"""Deterministic, hand-checkable examples for the project's inventory policies."""

import unittest
from datetime import date, timedelta

from src.inventory import simulate


MONDAY = date(2011, 5, 2)
DAY = timedelta(days=1)


def constant_sales(units, days_before, days_after):
    return {MONDAY + i * DAY: units for i in range(-days_before, days_after + 1)}


class InventoryTests(unittest.TestCase):
    def test_receipts_can_serve_demand_that_day_and_lost_sales_are_final(self):
        sales = constant_sales(2, days_before=56, days_after=28)
        rows = simulate(sales, start=MONDAY, end=MONDAY + 28 * DAY)

        self.assertEqual(rows[0].ordered, 28)
        self.assertEqual(sum(row.lost for row in rows[:7]), 14)
        self.assertEqual(sum(row.fulfilled for row in rows[:7]), 0)
        self.assertEqual((rows[7].opening_on_hand, rows[7].received), (0, 28))
        self.assertEqual((rows[7].fulfilled, rows[7].closing_on_hand), (2, 26))
        self.assertEqual(rows[7].ordered, 0)
        self.assertEqual(rows[14].ordered, 14)
        self.assertEqual(sum(row.lost for row in rows[7:]), 0)

    def test_open_orders_remain_in_inventory_position(self):
        sales = constant_sales(2, days_before=56, days_after=14)
        rows = simulate(sales, start=MONDAY, end=MONDAY + 14 * DAY, lead_days=14)

        self.assertEqual((rows[0].ordered, rows[0].outstanding), (42, 42))
        self.assertEqual((rows[7].target, rows[7].ordered, rows[7].outstanding), (42, 0, 42))
        self.assertEqual((rows[14].received, rows[14].outstanding), (42, 0))

    def test_nearest_rank_uses_all_complete_windows_and_no_current_or_future_demand(self):
        # Eleven days with demand 1 through 11. The four 8-day totals are
        # 36, 44, 52 and 60. Earlier and later values must not enter this review.
        sales = {MONDAY + offset * DAY: offset + 12 for offset in range(-11, 0)}
        sales[MONDAY - 12 * DAY] = 9999
        sales[MONDAY] = 9999
        sales[MONDAY + DAY] = 9999
        for q, expected in ((None, 48), (0.50, 44), (0.80, 60), (1.0, 60)):
            with self.subTest(q=q):
                first = simulate(sales, start=MONDAY, end=MONDAY, lead_days=1,
                                 quantile=q, lookback_days=11)[0]
                self.assertEqual((first.target, first.ordered), (expected, expected))

    def test_missing_dates_are_zero_and_mean_target_rounds_up(self):
        sales = {MONDAY - DAY: 1}
        first = simulate(sales, start=MONDAY, end=MONDAY, lead_days=1, lookback_days=11)[0]
        self.assertEqual((first.target, first.demand), (1, 0))

    def test_daily_flows_and_weekly_reviews_for_each_scenario(self):
        sales = {MONDAY + i * DAY: (i * i) % 13 for i in range(-56, 85) if i % 3}
        for lead in (3, 7, 14):
            for quantile in (None, .80, .90, .95, .99):
                with self.subTest(lead=lead, quantile=quantile):
                    rows = simulate(sales, start=MONDAY, end=MONDAY + 84 * DAY,
                                    lead_days=lead, quantile=quantile)
                    self.assertEqual(len(rows), 85)
                    on_hand = pipeline = 0
                    for i, row in enumerate(rows):
                        self.assertEqual(row.date, MONDAY + i * DAY)
                        self.assertEqual(row.opening_on_hand, on_hand)
                        self.assertEqual(row.received, rows[i - lead].ordered if i >= lead else 0)
                        self.assertEqual(row.demand, row.fulfilled + row.lost)
                        self.assertGreaterEqual(row.lost, 0)
                        self.assertGreaterEqual(row.fulfilled, 0)
                        on_hand += row.received - row.fulfilled
                        pipeline += row.ordered - row.received
                        self.assertEqual((row.closing_on_hand, row.outstanding), (on_hand, pipeline))
                        self.assertGreaterEqual(min(on_hand, pipeline), 0)
                        if row.date.weekday() != 0:
                            self.assertIsNone(row.target)
                            self.assertEqual(row.ordered, 0)
                        else:
                            self.assertIsNotNone(row.target)

    def test_zero_sales_and_invalid_inputs(self):
        rows = simulate({}, start=MONDAY, end=MONDAY + 20 * DAY, quantile=.90)
        self.assertTrue(all(row.ordered == row.fulfilled == row.lost == row.closing_on_hand == 0
                            for row in rows))
        for kwargs in ({"quantile": 0}, {"quantile": 1.2}, {"lead_days": 0},
                       {"lookback_days": 0}, {"lookback_days": 7, "quantile": .9}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                simulate({}, start=MONDAY, end=MONDAY, **kwargs)
        with self.assertRaises(ValueError):
            simulate({MONDAY: -1}, start=MONDAY, end=MONDAY)


if __name__ == "__main__":
    unittest.main()
