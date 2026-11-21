"""One paginated Gamma acquisition, no fills/books, frozen pilot selection."""

import base64
import hashlib
import gzip
import json
import re
import uuid
from collections import Counter, defaultdict
from pathlib import Path

from .collect import GAMMA, Client, market_category, now

RULE_VERSION = "gamma-binary-volume-category-rank-v3"
RULE = (
    "One bounded paginated Gamma snapshot with event-tag enrichment; "
    "active, non-closed binary YES/NO markets; volume24hr >= 5000; "
    "Gamma feesEnabled boolean; zero-fee: top 30 by volume; fee-enabled: sort by "
    "within-category descending-volume rank then category then condition_id, take 30; "
    "ties in volume resolved by condition_id. Category: explicit market category, "
    "else sorted unique Gamma event-tag labels joined with semicolon; unknown stays null. "
    "No fills, books, spreads or fee outcomes."
)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def enrich_categories(markets, events):
    enriched = []
    for market in markets:
        summaries = []
        for event in market.get("events") or []:
            full = events.get(str(event.get("id")), {})
            tags = event.get("tags") or full.get("tags")
            summaries.append(dict(event, tags=tags) if tags is not None else event)
        enriched.append(dict(market, events=summaries))
    return enriched


def decode_snapshot(raw):
    archive = json.loads(raw)
    if isinstance(archive, list):
        return archive
    if archive.get("format") != "pmliq-gamma-snapshot-v2":
        raise ValueError("Unknown Gamma snapshot archive format")
    markets, events = [], {}
    for record in archive["responses"]:
        body = base64.b64decode(record["body_base64"], validate=True)
        if hashlib.sha256(body).hexdigest() != record["sha256"]:
            raise ValueError("Gamma response checksum mismatch")
        if record.get("body_valid") is False:
            if archive.get("acquisition_status") != "complete":
                raise ValueError("Invalid Gamma response in archive")
            continue
        payload = json.loads(body)
        if record["endpoint"] == GAMMA + "/markets":
            markets.extend(payload)
        elif record["endpoint"] == GAMMA + "/events":
            events.update((str(event["id"]), event) for event in payload)
        else:
            raise ValueError("Unexpected snapshot endpoint")
    return enrich_categories(markets, events)


def acquire_snapshot(client, limit, failure_root=None):
    records, context = [], {}
    try:
        return _acquire_snapshot(client, limit, records, context)
    except Exception as exc:
        if failure_root is not None:
            from .provenance import provenance

            folder = Path(failure_root)
            folder.mkdir(parents=True, exist_ok=True)
            attempt = uuid.uuid4().hex
            raw = json.dumps(
                dict(format="pmliq-gamma-snapshot-v2", responses=records),
                sort_keys=True,
            ).encode()
            compressed = gzip.compress(raw, mtime=0)
            with (folder / f"{attempt}.gamma.json.gz").open("xb") as f:
                f.write(compressed)
            manifest = dict(
                **provenance(dict(snapshot_limit=limit, rule_version=RULE_VERSION)),
                status="failed",
                error_type=type(exc).__name__,
                request_that_failed=context,
                response_count=len(records),
                archive=f"{attempt}.gamma.json.gz",
                raw_snapshot_sha256=hashlib.sha256(raw).hexdigest(),
                raw_snapshot_gzip_sha256=hashlib.sha256(compressed).hexdigest(),
                coverage="Partial failed acquisition; not eligible for collection or selection",
            )
            with (folder / f"{attempt}.json").open("x") as f:
                json.dump(manifest, f, sort_keys=True, indent=2)
        raise


