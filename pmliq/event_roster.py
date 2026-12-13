"""Freeze a targeted roster for one reward-change capture window.

The selection uses reward terms and Gamma market metadata only. It never reads
post-change books, fills, spreads, depths, costs or markouts.
"""

import argparse
import base64
import gzip
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from .collect import GAMMA, Client, market_category, now
from .provenance import provenance
from .reward_watch import CAPTURE_RATE_DOLLARS, CAPTURE_RATE_RELATIVE, terms
from .roster import digest, enrich_categories

RULE_VERSION = "reward-change-targeted-v1"
TREATED_LIMIT = 20
COMPARATOR_LIMIT = 40
RATE_EVENT_DOLLARS = CAPTURE_RATE_DOLLARS
RATE_EVENT_RELATIVE = CAPTURE_RATE_RELATIVE
COMPARATOR_RATE_DOLLARS = 5.0
MAX_TREATED_PER_FAMILY = 3
VOLUME_FLOOR = 5000.0
GAMMA_BATCH = 100
EVENT_BATCH = 100

RULE = (
    "Reward-change targeted roster v1: up to 20 primary rate-change treated markets "
    "largest by absolute daily-rate movement, plus up to 40 stable rewarded comparators; "
    "active non-closed binary YES/NO markets, volume24hr >= 5000, known feesEnabled. "
    "Selection uses reward terms and market metadata only, never post-change outcomes."
)

# Non-outcome Gamma metadata kept in frozen rosters and blind panel builders.
# Quote, price-change and liquidity outcome fields (bestBid, bestAsk, spread,
# lastTradePrice, outcomePrices, oneHourPriceChange, liquidity*, competitive,
# etc.) are excluded by omission so post-t0 outcomes cannot leak via gamma.
GAMMA_METADATA_FIELDS = frozenset(
    {
        "id",
        "conditionId",
        "slug",
        "question",
        "description",
        "resolutionSource",
        "outcomes",
        "clobTokenIds",
        "category",
        "groupItemTitle",
        "marketType",
        "version",
        "negRisk",
        "negRiskMarketID",
        "negRiskRequestID",
        "active",
        "closed",
        "archived",
        "restricted",
        "acceptingOrders",
        "acceptingOrdersTimestamp",
        "enableOrderBook",
        "startDate",
        "endDate",
        "createdAt",
        "closedTime",
        "umaResolutionStatus",
        "umaResolutionTime",
        "volume24hr",
        "feesEnabled",
        "feeType",
        "feeSchedule",
        "makerBaseFee",
        "takerBaseFee",
        "rebateRate",
        "clobRewards",
        "rewardsMinSize",
        "rewardsMaxSpread",
        "orderPriceMinTickSize",
        "orderMinSize",
        "events",
    }
)
GAMMA_EVENT_FIELDS = frozenset(
    {
        "id",
        "slug",
        "title",
        "category",
        "tags",
        "series",
        "startDate",
        "endDate",
        "active",
        "closed",
        "negRisk",
    }
)


def whitelist_gamma(market):
    """Return a copy of Gamma metadata stripped of quote/liquidity outcome fields.

    Preserves all fields required by ``binary_meta``,
    ``pilot_collect.outcome_tokens``, ``pilot_collect.settings``,
    ``pilot_collect.contract_settings``, lifecycle screening, and
    ``stacked_event_study``.
    """
    if not isinstance(market, dict):
        return {}
    out = {k: v for k, v in market.items() if k in GAMMA_METADATA_FIELDS}
    if isinstance(out.get("events"), list):
        out["events"] = [
            {k: v for k, v in event.items() if k in GAMMA_EVENT_FIELDS}
            if isinstance(event, dict)
            else event
            for event in out["events"]
        ]
    return out


def rate_event(change):
    before, after = change["before"], change["after"]
    if any(
        before.get(key) != after.get(key)
        for key in ("rewards_max_spread", "rewards_min_size")
    ):
        return None
    try:
        old = float(before.get("rate_per_day") or 0.0)
        new = float(after.get("rate_per_day") or 0.0)
    except (TypeError, ValueError):
        return None
    delta = new - old
    if old <= 0 or not math.isfinite(delta):
        return None
    if abs(delta) < RATE_EVENT_DOLLARS or abs(delta) < RATE_EVENT_RELATIVE * old:
        return None
    return dict(
        direction="cut" if delta < 0 else "increase",
        rate_before=old,
        rate_after=new,
        rate_change=delta,
        abs_rate_change=abs(delta),
    )


