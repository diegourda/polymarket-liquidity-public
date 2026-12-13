#!/usr/bin/env python3
"""Blind runner for the stacked reward-change event study (synthetic dry run only).

The identification card controls: research/identification_cards/
2026-11-27-stacked-reward-change-event-study.md. Gate 0 and Gate 2 are open, so
this runner only produces watermarked synthetic artifacts. Real capture
directories are refused unless --unblind-approved is given, and even then the
raw-capture panel builder is intentionally not implemented.
"""

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = (ROOT / "paper" / "manuscript").resolve()
sys.path.insert(0, str(ROOT))

from pmliq import reward_watch  # noqa: E402
from pmliq import stacked_event_study as ses  # noqa: E402
from pmliq.event_roster import build_event_roster  # noqa: E402

DEFAULT_OUT = "output/stacked-event-study-synthetic-dryrun"
DEFAULT_SEED = 20261208
SCENARIOS = ("null", "effect", "pretrend")
CATEGORIES = ("Sports", "Politics", "Crypto", "Geopolitics")
BASE_EPOCH = int(datetime(2099, 1, 1, 9, 0, 0, tzinfo=UTC).timestamp())
DAY = 86400
HOUR = 3600
POLLS_BEFORE = 26
POLLS_AFTER = 26
IDX_PRIOR = POLLS_BEFORE - 1
IDX_L = POLLS_BEFORE
IDX_T0 = POLLS_BEFORE + 1
N_POLLS = POLLS_BEFORE + 2 + POLLS_AFTER
LEVELS = 8
LATENT_TICK = 0.001
MC_DELTAS = (0.0, 0.001, 0.005)
MC_WINDOWS = 40
MC_TREATED_FAMILIES = (3, 3, 3, 3, 2)
MC_COMPARATORS = 38
SYNTHETIC_COLUMN = "SYNTHETIC"
RAW_UNIT = 1_000_000


@dataclass(frozen=True)
class SyntheticConfig:
    seed: int = DEFAULT_SEED
    contributing_windows: int = 40
    legacy_windows: int = 2
    cut_candidates: int = 16
    increase_candidates: int = 8
    comparator_candidates: int = 70
    neither_candidates: int = 5
    program_rule_candidates: int = 2
    metadata_ineligible: int = 6
    treated_family_sizes: tuple = (4, 3, 3, 2, 2, 2)
    few_comparators_keep: int = 7
    mc_reps: int = 1000
    delta_ticks: int = 5
    rho_ticks: int = 2


@dataclass
class MarketSpec:
    m: int
    condition_id: str
    family: str
    kind: str
    gamma: dict
    series: list
    center: int
    half_spread_base: int
    spacing: int
    depth_scale: float
    market_shock: float
    role: str | None = None
    tag: str | None = None
    obs_probability: float = 0.97
    shock: int = 0


@dataclass
class WindowSpec:
    w: int
    kind: str
    window_id: str
    poll_times: list
    gaps: tuple
    legacy: bool
    dispatched: bool
    skip_reason: str | None
    coverage_end: float
    capture_start: float
    candidate_families: frozenset
    all_specs: list
    rostered: list


def rng_for(cfg, w, m, stream):
    return np.random.default_rng([cfg.seed, w, m, stream])


def terms_row(rate, spread, min_size):
    return dict(
        rate_per_day=float(rate),
        rewards_max_spread=float(spread),
        rewards_min_size=float(min_size),
        total_daily_rate=float(rate),
        reward_ids=["SYN"],
    )


def make_series(before, after, blips):
    series = []
    for i in range(N_POLLS):
        base = before if i <= IDX_L else after
        if i in blips:
            base = dict(
                base,
                rate_per_day=base["rate_per_day"] + blips[i],
                total_daily_rate=base["total_daily_rate"] + blips[i],
            )
        series.append(base)
    return series


def bump(series, start, rate=0.0, spread=0.0):
    for i in range(start, len(series)):
        row = series[i]
        series[i] = dict(
            row,
            rate_per_day=row["rate_per_day"] + rate,
            total_daily_rate=row["total_daily_rate"] + rate,
            rewards_max_spread=row["rewards_max_spread"] + spread,
        )


def family_assignment(cfg, count):
    sizes = list(cfg.treated_family_sizes)
    out = []
    for f, size in enumerate(sizes):
        out.extend([f] * size)
    while len(out) < count:
        out.append(max(out, default=-1) + 1)
    return out[:count]


