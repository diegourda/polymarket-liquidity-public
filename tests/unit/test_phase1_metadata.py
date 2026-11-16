"""Synthetic, offline tests for the Phase 1 metadata checker."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
from check_phase1_metadata import REQUIRED_CROSSWALK_COLUMNS, validate_run  # noqa: E402


class Phase1MetadataCheckerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "AGENTS.md").write_text("synthetic test root\n", encoding="utf-8")
        self.manifest_dir = self.root / "data" / "manifests" / "phase1_market_metadata"
        self.manifest_dir.mkdir(parents=True)
        self.raw_dir = self.root / "data" / "raw" / "phase1_market_metadata"
        self.raw_dir.mkdir(parents=True)
        self.manifest_path = self.manifest_dir / "run.json"
        self.scope_path = self.root / "research" / "audits" / "phase1-metadata-scope.md"
        self.scope_path.parent.mkdir(parents=True)
        self.scope_path.write_text("synthetic approved scope\n", encoding="utf-8")
        self.crosswalk_path = self.root / "research" / "market_policy_crosswalk.csv"
        self.crosswalk_path.parent.mkdir(parents=True, exist_ok=True)
        self.manifest = self.empty_interrupted_manifest()
        self.manifest["scope"]["sha256"] = hashlib.sha256(self.scope_path.read_bytes()).hexdigest()
        self.write_manifest()
        self.write_crosswalk([])

    def tearDown(self) -> None:
        self.temp.cleanup()

    def empty_interrupted_manifest(self) -> dict:
        return {
            "schema_version": "1.0",
            "run_id": "synthetic-run-20261116-001",
            "status": "interrupted",
            "created_at_utc": "2026-11-16T12:00:00Z",
            "interruption_reason": "synthetic stop before any request",
            "scope": {
                "path": "research/audits/phase1-metadata-scope.md",
                "sha256": "a" * 64,
                "approval_status": "approved",
                "approval_reference": "synthetic-user-decision",
            },
            "collection_approval": {
                "status": "approved",
                "reference": "synthetic-collection-approval",
            },
            "rights_basis": {
                "status": "written_permission_or_clarification",
                "evidence_reference": "synthetic-rights-letter",
            },
            "source": {
                "source_id": "SRC-008",
                "name": "Synthetic Gamma metadata fixture",
                "base_url": "https://gamma-api.polymarket.com",
                "retrieval_timezone": "UTC",
                "event_timezone": "UTC",
                "access_restrictions": ["synthetic fixture only"],
            },
            "retrieval_interval": {
                "start_utc": "2026-11-16T12:00:00Z",
                "end_utc": "2026-11-16T12:00:00Z",
            },
            "event_interval": {
                "start_utc": "2026-02-17T00:00:00Z",
                "end_utc": "2026-11-08T23:59:59Z",
                "timezone": "UTC",
            },
            "lineage": {
                "git_commit": "synthetic-commit",
                "config_sha256": "b" * 64,
                "code_sha256": "c" * 64,
                "dependency_lock_sha256": "d" * 64,
                "transformation_path": "scripts/check_phase1_metadata.py",
            },
            "counts": {
                "request_attempts": 0,
                "receipts": 0,
                "markets": 0,
                "crosswalk_rows": 0,
            },
            "missingness": {
                "unknown_fields": 0,
                "disputed_fields": 0,
                "not_applicable_fields": 0,
            },
            "receipts": [],
            "supported_intervals": [],
        }

    def write_manifest(self) -> None:
        self.manifest_path.write_text(json.dumps(self.manifest, indent=2), encoding="utf-8")

    def write_crosswalk(self, rows: list[dict[str, str]]) -> None:
        with self.crosswalk_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=sorted(REQUIRED_CROSSWALK_COLUMNS))
            writer.writeheader()
            writer.writerows(rows)

    def add_receipt(self) -> None:
        body = b'{"synthetic":true}\n'
        raw_path = self.raw_dir / "receipt-001.json"
        raw_path.write_bytes(body)
        self.manifest["receipts"] = [
            {
                "receipt_id": "receipt-001",
                "path": "data/raw/phase1_market_metadata/receipt-001.json",
                "status": "http_200",
                "http_status": 200,
                "source_url": "https://gamma-api.polymarket.com/markets",
                "query": {"limit": 1},
                "received_at_utc": "2026-11-16T12:01:00Z",
                "size_bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
                "content_encoding": "identity",
                "body_complete": True,
                "source_id": "SRC-008",
            }
        ]
        self.manifest["counts"].update(
            {"request_attempts": 1, "receipts": 1, "markets": 1, "crosswalk_rows": 1}
        )
        self.manifest["status"] = "complete"

    def crosswalk_row(self) -> dict[str, str]:
        row = {column: "" for column in REQUIRED_CROSSWALK_COLUMNS}
        row.update(
            {
                "run_id": self.manifest["run_id"],
                "market_id": "synthetic-market-001",
                "venue": "Polymarket International CLOB",
                "market_group": "synthetic-group",
                "event_id": "synthetic-event-001",
                "condition_id": "synthetic-condition-001",
                "outcome_id": "synthetic-outcome-001",
                "protocol_version": "synthetic-v1",
                "start_date_utc": "2026-02-18T12:00:00Z",
                "end_date_utc": "UNKNOWN",
                "lifecycle_status": "unknown",
                "retrieved_at_utc": "2026-11-16T12:01:00Z",
                "source_ids": "SRC-008",
                "receipt_ids": "receipt-001",
                "evidence_basis": "retrieval_only",
                "disputed_claim_ids": "",
                "interval_status": "unknown",
                "valid_from_utc": "",
                "valid_to_utc": "",
                "interval_source_id": "",
            }
        )
        for field in (
            "fee_enabled",
            "fee_rate",
            "fee_exponent",
            "taker_only",
            "rebate_rate",
            "quote_reward_allocation",
            "quote_reward_min_size",
            "quote_reward_max_spread",
            "quote_reward_start_date",
            "quote_reward_end_date",
        ):
            row[f"{field}_current"] = ""
            row[f"{field}_current_status"] = "unknown"
            row[f"{field}_historical"] = ""
            row[f"{field}_historical_status"] = "unknown"
        return row

    def errors(self) -> list[str]:
        self.write_manifest()
        return validate_run(self.manifest_path, self.crosswalk_path)

    def test_empty_interrupted_run_keeps_status_and_is_valid(self) -> None:
        self.assertEqual([], self.errors())

    def test_duplicate_run_identity_is_rejected(self) -> None:
        duplicate = self.manifest_dir / "duplicate.json"
        duplicate.write_text(json.dumps(self.manifest), encoding="utf-8")
        self.assertTrue(any("duplicate run identity" in error for error in self.errors()))

    def test_receipt_hash_mismatch_is_rejected(self) -> None:
        self.add_receipt()
        self.write_crosswalk([self.crosswalk_row()])
        (self.raw_dir / "receipt-001.json").write_text("changed\n", encoding="utf-8")
        self.assertTrue(any("sha256: recorded hash does not match" in error for error in self.errors()))

    def test_unsupported_historical_interval_boundary_is_rejected(self) -> None:
        self.add_receipt()
        row = self.crosswalk_row()
        row.update(
            {
                "source_ids": "SRC-004;SRC-008",
                "evidence_basis": "dated_primary_source",
                "interval_status": "supported",
                "valid_from_utc": "2026-02-17T00:00:00Z",
                "valid_to_utc": "2026-02-19T00:00:00Z",
                "interval_source_id": "SRC-004",
                "fee_rate_historical": "0.25",
                "fee_rate_historical_status": "verified",
            }
        )
        self.manifest["supported_intervals"] = [
            {
                "market_id": "synthetic-market-001",
                "field": "fee_rate",
                "valid_from_utc": "2026-02-18T00:00:00Z",
                "valid_to_utc": "2026-02-19T00:00:00Z",
                "source_id": "SRC-004",
            }
        ]
        self.write_crosswalk([row])
        self.assertTrue(any("interval boundary is not supported" in error for error in self.errors()))

    def test_source_zero_is_distinct_from_unknown_historical_fee(self) -> None:
        self.add_receipt()
        row = self.crosswalk_row()
        row["fee_rate_current"] = "0"
        row["fee_rate_current_status"] = "reported"
        row["quote_reward_allocation_current"] = "0"
        row["quote_reward_allocation_current_status"] = "reported"
        self.write_crosswalk([row])
        self.assertEqual([], self.errors())

    def test_missing_required_lineage_is_rejected(self) -> None:
        del self.manifest["lineage"]["dependency_lock_sha256"]
        self.assertTrue(any("lineage.dependency_lock_sha256: required" in error for error in self.errors()))

    def test_scope_hash_must_match_the_approved_file(self) -> None:
        self.manifest["scope"]["sha256"] = "e" * 64
        self.assertTrue(any("does not match the approved scope file" in error for error in self.errors()))

    def test_receipt_missing_a_required_field_is_rejected(self) -> None:
        self.add_receipt()
        del self.manifest["receipts"][0]["query"]
        self.write_crosswalk([self.crosswalk_row()])
        self.assertTrue(any("missing fields: query" in error for error in self.errors()))

    def test_invalid_receipt_path_is_rejected(self) -> None:
        self.add_receipt()
        self.manifest["receipts"][0]["path"] = "data/raw/phase1_market_metadata/../../outside.json"
        self.write_crosswalk([self.crosswalk_row()])
        self.assertTrue(any("must stay under data/raw/phase1_market_metadata" in error for error in self.errors()))

    def test_retrieval_only_evidence_cannot_assign_historical_value(self) -> None:
        self.add_receipt()
        row = self.crosswalk_row()
        row.update(
            {
                "interval_status": "supported",
                "valid_from_utc": "2026-02-18T00:00:00Z",
                "valid_to_utc": "2026-02-19T00:00:00Z",
                "interval_source_id": "SRC-008",
                "fee_rate_historical": "0.25",
                "fee_rate_historical_status": "verified",
            }
        )
        self.manifest["supported_intervals"] = [
            {
                "market_id": "synthetic-market-001",
                "field": "fee_rate",
                "valid_from_utc": "2026-02-18T00:00:00Z",
                "valid_to_utc": "2026-02-19T00:00:00Z",
                "source_id": "SRC-008",
            }
        ]
        self.write_crosswalk([row])
        self.assertTrue(any("retrieval-only evidence cannot support" in error for error in self.errors()))


if __name__ == "__main__":
    unittest.main()