def stable_reward_market(before, after, change):
    if change is None:
        return True
    if any(
        change["before"].get(key) != change["after"].get(key)
        for key in ("rewards_max_spread", "rewards_min_size")
    ):
        return False
    try:
        move = abs(
            float(after.get("rate_per_day") or 0.0)
            - float(before.get("rate_per_day") or 0.0)
        )
    except (TypeError, ValueError):
        return False
    return move < COMPARATOR_RATE_DOLLARS


def binary_meta(market):
    try:
        if market.get("active") is not True or market.get("closed") is not False:
            return None, "inactive_or_closed"
        if type(market.get("feesEnabled")) is not bool:
            return None, "unknown_fee_flag"
        volume = float(market.get("volume24hr"))
        if not VOLUME_FLOOR <= volume < float("inf"):
            return None, "volume_floor_or_invalid"
        outcomes, tokens = market["outcomes"], market["clobTokenIds"]
        outcomes = json.loads(outcomes) if isinstance(outcomes, str) else outcomes
        tokens = json.loads(tokens) if isinstance(tokens, str) else tokens
        if (
            len(outcomes) != 2
            or len(tokens) != 2
            or {x.lower() for x in outcomes} != {"yes", "no"}
        ):
            return None, "not_binary_yes_no"
        yes = str(tokens[[x.lower() for x in outcomes].index("yes")])
        meta = dict(
            condition_id=market.get("conditionId"),
            token_id=yes,
            category=market_category(market),
            category_unknown=market_category(market) is None,
            volume24hr=volume,
            stratum="fee" if market["feesEnabled"] else "no-fee",
            gamma=whitelist_gamma(market),
            event_family=str(
                (market.get("events") or [{}])[0].get("id") or market.get("conditionId")
            ),
        )
        if not meta["condition_id"]:
            return None, "missing_condition"
        return meta, None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None, "invalid_gamma_metadata"


def gamma_key(market):
    return market["stratum"], market["category"] or "UNKNOWN"


def allocate_slots(counts, total):
    if not counts:
        return {}
    treated_total = sum(counts.values())
    exact = {key: total * count / treated_total for key, count in counts.items()}
    allocation = {key: int(value) for key, value in exact.items()}
    remaining = total - sum(allocation.values())
    order = sorted(
        exact,
        key=lambda key: (-(exact[key] - allocation[key]), key[0], key[1]),
    )
    for key in order[:remaining]:
        allocation[key] += 1
    return allocation


