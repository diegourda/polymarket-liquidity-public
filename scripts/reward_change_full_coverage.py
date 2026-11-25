"""Outcome-blind full follow-up coverage for the two registered reward events."""

import argparse
import csv
import hashlib
import itertools
import json
import tarfile
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scripts.reward_change_coverage import (
    CARD,
    END,
    FIELDS,
    PILOT,
    PIN,
    RAISE,
    REST,
    ROOT,
    START,
    csv_rows,
    digest,
    frozen_roster,
    git,
    row_receipt,
    scheduled,
    slot,
    time_text,
    utc,
    write_json,
)

DECISION = "research/decisions/2026-11-23-reward-change-event-study.md"
STOP1 = utc("2026-11-24T10:20:45.24Z")
RESTART = utc("2026-11-24T11:22:00.388Z")
CLOSE = utc("2026-11-25T12:50:59.9Z")
LATE_SHARD_SHA256 = "e72ced92d056a97be9d467cffede0927f2d7ca652292bb16b85762fc7ae862c8"
LATE_RUN = "992fa93d8a1549e88451cc656c6fcca6"
START_ONLY = "60495c30029a446bbe6fa8de799b278e"
# Source: logger gaps.md, clock bounds as reported or rounded outwards.
BOOK_OUTAGES = (
    ("2026-11-23T12:51:21Z", "2026-11-23T12:54:01Z", "startup"),
    ("2026-11-23T13:23:19.416Z", "2026-11-23T13:24:29.255Z", "version boundary"),
    ("2026-11-23T16:52:44.685Z", "2026-11-23T16:53:45.610Z", "continuous cold start"),
    ("2026-11-24T10:50:24.565Z", "2026-11-24T11:22:00.388Z", "halt"),
    ("2026-11-24T12:50:49.048Z", "2026-11-24T12:50:52.841Z", "split/reconnect WS"),
    ("2026-11-24T14:09:35.107Z", "2026-11-24T14:10:46.722822Z", "relaunch"),
    (
        "2026-11-24T16:15:01.839037Z",
        "2026-11-24T16:46:10.869230Z",
        "VM suspension and stop",
    ),
    ("2026-11-24T16:46:13.103184Z", "2026-11-24T17:18:04.741378Z", "second stop"),
    ("2026-11-24T17:18:28.577802Z", "2026-11-24T17:29:36.355586Z", "third stop"),
    ("2026-11-24T18:20:48.696Z", "2026-11-24T18:21:21.229Z", "trades re-enabled"),
)
EVENT2_RAISES = {"0x32018ac6": "raise", "0x9b786700": "standalone_raise"}


def complete_hourly_inventory(paths):
    counts = Counter(p.name for p in paths)
    hour = START.replace(minute=0, second=0, microsecond=0)
    expected = set()
    while hour < CLOSE:
        hour += timedelta(hours=1)
        expected.add(hour.strftime("postchange-%Y%m%dT%H.json"))
    missing = sorted(expected - counts.keys())
    unexpected = sorted(counts.keys() - expected)
    duplicates = sorted(name for name, count in counts.items() if count > 1)
    if missing or unexpected or duplicates:
        raise ValueError(
            f"Incomplete hourly shard inventory: missing={missing}; "
            f"unexpected={unexpected}; duplicates={duplicates}"
        )


def shard_rows(paths, consume):
    complete_hourly_inventory(paths)
    seen = {}
    inputs = []
    for path in sorted(paths):
        payload = path.read_bytes()
        manifest = json.loads(payload)
        shard = path.with_name(manifest["shard"])
        if shard.name != path.with_suffix(".tar").name:
            raise ValueError(f"Manifest names a different hourly shard: {path.name}")
        with shard.open("rb") as fh:
            checksum = hashlib.file_digest(fh, "sha256").hexdigest()
        if (
            checksum != manifest["shard_sha256"]
            or shard.stat().st_size != manifest["shard_bytes"]
        ):
            raise ValueError(f"Wrong shard digest or size: {shard}")
        inputs.append(
            {
                "release_tag": manifest["release_tag"],
                "manifest": path.name,
                "manifest_sha256": digest(payload),
                "shard_sha256": checksum,
                "files": len(manifest["files"]),
            }
        )
        with tarfile.open(shard) as archive:
            members = {m.name: m for m in archive.getmembers() if m.isfile()}
            for file in manifest["files"]:
                name, checksum = file["path"], file["sha256"]
                if name in seen:
                    if seen[name] != checksum:
                        raise ValueError(f"Conflicting shard member: {name}")
                    continue
                seen[name] = checksum
                member = next(
                    members[n]
                    for n in (name, "./" + name, "./" + name.removeprefix("data/"))
                    if n in members
                )
                with archive.extractfile(member) as fh:
                    raw = fh.read()
                if digest(raw) != checksum or len(raw) != file["bytes"]:
                    raise ValueError(f"Wrong member digest or size: {name}")
                table = name.split("/")[1]
                if table in FIELDS or table in {
                    "book_events",
                    "raw_ws",
                    "pilot_fee_regimes",
                }:
                    for row in csv_rows(raw):
                        consume(table, row)
    return inputs, len(seen)


