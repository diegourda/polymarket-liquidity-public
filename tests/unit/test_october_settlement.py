"""Offline rendering of supplied settlement summaries, not a receipt re-audit."""

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from render_october_settlement import INPUT, MANIFEST, ROOT, TABLE, candidate_charge, compute_results, load_receipts, preserve_table, record_run, render_table

PUBLIC_SPLIT_AUDIT = Path("research/audits/2026-11-21-october-fee-flip-verification.md")
PUBLIC_SPLIT_LINK_REWRITES = {
    "https://github.com/diegourda/polymarket-liquidity-public/blob/ea5053a01/research/audits/2026-11-19-october-fee-holiday.md":
        "https://github.com/diegourda/polymarket-liquidity/blob/ea5053a01/research/audits/2026-11-19-october-fee-holiday.md",
    "https://github.com/diegourda/polymarket-liquidity-public/blob/ea5053a01/research/audits/2026-11-19-one-receipt-scope.md":
        "https://github.com/diegourda/polymarket-liquidity/blob/ea5053a01/research/audits/2026-11-19-one-receipt-scope.md",
}


def _reverse_windows_autocrlf(raw):
    """Reverse Git's pure LF -> CRLF working-tree translation on Windows.

    The Git index stores LF for both ``october_settlement.tex`` and the
    21 November audit, which are not marked ``-text`` in ``.gitattributes``.
    Only reverses when ``os.name == 'nt'`` and every newline is strictly CRLF
    with no bare CR, so mixed line endings or any content edit still fail
    SHA-256 verification.
    """
    if os.name != "nt" or b"\r\n" not in raw:
        return raw
    lf = raw.replace(b"\r\n", b"\n")
    if b"\r" not in lf and lf.replace(b"\n", b"\r\n") == raw:
        return lf
    return raw


def manifest_artifact_bytes(path):
    raw = _reverse_windows_autocrlf((ROOT / path).read_bytes())
    if Path(path) != PUBLIC_SPLIT_AUDIT:
        return raw
    # The public split rewrote exactly these two links. Reverse that publication-only
    # rewrite so the immutable pre-split manifest is checked against its original bytes.
    text = raw.decode("utf-8")
    for public_url, original_url in PUBLIC_SPLIT_LINK_REWRITES.items():
        if text.count(public_url) != 1:
            raise AssertionError(f"Expected one public-split link rewrite for {public_url}")
        text = text.replace(public_url, original_url)
    return text.encode("utf-8")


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
        self.assertEqual(table, TABLE.read_text(encoding="utf-8"))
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

    def test_committed_run_input_output_hashes_and_results_remain_valid(self):
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for field in ("input_manifests", "outputs"):
            for path, digest in manifest[field].items():
                self.assertEqual(hashlib.sha256(manifest_artifact_bytes(path)).hexdigest(), digest)
        self.assertEqual(manifest["results"], compute_results(self.rows))
        self.assertEqual(manifest["row_count"], len(self.rows))
        # Mixed line endings or bare CR must not be silently normalized.
        mixed = b"a\r\nb\nc\r\n"
        self.assertEqual(_reverse_windows_autocrlf(mixed), mixed)
        bare_cr = b"a\rb\r\n"
        self.assertEqual(_reverse_windows_autocrlf(bare_cr), bare_cr)

    def test_reruns_create_unique_records_and_preserve_original(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            original = directory / MANIFEST.name
            original.write_bytes(MANIFEST.read_bytes())
            before = original.read_bytes()
            first = record_run({"results": compute_results(self.rows)}, directory)
            first_bytes = first.read_bytes()
            second = record_run({"results": compute_results(self.rows)}, directory)
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_bytes(), first_bytes)
            self.assertEqual(original.read_bytes(), before)
            for path in (first, second):
                self.assertEqual(json.loads(path.read_text())["run_id"], path.stem)
                self.assertEqual(json.loads(path.read_text())["results"], compute_results(self.rows))

    def test_run_id_collision_refuses_to_overwrite(self):
        stamp = datetime(2026, 11, 21, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as directory, \
                patch("render_october_settlement.datetime") as clock, \
                patch("render_october_settlement.uuid4") as uuid:
            clock.now.return_value = stamp
            uuid.return_value.hex = "12345678"
            path = record_run({"results": []}, Path(directory))
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                record_run({"results": ["changed"]}, Path(directory))
            self.assertEqual(path.read_bytes(), before)

    def test_table_changes_require_explicit_provenance_review(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "table.tex"
            table = render_table(self.rows)
            preserve_table(path, table)
            before = path.read_bytes()
            preserve_table(path, table)
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ValueError):
                preserve_table(path, table + "% changed\n")
            self.assertEqual(path.read_bytes(), before)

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
