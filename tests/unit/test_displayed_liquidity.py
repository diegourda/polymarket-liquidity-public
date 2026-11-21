import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from displayed_liquidity import measure


def walk(levels, side="BUY", **changes):
    params = dict(side=side, shares=100, tick=".01", complete_side=True, fee_rate=".05")
    return measure(levels, **(params | changes))


class DisplayedDepthTest(unittest.TestCase):
    def test_fixed_shares_cash_fee_and_last_price(self):
        asks = walk([(".50", 60), (".40", 40)])
        self.assertEqual((asks.full_gross_cash, asks.full_modeled_fee, asks.full_cash_after_fee, asks.marginal_price),
                         (46, F("1.23"), F("47.23"), F(".50")))
        bids = walk([(".20", 60), (".30", 40)], "SELL")
        self.assertEqual((bids.full_gross_cash, bids.full_modeled_fee, bids.full_cash_after_fee, bids.marginal_price),
                         (24, F(".90"), F("23.10"), F(".20")))

    def test_prefix_empty_complete_and_undocumented_fee(self):
        levels = [(".40", 40), (".50", 30)]
        for complete, status in [(True, "insufficient_depth"), (False, "unknown_depth")]:
            a = walk(levels, complete_side=complete)
            self.assertEqual((a.status, a.visible_fill_shares, a.visible_principal), (status, 70, 31))
            self.assertIsNone(a.full_gross_cash)
            self.assertIsNone(a.full_cash_after_fee)
        self.assertEqual(walk([]).visible_fill_shares, 0)
        a = walk(levels, shares=50, complete_side=False, fee_rate=None)
        self.assertEqual((a.status, a.full_gross_cash), ("fillable", 21))
        self.assertIsNone(a.full_cash_after_fee)
        self.assertEqual(walk(levels, shares=50, fee_rate=0).full_cash_after_fee, 21)

    def test_old_price_depth_is_side_specific_and_extends_beyond_order(self):
        self.assertEqual(walk([(".23", 15), (".24", 25), (".25", 100)], shares=1,
                              reference_price=".24").visible_depth_at_reference, 40)
        self.assertEqual(walk([(".19", 40), (".20", 1)], "SELL", reference_price=".20").visible_depth_at_reference, 1)
        self.assertEqual(walk([(".25", 100)], reference_price=".24").visible_depth_at_reference, 0)
        self.assertTrue(walk([(".25", 100)], complete_side=False, reference_price=".24").reference_depth_complete)
        for side, price in [("BUY", ".23"), ("SELL", ".25")]:
            a = walk([(price, 1)], side, complete_side=False, reference_price=".24")
            self.assertEqual((a.visible_depth_at_reference, a.reference_depth_complete), (1, False))
        self.assertFalse(walk([], complete_side=False, reference_price=".24").reference_depth_complete)

    def test_old_reference_between_current_ticks(self):
        for side, last, old in [("BUY", ".23", ".235"), ("SELL", ".77", ".765")]:
            a = walk([(last, 1)], side, complete_side=False, reference_price=old)
            self.assertEqual((a.visible_depth_at_reference, a.reference_depth_complete), (1, True))
        self.assertTrue(walk([], "SELL", tick=".3", complete_side=False, reference_price=".95").reference_depth_complete)
        self.assertEqual(walk([(".99", 1)], complete_side=False).status, "insufficient_depth")

    def test_partial_snapshots_cannot_time_first_refill(self):
        def series(early):
            depths = [0] * 21
            if early:
                depths[1] = 1
            depths[19:] = [1, 1]
            return [walk([(".24", q)] if q else [], reference_price=".24").visible_depth_at_reference
                    for q in depths]
        a, b = series(True), series(False)
        self.assertEqual(a[::10], b[::10])
        self.assertEqual((a.index(1), b.index(1)), (1, 19))

    def test_depth_and_cost_monotonicity(self):
        levels = [(".31", 20), (".40", 50), (".41", 30)]
        charges = [walk(levels, shares=n).full_cash_after_fee / n for n in range(1, 101)]
        self.assertEqual(charges, sorted(charges))
        self.assertEqual(walk(levels), walk(list(reversed(levels))))
        depths = [walk(levels, reference_price=F(i, 100)).visible_depth_at_reference for i in range(1, 100)]
        self.assertEqual(depths, sorted(depths))
        for invalid in [[(".311", 1)], [(".31", -1)], [(".31", 1), (".310", 2)], [(0.31, 1)]]:
            with self.assertRaises(ValueError):
                walk(invalid)