def _acquire_snapshot(client, limit, records, context):
    markets, events, seen = [], {}, set()

    def fetch(endpoint, **params):
        context.update(endpoint=GAMMA + endpoint, params=params)

        def record(raw):
            records.append(
                dict(
                    endpoint=GAMMA + endpoint,
                    params=params,
                    received_at=now(),
                    sha256=hashlib.sha256(raw).hexdigest(),
                    body_base64=base64.b64encode(raw).decode(),
                    body_valid=False,
                )
            )

        previous_observer = getattr(client, "response_observer", None)

        def observe(raw):
            record(raw)
            if previous_observer is not None:
                previous_observer(raw)

        count = len(records)
        client.response_observer = observe
        try:
            payload = client.get(GAMMA + endpoint, **params)
        finally:
            client.response_observer = previous_observer
        raw = client.last_response_bytes
        if len(records) == count:
            record(raw)
        if not isinstance(payload, list) or json.loads(raw) != payload:
            raise ValueError("Expected matching Gamma list response and raw bytes")
        records[-1]["body_valid"] = True
        return payload

    offset, exhausted = 0, False
    while len(markets) < limit:
        page_limit = min(100, limit - len(markets))
        page = fetch(
            "/markets",
            active="true",
            closed="false",
            order="volume24hr",
            ascending="false",
            limit=page_limit,
            offset=offset,
        )
        if len(page) > page_limit:
            raise ValueError("Gamma exceeded requested page size")
        identities = {m.get("conditionId") or m.get("id") for m in page}
        if page and not identities - seen:
            raise ValueError("Gamma pagination did not advance")
        seen.update(identities)
        markets.extend(page)
        offset += len(page)
        if len(page) < page_limit:
            exhausted = True
            break
    for market in markets:
        if market_category(market) is not None:
            continue
        for event in market.get("events") or []:
            event_id = event.get("id")
            if event_id is None or str(event_id) in events or event.get("tags"):
                continue
            payload = fetch("/events", id=str(event_id), limit=1)
            if any(str(item.get("id")) != str(event_id) for item in payload):
                raise ValueError("Gamma events endpoint ignored ID filter")
            events[str(event_id)] = payload[0] if payload else {}
    raw = json.dumps(
        dict(
            format="pmliq-gamma-snapshot-v2",
            acquisition_status="complete",
            responses=records,
        ),
        sort_keys=True,
    ).encode()
    return enrich_categories(markets, events), raw, exhausted, records


def select_roster(markets):
    eligible, excluded, seen = [], [], set()
    for market in markets:
        condition = market.get("conditionId")
        if condition in seen:
            continue
        seen.add(condition)
        try:
            if market.get("active") is not True or market.get("closed") is not False:
                raise ValueError("inactive_or_closed")
            if type(market.get("feesEnabled")) is not bool:
                raise ValueError("unknown_fee_flag")
            if market.get("volume24hr") is None:
                raise ValueError("unknown_volume")
            volume = float(market["volume24hr"])
            if not 5000 <= volume < float("inf"):
                raise ValueError("volume_floor_or_invalid")
            outcomes, tokens = market["outcomes"], market["clobTokenIds"]
            outcomes = json.loads(outcomes) if isinstance(outcomes, str) else outcomes
            tokens = json.loads(tokens) if isinstance(tokens, str) else tokens
            if (
                len(outcomes) != 2
                or len(tokens) != 2
                or {x.lower() for x in outcomes} != {"yes", "no"}
            ):
                raise ValueError("not_binary_yes_no")
            if not condition:
                raise ValueError("missing_condition")
            eligible.append(
                dict(
                    condition_id=condition,
                    token_id=str(tokens[[x.lower() for x in outcomes].index("yes")]),
                    category=market_category(market),
                    category_unknown=market_category(market) is None,
                    volume24hr=volume,
                    stratum="fee" if market["feesEnabled"] else "no-fee",
                    gamma=market,
                )
            )
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            excluded.append(dict(condition_id=condition, reason=str(exc)))

    def order(m):
        return -m["volume24hr"], m["condition_id"]

    zeros = sorted((m for m in eligible if m["stratum"] == "no-fee"), key=order)[:30]
    categories = defaultdict(list)
    for market in eligible:
        if market["stratum"] == "fee":
            categories[market["category"] or "UNKNOWN"].append(market)
    ranked = []
    for category, group in sorted(categories.items()):
        for rank, market in enumerate(sorted(group, key=order), 1):
            ranked.append(dict(market, category_rank=rank))
    fees = sorted(
        ranked,
        key=lambda m: (
            m["category_rank"],
            m["category"] or "UNKNOWN",
            m["condition_id"],
        ),
    )[:30]
    selected = [dict(m, category_rank=m.get("category_rank")) for m in zeros + fees]
    return selected, excluded