def exclusion_times(exclusions):
    """Flatten per-pilot YES exclusion observations as condition -> sorted times."""
    times = defaultdict(list)
    for pilot_rows in exclusions.values():
        for cid, observed in pilot_rows.items():
            values = observed if isinstance(observed, list) else [observed]
            times[cid].extend(values)
    return {cid: sorted(values) for cid, values in times.items()}


def registered_change_exclusion(times, cid, t0):
    """First later settings change for a registered changed market."""
    later = [at for at in times.get(cid, []) if at > t0]
    return min(later) if later else None


def comparator_exclusion(times, cid):
    """First observed post-change settings change for a comparator."""
    values = times.get(cid, [])
    return min(values) if values else None


def windows(event, t):
    first = t + timedelta(hours=6)
    second = t + timedelta(hours=24)
    result = {
        "0-6h": (t, first, 75, 10),
        "6-24h": (first, second, 75, 20),
        "24-48h": (second, t + timedelta(hours=48), 75, 30),
    }
    if event == 1:
        result.update(
            {
                "primary": (t, END, 25, 5),
                "first_hour": (t, t + timedelta(hours=1), 25, 5),
                "second_short_bin": (t + timedelta(hours=1), END, 25, 5),
                "0-6h_after_rollout": (END, first, 75, 10),
            }
        )
    return result


def audit_key(row):
    return (
        row["condition_id"],
        utc(row["gap_window_start"]),
        utc(row["gap_window_end"]),
    )


def late_fetch(path, export, pilot_keys):
    payload = path.read_bytes()
    manifest = json.loads(payload)
    shard = path.with_name(manifest["shard"])
    with shard.open("rb") as fh:
        actual = hashlib.file_digest(fh, "sha256").hexdigest()
    if (
        actual != LATE_SHARD_SHA256
        or actual != manifest["shard_sha256"]
        or shard.stat().st_size != manifest["shard_bytes"]
    ):
        raise ValueError("Late-fetch shard digest or size mismatch")
    files = {}
    with tarfile.open(shard) as archive:
        for f in manifest["files"]:
            with archive.extractfile(f["path"]) as fh:
                raw = fh.read()
            if len(raw) != f["bytes"] or digest(raw) != f["sha256"]:
                raise ValueError(f"Late-fetch member mismatch: {f['path']}")
            files[f["path"]] = raw
    data = export.read_bytes()
    if data != files[export.name]:
        raise ValueError("Attached coverage export differs from the shipped export")
    windows = {
        audit_key(r): r for r in csv_rows(files["latefetch-20261124/windows.csv.gz"])
    }
    audited = defaultdict(list)
    mismatches = []
    for r in csv_rows(files["latefetch-20261124/fills.csv.gz"]):
        key = audit_key(r)
        duplicate = (r["condition_id"], r["trade_key"]) in pilot_keys
        event_at = utc(r["fill_ts"])
        if (
            key not in windows
            or not key[1] <= event_at < key[2]
            or r["late_fetch"] != "True"
            or r["late_fetch_run_id"] != LATE_RUN
            or duplicate != (r["already_in_pilot"] == "True")
        ):
            mismatches.append(
                {
                    "condition_id": key[0],
                    "window_start": time_text(key[1]),
                    "reason": "late-fetch fill metadata or duplicate status differs",
                }
            )
        audited[key].append(duplicate)
    ledger, by_market, reported_keys = [], defaultdict(list), set()
    for r in csv.DictReader(data.decode().splitlines()):
        cid, a, b = key = audit_key(r)
        verified = windows.get(key, {})
        count = len(audited[key])
        duplicates = sum(audited[key])
        if (
            key in reported_keys
            or r["late_fetch_run_id"] != LATE_RUN
            or any(
                r[k] != verified.get(k)
                for k in ("pages", "covered", "short_reason", "fills_in_window")
            )
            or (count, duplicates, count - duplicates)
            != tuple(
                int(r[k])
                for k in ("fills_in_window", "duplicates_already_in_pilot", "new_fills")
            )
        ):
            mismatches.append(
                {
                    "condition_id": cid,
                    "window_start": time_text(a),
                    "reason": "export, windows CSV, or independently counted fills differ",
                }
            )
        reported_keys.add(key)
        ledger.append(r)
        by_market[cid].append((a, b, len(ledger)))
    if reported_keys != windows.keys():
        mismatches.append(
            {"reason": "export and windows CSV have different window keys"}
        )
    return (
        ledger,
        by_market,
        mismatches,
        {
            "release_tag": manifest["release_tag"],
            "manifest": path.name,
            "manifest_sha256": digest(payload),
            "shard_sha256": actual,
            "files": len(files),
            "attached_export_sha256": digest(data),
        },
    )


