"""Offline rendering of supplied settlement summaries, not a receipt re-audit."""

from copy import deepcopy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from render_october_settlement import INPUT, MANIFEST, ROOT, TABLE, candidate_charge, compute_results, load_receipts, render_table


class OctoberSettlementTest(unittest.TestCase):
    def setUp(self):
        self.data = load_receipts(INPUT)
        self.rows = self.data["receipts"]

    def test_candidate_predictions_and_comparison_are_exact(self):
        results = compute_results(self.rows)
        self.assertEqual([Decimal(row["candidate_fee_pusd"]) for row in results], [
            Decimal("0.000851148"), Decimal("0.053946"),
            Decimal("0.0011613375"), Decimal("0.0001488510"),
        ])
        self.assertEqual([row["within_comparison_tolerance"] for row in results],
                         [False, True, True, True])
        self.assertGreater(Decimal(results[0]["candidate_fee_pusd"]), Decimal("0.000001"))
        self.assertEqual([Decimal(row["absolute_difference_pusd"]) for row in results], [
            Decimal("0.000851148"), Decimal("0.000006"),
            Decimal("0.0000013375"), Decimal("0.0000088510"),
        ])

    def test_price_boundaries_and_invalid_parameters(self):
        for price in ("0", "1"):
            self.assertEqual(candidate_charge("100", price), Decimal(0))
        for shares, price in (("0", "0.5"), ("-1", "0.5"), ("1", "-0.1"),
                              ("1", "1.1"), ("NaN", "0.5"), ("1", "Infinity")):
            with self.subTest(shares=shares, price=price), self.assertRaises(ValueError):
                candidate_charge(shares, price)

    def test_table_matches_derived_input_and_committed_output(self):
        table = render_table(self.rows)
        self.assertEqual(table, TABLE.read_text())
        self.assertEqual(table.count(r"\texttt{0x"), 4)
        for row in compute_results(self.rows):
            self.assertIn(row["tx_hash"], table)
            self.assertIn(row["market"], table)
            self.assertIn(row["gross_fee_pusd"] + " & " + row["candidate_fee_pusd"], table)
        self.assertIn(r"\label{tab:october-settlement}", table)

    def test_empty_input_is_not_a_settlement_table(self):
        self.assertEqual(compute_results([]), [])
        with self.assertRaises(ValueError):
            render_table([])
        empty = deepcopy(self.data)
        empty["receipts"] = []
        self.assert_invalid_input(empty)

    def test_manifest_hashes_and_results_match_committed_bytes(self):
        manifest = json.loads(MANIFEST.read_text())
        for field in ("input_manifests", "worktree_scripts_sha256", "outputs"):
            for path, digest in manifest[field].items():
                self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
        self.assertEqual(manifest["results"], compute_results(self.rows))
        self.assertEqual(manifest["row_count"], len(self.rows))

    def assert_invalid_input(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "summary.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_receipts(path)

    def test_bad_decoded_fields_are_rejected(self):
        for field, value in (("tx_hash", "0xbad"), ("price", "NaN"),
                             ("gross_fee_pusd", "-0.1"), ("side", "UNKNOWN"),
                             ("market", r"unsafe\input"),
                             ("block_time_utc", "2026-10-22T02:37:23")):
            with self.subTest(field=field):
                bad = deepcopy(self.data)
                bad["receipts"][0][field] = value
                self.assert_invalid_input(bad)
        duplicate = deepcopy(self.data)
        duplicate["receipts"].append(duplicate["receipts"][0])
        self.assert_invalid_input(duplicate)
