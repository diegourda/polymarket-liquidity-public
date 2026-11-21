"""One Gamma snapshot, no fills/books, deterministic frozen pilot selection."""

import hashlib
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .collect import GAMMA, Client, market_category, now

RULE_VERSION = "gamma-binary-volume-category-rank-v2"
RULE = (
    "One Gamma snapshot; active, non-closed binary YES/NO markets; volume24hr >= 5000; "
    "Gamma feesEnabled boolean; zero-fee: top 30 by volume; fee-enabled: sort by "
    "within-category descending-volume rank then category then condition_id, take 30; "
    "ties in volume resolved by condition_id. No fills, books, spreads or fee outcomes."
)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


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


def roster(root="data", pilot_id="public-20261121", snapshot_limit=500, client=None):
    from .provenance import provenance

    if not re.fullmatch(r"[A-Za-z0-9_-]+", pilot_id) or not 1 <= snapshot_limit <= 500:
        raise ValueError("Safe pilot ID and snapshot limit 1..500 required")
    path = Path(root) / "roster" / f"{pilot_id}.json"
    if (Path(root) / "STOP.json").exists():
        raise RuntimeError("STOP marker exists; roster acquisition prohibited")
    if path.exists():
        raise FileExistsError("Roster already frozen; never rebuild this pilot")
    built_at = now()
    client = client or Client(0.5)
    markets = client.get(
        GAMMA + "/markets",
        active="true",
        closed="false",
        order="volume24hr",
        ascending="false",
        limit=snapshot_limit,
    )
    raw = client.last_response_bytes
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
        coverage="Single API response only; universe completeness UNKNOWN; no pagination.",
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
