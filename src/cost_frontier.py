"""Compare simulated policies using a common holding cost and lost-unit penalty."""

import argparse
import csv
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path


SUMMARY = Path(__file__).resolve().parents[1] / "results" / "summary.csv"


@dataclass(frozen=True)
class Policy:
    name: str
    inventory_days: int
    lost: int

    def cost(self, penalty_days):
        return self.inventory_days + self.lost * penalty_days


def optimal_intervals(policies):
    """Find the nonnegative penalty interval on which each line is cheapest.

    Each competitor supplies at most one lower or upper bound. Keep exact
    fractions to preserve ties at the breakpoints. None denotes infinity.
    """
    intervals = []
    for candidate in policies:
        low, high = Fraction(0), None
        for rival in policies:
            delta_loss = rival.lost - candidate.lost
            extra_stock = candidate.inventory_days - rival.inventory_days
            if delta_loss == 0:
                if extra_stock > 0:
                    break
                continue
            crossing = Fraction(extra_stock, delta_loss)
            if delta_loss > 0:
                low = max(low, crossing)
            else:
                high = crossing if high is None else min(high, crossing)
        else:
            if high is None or low <= high:
                intervals.append((low, high, candidate.name))
    return sorted(intervals, key=lambda row: (row[0], row[2]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lead-days", type=int, choices=(3, 7, 14), default=7)
    parser.add_argument("--penalty-days", type=Fraction,
                        help="Cost of losing one unit divided by the cost of storing it for a day")
    parser.add_argument("--summary", type=Path, default=SUMMARY)
    args = parser.parse_args()
    if args.penalty_days is not None and args.penalty_days < 0:
        parser.error("--penalty-days must be nonnegative")
    with args.summary.open(encoding="utf-8", newline="") as stream:
        policies = [
            Policy(row["policy"], int(row["inventory_unit_days"]), int(row["lost_units"]))
            for row in csv.DictReader(stream) if int(row["lead_days"]) == args.lead_days
        ]
    if not policies:
        parser.error("No policy results for this supplier lead time")

    print(f"Lowest simulated cost at a {args.lead_days}-day supplier lead time")
    print("Penalty intervals in days of unit holding cost (boundaries rounded; ties at shared endpoints)")
    print(f"{'policy':<12}{'from':>12}{'through':>12}")
    for low, high, name in optimal_intervals(policies):
        upper = "unbounded" if high is None else f"{float(high):.4f}"
        print(f"{name:<12}{float(low):>12.4f}{upper:>12}")
    if args.penalty_days is not None:
        best_cost = min(p.cost(args.penalty_days) for p in policies)
        winners = [p.name for p in policies if p.cost(args.penalty_days) == best_cost]
        print(f"At {float(args.penalty_days):g} days: {', '.join(winners)}")


if __name__ == "__main__":
    main()