def build_market_specs(cfg, w, kind):
    """All candidate markets of one window (terms series and book parameters)."""
    cut = 0 if kind == "skipped" else cfg.cut_candidates
    inc = 0 if kind == "skipped" else cfg.increase_candidates
    plan = (
        ["cut"] * cut
        + ["increase"] * inc
        + ["comparator"] * cfg.comparator_candidates
        + ["neither"] * cfg.neither_candidates
        + ["program"] * cfg.program_rule_candidates
        + ["metadata"] * cfg.metadata_ineligible
    )
    families = family_assignment(cfg, cut + inc)
    next_family = (max(families) + 1) if families else 0
    group_rng = np.random.default_rng([cfg.seed, w, 9999, 1])
    total_families = next_family + len(plan) + 4
    family_shock = group_rng.normal(0, 2.0, size=total_families)
    role_shock = np.random.default_rng([cfg.seed, w, 9999, 0]).normal(0, 1.5, size=2)
    specs = []
    comparator_family_left = 0
    comparator_family = -1
    ineligible_pool = ["closed", "closed", "volume", "volume", "fees", "three"]
    for m, role in enumerate(plan):
        rng = rng_for(cfg, w, m, 0)
        near = rng.random() < 0.10
        low_side = rng.random() < 0.5
        interior_center = int(rng.integers(75, 926))
        boundary_center = int(
            rng.integers(35, 50) if low_side else rng.integers(951, 966)
        )
        center = boundary_center if near else interior_center
        hs_base = int(rng.integers(4, 7) if near else rng.integers(4, 31))
        spacing_pick = int(rng.integers(1, 4))
        spacing = 1 if near else spacing_pick
        depth_scale = float(rng.lognormal(np.log(40), 0.5))
        market_shock = float(rng.normal(0, 3.0))
        volume = 5000 + float(rng.lognormal(np.log(20000), 1.0))
        category = CATEGORIES[int(rng.integers(0, len(CATEGORIES)))]
        spread = float((2.5, 3.5, 4.5)[int(rng.integers(0, 3))])
        min_size = float((50, 100)[int(rng.integers(0, 2))])
        mult = float(rng.random())
        rate_u = float(rng.random())
        drift_u = float(rng.random())
        comparator_pair = bool(rng.random() < 0.5)
        sign = 1.0 if rng.random() < 0.5 else -1.0
        blip_polls = rng.choice(
            [i for i in range(N_POLLS) if i not in (IDX_L, IDX_T0)],
            size=3,
            replace=False,
        )
        blip_values = rng.uniform(-2, 2, size=3)
        cid = f"SYN-W{w:02d}-M{m:03d}"
        blips = {}
        if role in ("cut", "increase"):
            fam_index = families[m]
            before = 120 + rate_u * 780
            factor = 0.30 + mult * 0.45 if role == "cut" else 1.30 + mult * 1.20
            after = before * factor
        elif role == "comparator":
            if comparator_family_left == 0:
                comparator_family_left = 1 + int(comparator_pair)
                comparator_family = next_family
                next_family += 1
            fam_index = comparator_family
            comparator_family_left -= 1
            before = 60 + rate_u * 840
            after = before + (drift_u * 9.8 - 4.9)
            blips = {int(i): float(v) for i, v in zip(blip_polls, blip_values)}
        else:
            fam_index = next_family
            next_family += 1
            before = 60 + rate_u * 840
            if role == "neither":
                after = before + sign * (6 + drift_u * 18)
            else:
                after = before
        family = f"SYN-W{w:02d}-F{fam_index:03d}"
        before_terms = terms_row(before, spread, min_size)
        after_terms = terms_row(
            after, spread + (1.0 if role == "program" else 0.0), min_size
        )
        series = make_series(before_terms, after_terms, blips)
        gamma = dict(
            conditionId=cid,
            active=True,
            closed=False,
            feesEnabled=(m % 2 == 0),
            volume24hr=volume,
            outcomes='["Yes","No"]',
            clobTokenIds=json.dumps([f"{cid}-YES", f"{cid}-NO"]),
            events=[{"id": family, "tags": [{"label": category}]}],
            category=category,
        )
        if role == "metadata":
            pick = ineligible_pool[(m - (len(plan) - cfg.metadata_ineligible)) % 6]
            if pick == "closed":
                gamma["closed"] = True
            elif pick == "volume":
                gamma["volume24hr"] = 4000.0
            elif pick == "fees":
                gamma["feesEnabled"] = None
            else:
                gamma["outcomes"] = '["A","B","C"]'
                gamma["clobTokenIds"] = json.dumps([f"{cid}-A", f"{cid}-B", f"{cid}-C"])
            series = make_series(
                terms_row(before, spread, min_size),
                terms_row(before * 0.5, spread, min_size),
                {},
            )
        raw_shock = role_shock[0 if role in ("cut", "increase") else 1] + float(
            family_shock[fam_index]
        )
        spec = MarketSpec(
            m=m,
            condition_id=cid,
            family=family,
            kind=role,
            gamma=gamma,
            series=series,
            center=center,
            half_spread_base=hs_base,
            spacing=spacing,
            depth_scale=depth_scale,
            market_shock=market_shock,
            shock=int(np.clip(round(raw_shock + market_shock), -8, 8)),
        )
        specs.append(spec)
    return specs


def freeze_roster(cfg, w, specs):
    """Freeze the roster with the real registered rule (event_roster)."""
    before = {s.condition_id: s.series[IDX_L] for s in specs}
    after = {s.condition_id: s.series[IDX_T0] for s in specs}
    old = dict(fetched_at=float(IDX_L), markets=before)
    new = dict(fetched_at=float(IDX_T0), markets=after)
    report = reward_watch.diff(old, new)
    selected, excluded, treated_candidates, _ = build_event_roster(
        report, before, after, [s.gamma for s in specs]
    )
    by_id = {s.condition_id: s for s in specs}
    rostered = []
    for meta in selected:
        spec = by_id[meta["condition_id"]]
        spec.role = meta["event_role"]
        rostered.append(spec)
    candidate_families = frozenset(m["event_family"] for m in treated_candidates)
    return rostered, candidate_families, excluded


def inject(cfg, kind, rostered):
    """Deterministic failure injections chosen from roster order."""
    treated = [s for s in rostered if s.role == "treated"]
    comparators = [s for s in rostered if s.role == "comparator"]
    if kind == "normal":
        cuts = [s for s in treated if s.kind == "cut"]
        if cuts:
            cuts[0].tag = "treated_contam_post"
            bump(cuts[0].series, IDX_T0 + 6, rate=10.0)
        if len(cuts) > 1:
            cuts[1].tag = "treated_unsupported"
            cuts[1].obs_probability = 0.60
        plan = [
            ("comp_contam_post", 2),
            ("comp_contam_pre", 1),
            ("comp_lifecycle_fail", 1),
            ("comp_missing_baseline", 1),
            ("comp_thin_baseline", 2),
        ]
        cursor = 0
        for tag, count in plan:
            for spec in comparators[cursor : cursor + count]:
                spec.tag = tag
                if tag == "comp_contam_post":
                    bump(spec.series, IDX_T0 + 5, rate=10.0)
                elif tag == "comp_contam_pre":
                    bump(spec.series, IDX_L - 10, spread=1.0)
            cursor += count
    elif kind == "few_comparators":
        for spec in comparators[cfg.few_comparators_keep :]:
            spec.tag = "comp_contam_post"
            bump(spec.series, IDX_T0 + 5, rate=10.0)


