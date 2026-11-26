"""Regression checks for cohort leakage and portfolio KPI denominators."""

import unittest
from datetime import timedelta

from src.run_analysis import COHORT_START, SIM_START, Totals, select_cohort, tradeoff


class AnalysisTests(unittest.TestCase):
    def test_activity_cutoff_volume_order_and_holdout_leakage(self):
        eligible_dates = [COHORT_START + timedelta(weeks=week) for week in range(12)]
        sales = {f"S{i:02}": dict.fromkeys(eligible_dates, 1) for i in range(21)}
        # The last observations on both sides of the cutoff belong to different periods.
        sales["S20"][SIM_START - timedelta(days=1)] = 10
        sales["S19"][SIM_START] = 100_000
        sales["SPARSE"] = dict.fromkeys(eligible_dates[:11], 1000)
        sales["FUTURE_ONLY"] = {SIM_START: 2_000_000}
        selection = select_cohort(sales)
        self.assertEqual([item["sku"] for item in selection],
                         ["S20"] + [f"S{i:02}" for i in range(19)])
        self.assertEqual(selection[0]["pre_units"], 22)
        self.assertEqual(selection[0]["pre_active_weeks"], 13)

    def test_fill_is_weighted_by_units_and_inventory_is_summed_across_skus(self):
        portfolio = Totals(demand=100, fulfilled=90, lost=10, inventory_days=140)
        portfolio.combine(Totals(demand=10, fulfilled=2, lost=8, inventory_days=70))
        values = portfolio.metrics(7)
        self.assertAlmostEqual(float(values["fill_rate"]), 92 / 110)
        self.assertEqual(float(values["mean_end_inventory_units"]), 30.0)

    def test_break_even_uses_exact_unit_days_and_requires_an_inventory_tradeoff(self):
        prior = Totals(lost=30, inventory_days=149)
        next_policy = Totals(lost=23, inventory_days=201)
        result = tradeoff(prior, next_policy)
        self.assertEqual(result["additional_inventory_unit_days"], 52)
        self.assertEqual(result["avoided_lost_units"], 7)
        self.assertAlmostEqual(float(result["break_even_holding_days"]), 52 / 7, places=6)
        self.assertEqual(tradeoff(prior, prior)["break_even_holding_days"], "")
        self.assertEqual(tradeoff(prior, Totals(lost=23, inventory_days=100))[
            "break_even_holding_days"], "")


if __name__ == "__main__":
    unittest.main()
