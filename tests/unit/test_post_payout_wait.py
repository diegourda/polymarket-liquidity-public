"""Hand-worked synthetic payouts. No network or participant records."""

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from post_payout_wait import Wait, first_passive_fill  # noqa: E402


class PostPayoutTests(unittest.TestCase):
    def test_gap_before_fill_only_bounds_wait(self):
        self.assertEqual(first_passive_fill(10, [8], [(0, 3), (6, 10)]),
                         Wait("interval", 3, 8))

    def test_gap_after_verified_fill_does_not_hide_first(self):
        self.assertEqual(first_passive_fill(10, [8], [(0, 8), (9, 10)]),
                         Wait("exact", 8, 8))

    def test_empty_island_cannot_extend_verified_prefix(self):
        self.assertEqual(first_passive_fill(10, [], [(6, 10), (0, 3)]),
                         Wait("censored", 3, None))

    def test_coverage_union_is_order_independent_and_clipped(self):
        spans = [(4, 12), (2, 4), (-1, 3)]
        self.assertEqual(first_passive_fill(10, [], spans),
                         Wait("no_fill_in_window", 10, None))

    def test_follow_up_starts_strictly_after_credit_and_includes_horizon(self):
        self.assertEqual(first_passive_fill(10, [11, 10, 0, -1, 10], [(0, 10)]),
                         Wait("exact", 10, 10))

    def test_no_coverage_with_and_without_a_proven_fill(self):
        self.assertEqual(first_passive_fill(10, [], []), Wait("unobserved", 0, None))
        self.assertEqual(first_passive_fill(10, [4], []), Wait("interval", 0, 4))

    def test_different_order_and_duplicate_fills_preserve_earliest_wait(self):
        self.assertEqual(first_passive_fill(10, [9, 3, 5, 3], [(0, 4)]),
                         Wait("exact", 3, 3))

    def test_invalid_inputs_fail_even_if_a_fill_or_gap_was_already_seen(self):
        for horizon, fills, spans in [(0, [], []), (5, [1, True], []),
                                      (5, [], [(2, 3), (4, 4)]),
                                      (5, [], [(0, 1.5)])]:
            with self.subTest(horizon=horizon, fills=fills, spans=spans):
                with self.assertRaises(ValueError):
                    first_passive_fill(horizon, fills, spans)

    def test_bounds_cover_possible_unseen_fills(self):
        # Each tick is complete (0/1 actual fills), or incomplete (no fill,
        # hidden fill, observed fill). The oracle knows even the hidden rows.
        states = [(True, False, False), (True, True, True), (False, False, False),
                  (False, True, False), (False, True, True)]
        horizon = 5
        for episode in product(states, repeat=horizon):
            spans, observed, actual = [], [], []
            for tick, (certified, happened, seen) in enumerate(episode, start=1):
                if certified:
                    spans.append((tick - 1, tick))
                if seen:
                    observed.append(tick)
                if happened:
                    actual.append(tick)
            result = first_passive_fill(horizon, observed, spans)
            first = min(actual, default=horizon + 1)
            if result.status == "exact":
                self.assertEqual((result.lower_ms, result.upper_ms), (first, first))
            else:
                self.assertLess(result.lower_ms, first)
                if result.upper_ms is not None:
                    self.assertLessEqual(first, result.upper_ms)
                if result.status == "no_fill_in_window":
                    self.assertFalse(actual)
