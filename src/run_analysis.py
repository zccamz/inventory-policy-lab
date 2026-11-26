"""Evaluate periodic replenishment policies on a preselected UK retail assortment."""

import argparse
import csv
import gzip
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

if __package__:
    from .inventory import simulate
else:
    from inventory import simulate


ROOT = Path(__file__).resolve().parents[1]
COHORT_START = date(2011, 1, 3)
SIM_START = date(2011, 5, 2)
SCORE_START = date(2011, 5, 30)
SCORE_END = date(2011, 12, 4)
SCORE_DAYS = (SCORE_END - SCORE_START).days + 1
POLICIES = {"mean": None, "q80": 0.80, "q90": 0.90, "q95": 0.95, "q99": 0.99}
LEAD_TIMES = (3, 7, 14)


def load_demand(path):
    """Read positive, aggregated SKU-day units. Missing calendar dates imply zero."""
    demand = defaultdict(dict)
    dates = set()
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            day = date.fromisoformat(row["date"])
            sku = row["sku"]
            units = int(row["units"])
            if units <= 0 or not sku or day in demand[sku]:
                raise ValueError(f"Expected one positive record per SKU-day: {sku}, {day}")
            demand[sku][day] = units
            dates.add(day)
    if not dates or min(dates) > COHORT_START or max(dates) < SCORE_END:
        raise ValueError("Input does not span the cohort selection and evaluation dates")
    return demand


def select_cohort(demand):
    """Rank products on the 17 pre-simulation weeks, breaking ties by SKU."""
    candidates = []
    for sku, sales in demand.items():
        history = [(day, units) for day, units in sales.items() if COHORT_START <= day < SIM_START]
        active_weeks = len({(day - COHORT_START).days // 7 for day, _ in history})
        if active_weeks >= 12:
            candidates.append((sku, sum(units for _, units in history), active_weeks))
    candidates.sort(key=lambda item: (-item[1], item[0]))
    if len(candidates) < 20:
        raise ValueError("Fewer than 20 SKUs meet the pre-period activity threshold")
    return [
        {"rank": rank, "sku": sku, "pre_units": units, "pre_active_weeks": weeks}
        for rank, (sku, units, weeks) in enumerate(candidates[:20], start=1)
    ]


@dataclass
class Totals:
    demand: int = 0
    fulfilled: int = 0
    lost: int = 0
    inventory_days: int = 0
    orders: int = 0

    def observe(self, day):
        self.demand += day.demand
        self.fulfilled += day.fulfilled
        self.lost += day.lost
        self.inventory_days += day.closing_on_hand
        self.orders += int(day.ordered > 0)

    def combine(self, other):
        self.demand += other.demand
        self.fulfilled += other.fulfilled
        self.lost += other.lost
        self.inventory_days += other.inventory_days
        self.orders += other.orders

    def metrics(self, days):
        if self.fulfilled + self.lost != self.demand:
            raise ValueError("Fulfilled and lost units must sum to demand")
        # For portfolios, inventory_days already sums across SKUs at each day.
        return {
            "demand_units": self.demand,
            "served_units": self.fulfilled,
            "lost_units": self.lost,
            "fill_rate": f"{self.fulfilled / self.demand:.8f}" if self.demand else "",
            "inventory_unit_days": self.inventory_days,
            "mean_end_inventory_units": f"{self.inventory_days / days:.6f}",
            "orders": self.orders,
        }


def evaluate(demand, cohort):
    summary_rows, sku_rows, week_rows, tradeoff_rows = [], [], [], []
    expected_demand = {
        product["sku"]: sum(units for day, units in demand[product["sku"]].items()
                            if SCORE_START <= day <= SCORE_END)
        for product in cohort
    }
    for lead_days in LEAD_TIMES:
        previous = None
        for policy, quantile in POLICIES.items():
            portfolio = Totals()
            weekly = defaultdict(Totals)
            for product in cohort:
                sku = product["sku"]
                records = simulate(demand[sku], start=SIM_START, end=SCORE_END,
                                   lead_days=lead_days, quantile=quantile)
                scored = [day for day in records if SCORE_START <= day.date <= SCORE_END]
                if len(scored) != SCORE_DAYS:
                    raise ValueError(f"Missing evaluation days for {sku}")
                sku_total = Totals()
                for day in scored:
                    sku_total.observe(day)
                    if lead_days == 7:
                        monday = day.date - timedelta(days=day.date.weekday())
                        weekly[monday].observe(day)
                if sku_total.demand != expected_demand[sku]:
                    raise ValueError(f"Evaluation demand differs from input for {sku}")
                portfolio.combine(sku_total)
                if lead_days == 7:
                    sku_rows.append({"sku": sku, "policy": policy, **sku_total.metrics(SCORE_DAYS)})
            summary_rows.append({
                "lead_days": lead_days, "policy": policy, "skus": len(cohort),
                "evaluation_days": SCORE_DAYS, **portfolio.metrics(SCORE_DAYS),
            })
            if previous is not None:
                from_policy, from_total = previous
                tradeoff_rows.append({"lead_days": lead_days, "from_policy": from_policy,
                                      "to_policy": policy, **tradeoff(from_total, portfolio)})
            previous = policy, portfolio
            if lead_days == 7:
                crosscheck = Totals()
                for monday, totals in sorted(weekly.items()):
                    crosscheck.combine(totals)
                    week_rows.append({"week_start": monday.isoformat(), "policy": policy,
                                      **totals.metrics(7)})
                if len(weekly) * 7 != SCORE_DAYS or crosscheck != portfolio:
                    raise ValueError("Weekly and portfolio totals disagree")
    return summary_rows, sku_rows, week_rows, tradeoff_rows


def tradeoff(prior, next_policy):
    """Indifference ratio for a common holding cost and a common lost-unit penalty."""
    extra_stock_days = next_policy.inventory_days - prior.inventory_days
    avoided_loss = prior.lost - next_policy.lost
    threshold = (f"{extra_stock_days / avoided_loss:.6f}"
                 if avoided_loss > 0 and extra_stock_days >= 0 else "")
    return {"additional_inventory_unit_days": extra_stock_days, "avoided_lost_units": avoided_loss,
            "break_even_holding_days": threshold}


def write_table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "uk_daily_units.csv.gz",
                        help="Prepared SKU-day data (.csv.gz)")
    parser.add_argument("--out", type=Path, default=ROOT / "results",
                        help="Directory for the five result tables")
    args = parser.parse_args()
    demand = load_demand(args.data)
    cohort = select_cohort(demand)
    summary_rows, sku_rows, week_rows, tradeoff_rows = evaluate(demand, cohort)
    args.out.mkdir(parents=True, exist_ok=True)
    for filename, rows in [("cohort.csv", cohort), ("summary.csv", summary_rows),
                           ("sku_metrics.csv", sku_rows), ("weekly.csv", week_rows),
                           ("tradeoffs.csv", tradeoff_rows)]:
        write_table(args.out / filename, rows)
    print(f"Wrote {len(summary_rows)} scenarios for {len(cohort)} SKUs across "
          f"{SCORE_DAYS} evaluation days to {args.out}")


if __name__ == "__main__":
    main()