def within(at, intervals):
    return any(a <= at < b for a, b in intervals)


def trade_poll_flagged(row):
    return (
        row["possibly_truncated"] == "True"
        or bool(row["error_type"])
        or row.get("window_start_reached") == "False"
        or not row.get("poll_window_start")
        or row.get("poll_window_start_unknown") == "True"
        or row.get("poll_window_start_reason") == "unknown_previous_capture_end"
        or int(row.get("failed_pages") or 0) > 0
    )


def assess_window(
    spec,
    *,
    event,
    t,
    excluded,
    books,
    receipts,
    fills,
    capture,
    outages,
    audits=(),
    rollout_mask=(),
):
    a, b, percent, floor = spec
    receipt_cutoff = min(STOP1 if event == 1 else CLOSE, excluded or CLOSE)
    cutoff = min(b, receipt_cutoff)
    lower = max(a, START if event == 1 else RESTART)
    grid = {s for s in scheduled(a, b) if not within(s, rollout_mask)}
    slots = {
        s
        for s, last_receipt in books.items()
        if lower <= last_receipt < cutoff and s in grid
    }
    fill_start = a if event == 1 else lower
    eligible_fills = {
        key
        for at, received_at, key in fills
        if fill_start <= at < cutoff
        and received_at < receipt_cutoff
        and at > t
        and not within(at, rollout_mask)
    }
    book = (
        bool(grid)
        and len(slots) * 100 >= len(grid) * percent
        and (percent != 25 or len(slots) >= 120)
    )
    floor_met = len(eligible_fills) >= floor
    if lower >= cutoff or not any(x < cutoff and y > lower for x, y in capture):
        verdict = "unavailable"
    elif excluded and excluded < b and excluded >= a:
        verdict = "insufficient_exclusion"
    else:
        verdict = "met" if book and floor_met else "insufficient"
    return {
        "window": [time_text(a), time_text(b)],
        "eligible_capture_clip": [time_text(lower), time_text(cutoff)]
        if lower < cutoff
        else None,
        "manifest_capture_seconds": round(
            sum(
                max(0, (min(cutoff, y) - max(lower, x)).total_seconds())
                for x, y in capture
            ),
            6,
        ),
        "scheduled_book_slots": len(grid),
        "supported_book_slots": len(slots),
        "supported_book_minutes": len(slots) / 4,
        "book_minimum_met": book,
        "deduplicated_event_fills": len(eligible_fills),
        "fill_floor": floor,
        "fill_floor_met": floor_met,
        "post_count_gates": verdict,
        "row_counts_by_receipt": {
            table: bisect_left(times, cutoff) - bisect_left(times, lower)
            if lower < cutoff
            else 0
            for table, times in receipts.items()
        },
        "enumerated_book_gap_ids": [
            i for i, (x, y, _) in enumerate(outages, 1) if x < b and a < y
        ],
        "late_fetch_window_ids": [i for x, y, i in audits if x < b and a < y],
    }


def summarize(markets):
    result = defaultdict(Counter)
    for market in markets:
        for label, cells in market["bins"].items():
            pool = result[(market["pool"], label)]
            pool["markets"] += 1
            for field in ("book_minimum_met", "fill_floor_met"):
                pool[field] += all(c[field] for c in cells.values())
            pool["joint_count_pass_all_clocks"] += all(
                c["post_count_gates"] == "met" for c in cells.values()
            )
            pool["joint_count_pass_any_clock"] += any(
                c["post_count_gates"] == "met" for c in cells.values()
            )
    return {
        f"{pool}/{label}": counts for (pool, label), counts in sorted(result.items())
    }