def build_window_specs(cfg):
    n_normal = cfg.contributing_windows
    kinds = ["normal"] * n_normal + ["stopped", "few_comparators", "skipped"]
    out = []
    for w, kind in enumerate(kinds):
        specs = build_market_specs(cfg, w, kind)
        rostered, families, excluded = freeze_roster(cfg, w, specs)
        if kind == "skipped":
            skip = "no_treated_market_at_freeze" if not rostered else None
            if rostered:
                raise AssertionError("skipped window unexpectedly rostered")
            dispatched = False
        else:
            skip, dispatched = None, True
        if rostered:
            full = (
                cfg.cut_candidates + cfg.increase_candidates >= 24
                and cfg.comparator_candidates >= 70
            )
            treated = [s for s in rostered if s.role == "treated"]
            comps = [s for s in rostered if s.role == "comparator"]
            if full and (len(treated) != 20 or len(comps) != 40):
                raise AssertionError(f"window {w}: roster {len(treated)}/{len(comps)}")
            if {s.kind for s in rostered} - {"cut", "increase", "comparator"}:
                raise AssertionError("ineligible candidate rostered")
            if any(s.family in families for s in comps):
                raise AssertionError("comparator family overlaps candidate")
        inject(cfg, kind, rostered)
        L = BASE_EPOCH + w * DAY
        times = [L - POLLS_BEFORE * HOUR + i * HOUR for i in range(N_POLLS)]
        t0 = times[IDX_T0]
        capture_start = t0 + 120
        coverage_end = capture_start + (1800 if kind == "stopped" else 3600)
        gaps = ((capture_start + 1800, capture_start + 1890),) if w % 8 == 3 else ()
        out.append(
            WindowSpec(
                w=w,
                kind=kind,
                window_id=f"SYN-W{w:02d}",
                poll_times=times,
                gaps=gaps,
                legacy=w < cfg.legacy_windows,
                dispatched=dispatched,
                skip_reason=skip,
                coverage_end=coverage_end,
                capture_start=capture_start,
                candidate_families=families,
                all_specs=specs,
                rostered=rostered,
            )
        )
    return out


# --------------------------------------------------------------------------
# Book DGP
# --------------------------------------------------------------------------


def level_ticks(center, half_spread, spacing, crossed=False):
    bids = [center - half_spread - k * spacing for k in range(LEVELS)]
    start = (center - half_spread - 1) if crossed else (center + half_spread)
    asks = [start + k * spacing for k in range(LEVELS)]
    return bids, asks


def book_from_ticks(token, bid_ticks, ask_ticks, bid_sizes, ask_sizes, received, ts):
    """YES uses the latent ticks; NO is the exact mirror with the same sizes."""
    if token == 0:
        bids = tuple((t * LATENT_TICK, float(s)) for t, s in zip(bid_ticks, bid_sizes))
        asks = tuple((t * LATENT_TICK, float(s)) for t, s in zip(ask_ticks, ask_sizes))
    else:
        bids = tuple(
            ((1000 - t) / 1000, float(s)) for t, s in zip(ask_ticks, ask_sizes)
        )
        asks = tuple(
            ((1000 - t) / 1000, float(s)) for t, s in zip(bid_ticks, bid_sizes)
        )
    return ses.BookState(received, ts, bids, asks, True, True)


def draw_sizes(rng, scale, shape):
    sizes = np.round(scale * rng.lognormal(0.0, 0.25, size=shape), 2)
    return np.maximum(sizes, 1.0)


def scenario_shifts(cfg, scenario, spec):
    """Applied after truncation, never consuming draws (common random numbers)."""
    base = post = 0
    if spec.role == "treated":
        if scenario == "effect":
            post = cfg.delta_ticks
        elif scenario == "pretrend":
            base, post = cfg.rho_ticks, 2 * cfg.rho_ticks
    return base, post


def thin_book(token, spec, half_spread, received, ts):
    bids = [spec.center - half_spread - k for k in range(25)][:20]
    asks = [spec.center + half_spread + k for k in range(25)][:20]
    sizes = [4.0] * 20
    state = book_from_ticks(token, bids, asks, sizes, sizes, received, ts)
    return ses.BookState(received, ts, state.bids, state.asks, False, False)


def snapshots(cfg, scenario, wspec, spec, token):
    rng = rng_for(cfg, wspec.w, spec.m, 1)
    j = rng.integers(-1, 2, size=2)
    sizes = draw_sizes(rng, spec.depth_scale, (2, 2, LEVELS))
    lag = rng.uniform(5, 40, size=2)
    ts_back = rng.uniform(0.05, 0.5, size=2)
    base_shift, _ = scenario_shifts(cfg, scenario, spec)
    out = []
    for k, idx in enumerate((IDX_L, IDX_PRIOR)):
        poll = wspec.poll_times[idx]
        if k == 0 and spec.tag == "comp_missing_baseline" and token == 1:
            out.append(None)
            continue
        hs = max(1, spec.half_spread_base + int(j[k]))
        if k == 0:
            hs += base_shift
        received = poll + 20.0 + float(lag[k])
        ts = received - float(ts_back[k])
        if k == 0 and spec.tag == "comp_thin_baseline":
            state = thin_book(token, spec, hs, received, ts)
        else:
            bids, asks = level_ticks(spec.center, hs, spec.spacing)
            state = book_from_ticks(
                token, bids, asks, sizes[k, 0], sizes[k, 1], received, ts
            )
        out.append(ses.Snapshot(float(poll), state, poll + 20.0, received))
    return out[0], out[1]


