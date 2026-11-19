"""One published example. Amounts are score units before normalization."""

from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from check_quote_score_example import replay


class PublishedExampleTest(unittest.TestCase):
    def test_economic_side_changes_the_score_but_preserves_total_points(self):
        printed, corrected = replay()
        self.assertEqual(printed, (Fraction(1000, 9), 175, Fraction(1000, 9)))
        self.assertEqual(corrected, (275, Fraction(100, 9), Fraction(275, 3)))
        self.assertEqual(sum(printed[:2]), sum(corrected[:2]))
