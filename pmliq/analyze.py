"""Descriptive comparisons, with conservative time matching (no lookahead)."""

import csv
import gzip
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean


def load(root, table):
    rows = []
    for path in sorted(Path(root).glob(f"{table}/date=*/*.csv.gz")):
        with gzip.open(path, "rt", newline="") as f:
            rows.extend(csv.DictReader(f))
    return rows


def regime(fee):
    return {"True": "fee-enabled", "False": "zero-fee"}.get(
        str(fee.get("fees_enabled")), "unknown"
    )


def timestamp(value):
    return datetime.fromisoformat(value).timestamp()


def proxies(trade, quotes, horizon=120, tolerance=180):
    """Return signed half-spread proxies; None if no fresh bracketing quotes."""
    t = float(trade["timestamp"])
    before = [q for q in quotes if t - tolerance <= q["time"] <= t]
    after = [q for q in quotes if t + horizon <= q["time"] <= t + horizon + tolerance]
    if not before or trade["side"] not in ("BUY", "SELL"):
        return None
    m0 = max(before, key=lambda q: q["time"])["mid"]
    sign = 1 if trade["side"] == "BUY" else -1
    effective = sign * (float(trade["price"]) - m0)
    if not after:
        return effective, None, None
    m1 = min(after, key=lambda q: q["time"])["mid"]
    return effective, sign * (float(trade["price"]) - m1), sign * (m1 - m0)


def analyze(root="data", output="reports/first_read.md", horizon_minutes=2):
    fees, quotes, raw_fills = [
        load(root, table) for table in ("fees", "quotes", "fills")
    ]
    fee_index = {(f["run_id"], f["condition_id"], f["token_id"]): f for f in fees}
    # Keep earliest observation so fee regime is from the same collection run.
    fills = list(
        {
            f["trade_key"]: f for f in reversed(raw_fills) if f.get("is_own") != "True"
        }.values()
    )
    groups = defaultdict(
        lambda: dict(
            markets=set(), quotes=[], fills=[], effective=[], realized=[], impact=[]
        )
    )
    by_token = defaultdict(list)
    for q in quotes:
        fee = fee_index.get((q["run_id"], q["condition_id"], q["token_id"]), {})
        group = groups[regime(fee)]
        group["markets"].add(q["condition_id"])
        if q["mid"]:
            group["quotes"].append(q)
            # Use observation time, never a later snapshot to price an earlier trade.
            by_token[(q["condition_id"], q["token_id"])].append(
                dict(time=timestamp(q["collected_at"]), mid=float(q["mid"]))
            )
    for f in fills:
        group = groups[
            regime(fee_index.get((f["run_id"], f["condition_id"], f["token_id"]), {}))
        ]
        group["markets"].add(f["condition_id"])
        group["fills"].append(f)
        result = proxies(
            f, by_token[(f["condition_id"], f["token_id"])], horizon_minutes * 60
        )
        if result:
            for key, value in zip(("effective", "realized", "impact"), result):
                if value is not None:
                    group[key].append(value)

    def avg(values):
        return f"{mean(values):.6f}" if values else "NA"

    lines = [
        "# First read: fees and liquidity",
        "",
        f"Rows: fees={len(fees)}, quotes={len(quotes)}, fills={len(raw_fills)}; "
        f"deduplicated fills={len(fills)}.",
        f"Collection runs: {len(set(f['run_id'] for f in fees))}.",
        "",
        "| Regime | Markets | Valid quotes | Mean spread | Mean depth ±1c (shares) | Unique trades | Mean size (shares) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, g in sorted(groups.items()):
        lines.append(
            f"| {name} | {len(g['markets'])} | {len(g['quotes'])} | "
            f"{avg([float(q['spread']) for q in g['quotes']])} | "
            f"{avg([float(q['bid_depth_1c']) + float(q['ask_depth_1c']) for q in g['quotes']])} | "
            f"{len(g['fills'])} | {avg([float(f['size']) for f in g['fills']])} |"
        )
    lines += [
        "",
        f"## Signed trade/mid proxies ({horizon_minutes:g}-minute horizon)",
        "",
        "| Regime | Pre-mid matches | Effective half-spread | Forward matches | Realized half-spread | Signed impact |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, g in sorted(groups.items()):
        lines.append(
            f"| {name} | {len(g['effective'])} | {avg(g['effective'])} | "
            f"{len(g['realized'])} | {avg(g['realized'])} | {avg(g['impact'])} |"
        )
    configs = sorted(
        {(f["maker_base_bps"], f["taker_base_bps"], f["token_base_bps"]) for f in fees}
    )
    lines += [
        "",
        "## Interpretation and limitations",
        "",
        f"Observed CLOB (maker base, taker base, token base) bps tuples: {configs}.",
        "These are advertised base parameters, NOT measured charges. Gamma feesEnabled defines regimes; "
        "missing is unknown, not zero. Preserve feeSchedule: takerOnly, rate, exponent and rebates "
        "can override naive interpretation of identical maker/taker base fields.",
        "",
        "Prices/spreads/impact are probability-price units (0–1), not bps. Depth is shares within "
        "absolute distance of mid, both sides summed above. Means are snapshot-weighted, not "
        "market-balanced. Two outcome books are correlated.",
        "",
        "Sign is +1 BUY, −1 SELL, interpreted as trade direction, not proven aggressor identity. "
        "Effective = sign*(price−pre_mid); realized = sign*(price−future_mid); "
        "impact = sign*(future_mid−pre_mid). These are half-spreads, exclude fees/rebates, "
        "and effective = realized + impact on matched trades. Pre-mid must be observed at/before "
        "trade within 180 seconds. Forward mid is first observed at/after horizon within 180 seconds. "
        "Sparse snapshots are NOT tick-level prevailing quotes; no backwards-looking fill of missing mids.",
        "",
        "Recent-trade windows are capped at the configured limit per market/run, not full history or "
        "a common time interval; trade counts are not activity rates. Repeated windows are deduplicated "
        "by composite hash; identical executions can collapse. No trade pagination or completeness claim. "
        "A short, high-volume-selected observational sample cannot identify causal effects of fees. "
        "Category, price, volatility, time-to-resolution and market selection confound comparisons. "
        "If only one regime or no forward matches exists, no between-regime or realized-spread conclusion "
        "is possible. Longer collection and controls are required. Fee regime uses collection time, "
        "not historical trade-time configuration. Failed endpoints produce missing observations.",
        "",
    ]
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text("\n".join(lines))
    print("\n".join(lines))