def slot_draws(cfg, scenario, wspec, spec):
    rng = rng_for(cfg, wspec.w, spec.m, 2)
    slots = ses.SCHEDULED_CHECKPOINTS
    j = rng.integers(-1, 2, size=slots)
    observed = rng.random(slots) < spec.obs_probability
    flag = rng.random(slots)
    offset = rng.uniform(0.2, 2.0, size=slots)
    ts_back = rng.uniform(0.05, 0.5, size=slots)
    sizes = draw_sizes(rng, spec.depth_scale, (slots, 2, LEVELS))
    _, post_shift = scenario_shifts(cfg, scenario, spec)
    hs = np.maximum(1, spec.half_spread_base + spec.shock + j) + post_shift
    drift_rng = rng_for(cfg, wspec.w, spec.m, 5)
    steps = drift_rng.choice([-1, 0, 1], size=slots, p=[0.1, 0.8, 0.1])
    drift = np.clip(np.cumsum(steps), -4, 4)
    return hs, observed, flag, offset, ts_back, sizes, drift


def post_states_for(cfg, scenario, wspec, spec, token):
    hs, observed, flag, offset, ts_back, sizes, drift = slot_draws(
        cfg, scenario, wspec, spec
    )
    states = []
    for k in range(ses.SCHEDULED_CHECKPOINTS):
        if not observed[k]:
            continue
        received = wspec.capture_start + ses.CHECKPOINT_SECONDS * k + float(offset[k])
        if received >= wspec.coverage_end or any(
            s <= received < e for s, e in wspec.gaps
        ):
            continue
        crossed = 0.005 <= flag[k] < 0.007
        bids, asks = level_ticks(
            spec.center + int(drift[k]), int(hs[k]), spec.spacing, bool(crossed)
        )
        state = book_from_ticks(
            token,
            bids,
            asks,
            sizes[k, 0],
            sizes[k, 1],
            received,
            received - float(ts_back[k]),
        )
        if flag[k] < 0.005:
            state = ses.BookState(
                state.received_at,
                state.book_ts,
                () if token == 1 else state.bids,
                state.asks if token == 1 else (),
                True,
                True,
            )
        states.append(state)
    return states


def fills_for(cfg, scenario, wspec, spec, token):
    rng = rng_for(cfg, wspec.w, spec.m, 3 + token)
    hs, *_, drift = slot_draws(cfg, scenario, wspec, spec)
    n = int(rng.poisson(15))
    tau = rng.integers(
        int(wspec.capture_start), int(wspec.capture_start) + 3600, size=n
    )
    is_buy = rng.random(n) < 0.5
    size = np.maximum(np.round(rng.lognormal(np.log(50), 0.8, size=n), 2), 1.0)
    lag = rng.uniform(1, 20, size=n)
    receipt_u = rng.random(n)
    fee_u = rng.uniform(0, 0.002, size=n)
    out = []
    token_id = f"{spec.condition_id}-{'YES' if token == 0 else 'NO'}"
    for i in range(n):
        slot = (int(tau[i]) - int(wspec.capture_start)) // ses.CHECKPOINT_SECONDS
        bids, asks = level_ticks(
            spec.center + int(drift[slot]), int(hs[slot]), spec.spacing
        )
        if token == 0:
            best_bid, best_ask = bids[0] * LATENT_TICK, asks[0] * LATENT_TICK
        else:
            best_bid, best_ask = (1000 - asks[0]) / 1000, (1000 - bids[0]) / 1000
        price = best_ask if is_buy[i] else best_bid
        if receipt_u[i] < 0.70:
            receipt = dict(
                match_status="matched",
                taker_fee_raw=int(round(fee_u[i] * size[i] * RAW_UNIT)),
                maker_fee_total_raw=0,
            )
        elif receipt_u[i] < 0.90:
            receipt = dict(
                match_status="no_receipt", taker_fee_raw=None, maker_fee_total_raw=None
            )
        else:
            receipt = dict(
                match_status="ambiguous", taker_fee_raw=None, maker_fee_total_raw=None
            )
        out.append(
            ses.Fill(
                tau=int(tau[i]),
                received_at=float(tau[i]) + float(lag[i]),
                side="BUY" if is_buy[i] else "SELL",
                price=float(price),
                size=float(size[i]),
                trade_key=f"{token_id}-{i}",
                receipt=receipt,
            )
        )
    return out


def make_tokens(cfg, scenario, wspec, spec):
    tokens = []
    for token, name in enumerate(("YES", "NO")):
        baseline, prior = snapshots(cfg, scenario, wspec, spec, token)
        tokens.append(
            ses.Token(
                f"{spec.condition_id}-{name}",
                name.title(),
                baseline,
                prior,
                lambda t=token: post_states_for(cfg, scenario, wspec, spec, t),
                lambda t=token: fills_for(cfg, scenario, wspec, spec, t),
            )
        )
    return tuple(tokens)