def roster(
    root="data",
    pilot_id="public-20261121",
    snapshot_limit=500,
    client=None,
    supersedes=None,
):
    from .provenance import provenance

    if not re.fullmatch(r"[A-Za-z0-9_-]+", pilot_id) or not 1 <= snapshot_limit <= 500:
        raise ValueError("Safe pilot ID and snapshot limit 1..500 required")
    path = Path(root) / "roster" / f"{pilot_id}.json"
    if (Path(root) / "STOP.json").exists():
        raise RuntimeError("STOP marker exists; roster acquisition prohibited")
    if path.exists():
        raise FileExistsError("Roster already frozen; never rebuild this pilot")
    previous = None
    if supersedes is not None:
        previous_path = Path(root) / supersedes
        prior = json.loads(previous_path.read_text())
        if (
            previous_path.resolve().parent
            != (Path(root) / "roster/superseded").resolve()
        ):
            raise ValueError("Prior freeze must be preserved under roster/superseded")
        preserved_raw = previous_path.with_suffix(".gamma.json.gz").read_bytes()
        if (
            hashlib.sha256(preserved_raw).hexdigest()
            != prior["raw_snapshot_gzip_sha256"]
            or hashlib.sha256(gzip.decompress(preserved_raw)).hexdigest()
            != prior["raw_snapshot_sha256"]
        ):
            raise ValueError("Preserved prior snapshot checksum mismatch")
        previous = dict(
            manifest_path=str(previous_path.relative_to(Path(root))),
            manifest_sha256=hashlib.sha256(previous_path.read_bytes()).hexdigest(),
            roster_sha256=prior["sha256"],
            raw_snapshot_path=str(
                previous_path.with_suffix(".gamma.json.gz").relative_to(Path(root))
            ),
            reason="User-authorized pre-collection correction: paginate capped market responses and enrich missing categories from Gamma event tags.",
        )
    built_at = now()
    client = client or Client(0.5)
    markets, raw, exhausted, records = acquire_snapshot(
        client, snapshot_limit, failure_root=Path(root) / "roster/failures"
    )
    snapshot_path = path.with_name(f"{pilot_id}.gamma.json.gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    with snapshot_path.open("xb") as f:
        f.write(gzip.compress(raw, mtime=0))
    selected, excluded = select_roster(markets)
    manifest = dict(
        **provenance(
            dict(
                rule_version=RULE_VERSION,
                rule=RULE,
                snapshot_limit=snapshot_limit,
                volume_floor=5000,
                max_per_stratum=30,
                token="YES",
                page_limit=100,
                category_source="Gamma market category or event tags; /events?id= fallback",
            )
        ),
        pilot_id=pilot_id,
        built_at=built_at,
        rule_version=RULE_VERSION,
        rule=RULE,
        snapshot_sha256=digest(markets),
        raw_snapshot_path=str(snapshot_path.relative_to(Path(root))),
        raw_snapshot_sha256=hashlib.sha256(raw).hexdigest(),
        raw_snapshot_gzip_sha256=hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
        snapshot_limit=snapshot_limit,
        snapshot_count=len(markets),
        coverage="Bounded paginated acquisition, not an atomic exchange snapshot; universe completeness UNKNOWN.",
        snapshot_exhausted=exhausted,
        snapshot_format="pmliq-gamma-snapshot-v2",
        snapshot_requests=[
            {k: v for k, v in record.items() if k != "body_base64"}
            for record in records
        ],
        supersedes=previous,
        selected=selected,
        sha256=digest(selected),
        excluded=excluded,
        stratum_counts=dict(Counter(m["stratum"] for m in selected)),
        category_mix=dict(
            Counter(f"{m['stratum']}:{m['category'] or 'UNKNOWN'}" for m in selected)
        ),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(manifest, f, indent=2)
    print(
        json.dumps(
            dict(
                path=str(path),
                sha256=manifest["sha256"],
                counts=manifest["stratum_counts"],
            )
        )
    )
    return manifest
