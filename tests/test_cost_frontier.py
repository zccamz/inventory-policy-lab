import unittest
from fractions import Fraction

from src.cost_frontier import Policy, optimal_intervals


class FrontierTests(unittest.TestCase):
    def test_ties_dominance_and_middle_policy_above_lower_envelope(self):
        baseline = Policy("mean", 0, 4)
        expensive_middle = Policy("q80", 6, 3)
        winner = Policy("q90", 9, 2)
        dominated = Policy("q99", 11, 2)
        crossing = Fraction(9, 2)
        self.assertEqual(
            optimal_intervals([baseline, expensive_middle, winner, dominated]),
            [(0, crossing, "mean"), (crossing, None, "q90")],
        )
        self.assertEqual(baseline.cost(crossing), winner.cost(crossing))