def choose_comparators(treated, candidates, total=COMPARATOR_LIMIT):
    if not treated:
        return []
    groups = defaultdict(list)
    for market in treated:
        groups[gamma_key(market)].append(market)
    allocation = allocate_slots({key: len(v) for key, v in groups.items()}, total)
    chosen, used = [], set()
    by_group = defaultdict(list)
    for market in candidates:
        by_group[gamma_key(market)].append(market)
    for key in sorted(allocation):
        group_treated = groups[key]
        target = sorted(math.log(m["event"]["rate_before"]) for m in group_treated)
        median = (
            target[len(target) // 2]
            if len(target) % 2
            else sum(target[len(target) // 2 - 1 : len(target) // 2 + 1]) / 2
        )

        def rank(market):
            rate = max(float(market["reward_terms"]["rate_per_day"] or 0.0), 1e-12)
            return (
                abs(math.log(rate) - median),
                -market["volume24hr"],
                market["condition_id"],
            )

        for market in sorted(by_group.get(key, []), key=rank):
            if len([m for m in chosen if gamma_key(m) == key]) >= allocation[key]:
                break
            if market["condition_id"] not in used:
                chosen.append(market)
                used.add(market["condition_id"])
    if len(chosen) < total:
        all_rates = sorted(math.log(m["event"]["rate_before"]) for m in treated)
        median = (
            all_rates[len(all_rates) // 2]
            if len(all_rates) % 2
            else sum(all_rates[len(all_rates) // 2 - 1 : len(all_rates) // 2 + 1]) / 2
        )

        def global_rank(market):
            rate = max(float(market["reward_terms"]["rate_per_day"] or 0.0), 1e-12)
            return (
                abs(math.log(rate) - median),
                -market["volume24hr"],
                market["condition_id"],
            )

        remainder = sorted(
            (m for m in candidates if m["condition_id"] not in used),
            key=global_rank,
        )
        for market in remainder[: total - len(chosen)]:
            chosen.append(market)
            used.add(market["condition_id"])
    return chosen


def recorded_get(client, endpoint, params):
    payload = client.get(endpoint, **params)
    raw = client.last_response_bytes
    if not isinstance(payload, list) or json.loads(raw) != payload:
        raise ValueError("Expected matching Gamma list response and raw bytes")
    record = dict(
        endpoint=endpoint,
        params=params,
        received_at=now(),
        sha256=hashlib.sha256(raw).hexdigest(),
        body_base64=base64.b64encode(raw).decode(),
        body_valid=True,
    )
    return payload, record


def acquire_markets(condition_ids, client=None, batch_size=GAMMA_BATCH):
    client = client or Client(0.25)
    records, markets = [], []
    ids = sorted(set(condition_ids))
    for start in range(0, len(ids), batch_size):
        batch = ids[start : start + batch_size]
        params = dict(condition_ids=batch, limit=batch_size)
        payload, record = recorded_get(client, GAMMA + "/markets", params)
        records.append(record)
        markets.extend(payload)
    return markets, records


def acquire_event_details(event_ids, client=None, batch_size=EVENT_BATCH):
    client = client or Client(0.25)
    records, events = [], []
    ids = sorted({str(x) for x in event_ids if x is not None})
    for start in range(0, len(ids), batch_size):
        batch = ids[start : start + batch_size]
        params = dict(id=batch, limit=batch_size)
        payload, record = recorded_get(client, GAMMA + "/events", params)
        records.append(record)
        events.extend(payload)
    return events, records


def candidate_event_ids(*groups):
    ids = set()
    for group in groups:
        for market in group:
            event = (market.get("gamma", {}).get("events") or [{}])[0]
            if event.get("id") is not None:
                ids.add(str(event["id"]))
    return ids


def load_reward_rows(path):
    with gzip.open(path, "rt") as handle:
        payload = json.load(handle)
    rows = payload.get("rows")
    if not isinstance(rows, list):
        raise ValueError("Reward snapshot lacks rows")
    return {row["condition_id"]: terms(row) for row in rows}


def build_event_roster(change_report, before_terms, after_terms, gamma_markets):
    changed = {c["condition_id"]: c for c in change_report["changed"]}
    gamma_by_id = {m.get("conditionId"): m for m in gamma_markets}
    excluded = []
    treated_candidates = []
    common = sorted(set(before_terms) & set(after_terms))
    for condition in common:
        meta, reason = binary_meta(gamma_by_id.get(condition) or {})
        if meta is None:
            if condition in changed:
                excluded.append(dict(condition_id=condition, reason=reason))
            continue
        meta["reward_terms"] = before_terms[condition]
        change = changed.get(condition)
        if change is not None:
            event = rate_event(change)
            if event is not None:
                treated_candidates.append(dict(meta, event=event, event_role="treated"))
    ranked_treated = sorted(
        treated_candidates,
        key=lambda m: (-m["event"]["abs_rate_change"], m["condition_id"]),
    )
    treated = []
    family_counts = Counter()
    for market in ranked_treated:
        family = market["event_family"]
        if len(treated) >= TREATED_LIMIT:
            break
        if family_counts[family] >= MAX_TREATED_PER_FAMILY:
            continue
        treated.append(market)
        family_counts[family] += 1
    if not treated:
        return [], excluded, treated_candidates, []
    treated_ids = {m["condition_id"] for m in treated}
    treated_families = {m["event_family"] for m in treated_candidates}
    comparator_candidates = []
    for condition in common:
        if condition in treated_ids:
            continue
        if not stable_reward_market(
            before_terms[condition], after_terms[condition], changed.get(condition)
        ):
            continue
        meta, _ = binary_meta(gamma_by_id.get(condition) or {})
        if meta is not None and meta["event_family"] not in treated_families:
            meta["reward_terms"] = before_terms[condition]
            comparator_candidates.append(dict(meta, event_role="comparator"))
    comparators = choose_comparators(treated, comparator_candidates)
    selected = treated + comparators
    return selected, excluded, treated_candidates, comparator_candidates


def freeze(root, pilot_id, change_path, current_path, previous_path, client=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", pilot_id):
        raise ValueError("Safe pilot ID required")
    client = client or Client(0.25)
    root = Path(root)
    path = root / "roster" / f"{pilot_id}.json"
    if path.exists():
        raise FileExistsError("Roster already frozen; never rebuild this pilot")
    with gzip.open(change_path, "rt") as handle:
        change_report = json.load(handle)
    before_terms = load_reward_rows(previous_path)
    after_terms = load_reward_rows(current_path)
    needed = sorted(set(before_terms) & set(after_terms))
    gamma_markets, records = acquire_markets(needed, client=client)
    selected, excluded, treated_candidates, comparator_candidates = build_event_roster(
        change_report, before_terms, after_terms, gamma_markets
    )
    event_ids = candidate_event_ids(treated_candidates, comparator_candidates)
    if event_ids:
        event_details, event_records = acquire_event_details(event_ids, client=client)
        records.extend(event_records)
        full_events = {str(event.get("id")): event for event in event_details}
        gamma_markets = enrich_categories(gamma_markets, full_events)
        selected, excluded, treated_candidates, comparator_candidates = (
            build_event_roster(change_report, before_terms, after_terms, gamma_markets)
        )
    raw_archive = json.dumps(
        dict(
            format="pmliq-gamma-snapshot-v2",
            acquisition_status="complete",
            responses=records,
        ),
        sort_keys=True,
    ).encode()
    snapshot_path = path.with_name(f"{pilot_id}.gamma.json.gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    with snapshot_path.open("xb") as handle:
        handle.write(gzip.compress(raw_archive, mtime=0))
    built_at = now()
    manifest = dict(
        **provenance(
            dict(
                rule_version=RULE_VERSION,
                rule=RULE,
                treated_limit=TREATED_LIMIT,
                comparator_limit=COMPARATOR_LIMIT,
                rate_event_dollars=RATE_EVENT_DOLLARS,
                rate_event_relative=RATE_EVENT_RELATIVE,
                max_treated_per_family=MAX_TREATED_PER_FAMILY,
                comparator_rate_dollars=COMPARATOR_RATE_DOLLARS,
                volume_floor=VOLUME_FLOOR,
            )
        ),
        pilot_id=pilot_id,
        built_at=built_at,
        rule_version=RULE_VERSION,
        rule=RULE,
        snapshot_sha256=digest(gamma_markets),
        raw_snapshot_path=str(snapshot_path.relative_to(root)),
        raw_snapshot_sha256=hashlib.sha256(raw_archive).hexdigest(),
        raw_snapshot_gzip_sha256=hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
        snapshot_count=len(gamma_markets),
        coverage="Gamma metadata queried by rewarded condition id; not an atomic exchange snapshot; category tags may be incomplete.",
        snapshot_format="pmliq-gamma-snapshot-v2",
        snapshot_requests=[
            {k: v for k, v in record.items() if k != "body_base64"}
            for record in records
        ],
        change_previous_fetched_at=change_report["previous_fetched_at"],
        change_fetched_at=change_report["fetched_at"],
        selected=selected,
        sha256=digest(selected),
        excluded=excluded,
        event_counts=dict(
            treated=len([m for m in selected if m["event_role"] == "treated"]),
            comparator=len([m for m in selected if m["event_role"] == "comparator"]),
            treated_candidates=len(treated_candidates),
            comparator_candidates=len(comparator_candidates),
        ),
        stratum_counts=dict(Counter(m["stratum"] for m in selected)),
        category_mix=dict(
            Counter(f"{m['stratum']}:{m['category'] or 'UNKNOWN'}" for m in selected)
        ),
    )
    with path.open("x") as handle:
        json.dump(manifest, handle, indent=2)
    result = dict(
        path=str(path),
        sha256=manifest["sha256"],
        counts=manifest["event_counts"],
        capture_ready=bool(
            manifest["event_counts"]["treated"]
            and manifest["event_counts"]["comparator"] >= 8
        ),
    )
    print(json.dumps(result, sort_keys=True))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--pilot-id", required=True)
    parser.add_argument("--changes", required=True)
    parser.add_argument("--current-rewards", required=True)
    parser.add_argument("--previous-rewards", required=True)
    args = parser.parse_args(argv)
    return freeze(
        args.data_dir,
        args.pilot_id,
        args.changes,
        args.current_rewards,
        args.previous_rewards,
    )


if __name__ == "__main__":
    main()