def make_window(cfg, scenario, wspec):
    L = wspec.poll_times[IDX_L]
    polls = tuple(
        (float(t), {s.condition_id: s.series[i] for s in wspec.all_specs})
        for i, t in enumerate(wspec.poll_times)
    )
    markets = []
    for spec in wspec.rostered:
        before, after = spec.series[IDX_L], spec.series[IDX_T0]
        markets.append(
            ses.Market(
                condition_id=spec.condition_id,
                role=spec.role,
                event_family=spec.family,
                gamma=spec.gamma,
                terms_before=before,
                terms_after=after,
                lifecycle_screen="fail"
                if spec.tag == "comp_lifecycle_fail"
                else "pass",
                tokens=make_tokens(cfg, scenario, wspec, spec),
                stratum="fee" if spec.gamma["feesEnabled"] else "no-fee",
                category=spec.gamma["category"],
            )
        )
    return ses.Window(
        window_id=wspec.window_id,
        poll_prior=float(wspec.poll_times[IDX_PRIOR]),
        poll_L=float(L),
        poll_t0=float(wspec.poll_times[IDX_T0]),
        capture_start=float(wspec.capture_start),
        coverage_end=float(wspec.coverage_end),
        gaps=wspec.gaps,
        legacy_generic_roster=wspec.legacy,
        dispatched=wspec.dispatched,
        skip_reason=wspec.skip_reason,
        candidate_families=wspec.candidate_families,
        reward_polls=polls,
        markets=tuple(markets),
    )


def build_windows(cfg, specs, scenario):
    return [make_window(cfg, scenario, wspec) for wspec in specs]


# --------------------------------------------------------------------------
# Injection plan: expected accounting derived from the injection tags
# --------------------------------------------------------------------------

FIRST_REASON = {
    "treated_contam_post": "contaminated_post",
    "comp_contam_post": "contaminated_post",
    "comp_contam_pre": "contaminated_pre",
    "comp_lifecycle_fail": "lifecycle_fail",
}


def expected_plan(specs):
    windows = dict(
        total=len(specs),
        dispatched=sum(s.dispatched for s in specs),
        skipped_at_freeze={},
        legacy=sum(s.legacy for s in specs),
    )
    for s in specs:
        if not s.dispatched:
            windows["skipped_at_freeze"][s.skip_reason] = (
                windows["skipped_at_freeze"].get(s.skip_reason, 0) + 1
            )
    markets = {}
    for role in ("treated", "comparator"):
        rostered = eligible = 0
        first = {}
        for s in specs:
            for spec in s.rostered:
                if spec.role != role:
                    continue
                rostered += 1
                reason = FIRST_REASON.get(spec.tag)
                if reason is None:
                    eligible += 1
                else:
                    first[reason] = first.get(reason, 0) + 1
        markets[role] = dict(
            rostered=rostered,
            eligible=eligible,
            excluded_by_first_reason=dict(sorted(first.items())),
            all_reason_counts=dict(sorted(first.items())),
        )
    baseline, prior = {}, {}
    supported = unsupported = 0
    for s in specs:
        for spec in s.rostered:
            if FIRST_REASON.get(spec.tag) is not None:
                continue
            tokens = 2
            for token in range(tokens):
                status = (
                    "missing"
                    if spec.tag == "comp_missing_baseline" and token == 1
                    else "ok"
                )
                baseline[status] = baseline.get(status, 0) + 1
                prior["ok"] = prior.get("ok", 0) + 1
                if spec.tag == "treated_unsupported" or s.kind == "stopped":
                    unsupported += 1
                else:
                    supported += 1
    cells = {}
    for direction in ses.DIRECTIONS:
        contributing = []
        reasons = {}
        for s in sorted(specs, key=lambda x: x.window_id):
            if not s.dispatched:
                reason = "not_dispatched"
            else:
                treated = [
                    x
                    for x in s.rostered
                    if x.role == "treated"
                    and x.kind == direction
                    and x.tag is None
                    and s.kind != "stopped"
                ]
                comps = [
                    x
                    for x in s.rostered
                    if x.role == "comparator" and x.tag is None and s.kind != "stopped"
                ]
                parts = []
                if not treated:
                    parts.append("no_treated")
                if len(comps) < ses.MIN_COMPARATORS_PER_WINDOW:
                    parts.append("fewer_than_8_comparators")
                reason = ";".join(parts) or None
            if reason is None:
                contributing.append(s.window_id)
            else:
                reasons[reason] = reasons.get(reason, 0) + 1
        cells[f"{direction}|cost_q100|main"] = dict(
            contributing=contributing,
            non_contributing_by_reason=dict(sorted(reasons.items())),
        )
    return dict(
        windows=windows,
        markets=markets,
        tokens=dict(
            baseline_status=dict(sorted(baseline.items())),
            prior_status=dict(sorted(prior.items())),
            post=dict(supported=supported, unsupported=unsupported),
        ),
        cells=cells,
    )


def observed_signature(accounting):
    return dict(
        windows=accounting["windows"],
        markets={
            role: {k: v for k, v in accounting["markets"][role].items()}
            for role in accounting["markets"]
        },
        tokens=dict(
            baseline_status=accounting["tokens"]["baseline_status"],
            prior_status=accounting["tokens"]["prior_status"],
            post={
                key: sum(
                    group["post"][key]
                    for group in accounting["tokens"]["groups"].values()
                    if "post" in group
                )
                for key in ("supported", "unsupported")
            },
        ),
        cells={
            key: accounting["cells"][key]
            for key in ("cut|cost_q100|main", "increase|cost_q100|main")
        },
    )


def diff_dicts(expected, observed, prefix=""):
    out = []
    if isinstance(expected, dict) and isinstance(observed, dict):
        for key in sorted(set(expected) | set(observed)):
            out.extend(
                diff_dicts(expected.get(key), observed.get(key), f"{prefix}/{key}")
            )
    elif expected != observed:
        out.append(dict(path=prefix, expected=expected, observed=observed))
    return out


# --------------------------------------------------------------------------
# Recovery checks
# --------------------------------------------------------------------------