def build(paths, gap_log, end_summary, late_manifest, late_export):
    roster, origin1, groups, hashes = frozen_roster()
    tokens = {
        cid: set(json.loads(roster[cid]["gamma"]["clobTokenIds"])) for cid in roster
    }
    token_owner = {token: cid for cid, ids in tokens.items() for token in ids}
    receipts = defaultdict(lambda: defaultdict(list))
    checkpoints = defaultdict(list)
    fills = defaultdict(list)
    keys = defaultdict(set)
    pilot_b_keys = set()
    metrics = defaultdict(Counter)
    runs = defaultdict(dict)
    run_ids = defaultdict(set)
    observed_book_receipts = set()
    gaps = defaultdict(list)
    applicable_gap_types = defaultdict(Counter)
    exclusions = defaultdict(dict)
    origin2 = {}
    start_only_rows = Counter()

    def consume(table, row):
        pilot = row["pilot_id"]
        if pilot not in {PILOT, PILOT + "b"}:
            raise ValueError(f"Unexpected pilot {pilot}")
        run = row["run_id"]
        if run == START_ONLY:
            start_only_rows[table] += 1
        metrics[pilot][table] += 1
        cid = row.get("condition_id") or token_owner.get(row.get("token_id"))
        if table == "runs":
            run_ids[pilot].add(run)
            a, b = (
                utc(row.get("capture_started_at")),
                utc(row.get("capture_finished_at")),
            )
            if a and b:
                runs[pilot][run] = (a, b, row["logger_version"], row["git_commit"])
        elif table == "pilot_fee_regimes":
            if row["token_role"] != "yes" or not row.get("excluded_from"):
                return
            at = utc(row["collected_at"])
            exclusions[pilot].setdefault(cid, []).append(at)
            if pilot == PILOT and cid in origin1 and at >= STOP1:
                origin2[cid] = min(at, origin2.get(cid, at))
        elif table == "gaps":
            cid = cid or (row["reason"] if row["reason"] in roster else None)
            at = utc(row["collected_at"])
            applicable_gap_types[cid][row["gap_type"]] += 1
            if cid in groups or not cid:
                receipts[cid]["gap_records"].append(at)
                a, b = utc(row["gap_start"]), utc(row["gap_end"])
                if a and b and "rest" in json.loads(row["invalidates_sources"] or "[]"):
                    gaps[cid].append((a, b, row["token_id"]))
        else:
            if table == "book_events":
                at = (
                    utc(row.get("received_at"))
                    if row.get("received_at_unknown") != "True"
                    else None
                )
                if at is None:
                    metrics[pilot]["book_receipt_unknown"] += 1
                else:
                    observed_book_receipts.add(at)
            elif table == "raw_ws":
                at = (
                    utc(row.get("received_at"))
                    if row.get("received_at_unknown") != "True"
                    else None
                )
            else:
                at = row_receipt(table, row)
            if table == "fills":
                keys[pilot].add(row["trade_key"])
                if pilot == PILOT + "b":
                    pilot_b_keys.add((cid, row["trade_key"]))
                ft = utc(row["fill_ts"])
                if (
                    cid in groups
                    and at
                    and START <= at < CLOSE
                    and ft
                    and row["trade_key"]
                ):
                    fills[cid].append((ft, at, row["trade_key"]))
            if cid not in groups or at is None or not START <= at < CLOSE:
                return
            receipts[cid][table].append(at)
            if table == "trade_polls" and trade_poll_flagged(row):
                receipts[cid]["flagged_trade_polls"].append(at)
            if table == "quotes" and row["source"] in REST:
                receipts[cid][row["source"]].append(at)
                if all(
                    row[k] == "False"
                    for k in ("book_incomplete", "levels_unknown", "book_crossed")
                ):
                    checkpoints[cid].append((at, row["token_id"]))

    inputs, file_count = shard_rows(paths, consume)
    ledger, audits, mismatches, late_input = late_fetch(
        late_manifest, late_export, pilot_b_keys
    )
    inputs.append(late_input)
    exclusion_observations = exclusion_times(exclusions)
    carry = {cid: min(at) for cid, at in exclusions[PILOT].items()}
    if len(carry) != 14 or origin2.keys() != origin1.keys():
        raise ValueError(
            f"Settings verification failed: carry={len(carry)} Event 2 clocks={len(origin2)}"
        )
    all_runs = sorted(
        (a, b, p, run, version, commit)
        for p, rs in runs.items()
        for run, (a, b, version, commit) in rs.items()
    )
    if not all_runs or all_runs[-1][1] < CLOSE:
        raise ValueError("Run metadata does not reach collection close")
    capture = [(a, b) for a, b, *_ in all_runs]
    inter_run = [
        (b, c, "manifest capture gap")
        for (_, b), (c, _) in itertools.pairwise(capture)
        if b < c
    ]
    reported = [(utc(a), utc(b), label) for a, b, label in BOOK_OUTAGES]
    ordered = sorted(observed_book_receipts)
    receipt_silences = [
        (a, b, "global book receipt silence >30s")
        for a, b in itertools.pairwise(ordered)
        if b - a > timedelta(seconds=30)
    ]
    outages = sorted(reported + inter_run + receipt_silences)
    # A WS/book-event silence alone does not invalidate independent REST receipts.
    mask = [(a, b) for a, b, label in reported if label != "split/reconnect WS"]
    mask += [(a, b) for a, b, _ in inter_run]
    event_reports = {}
    for event, origins in ((1, origin1), (2, origin2)):
        markets = []
        for cid, frozen_pool in sorted(groups.items()):
            own = cid in origins
            pool = (
                (
                    ("raise" if cid == RAISE else "cut")
                    if event == 1
                    else EVENT2_RAISES.get(cid[:10], "cut")
                )
                if own
                else frozen_pool
            )
            excluded = (
                registered_change_exclusion(
                    exclusion_observations,
                    cid,
                    origins[cid],
                )
                if own
                else comparator_exclusion(exclusion_observations, cid)
            )
            token_slots = defaultdict(dict)
            local = gaps[cid] + gaps[None]
            for at, token in checkpoints[cid]:
                if (
                    token in tokens[cid]
                    and (not excluded or at < excluded)
                    and not within(at, mask)
                    and not any(
                        a < at < b and (not tok or tok == token) for a, b, tok in local
                    )
                ):
                    slot_tokens = token_slots[slot(at)]
                    slot_tokens[token] = min(at, slot_tokens.get(token, at))
            book = {
                at: max(ids.values())
                for at, ids in token_slots.items()
                if tokens[cid] <= ids.keys()
            }
            counts = {table: sorted(ts) for table, ts in receipts[cid].items()}
            counts["global_gap_records"] = sorted(receipts[None]["gap_records"])
            clocks = (
                {cid: origins[cid]}
                if own
                else {
                    c: t
                    for c, t in origins.items()
                    if event == 1 or c[:10] != "0x9b786700"
                }
            )
            bins = defaultdict(dict)
            for clock_cid, t in clocks.items():
                for label, spec in windows(event, t).items():
                    opts = {
                        "event": event,
                        "t": t,
                        "excluded": excluded,
                        "books": book,
                        "receipts": counts,
                        "fills": fills[cid],
                        "capture": capture,
                        "outages": outages,
                        "audits": audits[cid],
                    }
                    bins[label][clock_cid] = assess_window(spec, **opts)
                    if event == 1:
                        bins[label + "_rollout_mask"][clock_cid] = assess_window(
                            spec,
                            **opts,
                            rollout_mask=(
                                (
                                    END - timedelta(minutes=30),
                                    END + timedelta(minutes=30),
                                ),
                            ),
                        )
            markets.append(
                {
                    "condition_id": cid,
                    "name": roster[cid]["gamma"].get("question"),
                    "pool": pool,
                    "bins": bins,
                    "later_exclusion": time_text(excluded),
                    "recorded_gap_type_counts": applicable_gap_types[cid],
                }
            )
        event_reports[f"event_{event}"] = {
            "markets": markets,
            "pool_counts": summarize(markets),
        }
    recon = {}
    for pilot in (PILOT, PILOT + "b"):
        recon[pilot] = {
            "row_counts": metrics[pilot],
            "distinct_trade_keys": len(keys[pilot] - {""}),
            "distinct_run_csv_ids": len(run_ids[pilot]),
            "counted_runs": len(run_ids[pilot] - {START_ONLY}),
            "complete_capture_bounds": len(runs[pilot]),
            "run_ids_without_capture_bounds": sorted(
                run_ids[pilot] - runs[pilot].keys()
            ),
            "summed_capture_seconds": round(
                sum((b - a).total_seconds() for a, b, *_ in runs[pilot].values()), 6
            ),
        }
    return (
        {
            "collection": [time_text(START), time_text(CLOSE)],
            "gate_0": "OPEN",
            "late_fetch_windows": ledger,
            "late_fetch_mismatches": mismatches,
            "start_only_successor_rows_by_scanned_table": start_only_rows,
            "manifested_files": file_count,
            "event_2_yes_clocks": {c: time_text(t) for c, t in origin2.items()},
            "carry_forward_exclusions": {c: time_text(t) for c, t in carry.items()},
            "post_reset_exclusion_observations": {
                c: [time_text(t) for t in sorted(ts)]
                for c, ts in sorted(exclusions[PILOT + "b"].items())
            },
            "capture_spans": [
                [time_text(a), time_text(b), *meta] for a, b, *meta in all_runs
            ],
            "book_gap_ledger": [
                [time_text(a), time_text(b), label] for a, b, label in outages
            ],
            "trade_poll_operational_flags": {
                "trades_off": ["2026-11-24T17:29:03Z", "2026-11-24T18:20:50Z"],
                "backfill_reported_complete_from": "2026-11-24T17:18:28.652Z",
                "late_fetch_retrieval": [
                    "2026-11-24T18:32:56Z",
                    "2026-11-24T18:34:41Z",
                ],
                "late_fetch_reported": {
                    "windows": 103,
                    "fills_already_present": 51,
                    "markets": 19,
                },
                "final_deadline_error_prefixes": [
                    "0xa94d6d38",
                    "0x5c79dfde",
                    "0xd1796c09",
                ],
            },
            "global_recorded_gap_type_counts": applicable_gap_types[None],
            "reconciliation": recon,
            "input_log_sha256": {
                p.name: digest(p.read_bytes()) for p in (gap_log, end_summary)
            },
            **event_reports,
        },
        inputs,
        hashes,
    )


