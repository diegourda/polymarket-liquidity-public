"""Synthetic amounts in shares and gross cash units."""

import sys
import unittest
from fractions import Fraction as F
from itertools import combinations_with_replacement
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from maker_score_bounds import maker_score_bounds


class MakerScoreBoundsTest(unittest.TestCase):
    def test_same_volume_and_average_can_cross_first_threshold(self):
        self.assertEqual(maker_score_bounds(820000, 410000, ".40", ".60"), (196800, 205000))
        self.assertEqual(maker_score_bounds(820000, 410000, ".50", ".50"), (205000, 205000))

    def test_verified_zero_and_invalid_evidence(self):
        self.assertEqual(maker_score_bounds(0, 0, 0, 1), (0, 0))
        for values in [(0, 1, 0, 1), (-1, 0, 0, 1), (10, 6, 0, ".5"), (1, 1, 1, 0),
                       (1, 0, -1, 1), (1, 1, 0, 2), (True, 0, 0, 1), (1, 0.1, 0, 1)]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                maker_score_bounds(*values)

    def test_exact_scores_and_their_complements_stay_in_bounds(self):
        prices = [F(i, 5) for i in range(6)]
        for legs in combinations_with_replacement(prices, 4):
            shares = (1, 2, 3, 4)
            cash = sum(q * p for q, p in zip(shares, legs))
            score = sum(q * p * (1 - p) for q, p in zip(shares, legs))
            bounds = maker_score_bounds(10, cash, min(legs), max(legs))
            self.assertLessEqual(bounds[0], score)
            self.assertGreaterEqual(bounds[1], score)
            self.assertEqual(bounds, maker_score_bounds(10, 10 - cash, 1 - max(legs), 1 - min(legs)))
            excess = sum(q * (p - cash / 10)**2 for q, p in zip(shares, legs))
            self.assertEqual(bounds[1] - score, excess)