def recovery_check(expected, observed):
    if observed is None:
        return dict(
            expected=expected,
            observed=None,
            abs_error=None,
            tolerance=1e-9,
            **{"pass": False},
        )
    error = abs(observed - expected)
    return dict(
        expected=expected,
        observed=observed,
        abs_error=error,
        tolerance=1e-9,
        **{"pass": bool(error <= 1e-9)},
    )


def estimate(study, direction, outcome, spec):
    return study["estimates"][direction][outcome][spec].get("estimate")


def difference(a, b):
    return None if a is None or b is None else a - b


def recovery_checks(studies, plan_diff, cfg):
    null, effect, pretrend = studies["null"], studies["effect"], studies["pretrend"]
    delta = cfg.delta_ticks * LATENT_TICK
    rho = cfg.rho_ticks * LATENT_TICK
    checks = {
        "effect_minus_null_cut_main_cost_q100": recovery_check(
            delta,
            difference(
                estimate(effect, "cut", "cost_q100", "main"),
                estimate(null, "cut", "cost_q100", "main"),
            ),
        ),
        "effect_minus_null_cut_main_spread": recovery_check(
            2 * delta,
            difference(
                estimate(effect, "cut", "spread", "main"),
                estimate(null, "cut", "spread", "main"),
            ),
        ),
        "effect_minus_null_cut_main_fillable_q100": recovery_check(
            0.0,
            difference(
                estimate(effect, "cut", "fillable_q100", "main"),
                estimate(null, "cut", "fillable_q100", "main"),
            ),
        ),
        "effect_minus_null_increase_main_cost_q100": recovery_check(
            delta,
            difference(
                estimate(effect, "increase", "cost_q100", "main"),
                estimate(null, "increase", "cost_q100", "main"),
            ),
        ),
        "pretrend_minus_null_cut_placebo_cost_q100": recovery_check(
            rho,
            difference(
                estimate(pretrend, "cut", "cost_q100", "placebo"),
                estimate(null, "cut", "cost_q100", "placebo"),
            ),
        ),
        "pretrend_minus_null_cut_main_cost_q100": recovery_check(
            rho,
            difference(
                estimate(pretrend, "cut", "cost_q100", "main"),
                estimate(null, "cut", "cost_q100", "main"),
            ),
        ),
    }
    checks["accounting_equals_injection_plan"] = {
        "pass": not plan_diff,
        "diff": plan_diff,
    }
    informational = {}
    for scenario, study in studies.items():
        informational[scenario] = {
            spec: {
                "estimate": study["estimates"]["cut"]["cost_q100"][spec].get(
                    "estimate"
                ),
                "ci95": study["estimates"]["cut"]["cost_q100"][spec].get("ci95"),
            }
            for spec in ("main", "placebo")
        }
    checks["informational_cut_cost_q100"] = informational
    return checks


# --------------------------------------------------------------------------
# Tier 2 Monte Carlo
# --------------------------------------------------------------------------


def mc_replicate(seed, scenario_index, r, delta, replicates):
    rng = np.random.default_rng([seed, scenario_index, r])
    K, T, C = MC_WINDOWS, sum(MC_TREATED_FAMILIES), MC_COMPARATORS
    g_t = rng.normal(0, 1.5, size=K)
    g_c = rng.normal(0, 1.5, size=K)
    f = rng.normal(0, 2.0, size=(K, len(MC_TREATED_FAMILIES)))
    e_t = rng.normal(0, 3.0, size=(K, T))
    e_c = rng.normal(0, np.sqrt(3.0**2 + 2.0**2), size=(K, C))
    family_of = np.repeat(np.arange(len(MC_TREATED_FAMILIES)), MC_TREATED_FAMILIES)
    treated = 0.001 * (g_t[:, None] + f[:, family_of] + e_t) + delta
    comparators = 0.001 * (g_c[:, None] + e_c)
    boot_seed = int(rng.integers(0, 2**32))
    cells = [
        ses.WindowCell(
            f"MC{k:02d}",
            tuple(
                (float(v), f"MC{k:02d}-F{int(family_of[i])}")
                for i, v in enumerate(treated[k])
            ),
            tuple(float(v) for v in comparators[k]),
            utc_day=datetime.fromtimestamp(BASE_EPOCH + k * DAY, tz=UTC).date(),
        )
        for k in range(K)
    ]
    result = ses.evaluate_cell(cells, replicates=replicates, seed=boot_seed)
    return result["estimate"], result["ci95"]


def monte_carlo(seed, reps, replicates=ses.BOOTSTRAP_REPLICATES):
    out = {}
    for index, delta in enumerate(MC_DELTAS):
        estimates, lows, highs = [], [], []
        for r in range(reps):
            est, ci = mc_replicate(seed, index, r, delta, replicates)
            estimates.append(est)
            lows.append(ci[0])
            highs.append(ci[1])
        est = np.array(estimates)
        lo, hi = np.array(lows), np.array(highs)
        sd = float(est.std(ddof=1)) if reps > 1 else float("nan")
        mcse = sd / math.sqrt(reps)
        bias = float(est.mean() - delta)
        rejection = float(np.mean((lo > 0) | (hi < 0)))
        coverage = float(np.mean((lo <= delta) & (delta <= hi)))
        block = dict(
            delta=delta,
            replications=reps,
            bootstrap_replicates=replicates,
            mean_estimate=float(est.mean()),
            bias=bias,
            sd=sd,
            mc_se=mcse,
            bias_in_mc_se=bias / mcse if mcse else None,
            rejection_rate=rejection,
            coverage=coverage,
            mean_ci_width=float(np.mean(hi - lo)),
        )
        bias_ok = abs(bias) <= 3 * mcse
        if delta == 0.0:
            block["acceptance"] = dict(
                rule="|bias| <= 3*MCSE and 0.02 <= rejection <= 0.10",
                bias_pass=bool(bias_ok),
                band_pass=bool(0.02 <= rejection <= 0.10),
            )
        else:
            block["acceptance"] = dict(
                rule="|bias| <= 3*MCSE and 0.90 <= coverage <= 0.98",
                bias_pass=bool(bias_ok),
                band_pass=bool(0.90 <= coverage <= 0.98),
            )
        block["acceptance"]["pass"] = (
            block["acceptance"]["bias_pass"] and block["acceptance"]["band_pass"]
        )
        out[f"delta_{delta:g}"] = block
    return out