def main():
    csv.field_size_limit(16 * 1024 * 1024)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "output",
        "manifest-output",
        "gap-log",
        "end-summary",
        "late-manifest",
        "late-export",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("shards", nargs="+", type=Path)
    args = parser.parse_args()
    if (
        args.output.exists()
        or args.manifest_output.exists()
        or args.output == args.manifest_output
    ):
        parser.error("Choose distinct new immutable output paths")
    result, inputs, hashes = build(
        args.shards,
        args.gap_log,
        args.end_summary,
        args.late_manifest,
        args.late_export,
    )
    write_json(args.output, result)
    manifest = {
        "run_id": args.manifest_output.stem,
        "created_at_utc": time_text(datetime.now(UTC)),
        "git_commit": git("rev-parse", "HEAD").decode().strip(),
        "research_plan_version": "Event 1 v1.1 and Event 2 24 November conditional registration",
        "mode": "preregistered",
        "question": "Which registered post bins meet condition-level book support and fill count floors?",
        "estimand": "None; coverage only",
        "treatment_definition": "frozen reporting labels only",
        "outcomes": [],
        "sample": "6 changed and 44 frozen candidate conditions; events separate",
        "input_manifests": inputs
        + [{"git_commit": PIN, "files_sha256": hashes}, result["input_log_sha256"]],
        "config_hash": digest(
            (ROOT / CARD).read_bytes() + (ROOT / DECISION).read_bytes()
        ),
        "environment_lock_hash": digest((ROOT / "requirements.txt").read_bytes()),
        "random_seed": 0,
        "estimator": "None; UTC receipt slots and deduplicated fill timestamps",
        "inference": "None",
        "outputs": [
            {"path": str(args.output), "sha256": digest(args.output.read_bytes())}
        ],
        "known_limitations": [
            "Late-fetch audit is a separate receipt stream, never added to original fill counts.",
            "Post-count gates only, not matched-clock baseline, fill horizons or contrast eligibility.",
            "Global book-event silences do not invalidate independently observed valid REST receipts.",
        ],
    }
    write_json(args.manifest_output, manifest)
    for key in ("event_1", "event_2"):
        print(key, json.dumps(result[key]["pool_counts"], sort_keys=True))


if __name__ == "__main__":
    main()
