"""Gate 1 feasibility measurements for the 48-hour public pilot.

The module uses only coverage, timestamps, keys, book validity and displayed
share counts. It computes no spread, midpoint, markout, execution-cost or
other liquidity outcome values.
"""

import argparse
import csv
import gzip
import json
import math
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

PREVAILING_TOLERANCE_SECONDS = 30.0
HORIZON_SECONDS = 120.0
HORIZON_TOLERANCE_SECONDS = 30.0
REFERENCE_ORDER_SHARES = 100.0
MIN_PASSING_MARKETS = 30
MIN_MATCH_SHARE = 0.5
MIN_EXECUTABLE_SHARE = 0.5
MAX_REST_MEDIAN_SECONDS = 30.0
PILOT_LEVEL_LIMIT = 20


@dataclass(frozen=True)
class QuoteState:
    received: float
    book_time: float | None
    valid: bool
    source: str


@dataclass(frozen=True)
class Fill:
    key: str
    run_id: str
    condition_id: str
    token_id: str
    timestamp: float


def parse_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timezone required")
    return parsed.timestamp()


def iso_utc(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def truth(value):
    return str(value).strip().lower() == "true"


def optional_float(value):
    if value in (None, ""):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def parse_levels(value):
    if value in (None, ""):
        return None, True
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return None, True
    if parsed is None:
        return None, True
    if not isinstance(parsed, list):
        return None, True
    levels = []
    try:
        for level in parsed:
            price = float(level["price"])
            size = float(level["size"])
            if not (
                math.isfinite(price)
                and 0 <= price <= 1
                and math.isfinite(size)
                and size >= 0
            ):
                return None, True
            levels.append((price, size))
    except (KeyError, TypeError, ValueError):
        return None, True
    return levels, False


def book_state(row):
    bids, bids_unknown = parse_levels(row.get("bids"))
    asks, asks_unknown = parse_levels(row.get("asks"))
    unknown = bids_unknown or asks_unknown or truth(row.get("levels_unknown"))
    bid = optional_float(row.get("best_bid"))
    ask = optional_float(row.get("best_ask"))
    if bid is None or ask is None:
        if not bids or not asks:
            return dict(valid=False, unknown=unknown, bid_size=0.0, ask_size=0.0)
        bid, ask = bids[0][0], asks[0][0]
    if bid > ask:
        return dict(valid=False, unknown=unknown, bid_size=0.0, ask_size=0.0)
    return dict(
        valid=True,
        unknown=unknown,
        band_censored=not truth(row.get("band_eligibility_unknown")),
        bid_size=sum(size for _, size in bids or []),
        ask_size=sum(size for _, size in asks or []),
        bid_levels=len(bids or []),
        ask_levels=len(asks or []),
    )


def depth_status(
    visible_size,
    level_count,
    levels_unknown,
    band_censored=False,
    quantity=REFERENCE_ORDER_SHARES,
):
    """Return yes/no/unknown for displayed fillability at the reference size."""
    if visible_size >= quantity:
        return "yes"
    if levels_unknown or band_censored or level_count >= PILOT_LEVEL_LIMIT:
        return "unknown"
    return "no"


def combine_either(bid_status, ask_status):
    if "yes" in (bid_status, ask_status):
        return "yes"
    if "unknown" in (bid_status, ask_status):
        return "unknown"
    return "no"


def combine_both(bid_status, ask_status):
    if "no" in (bid_status, ask_status):
        return "no"
    if bid_status == "yes" and ask_status == "yes":
        return "yes"
    return "unknown"


def load_roster(path):
    roster = json.loads(Path(path).read_text())
    condition_tokens = {}
    for market in roster["selected"]:
        try:
            token_ids = json.loads(market["gamma"]["clobTokenIds"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Roster market is missing clobTokenIds") from exc
        if len(token_ids) != 2:
            raise ValueError("Roster market is not binary")
        condition_tokens[market["condition_id"]] = tuple(str(t) for t in token_ids)
    return roster, condition_tokens


def load_manifests(data_dir, pilot_id):
    manifests = []
    for path in sorted((Path(data_dir) / "run_manifests").glob("*.json")):
        manifest = json.loads(path.read_text())
        if manifest.get("pilot_id") == pilot_id:
            manifests.append(manifest)
    if not manifests:
        raise ValueError("No pilot run manifests found")
    return manifests


def scan_quotes(data_dir, pilot_id, run_ids, token_condition):
    states = defaultdict(list)
    rest_times = defaultdict(lambda: defaultdict(list))
    execution = defaultdict(Counter)
    counts = Counter()
    for path in sorted((Path(data_dir) / "quotes").glob("date=*/*.csv.gz")):
        with gzip.open(path, "rt", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("pilot_id") != pilot_id or row.get("run_id") not in run_ids:
                    continue
                token = row.get("token_id")
                condition = token_condition.get(token)
                if condition is None:
                    counts["rows_non_roster_token"] += 1
                    continue
                counts["rows"] += 1
                counts["source_" + row.get("source", "UNKNOWN")] += 1
                received = parse_time(row["collected_at"])
                book_ms = row.get("book_timestamp") or None
                book_time = None
                if book_ms is not None:
                    try:
                        book_time = float(book_ms) / 1000.0
                    except ValueError:
                        counts["rows_bad_book_timestamp"] += 1
                book = book_state(row)
                if not book["valid"]:
                    counts["invalid_book_rows"] += 1
                state = QuoteState(
                    received, book_time, book["valid"], row.get("source", "")
                )
                states[token].append(state)
                if row.get("source", "").startswith("rest_"):
                    rest_times[token][row["run_id"]].append(received)
                if book["valid"]:
                    bid_status = depth_status(
                        book["bid_size"],
                        book["bid_levels"],
                        book["unknown"],
                        book["band_censored"],
                    )
                    ask_status = depth_status(
                        book["ask_size"],
                        book["ask_levels"],
                        book["unknown"],
                        book["band_censored"],
                    )
                    either = combine_either(bid_status, ask_status)
                    both = combine_both(bid_status, ask_status)
                    stats = execution[condition]
                    stats["valid_states"] += 1
                    for name, value in (
                        ("buy", ask_status),
                        ("sell", bid_status),
                        ("either", either),
                        ("both", both),
                    ):
                        stats[f"{name}_{value}"] += 1
    for token in states:
        states[token].sort(key=lambda state: state.received)
    return states, rest_times, execution, counts


def scan_fills(data_dir, run_ids, roster_conditions, roster_tokens):
    fills = {}
    counts = Counter()
    for path in sorted((Path(data_dir) / "fills").glob("date=*/*.csv.gz")):
        with gzip.open(path, "rt", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("run_id") not in run_ids:
                    counts["rows_without_pilot_manifest"] += 1
                    continue
                counts["rows"] += 1
                key = row.get("trade_key")
                if not key:
                    counts["rows_without_trade_key"] += 1
                    continue
                if row.get("condition_id") not in roster_conditions:
                    counts["rows_non_roster_condition"] += 1
                    continue
                if row.get("token_id") not in roster_tokens:
                    counts["rows_non_roster_token"] += 1
                    continue
                if key in fills:
                    counts["duplicate_rows"] += 1
                    prior = fills[key]
                    if (
                        prior.condition_id != row.get("condition_id")
                        or prior.token_id != row.get("token_id")
                        or prior.timestamp != float(row["timestamp"])
                    ):
                        counts["conflicting_duplicate_rows"] += 1
                    continue
                fills[key] = Fill(
                    key=key,
                    run_id=row["run_id"],
                    condition_id=row["condition_id"],
                    token_id=row["token_id"],
                    timestamp=float(row["timestamp"]),
                )
    return fills, counts


def prevailing_match(states, trade_time):
    primary = None
    one_clock_states = 0
    receipt_candidates = 0
    book_candidates = 0
    missing_book_time = 0
    floor_trade = math.floor(trade_time)
    for state in states:
        if state.received > trade_time:
            break
        if not state.valid:
            continue
        receipt_age = trade_time - state.received
        receipt_pass = 0 <= receipt_age <= PREVAILING_TOLERANCE_SECONDS
        if state.book_time is None:
            book_pass = False
            if receipt_pass:
                missing_book_time += 1
        else:
            book_age = trade_time - state.book_time
            book_pass = (
                state.book_time < floor_trade
                and 0 <= book_age <= PREVAILING_TOLERANCE_SECONDS
            )
        receipt_candidates += int(receipt_pass)
        book_candidates += int(book_pass)
        if receipt_pass and book_pass:
            if primary is None or state.received >= primary.received:
                primary = state
        elif receipt_pass or book_pass:
            one_clock_states += 1
    return dict(
        matched=primary is not None,
        one_clock_states=one_clock_states,
        receipt_candidates=receipt_candidates,
        book_candidates=book_candidates,
        missing_book_time=missing_book_time,
    )


def horizon_match(states, trade_time, observation_end=None):
    target = trade_time + HORIZON_SECONDS
    upper = target + HORIZON_TOLERANCE_SECONDS
    if observation_end is not None:
        upper = min(upper, observation_end)
    for state in states:
        if state.received < target:
            continue
        if state.received > upper:
            break
        if state.valid:
            return True
    return False


def capture_span(spans, timestamp):
    for start, end in spans:
        if start <= timestamp <= end:
            return start, end
    return None


def match_fills(fills, states, spans):
    markets = {}
    totals = Counter()
    for fill in fills.values():
        market = markets.setdefault(
            fill.condition_id,
            Counter(
                fills=0,
                fills_inside_capture=0,
                fills_outside_capture=0,
                prevailing=0,
                horizon=0,
                both=0,
                inside_prevailing=0,
                inside_horizon=0,
                inside_both=0,
                clock_ambiguous=0,
                one_clock_states=0,
                missing_book_time=0,
                horizon_extends_past_capture=0,
            ),
        )
        market["fills"] += 1
        totals["fills"] += 1
        span = capture_span(spans, fill.timestamp)
        if span is None:
            market["fills_outside_capture"] += 1
            totals["fills_outside_capture"] += 1
        else:
            market["fills_inside_capture"] += 1
            totals["fills_inside_capture"] += 1
            if fill.timestamp + HORIZON_SECONDS > span[1]:
                market["horizon_extends_past_capture"] += 1
                totals["horizon_extends_past_capture"] += 1
        token_states = states.get(fill.token_id, [])
        prevailing = prevailing_match(token_states, fill.timestamp)
        horizon = horizon_match(
            token_states, fill.timestamp, observation_end=span[1] if span else None
        )
        market["one_clock_states"] += prevailing["one_clock_states"]
        market["missing_book_time"] += prevailing["missing_book_time"]
        if prevailing["matched"]:
            market["prevailing"] += 1
            totals["prevailing"] += 1
        elif prevailing["one_clock_states"]:
            market["clock_ambiguous"] += 1
            totals["clock_ambiguous"] += 1
        if horizon:
            market["horizon"] += 1
            totals["horizon"] += 1
        if prevailing["matched"] and horizon:
            market["both"] += 1
            totals["both"] += 1
        if span is not None:
            market["inside_prevailing"] += int(prevailing["matched"])
            market["inside_horizon"] += int(horizon)
            market["inside_both"] += int(prevailing["matched"] and horizon)
            totals["inside_prevailing"] += int(prevailing["matched"])
            totals["inside_horizon"] += int(horizon)
            totals["inside_both"] += int(prevailing["matched"] and horizon)
    return markets, totals


def cadence_report(rest_times):
    tokens = {}
    max_job_median = 0.0
    strict_pass = True
    for token, jobs in sorted(rest_times.items()):
        job_reports = {}
        pooled = []
        for run_id, times in sorted(jobs.items()):
            unique = sorted(set(times))
            intervals = [b - a for a, b in zip(unique, unique[1:])]
            if intervals:
                median = statistics.median(intervals)
                job_reports[run_id] = dict(
                    snapshots=len(unique), median_interval_seconds=median
                )
                pooled.extend(intervals)
                max_job_median = max(max_job_median, median)
                if median > MAX_REST_MEDIAN_SECONDS:
                    strict_pass = False
            else:
                job_reports[run_id] = dict(
                    snapshots=len(unique), median_interval_seconds=None
                )
                strict_pass = False
        tokens[token] = dict(
            jobs=job_reports,
            pooled_median_interval_seconds=statistics.median(pooled)
            if pooled
            else None,
        )
        if not pooled or statistics.median(pooled) > MAX_REST_MEDIAN_SECONDS:
            strict_pass = strict_pass and False
    return dict(
        tokens=tokens,
        token_count=len(tokens),
        max_within_job_median_seconds=max_job_median,
        every_collected_token_job_median_at_most_30s=strict_pass,
    )


def scan_polls_and_gaps(data_dir, pilot_id, run_ids):
    counts = Counter()
    gap_counts = Counter()
    for path in sorted((Path(data_dir) / "trade_polls").glob("date=*/*.csv.gz")):
        with gzip.open(path, "rt", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("pilot_id") != pilot_id or row.get("run_id") not in run_ids:
                    continue
                counts["trade_poll_rows"] += 1
                counts["trade_poll_coverage_unknown"] += int(
                    truth(row.get("coverage_unknown"))
                )
                counts["trade_poll_possibly_truncated"] += int(
                    truth(row.get("possibly_truncated"))
                )
    for path in sorted((Path(data_dir) / "gaps").glob("date=*/*.csv.gz")):
        with gzip.open(path, "rt", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("pilot_id") != pilot_id or row.get("run_id") not in run_ids:
                    continue
                counts["gap_rows"] += 1
                gap_counts[row.get("gap_type") or "UNKNOWN"] += 1
    return counts, gap_counts


def evaluate(data_dir, roster_path):
    roster, condition_tokens = load_roster(roster_path)
    pilot_id = roster["pilot_id"]
    manifests = load_manifests(data_dir, pilot_id)
    run_ids = {m["run_id"] for m in manifests}
    token_condition = {
        token: condition
        for condition, tokens in condition_tokens.items()
        for token in tokens
    }
    roster_tokens = set(token_condition)
    states, rest_times, execution, quote_counts = scan_quotes(
        data_dir, pilot_id, run_ids, token_condition
    )
    fills, fill_counts = scan_fills(
        data_dir, run_ids, set(condition_tokens), roster_tokens
    )
    capture_spans = []
    statuses = Counter()
    for manifest in manifests:
        statuses[manifest.get("status", "UNKNOWN")] += 1
        if manifest.get("capture_started_at") and manifest.get("capture_finished_at"):
            capture_spans.append(
                (
                    parse_time(manifest["capture_started_at"]),
                    parse_time(manifest["capture_finished_at"]),
                )
            )
    capture_spans.sort()
    matching, matching_totals = match_fills(fills, states, capture_spans)
    cadence = cadence_report(rest_times)
    poll_counts, gap_counts = scan_polls_and_gaps(data_dir, pilot_id, run_ids)

    market_rows = []
    matching_passing = 0
    executable_passing = 0
    for condition, tokens in sorted(condition_tokens.items()):
        match = matching.get(condition, Counter())
        total = match.get("fills", 0)
        match_share = match.get("both", 0) / total if total else None
        inside_total = match.get("fills_inside_capture", 0)
        inside_match_share = (
            match.get("inside_both", 0) / inside_total if inside_total else None
        )
        match_pass = bool(total and match_share >= MIN_MATCH_SHARE)
        matching_passing += int(match_pass)

        exe = execution.get(condition, Counter())
        valid_states = exe.get("valid_states", 0)
        either_yes = exe.get("either_yes", 0)
        either_share = either_yes / valid_states if valid_states else None
        exe_pass = bool(valid_states and either_share >= MIN_EXECUTABLE_SHARE)
        executable_passing += int(exe_pass)
        market_rows.append(
            dict(
                condition_id=condition,
                token_ids=list(tokens),
                fills=total,
                fills_inside_capture=match.get("fills_inside_capture", 0),
                fills_outside_capture=match.get("fills_outside_capture", 0),
                horizon_extends_past_capture=match.get(
                    "horizon_extends_past_capture", 0
                ),
                prevailing_matched=match.get("prevailing", 0),
                horizon_matched=match.get("horizon", 0),
                both_matched=match.get("both", 0),
                match_share=match_share,
                inside_both_matched=match.get("inside_both", 0),
                inside_match_share=inside_match_share,
                clock_ambiguous_fills=match.get("clock_ambiguous", 0),
                one_clock_states=match.get("one_clock_states", 0),
                missing_book_time_states=match.get("missing_book_time", 0),
                matching_pass=match_pass,
                valid_states=valid_states,
                executable_either_yes=either_yes,
                executable_either_unknown=exe.get("either_unknown", 0),
                executable_either_no=exe.get("either_no", 0),
                executable_either_share=either_share,
                executable_both_yes=exe.get("both_yes", 0),
                executable_both_unknown=exe.get("both_unknown", 0),
                executable_both_no=exe.get("both_no", 0),
                executable_both_share=(
                    exe.get("both_yes", 0) / valid_states if valid_states else None
                ),
                executable_pass=exe_pass,
            )
        )

    inside_supported_passing = sum(
        bool(
            row["fills_inside_capture"]
            and row["inside_match_share"] is not None
            and row["inside_match_share"] >= MIN_MATCH_SHARE
        )
        for row in market_rows
    )
    gates = dict(
        matching=dict(
            passing_markets=matching_passing,
            required_markets=MIN_PASSING_MARKETS,
            passed=matching_passing >= MIN_PASSING_MARKETS,
            diagnostic_inside_capture_passing_markets=inside_supported_passing,
            diagnostic_inside_capture_note="Not the registered gate denominator: restricted to fills whose trade time lies inside a manifest capture span.",
        ),
        cadence=dict(
            collected_tokens=cadence["token_count"],
            required_tokens=len(roster_tokens),
            max_within_job_median_seconds=cadence["max_within_job_median_seconds"],
            passed=(
                cadence["token_count"] == len(roster_tokens)
                and cadence["every_collected_token_job_median_at_most_30s"]
            ),
        ),
        executability=dict(
            passing_markets=executable_passing,
            required_markets=MIN_PASSING_MARKETS,
            passed=executable_passing >= MIN_PASSING_MARKETS,
        ),
    )
    passed = all(gate["passed"] for gate in gates.values())
    return dict(
        pilot_id=pilot_id,
        roster_sha256=roster["sha256"],
        roster_markets=len(condition_tokens),
        roster_tokens=len(roster_tokens),
        run_manifests=len(manifests),
        run_statuses=dict(statuses),
        capture_hours=sum(end - start for start, end in capture_spans) / 3600,
        quote_counts=dict(quote_counts),
        fill_counts=dict(fill_counts, distinct_trade_keys=len(fills)),
        matching_totals=dict(matching_totals),
        poll_counts=dict(poll_counts),
        gap_counts=dict(gap_counts),
        cadence_summary={
            key: value for key, value in cadence.items() if key != "tokens"
        },
        gates=gates,
        gate1_passed=passed,
        markets=market_rows,
        limitations=[
            "Fill matching is a coverage test only; no markout or spread outcome is computed.",
            "A zero-fill market cannot demonstrate fill matching and is counted as not passing that market-level criterion.",
            "The executability row implements the literal singular 'an order' as either a buy or a sell; both-side depth is reported as a stricter sensitivity. Depth hidden by the pilot's midpoint band or retained-level cap is unknown rather than insufficient, and unknown states are counted as not fillable in the pass test.",
            "Horizon matching uses receipt time because the registered parameter record specifies the two-clock rule only for prevailing states.",
        ],
    )


def markdown_report(result):
    lines = [
        "# Gate 1 feasibility report",
        "",
        f"Pilot: `{result['pilot_id']}`; roster SHA-256 `{result['roster_sha256']}`.",
        "",
        "| Gate | Result | Evidence |",
        "|---|---|---|",
    ]
    for name in ("matching", "cadence", "executability"):
        gate = result["gates"][name]
        if name == "cadence":
            evidence = (
                f"{gate['collected_tokens']}/{gate['required_tokens']} tokens; "
                f"max within-job median {gate['max_within_job_median_seconds']:.3f}s"
            )
        else:
            evidence = (
                f"{gate['passing_markets']}/{gate['required_markets']} required markets"
            )
        lines.append(
            f"| {name} | {'PASS' if gate['passed'] else 'FAIL'} | {evidence} |"
        )
    lines.extend(
        [
            "",
            f"Overall Gate 1: **{'PASS' if result['gate1_passed'] else 'FAIL'}**.",
            "",
            "This report contains coverage and feasibility counts only. It reports no spread, midpoint, markout or execution-cost outcome values.",
        ]
    )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--roster", required=True)
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--markdown-out", required=True)
    args = parser.parse_args()
    result = evaluate(args.data_dir, args.roster)
    Path(args.json_out).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    Path(args.markdown_out).write_text(markdown_report(result))


if __name__ == "__main__":
    main()