# --------------------------------------------------------------------------
# Output files
# --------------------------------------------------------------------------


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow(["" if v is None else v for v in row])


def csv_float(value):
    return None if value is None else repr(round(float(value), 12))


def event_time_rows(scenarios):
    rows = []
    labels = {
        -1: "L-1 (second-last pre poll)",
        0: "L (last pre poll, baseline)",
        1: "post [0,60) min",
    }
    for scenario in SCENARIOS:
        estimates = scenarios[scenario]["estimates"]
        for direction in ses.DIRECTIONS:
            for outcome in ("cost_q100", "spread"):
                placebo = estimates[direction][outcome]["placebo"]
                main = estimates[direction][outcome]["main"]
                neg = None if placebo.get("estimate") is None else -placebo["estimate"]
                ci = placebo.get("ci95")
                day_ci = placebo.get("day_ci95")
                rows.append(
                    (
                        SYNTHETIC_COLUMN,
                        scenario,
                        direction,
                        outcome,
                        -1,
                        labels[-1],
                        csv_float(neg),
                        csv_float(None if ci is None else -ci[1]),
                        csv_float(None if ci is None else -ci[0]),
                        placebo["clusters"],
                        placebo["status"],
                        csv_float(None if day_ci is None else -day_ci[1]),
                        csv_float(None if day_ci is None else -day_ci[0]),
                    )
                )
                rows.append(
                    (
                        SYNTHETIC_COLUMN,
                        scenario,
                        direction,
                        outcome,
                        0,
                        labels[0],
                        "0.0",
                        None,
                        None,
                        main["clusters"],
                        "zero_by_construction",
                        None,
                        None,
                    )
                )
                ci = main.get("ci95")
                day_ci = main.get("day_ci95")
                rows.append(
                    (
                        SYNTHETIC_COLUMN,
                        scenario,
                        direction,
                        outcome,
                        1,
                        labels[1],
                        csv_float(main.get("estimate")),
                        csv_float(None if ci is None else ci[0]),
                        csv_float(None if ci is None else ci[1]),
                        main["clusters"],
                        main["status"],
                        csv_float(None if day_ci is None else day_ci[0]),
                        csv_float(None if day_ci is None else day_ci[1]),
                    )
                )
    return sorted(rows, key=lambda r: (r[1], r[2], r[3], r[4]))


def window_contrast_rows(studies):
    rows = []
    for scenario in SCENARIOS:
        for direction in ses.DIRECTIONS:
            for outcome in ses.OUTCOMES:
                for spec in ses.SPECS:
                    result = studies[scenario]["estimates"][direction][outcome][spec]
                    for row in result["window_contrasts"]:
                        rows.append(
                            (
                                SYNTHETIC_COLUMN,
                                scenario,
                                direction,
                                outcome,
                                spec,
                                row["window_id"],
                                row.get("n_treated"),
                                row.get("n_comparators"),
                                csv_float(row.get("treated_mean")),
                                csv_float(row.get("comparator_mean")),
                                csv_float(row.get("contrast")),
                            )
                        )
    return rows


README = f"""# {ses.SYNTHETIC_LABEL}

Everything in this directory is generated from a synthetic data-generating
process by `scripts/run_stacked_event_study.py --synthetic`. It is a blind dry
run of the stacked reward-change event-study pipeline. No real or private data
were read, and none of these numbers is a result about Polymarket.

* Controlling protocol: `{ses.CARD_PATH}` (the card controls; the code only
  operationalizes it). Gate 0 and Gate 2 remain open.
* `summary.json` is deterministic for a fixed seed; `run_manifest.json` is the
  only file with timestamps and git state.
* `event_time.csv`, `window_contrasts.csv`, `tables/` and `figures/` are derived
  from `summary.json` and the CSVs and carry the same synthetic watermark.
* Regenerate: `python scripts/run_stacked_event_study.py --synthetic
  --overwrite-synthetic`, then `python scripts/render_event_study_tables.py`.
"""


def git_state():
    def run(*args):
        try:
            return subprocess.run(
                ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
            ).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    commit = run("rev-parse", "HEAD")
    status = run("status", "--porcelain")
    return commit, (None if status is None else bool(status))


def build_summary(cfg, studies, checks, mc, plan):
    first = studies["null"]
    return dict(
        synthetic=True,
        label=ses.SYNTHETIC_LABEL,
        pipeline_version=ses.PIPELINE_VERSION,
        registered_parameters=first["registered_parameters"],
        identification_card=first["identification_card"],
        synthetic_config=asdict(cfg),
        scenarios={
            name: ses.strip_window_contrasts(
                {k: v for k, v in study.items() if k != "registered_parameters"}
            )
            for name, study in studies.items()
        },
        injection_plan=plan,
        recovery_checks=checks,
        monte_carlo=mc,
    )


RUN_FILES = (
    "summary.json",
    "event_time.csv",
    "window_contrasts.csv",
    "README.md",
    "run_manifest.json",
)


def is_synthetic_run(summary_path):
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(summary, dict) and summary.get("synthetic") is True


