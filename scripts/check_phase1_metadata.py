"""Check local Phase 1 metadata receipts and policy crosswalk rows.

This checker is offline by design. It reads only the manifest, receipt files,
and crosswalk paths supplied on the command line.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse


HASH_RE = re.compile(r"^[0-9a-f]{64}$")
HISTORICAL_FIELDS = (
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
)
CURRENT_FIELDS = HISTORICAL_FIELDS
BOOLEAN_FIELDS = {"fee_enabled", "taker_only"}
DATE_FIELDS = {"quote_reward_start_date", "quote_reward_end_date"}
REQUIRED_MANIFEST_KEYS = (
    "schema_version",
    "run_id",
    "status",
    "created_at_utc",
    "scope",
    "collection_approval",
    "rights_basis",
    "source",
    "retrieval_interval",
    "event_interval",
    "lineage",
    "counts",
    "missingness",
    "receipts",
    "supported_intervals",
)
REQUIRED_CROSSWALK_COLUMNS = {
    "run_id",
    "market_id",
    "venue",
    "market_group",
    "event_id",
    "condition_id",
    "outcome_id",
    "protocol_version",
    "start_date_utc",
    "end_date_utc",
    "lifecycle_status",
    "retrieved_at_utc",
    "source_ids",
    "receipt_ids",
    "evidence_basis",
    "disputed_claim_ids",
    "interval_status",
    "valid_from_utc",
    "valid_to_utc",
    "interval_source_id",
    *{
        f"{field}_{period}{suffix}"
        for field in CURRENT_FIELDS
        for period, suffix in (("current", "_status"), ("historical", "_status"))
    },
    *{
        f"{field}_{period}"
        for field in CURRENT_FIELDS
        for period in ("current", "historical")
    },
}
RECEIPT_KEYS = (
    "receipt_id",
    "path",
    "status",
    "http_status",
    "source_url",
    "query",
    "received_at_utc",
    "size_bytes",
    "sha256",
    "content_encoding",
    "body_complete",
    "source_id",
)


def _is_nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_utc_datetime(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _repo_root(path: Path) -> Path | None:
    for candidate in (path.parent, *path.parent.parents):
        if (candidate / "AGENTS.md").is_file() or (candidate / ".git").exists():
            return candidate
    return None


def _list(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def _check_decimal(value: str, label: str, errors: list[str]) -> None:
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        errors.append(f"{label}: expected a decimal value, got {value!r}")
        return
    if not parsed.is_finite() or parsed < 0:
        errors.append(f"{label}: expected a finite non-negative decimal")


def _check_market_value(field: str, value: str, label: str, errors: list[str]) -> None:
    if field in BOOLEAN_FIELDS:
        if value.lower() not in {"true", "false"}:
            errors.append(f"{label}: expected true or false")
    elif field in DATE_FIELDS:
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            try:
                date.fromisoformat(value)
            except ValueError:
                errors.append(f"{label}: expected an ISO date or timestamp")
    else:
        _check_decimal(value, label, errors)


def _load_json(path: Path, label: str, errors: list[str]) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: cannot read JSON: {exc}")
        return None
    if not isinstance(value, dict):
        errors.append(f"{label}: expected a JSON object")
        return None
    return value


def validate_run(manifest_path: str | Path, crosswalk_path: str | Path) -> list[str]:
    """Return validation errors for one local run; an empty list means valid."""
    manifest_path = Path(manifest_path).resolve()
    crosswalk_path = Path(crosswalk_path).resolve()
    errors: list[str] = []
    root = _repo_root(manifest_path)
    if root is None:
        return ["manifest: cannot find repository root (AGENTS.md or .git)"]
    manifest = _load_json(manifest_path, "manifest", errors)
    if manifest is None:
        return errors

    missing = [key for key in REQUIRED_MANIFEST_KEYS if key not in manifest]
    if missing:
        errors.append("manifest: missing required lineage keys: " + ", ".join(missing))

    run_id = manifest.get("run_id")
    if not _is_nonempty(run_id):
        errors.append("manifest.run_id: must be a non-empty string")
    else:
        for sibling in manifest_path.parent.glob("*.json"):
            if sibling.resolve() == manifest_path:
                continue
            other = _load_json(sibling, f"manifest {sibling.name}", errors)
            if other and other.get("run_id") == run_id:
                errors.append(f"manifest.run_id: duplicate run identity also used by {sibling.name}")

    scope = manifest.get("scope")
    if not isinstance(scope, dict):
        errors.append("manifest.scope: expected an object")
    else:
        if not HASH_RE.fullmatch(str(scope.get("sha256", ""))):
            errors.append("manifest.scope.sha256: expected a 64-character SHA-256")
        if not _is_nonempty(scope.get("path")):
            errors.append("manifest.scope.path: required")
        else:
            scope_relative = PurePosixPath(str(scope["path"]))
            if scope_relative.is_absolute() or ".." in scope_relative.parts or "\\" in str(scope["path"]):
                errors.append("manifest.scope.path: expected a safe repository-relative POSIX path")
            else:
                scope_file = (root / Path(*scope_relative.parts)).resolve()
                try:
                    scope_file.relative_to(root)
                except ValueError:
                    errors.append("manifest.scope.path: resolves outside the repository")
                else:
                    if not scope_file.is_file():
                        errors.append("manifest.scope.path: approved scope file does not exist")
                    elif HASH_RE.fullmatch(str(scope.get("sha256", ""))):
                        actual_scope_hash = hashlib.sha256(scope_file.read_bytes()).hexdigest()
                        if actual_scope_hash != scope.get("sha256"):
                            errors.append("manifest.scope.sha256: does not match the approved scope file")
        if scope.get("approval_status") != "approved" or not _is_nonempty(scope.get("approval_reference")):
            errors.append("manifest.scope: approved scope and its decision reference are required")

    collection_approval = manifest.get("collection_approval")
    if not isinstance(collection_approval, dict) or collection_approval.get("status") != "approved" or not _is_nonempty(collection_approval.get("reference")):
        errors.append("manifest.collection_approval: separate approval and its reference are required")

    rights_basis = manifest.get("rights_basis")
    if not isinstance(rights_basis, dict) or rights_basis.get("status") != "written_permission_or_clarification" or not _is_nonempty(rights_basis.get("evidence_reference")):
        errors.append("manifest.rights_basis: written permission or clarification evidence is required")

    source = manifest.get("source")
    if not isinstance(source, dict):
        errors.append("manifest.source: expected an object")
    else:
        for key in ("source_id", "name", "base_url", "retrieval_timezone", "event_timezone", "access_restrictions"):
            if key not in source or source[key] in (None, "", []):
                errors.append(f"manifest.source.{key}: required")
        parsed_base = urlparse(str(source.get("base_url", "")))
        if parsed_base.scheme != "https" or parsed_base.hostname != "gamma-api.polymarket.com":
            errors.append("manifest.source.base_url: expected the documented Gamma HTTPS host")

    for interval_name in ("retrieval_interval", "event_interval"):
        interval = manifest.get(interval_name)
        if not isinstance(interval, dict):
            errors.append(f"manifest.{interval_name}: expected an object")
            continue
        for endpoint in ("start_utc", "end_utc"):
            if not _is_utc_datetime(interval.get(endpoint)):
                errors.append(f"manifest.{interval_name}.{endpoint}: expected a timezone-aware timestamp")

    lineage = manifest.get("lineage")
    if not isinstance(lineage, dict):
        errors.append("manifest.lineage: expected an object")
    else:
        for key in ("git_commit", "config_sha256", "code_sha256", "dependency_lock_sha256", "transformation_path"):
            if not _is_nonempty(lineage.get(key)):
                errors.append(f"manifest.lineage.{key}: required")
        for key in ("config_sha256", "code_sha256", "dependency_lock_sha256"):
            if key in lineage and not HASH_RE.fullmatch(str(lineage[key])):
                errors.append(f"manifest.lineage.{key}: expected a 64-character SHA-256")

    counts = manifest.get("counts")
    if not isinstance(counts, dict):
        errors.append("manifest.counts: expected an object")
        counts = {}
    for key in ("request_attempts", "receipts", "markets", "crosswalk_rows"):
        if not isinstance(counts.get(key), int) or counts.get(key, -1) < 0:
            errors.append(f"manifest.counts.{key}: expected a non-negative integer")
    if isinstance(counts.get("request_attempts"), int) and counts["request_attempts"] > 40:
        errors.append("manifest.counts.request_attempts: exceeds the approved cap of 40")
    if isinstance(counts.get("markets"), int) and counts["markets"] > 16:
        errors.append("manifest.counts.markets: exceeds the approved cap of 16")

    missingness = manifest.get("missingness")
    if not isinstance(missingness, dict) or any(not isinstance(missingness.get(key), int) or missingness[key] < 0 for key in ("unknown_fields", "disputed_fields", "not_applicable_fields")):
        errors.append("manifest.missingness: unknown, disputed, and not-applicable counts are required")

    receipts = manifest.get("receipts")
    if not isinstance(receipts, list):
        errors.append("manifest.receipts: expected a list")
        receipts = []
    if isinstance(counts.get("receipts"), int) and counts["receipts"] != len(receipts):
        errors.append("manifest.counts.receipts: does not match the receipt list")
    if isinstance(counts.get("request_attempts"), int) and counts["request_attempts"] < len(receipts):
        errors.append("manifest.counts.request_attempts: fewer than the preserved receipt count")

    receipt_ids: set[str] = set()
    receipt_paths: set[str] = set()
    total_bytes = 0
    for index, receipt in enumerate(receipts):
        label = f"manifest.receipts[{index}]"
        if not isinstance(receipt, dict):
            errors.append(f"{label}: expected an object")
            continue
        absent = [key for key in RECEIPT_KEYS if key not in receipt]
        if absent:
            errors.append(f"{label}: missing fields: " + ", ".join(absent))
            continue
        receipt_id = receipt.get("receipt_id")
        if not _is_nonempty(receipt_id):
            errors.append(f"{label}.receipt_id: required")
        elif receipt_id in receipt_ids:
            errors.append(f"{label}.receipt_id: duplicate receipt identity {receipt_id!r}")
        else:
            receipt_ids.add(receipt_id)
        if not _is_utc_datetime(receipt.get("received_at_utc")):
            errors.append(f"{label}.received_at_utc: expected a timezone-aware timestamp")
        if not isinstance(receipt.get("query"), dict):
            errors.append(f"{label}.query: expected an object")
        parsed_url = urlparse(str(receipt.get("source_url", "")))
        if parsed_url.scheme != "https" or parsed_url.hostname != "gamma-api.polymarket.com":
            errors.append(f"{label}.source_url: expected the documented Gamma HTTPS host")
        size = receipt.get("size_bytes")
        if not isinstance(size, int) or size < 0:
            errors.append(f"{label}.size_bytes: expected a non-negative integer")
            continue
        total_bytes += size
        if not HASH_RE.fullmatch(str(receipt.get("sha256", ""))):
            errors.append(f"{label}.sha256: expected a 64-character SHA-256")
        if not isinstance(receipt.get("body_complete"), bool):
            errors.append(f"{label}.body_complete: expected true or false")
        raw_path = receipt.get("path")
        if not _is_nonempty(raw_path) or "\\" in str(raw_path):
            errors.append(f"{label}.path: expected a repository-relative POSIX path")
            continue
        if str(raw_path) in receipt_paths:
            errors.append(f"{label}.path: raw receipt paths must be unique")
        receipt_paths.add(str(raw_path))
        relative_path = PurePosixPath(str(raw_path))
        if relative_path.is_absolute() or ".." in relative_path.parts or relative_path.parts[:3] != ("data", "raw", "phase1_market_metadata"):
            errors.append(f"{label}.path: must stay under data/raw/phase1_market_metadata/")
            continue
        file_path = (root / Path(*relative_path.parts)).resolve()
        try:
            file_path.relative_to((root / "data" / "raw" / "phase1_market_metadata").resolve())
        except ValueError:
            errors.append(f"{label}.path: resolves outside the raw metadata directory")
            continue
        if not file_path.is_file():
            errors.append(f"{label}.path: receipt file does not exist")
            continue
        body = file_path.read_bytes()
        if len(body) != size:
            errors.append(f"{label}.size_bytes: recorded {size}, file has {len(body)}")
        actual_hash = hashlib.sha256(body).hexdigest()
        if actual_hash != receipt.get("sha256"):
            errors.append(f"{label}.sha256: recorded hash does not match receipt bytes")

    if total_bytes > 8 * 1024 * 1024:
        errors.append("manifest.receipts: total response bodies exceed the approved 8 MiB cap")

    supported = manifest.get("supported_intervals")
    if not isinstance(supported, list):
        errors.append("manifest.supported_intervals: expected a list")
        supported = []
    for index, item in enumerate(supported):
        label = f"manifest.supported_intervals[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label}: expected an object")
            continue
        for key in ("market_id", "field", "valid_from_utc", "source_id"):
            if not _is_nonempty(item.get(key)):
                errors.append(f"{label}.{key}: required")
        start_value = item.get("valid_from_utc")
        if not _is_utc_datetime(start_value):
            errors.append(f"{label}.valid_from_utc: expected a timezone-aware timestamp")
        end_value = item.get("valid_to_utc")
        if end_value is not None and not _is_utc_datetime(end_value):
            errors.append(f"{label}.valid_to_utc: expected null or a timezone-aware timestamp")
        if _is_utc_datetime(start_value) and _is_utc_datetime(end_value):
            start_dt = datetime.fromisoformat(str(start_value).replace("Z", "+00:00"))
            end_dt = datetime.fromisoformat(str(end_value).replace("Z", "+00:00"))
            if end_dt < start_dt:
                errors.append(f"{label}: valid_to_utc precedes valid_from_utc")

    try:
        with crosswalk_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            headers = set(reader.fieldnames or [])
            absent = sorted(REQUIRED_CROSSWALK_COLUMNS - headers)
            if absent:
                errors.append("crosswalk: missing required columns: " + ", ".join(absent))
            rows = list(reader)
    except OSError as exc:
        errors.append(f"crosswalk: cannot read CSV: {exc}")
        rows = []

    if isinstance(counts.get("crosswalk_rows"), int) and counts["crosswalk_rows"] != len(rows):
        errors.append("manifest.counts.crosswalk_rows: does not match the crosswalk")
    if isinstance(counts.get("markets"), int) and counts["markets"] < len({row.get("market_id", "") for row in rows if row.get("market_id")}):
        errors.append("manifest.counts.markets: fewer than the unique crosswalk market count")

    seen_rows: set[tuple[str, str, str, str]] = set()
    known_receipts = receipt_ids
    for index, row in enumerate(rows, start=2):
        label = f"crosswalk row {index}"
        if row.get("run_id") != run_id:
            errors.append(f"{label}.run_id: does not match the manifest")
        market_id = row.get("market_id", "").strip()
        if not market_id:
            errors.append(f"{label}.market_id: required")
        for key in ("venue", "market_group", "lifecycle_status"):
            if not row.get(key, "").strip():
                errors.append(f"{label}.{key}: required; use UNKNOWN when the source does not provide it")
        start_date = row.get("start_date_utc", "").strip()
        if start_date != "UNKNOWN" and not _is_utc_datetime(start_date):
            errors.append(f"{label}.start_date_utc: expected a timezone-aware timestamp or UNKNOWN")
        end_date = row.get("end_date_utc", "").strip()
        if end_date not in {"", "UNKNOWN"} and not _is_utc_datetime(end_date):
            errors.append(f"{label}.end_date_utc: expected a timezone-aware timestamp, blank, or UNKNOWN")
        if not _is_utc_datetime(row.get("retrieved_at_utc", "")):
            errors.append(f"{label}.retrieved_at_utc: expected a timezone-aware timestamp")
        row_key = (row.get("run_id", ""), market_id, row.get("valid_from_utc", ""), row.get("valid_to_utc", ""))
        if row_key in seen_rows:
            errors.append(f"{label}: duplicate market interval row")
        seen_rows.add(row_key)
        if not row.get("source_ids", "").strip():
            errors.append(f"{label}.source_ids: source references are required")
        referenced_receipts = _list(row.get("receipt_ids", ""))
        unknown_receipts = [item for item in referenced_receipts if item not in known_receipts]
        if unknown_receipts:
            errors.append(f"{label}.receipt_ids: unknown receipt ID(s): " + ", ".join(unknown_receipts))

        evidence_basis = row.get("evidence_basis", "").strip().lower()
        disputed_ids = _list(row.get("disputed_claim_ids", ""))
        for field in CURRENT_FIELDS:
            value = row.get(f"{field}_current", "").strip()
            status = row.get(f"{field}_current_status", "").strip().lower()
            field_label = f"{label}.{field}_current"
            if status not in {"reported", "unknown", "not_applicable"}:
                errors.append(f"{field_label}_status: expected reported, unknown, or not_applicable")
            elif status == "reported":
                if not value:
                    errors.append(f"{field_label}: reported value is blank")
                else:
                    _check_market_value(field, value, field_label, errors)
            elif value:
                errors.append(f"{field_label}: unknown or not-applicable values must be blank")

            historical_value = row.get(f"{field}_historical", "").strip()
            historical_status = row.get(f"{field}_historical_status", "").strip().lower()
            historical_label = f"{label}.{field}_historical"
            if historical_status not in {"verified", "disputed", "unknown"}:
                errors.append(f"{historical_label}_status: expected verified, disputed, or unknown")
                continue
            if historical_status == "unknown" and historical_value:
                errors.append(f"{historical_label}: unknown values must be blank")
            elif historical_status == "disputed":
                if historical_value:
                    errors.append(f"{historical_label}: disputed values must remain blank")
                if len(disputed_ids) < 2:
                    errors.append(f"{historical_label}: disputed claim IDs must identify at least two claims")
            elif historical_status == "verified":
                if not historical_value:
                    errors.append(f"{historical_label}: verified value is blank")
                else:
                    _check_market_value(field, historical_value, historical_label, errors)
                if evidence_basis in {"retrieval_only", "current_observation_only"}:
                    errors.append(f"{historical_label}: retrieval-only evidence cannot support a historical value")
                if row.get("interval_status", "").strip().lower() != "supported":
                    errors.append(f"{historical_label}: verified value requires interval_status=supported")
                start = row.get("valid_from_utc", "").strip()
                end = row.get("valid_to_utc", "").strip()
                source_id = row.get("interval_source_id", "").strip()
                if not _is_nonempty(source_id) or source_id not in _list(row.get("source_ids", "")):
                    errors.append(f"{historical_label}: interval source must appear in source_ids")
                interval_match = any(
                    isinstance(item, dict)
                    and item.get("market_id") == market_id
                    and item.get("field") == field
                    and item.get("valid_from_utc", "") == start
                    and item.get("valid_to_utc", "") == (end or None)
                    and item.get("source_id") == source_id
                    for item in supported
                )
                if not interval_match:
                    errors.append(f"{historical_label}: interval boundary is not supported by the manifest")

    status = manifest.get("status")
    if status not in {"complete", "interrupted", "empty"}:
        errors.append("manifest.status: expected complete, interrupted, or empty")
    if status == "empty" and (receipts or rows):
        errors.append("manifest.status=empty: receipts and crosswalk rows must be empty")
    if status == "interrupted" and not _is_nonempty(manifest.get("interruption_reason")):
        errors.append("manifest.interruption_reason: required for an interrupted run")
    if status == "complete" and counts.get("request_attempts", 0) == 0:
        errors.append("manifest.status=complete: at least one request attempt is required")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="path to one local run manifest JSON")
    parser.add_argument("crosswalk", help="path to that run's local crosswalk CSV")
    args = parser.parse_args(argv)
    errors = validate_run(args.manifest, args.crosswalk)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("OK: manifest, local receipts, and crosswalk are consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