def run_synthetic(args, cfg=None):
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out = out.resolve()
    if out == MANUSCRIPT or MANUSCRIPT in out.parents:
        raise SystemExit("refusing to write synthetic output under paper/manuscript")
    summary_path = out / "summary.json"
    existing = [out / name for name in RUN_FILES if (out / name).exists()]
    if existing:
        if not args.overwrite_synthetic:
            raise SystemExit(
                f"{existing[0]} exists; pass --overwrite-synthetic to replace it"
            )
        if not is_synthetic_run(summary_path):
            raise SystemExit(
                f"refusing to overwrite {existing[0]}: {out} is not a synthetic run"
            )
    cfg = cfg or SyntheticConfig(seed=args.seed, mc_reps=args.mc_reps)
    summary, studies = execute_synthetic(cfg)
    write_text(summary_path, ses.dumps(summary))
    write_csv(
        out / "event_time.csv",
        [
            "label",
            "scenario",
            "direction",
            "outcome",
            "position",
            "position_label",
            "estimate",
            "ci_lo",
            "ci_hi",
            "clusters",
            "status",
            "day_ci_lo",
            "day_ci_hi",
        ],
        event_time_rows(summary["scenarios"]),
    )
    write_csv(
        out / "window_contrasts.csv",
        [
            "label",
            "scenario",
            "direction",
            "outcome",
            "spec",
            "window_id",
            "n_treated",
            "n_comparators",
            "treated_mean",
            "comparator_mean",
            "contrast",
        ],
        window_contrast_rows(studies),
    )
    write_text(out / "README.md", README)
    write_manifest(out, cfg, summary)
    return summary


def write_manifest(out, cfg, summary):
    commit, dirty = git_state()
    card_hash = summary["identification_card"]["sha256"]
    config = dict(
        synthetic_config=asdict(cfg),
        registered_parameters=summary["registered_parameters"],
        scenarios=list(SCENARIOS),
    )
    config_hash = hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    env_lock = hashlib.sha256(
        (ROOT / "requirements-analysis.txt").read_bytes()
    ).hexdigest()
    created = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = dict(
        run_id=f"synthetic-{created.replace(':', '')}-{config_hash[:8]}",
        created_at_utc=created,
        git_commit=commit,
        git_dirty=dirty,
        research_plan_version=f"{ses.CARD_PATH}@sha256:{card_hash}",
        mode="synthetic-blind-dry-run",
        label=ses.SYNTHETIC_LABEL,
        question="Does the pipeline recover known synthetic effects and nulls?",
        estimand=(
            "Unweighted mean over event windows of treated-minus-comparator mean "
            "changes from the last pre-change watcher snapshot to the 60-minute "
            "post-detection capture (synthetic data)"
        ),
        treatment_definition="synthetic; no policy ledger",
        outcomes=list(ses.OUTCOMES),
        sample="synthetic windows from scripts/run_stacked_event_study.py",
        input_manifests=[],
        config_hash=config_hash,
        environment_lock_hash=env_lock,
        random_seed=dict(
            synthetic=cfg.seed,
            bootstrap=ses.BOOTSTRAP_SEED,
            day_bootstrap=ses.DAY_BOOTSTRAP_SEED,
            sign_flip=ses.SIGN_FLIP_SEED,
            monte_carlo=cfg.seed,
        ),
        estimator="unweighted mean of window contrasts (pmliq.stacked_event_study)",
        inference=(
            f"Co-primary 95% percentile bootstraps over windows and UTC days, "
            f"{ses.BOOTSTRAP_REPLICATES} replicates each, seeds {ses.BOOTSTRAP_SEED} "
            f"and {ses.DAY_BOOTSTRAP_SEED}, respectively. Secondary day sign-flip "
            f"check: exact through {ses.SIGN_FLIP_EXACT_MAX_DAYS} days, else "
            f"{ses.SIGN_FLIP_DRAWS} draws, seed {ses.SIGN_FLIP_SEED}."
        ),
        outputs=[
            "summary.json",
            "event_time.csv",
            "window_contrasts.csv",
            "README.md",
            "run_manifest.json",
        ],
        known_limitations=[
            "Synthetic data only; no real outcome was read.",
            "Tier 2 Monte Carlo acceptance bands are fixed and reported, not tuned.",
            "The raw-capture panel builder is not implemented.",
        ],
    )
    write_text(
        out / "run_manifest.json", json.dumps(manifest, sort_keys=True, indent=1) + "\n"
    )


def execute_synthetic(cfg):
    specs = build_window_specs(cfg)
    plan = expected_plan(specs)
    studies = {}
    for scenario in SCENARIOS:
        windows = build_windows(cfg, specs, scenario)
        studies[scenario] = ses.run_study(windows, synthetic=True)
    plan_diff = diff_dicts(
        plan,
        observed_signature(studies["null"]["accounting"]),
    )
    for scenario in ("effect", "pretrend"):
        extra = diff_dicts(
            observed_signature(studies["null"]["accounting"]),
            observed_signature(studies[scenario]["accounting"]),
            f"/{scenario}_vs_null",
        )
        plan_diff.extend(extra)
    checks = recovery_checks(studies, plan_diff, cfg)
    mc = monte_carlo(cfg.seed, cfg.mc_reps)
    return build_summary(cfg, studies, checks, mc, plan), studies


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--synthetic", action="store_true")
    source.add_argument("--capture-dir", nargs="+")
    parser.add_argument("--unblind-approved", action="store_true")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--mc-reps", type=int, default=1000)
    parser.add_argument("--overwrite-synthetic", action="store_true")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.capture_dir:
        try:
            ses.require_unblind_approval(args.capture_dir, args.unblind_approved)
        except ses.BlindingError as error:
            parser.error(str(error))
        return ses.load_real_panel(args.capture_dir, unblind_approved=True)
    run_synthetic(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
