"""Blind stacked reward-change event-study pipeline.

The identification card
``research/identification_cards/2026-11-27-stacked-reward-change-event-study.md``
controls every rule here; this module only operationalizes it and comments cite
card sections. Gate 0 and Gate 2 remain open and no outcome read is authorized:
the only data entry point is a synthetic panel built by
``scripts/run_stacked_event_study.py --synthetic``. The real-data entry point
raises before any filesystem access.

Panel contract (numpy and stdlib only; pandas is never used):

* ``BookState``: one REST book state, levels best-first. ``*_complete=False``
  marks a verified best-first prefix of a longer side (watcher top-20 trim).
* ``Fill``: one public trade; ``tau`` is exchange time (whole epoch seconds),
  ``received_at`` the receipt clock. ``receipt`` is None when receipt columns
  are absent, else the ``polygon_fills.match_public_trade`` fields
  ``match_status``, ``taker_fee_raw`` and ``maker_fee_total_raw``.
* ``Snapshot``: the watcher book at one reward poll plus the two timing fields
  needed to report baseline contamination.
* ``Token``: baseline (poll L) and prior (poll L-1) snapshots plus streaming
  callables ``post_states`` and ``fills`` that the outcome stage invokes at most
  once each; their results are never retained after the token is processed.
* ``Market``: one frozen roster row with reward terms at L and t0 and the
  lifecycle screen (None means the Gate 0 screen is incomplete).
* ``Window``: one dispatched (or skipped) poll bracket, i.e. one cluster.

Non-outcome screens (``screen_market``, ``contamination_screen``,
``validate_roster``) never touch ``post_states`` or ``fills``.
"""

import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

from .event_roster import (
    COMPARATOR_LIMIT,
    COMPARATOR_RATE_DOLLARS,
    MAX_TREATED_PER_FAMILY,
    RATE_EVENT_DOLLARS,
    RATE_EVENT_RELATIVE,
    TREATED_LIMIT,
    VOLUME_FLOOR,
    binary_meta,
    rate_event,
    stable_reward_market,
)
from .pmdata_book import SCALE, to_tick
from .polygon_fills import UNIT
from .reward_watch import MATERIAL_RATE_DOLLARS, material

ROOT = Path(__file__).resolve().parents[1]
# Controlling protocol; the card, not this module, defines every registered rule.
CARD_PATH = (
    "research/identification_cards/2026-11-27-stacked-reward-change-event-study.md"
)
PIPELINE_VERSION = "stacked-event-study-v3"
# Pre-unblinding readings of rules the card leaves open (placebo threshold and
# sample, per-direction resilience minimum); recorded before any outcome read.
DECISIONS_PATH = "research/decisions/2026-12-11-stacked-pre-unblinding-decisions.md"
SYNTHETIC_LABEL = "SYNTHETIC / BLIND DRY RUN \u2014 NOT REAL RESULTS"

# Card "Event definition": 24-hour material-change exclusion before L and after t0.
CONTAMINATION_SECONDS = 24 * 3600
# Card "Window and measurement": 60-minute continuous capture window.
WINDOW_SECONDS = 3600
# Card "Window and measurement": scheduled 15-second REST checkpoints.
CHECKPOINT_SECONDS = 15
SCHEDULED_CHECKPOINTS = WINDOW_SECONDS // CHECKPOINT_SECONDS
# Card "Window and measurement": at least 75% of scheduled checkpoints supported.
BOOK_SUPPORT_SHARE = 0.75
# Card "Window and measurement": registered reference size Q = 100 shares.
REFERENCE_SHARES = 100.0
# Card "Falsification": interior-price sensitivity [0.05, 0.95].
INTERIOR_MID = (0.05, 0.95)
# Card "Comparator definition" / "Minimum sample": at least 8 comparators per window.
MIN_COMPARATORS_PER_WINDOW = 8
# Card "Minimum sample and clusters" items 1-3.
MIN_CLUSTERS = 24
MIN_TREATED_EVENTS = 60
MIN_FAMILIES = 12
# Decision 2026-12-02 (stacked-target-40-windows): reported only, never an activation rule.
DECISION_TARGET_CLUSTERS = 40
# Card "Aggregation, inference": 10,000 percentile bootstrap replicates; the seed
# value is locked here before unblinding and recorded in every manifest.
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20261127
DAY_BOOTSTRAP_SEED = 20261211
SIGN_FLIP_SEED = 20261212
SIGN_FLIP_EXACT_MAX_DAYS = 20
SIGN_FLIP_DRAWS = 100_000
CI_PERCENTILES = (2.5, 97.5)
# Card "Window and measurement" and definitions.tex fill measures: prevailing
# state tolerance, horizons (120 s primary, 2026-11-21 measurement decision).
PREVAILING_TOLERANCE_SECONDS = 30.0
HORIZONS_SECONDS = (120, 900)
HORIZON_TOLERANCE_SECONDS = 30.0
NEAR_BOUNDARY_MID = (0.05, 0.95)
# Card "Resilience decision": 120 s recovery, 20 episodes, 8 clusters.
RESILIENCE_RECOVERY_SECONDS = 120
RESILIENCE_MIN_EPISODES = 20
RESILIENCE_MIN_CLUSTERS = 8
PLACEBO_RULE = (
    "pass only if both co-primary main 95% CIs exclude zero and |placebo estimate| "
    "is below both half the main day-clustered CI half-width and half of "
    "|main estimate| (same direction and outcome); uninformative if the main "
    "estimate is zero or either CI includes zero"
)

DIRECTIONS = ("cut", "increase")
OUTCOMES = ("cost_q100", "spread", "fillable_q100", "band_depth")
SPECS = ("main", "placebo", "interior", "excluding_legacy")

INSUFFICIENT_DISPLAYED = "insufficient_displayed_depth"
INSUFFICIENT_RETAINED = "insufficient_retained_depth"
FILLABLE = "fillable"
SIZE_EPSILON = 1e-9
SUPPRESSED = "suppressed_primary_below_registered_minimum"


class BlindingError(RuntimeError):
    """Raised when an outcome read is attempted before an approved unblinding."""


class RosterRuleViolation(ValueError):
    """Raised when a frozen roster breaks the card's roster caps."""


@dataclass(frozen=True)
class BookState:
    received_at: float
    book_ts: float | None
    bids: tuple[tuple[float, float], ...]
    asks: tuple[tuple[float, float], ...]
    bids_complete: bool
    asks_complete: bool


@dataclass(frozen=True)
class Fill:
    tau: int
    received_at: float
    side: str
    price: float
    size: float
    trade_key: str
    receipt: dict | None = None


@dataclass(frozen=True)
class Snapshot:
    poll_at: float
    state: BookState | None
    rewards_fetch_finished_epoch: float | None
    book_received_epoch: float | None


@dataclass(frozen=True)
class Token:
    token_id: str
    outcome: str
    baseline: Snapshot | None
    prior: Snapshot | None
    post_states: Callable[[], Sequence[BookState]]
    fills: Callable[[], Sequence[Fill]]


@dataclass(frozen=True)
class Market:
    condition_id: str
    role: str
    event_family: str
    gamma: dict
    terms_before: dict | None
    terms_after: dict | None
    lifecycle_screen: str | None
    tokens: tuple[Token, Token]
    stratum: str
    category: str | None


@dataclass(frozen=True)
class Window:
    window_id: str
    poll_prior: float | None
    poll_L: float
    poll_t0: float
    capture_start: float
    coverage_end: float
    gaps: tuple[tuple[float, float], ...]
    legacy_generic_roster: bool
    dispatched: bool
    skip_reason: str | None
    candidate_families: frozenset[str]
    reward_polls: tuple[tuple[float, dict], ...]
    markets: tuple[Market, ...]


@dataclass(frozen=True)
class WindowCell:
    """Market-level changes of one window for one (direction, outcome, spec)."""

    window_id: str
    treated: tuple[tuple[float | None, str], ...]
    comparators: tuple[float | None, ...]
    lifecycle_complete: bool = True
    forced_reason: str | None = None
    utc_day: date = field(kw_only=True)


def registered_parameters() -> dict:
    return dict(
        pipeline_version=PIPELINE_VERSION,
        treated_limit=TREATED_LIMIT,
        comparator_limit=COMPARATOR_LIMIT,
        max_treated_per_family=MAX_TREATED_PER_FAMILY,
        volume_floor=VOLUME_FLOOR,
        comparator_rate_dollars=COMPARATOR_RATE_DOLLARS,
        rate_event_dollars=RATE_EVENT_DOLLARS,
        rate_event_relative=RATE_EVENT_RELATIVE,
        material_rate_dollars=MATERIAL_RATE_DOLLARS,
        contamination_seconds=CONTAMINATION_SECONDS,
        window_seconds=WINDOW_SECONDS,
        checkpoint_seconds=CHECKPOINT_SECONDS,
        scheduled_checkpoints=SCHEDULED_CHECKPOINTS,
        book_support_share=BOOK_SUPPORT_SHARE,
        reference_shares=REFERENCE_SHARES,
        interior_mid=list(INTERIOR_MID),
        min_comparators_per_window=MIN_COMPARATORS_PER_WINDOW,
        min_clusters=MIN_CLUSTERS,
        min_treated_events=MIN_TREATED_EVENTS,
        min_families=MIN_FAMILIES,
        decision_target_clusters=DECISION_TARGET_CLUSTERS,
        bootstrap_replicates=BOOTSTRAP_REPLICATES,
        bootstrap_seed=BOOTSTRAP_SEED,
        day_bootstrap_replicates=BOOTSTRAP_REPLICATES,
        day_bootstrap_seed=DAY_BOOTSTRAP_SEED,
        sign_flip_seed=SIGN_FLIP_SEED,
        sign_flip_exact_max_days=SIGN_FLIP_EXACT_MAX_DAYS,
        sign_flip_draws=SIGN_FLIP_DRAWS,
        ci_percentiles=list(CI_PERCENTILES),
        prevailing_tolerance_seconds=PREVAILING_TOLERANCE_SECONDS,
        horizons_seconds=list(HORIZONS_SECONDS),
        horizon_tolerance_seconds=HORIZON_TOLERANCE_SECONDS,
        near_boundary_mid=list(NEAR_BOUNDARY_MID),
        resilience_recovery_seconds=RESILIENCE_RECOVERY_SECONDS,
        resilience_min_episodes=RESILIENCE_MIN_EPISODES,
        resilience_min_clusters=RESILIENCE_MIN_CLUSTERS,
        directions=list(DIRECTIONS),
        outcomes=list(OUTCOMES),
        specs=list(SPECS),
        fee_raw_unit=int(UNIT),
        price_scale=SCALE,
    )


# --------------------------------------------------------------------------
# Blinding guard
# --------------------------------------------------------------------------


def require_unblind_approval(paths, unblind_approved: bool) -> None:
    """Refuse any real-data path unless unblinding is approved.

    Deliberately touches no filesystem state before raising, so a missing or
    private path cannot leak through an exists/stat error.
    """
    if paths and not unblind_approved:
        raise BlindingError(
            "Real capture paths were supplied without --unblind-approved. "
            f"The identification card {CARD_PATH} does not close Gate 0 or "
            "Gate 2: both are open and no event-study outcome read is authorized."
        )


def load_real_panel(paths, *, unblind_approved=False):
    require_unblind_approval(paths, unblind_approved)
    raise NotImplementedError(
        "raw capture/watcher -> stacked panel builder is not implemented; it must "
        "be written and independently reviewed against the private capture "
        "formats before unblinding"
    )


# --------------------------------------------------------------------------
# Book-state measures
# --------------------------------------------------------------------------


def _side_ticks(levels, name: str, descending: bool):
    out = []
    previous = None
    for price, size in levels:
        if not (math.isfinite(price) and 0 < price < 1):
            raise ValueError(f"{name} price {price!r} outside (0, 1)")
        if not (math.isfinite(size) and size > 0):
            raise ValueError(f"{name} size {size!r} is not positive and finite")
        tick = to_tick(price)
        if previous is not None and (
            tick >= previous if descending else tick <= previous
        ):
            raise ValueError(f"{name} levels are duplicated or not best-first")
        previous = tick
        out.append((tick, float(size)))
    return out


def _book_ticks(state: BookState):
    bids = _side_ticks(state.bids, "bid", descending=True)
    asks = _side_ticks(state.asks, "ask", descending=False)
    if not bids and not asks:
        status = "empty"
    elif not bids or not asks:
        status = "one_sided"
    elif bids[0][0] > asks[0][0]:
        status = "crossed"
    elif bids[0][0] == asks[0][0]:
        status = "locked"
    else:
        status = "valid"
    return status, bids, asks


def _walk(levels, q: float, complete: bool):
    remaining = q
    total = 0.0
    for tick, size in levels:
        take = min(size, remaining)
        total += tick * take
        remaining -= take
        if remaining <= SIZE_EPSILON:
            return total / q, FILLABLE
    return None, INSUFFICIENT_DISPLAYED if complete else INSUFFICIENT_RETAINED


def state_measures(state: BookState, q: float = REFERENCE_SHARES, band=None) -> dict:
    """Spread, Q-share walk costs and band depth of one validated book state.

    Corrupt levels raise ValueError; they are never repaired. Costs are None
    (never zero) when the walk runs out of levels (card: no imputation).
    """
    status, bids, asks = _book_ticks(state)
    out = dict(
        status=status,
        mid=None,
        spread=None,
        c_buy=None,
        c_sell=None,
        status_buy=None,
        status_sell=None,
        depth_bid=None,
        depth_ask=None,
        band_measurable_bid=False,
        band_measurable_ask=False,
    )
    if status != "valid":
        return out
    best_bid, best_ask = bids[0][0], asks[0][0]
    mid2 = best_bid + best_ask
    out["mid"] = mid2 / 2 / SCALE
    out["spread"] = (best_ask - best_bid) / SCALE
    avg_buy, out["status_buy"] = _walk(asks, q, state.asks_complete)
    avg_sell, out["status_sell"] = _walk(bids, q, state.bids_complete)
    if avg_buy is not None:
        out["c_buy"] = (avg_buy - mid2 / 2) / SCALE
    if avg_sell is not None:
        out["c_sell"] = (mid2 / 2 - avg_sell) / SCALE
    if band is not None:
        # Compare exactly in doubled ticks: 2t >= mid2 - 2*delta for bids.
        delta2 = 2 * to_tick(band)
        out["depth_bid"] = sum(s for t, s in bids if 2 * t >= mid2 - delta2)
        out["depth_ask"] = sum(s for t, s in asks if 2 * t <= mid2 + delta2)
        out["band_measurable_bid"] = state.bids_complete or (
            2 * bids[-1][0] <= mid2 - delta2
        )
        out["band_measurable_ask"] = state.asks_complete or (
            2 * asks[-1][0] >= mid2 + delta2
        )
        if not out["band_measurable_bid"]:
            out["depth_bid"] = None
        if not out["band_measurable_ask"]:
            out["depth_ask"] = None
    return out


def _mean(values):
    values = [v for v in values if v is not None]
    return float(sum(values) / len(values)) if values else None


def _book_outcomes(measures: Sequence[dict]) -> dict:
    """Token-level book outcomes over the chosen valid states (card: market
    values average token quantities; sides are averaged, never summed)."""
    n = len(measures)
    buy = [m["c_buy"] for m in measures if m["c_buy"] is not None]
    sell = [m["c_sell"] for m in measures if m["c_sell"] is not None]
    mean_buy = float(sum(buy) / len(buy)) if buy else None
    mean_sell = float(sum(sell) / len(sell)) if sell else None
    cost = (
        (mean_buy + mean_sell) / 2
        if mean_buy is not None and mean_sell is not None
        else None
    )
    share = []
    exhausted = {}
    status_counts = {}
    for side in ("buy", "sell"):
        statuses = [m[f"status_{side}"] for m in measures]
        status_counts[side] = dict(sorted(Counter(statuses).items()))
        exhausted[side] = (
            sum(s == INSUFFICIENT_RETAINED for s in statuses) / n if n else None
        )
        kept = [s for s in statuses if s != INSUFFICIENT_RETAINED]
        share.append(sum(s == FILLABLE for s in kept) / len(kept) if kept else None)
    fillable = float(sum(share) / 2) if None not in share else None
    depth_sides = []
    for key in ("depth_bid", "depth_ask"):
        depth_sides.append(_mean([m[key] for m in measures]))
    depth = float(sum(depth_sides) / 2) if None not in depth_sides else None
    return dict(
        cost_q100=cost,
        spread=_mean([m["spread"] for m in measures]),
        fillable_q100=fillable,
        band_depth=depth,
        cost_support_buy=len(buy) / n if n else None,
        cost_support_sell=len(sell) / n if n else None,
        retained_exhaustion_buy=exhausted["buy"],
        retained_exhaustion_sell=exhausted["sell"],
        status_counts=status_counts,
    )


def baseline_token(snapshot, expected_poll, q=REFERENCE_SHARES, band=None) -> dict:
    """Baseline (or prior) watcher state of one token.

    Card "Window and measurement": same poll as L, no fallback to an earlier
    poll; unknown timing fails the completeness screen rather than passing as
    uncontaminated.
    """
    out = dict(status="missing", contamination_seconds=None, outcomes=None, mid=None)
    if snapshot is None or snapshot.state is None or expected_poll is None:
        return out
    if snapshot.poll_at != expected_poll:
        out["status"] = "wrong_poll"
        return out
    fetched = snapshot.rewards_fetch_finished_epoch
    received = snapshot.book_received_epoch
    if fetched is None or received is None:
        out["status"] = "timing_unknown"
        return out
    out["contamination_seconds"] = received - fetched
    if received < fetched:
        out["status"] = "timing_inconsistent"
        return out
    measures = state_measures(snapshot.state, q, band)
    if measures["status"] != "valid":
        out["status"] = "invalid_state"
        return out
    out["status"] = "ok"
    out["mid"] = measures["mid"]
    out["measures"] = measures
    out["outcomes"] = _book_outcomes([measures])
    out["status_buy"] = measures["status_buy"]
    out["status_sell"] = measures["status_sell"]
    return out


# --------------------------------------------------------------------------
# Post-window measures
# --------------------------------------------------------------------------


def _in_gap(t: float, gaps) -> bool:
    return any(start <= t < end for start, end in gaps)


def _gap_intersects(a: float, b: float, gaps) -> bool:
    return any(start <= b and end > a for start, end in gaps)


def _means(values, weights):
    if not values:
        return None, None
    equal = float(sum(values) / len(values))
    total = sum(weights)
    weighted = float(sum(v * w for v, w in zip(values, weights)) / total)
    return equal, weighted


def _prevailing(times, entries, tau, gaps, two_clock=True):
    """Prevailing state of a fill (definitions.tex, prevailing state and clocks).

    Eligible states are valid, received no later than the trade and, under the
    two-clock rule, carry an exchange timestamp strictly before the trade
    second. The prevailing state is the latest eligible one by receipt time; it
    must be at most 30 s old and span no coverage gap, else the fill has none.
    ``two_clock=False`` ignores book_ts (receipt-clock-only comparison).
    """
    idx = bisect_right(times, tau) - 1
    trade_second = math.floor(tau)
    while idx >= 0:
        entry = entries[idx]
        if tau - entry[0] > PREVAILING_TOLERANCE_SECONDS:
            return None
        if not two_clock or (entry[1] is not None and entry[1] < trade_second):
            if _gap_intersects(entry[0], tau, gaps):
                return None
            return entry
        idx -= 1
    return None


def _fill_in_window(fill: Fill, window: Window) -> bool:
    """definitions.tex:163-165: a fill enters by tau only if both tau and
    its receipt precede the window cutoff."""
    return (
        window.capture_start <= fill.tau < window.coverage_end
        and fill.received_at is not None
        and fill.received_at < window.coverage_end
    )


def _fill_part(fills, valid_entries, window):
    times = [e[0] for e in valid_entries]
    gaps = window.gaps
    in_window = [f for f in fills if _fill_in_window(f, window)]
    horizons = {
        h: dict(matched=0, censored=0, no_horizon=0, e=[], r=[], lam=[], w=[], ids=[])
        for h in HORIZONS_SECONDS
    }
    no_prevailing = 0
    near_boundary = 0
    clock_ambiguous = 0
    for index, fill in enumerate(in_window):
        prev = _prevailing(times, valid_entries, fill.tau, gaps)
        receipt_only = _prevailing(times, valid_entries, fill.tau, gaps, False)
        if prev is not receipt_only:
            clock_ambiguous += 1
        if prev is None:
            no_prevailing += 1
            continue
        mid_before = prev[2]["mid"]
        interior = NEAR_BOUNDARY_MID[0] <= mid_before <= NEAR_BOUNDARY_MID[1]
        if not interior:
            near_boundary += 1
        sign = 1.0 if fill.side.upper() == "BUY" else -1.0
        for h, bucket in horizons.items():
            # Coverage must hold through the matched horizon state; the unused
            # end of the tolerance only matters when no state matches.
            limit = fill.tau + h + HORIZON_TOLERANCE_SECONDS
            j = bisect_left(times, fill.tau + h)
            if j >= len(times) or times[j] > limit:
                if limit >= window.coverage_end or _gap_intersects(
                    fill.tau, limit, gaps
                ):
                    bucket["censored"] += 1
                else:
                    bucket["no_horizon"] += 1
                continue
            if _gap_intersects(fill.tau, times[j], gaps):
                bucket["censored"] += 1
                continue
            bucket["matched"] += 1
            if not interior:
                continue
            mid_after = valid_entries[j][2]["mid"]
            bucket["e"].append(sign * (fill.price - mid_before))
            bucket["r"].append(sign * (fill.price - mid_after))
            bucket["lam"].append(sign * (mid_after - mid_before))
            bucket["w"].append(fill.size)
            bucket["ids"].append(index)
    n = len(in_window)
    out = dict(
        n_fills=n,
        n_no_prevailing=no_prevailing,
        n_near_boundary=near_boundary,
        n_clock_ambiguous=clock_ambiguous,
        horizons={},
    )
    e120 = {}
    for h, bucket in horizons.items():
        e_eq, e_sw = _means(bucket["e"], bucket["w"])
        r_eq, r_sw = _means(bucket["r"], bucket["w"])
        l_eq, l_sw = _means(bucket["lam"], bucket["w"])
        interior_matched = len(bucket["e"])
        out["horizons"][str(h)] = dict(
            matched=bucket["matched"],
            censored=bucket["censored"],
            no_horizon=bucket["no_horizon"],
            interior_matched=interior_matched,
            e_equal=e_eq,
            e_share=e_sw,
            r_equal=r_eq,
            r_share=r_sw,
            lambda_equal=l_eq,
            lambda_share=l_sw,
            unmatched_share=(1 - interior_matched / n) if n else None,
            censored_share=bucket["censored"] / n if n else None,
        )
        if h == HORIZONS_SECONDS[0]:
            e120 = dict(zip(bucket["ids"], bucket["e"]))
    out["receipts"] = _receipt_part(in_window, e120)
    return out


def _receipt_part(in_window, e120):
    present = any(f.receipt is not None for f in in_window)
    out = dict(
        receipt_columns_present=present,
        receipt_match_share=None,
        n_receipt_matched=None,
        n_taker_fee_rows=None,
        n_maker_fee_rows=None,
        n_e_fee_rows=None,
        taker_fee_per_share_equal=None,
        taker_fee_per_share_share=None,
        maker_fee_per_share_equal=None,
        maker_fee_per_share_share=None,
        e_fee_equal=None,
        e_fee_share=None,
    )
    if not present:
        return out
    taker, taker_w, maker, maker_w, efee, efee_w = [], [], [], [], [], []
    matched = 0
    for index, fill in enumerate(in_window):
        receipt = fill.receipt
        if receipt is None or receipt.get("match_status") != "matched":
            continue
        matched += 1
        raw = receipt.get("taker_fee_raw")
        per_share = None
        if raw is not None:
            per_share = float(raw) / float(UNIT) / fill.size
            taker.append(per_share)
            taker_w.append(fill.size)
        raw_maker = receipt.get("maker_fee_total_raw")
        if raw_maker is not None:
            maker.append(float(raw_maker) / float(UNIT) / fill.size)
            maker_w.append(fill.size)
        if per_share is not None and index in e120:
            efee.append(e120[index] + per_share)
            efee_w.append(fill.size)
    out["receipt_match_share"] = matched / len(in_window) if in_window else None
    out["n_receipt_matched"] = matched
    out["n_taker_fee_rows"] = len(taker)
    out["n_maker_fee_rows"] = len(maker)
    out["n_e_fee_rows"] = len(efee)
    out["taker_fee_per_share_equal"], out["taker_fee_per_share_share"] = _means(
        taker, taker_w
    )
    out["maker_fee_per_share_equal"], out["maker_fee_per_share_share"] = _means(
        maker, maker_w
    )
    out["e_fee_equal"], out["e_fee_share"] = _means(efee, efee_w)
    return out


def _depth_through(levels, tick, descending):
    if descending:
        return sum(s for t, s in levels if t >= tick)
    return sum(s for t, s in levels if t <= tick)


def _resilience_part(fills, valid_entries, later_entries, window):
    """Fixed-old-price, depleted-side resilience (card "Resilience decision").

    Descriptive only: no pre-change baseline exists. Gap, unknown-retained and
    no-post-state episodes are ineligible.
    """
    times = [e[0] for e in valid_entries]
    later_times = [e[0] for e in later_entries]
    gaps = window.gaps
    in_window = sorted(
        (f for f in fills if _fill_in_window(f, window)),
        key=lambda f: f.tau,
    )
    outcomes = Counter()
    by_120 = Counter()
    bounds = []
    prevailing_count = 0
    for index, fill in enumerate(in_window):
        prev = _prevailing(times, valid_entries, fill.tau, gaps)
        if prev is None:
            outcomes["no_prevailing"] += 1
            continue
        prevailing_count += 1
        buy = fill.side.upper() == "BUY"
        state = prev[3]
        levels = state.asks if buy else state.bids
        star = to_tick(levels[0][0])
        ticks = _side_ticks(levels, "ask" if buy else "bid", not buy)
        v_star = _depth_through(ticks, star, not buy)
        end, end_kind = window.coverage_end, "censored_window_end"
        for later in in_window[index + 1 :]:
            if later.side.upper() == fill.side.upper() and later.tau < end:
                end, end_kind = later.tau, "censored_new_fill"
                break
        gap_starts = [g[0] for g in gaps if g[0] > fill.tau]
        if gap_starts and min(gap_starts) <= end:
            end, end_kind = min(gap_starts), "censored_gap"
        first = bisect_right(later_times, fill.tau)
        depleted = False
        last_depleted = None
        outcome = None
        recovered_at = None
        examined = 0
        for entry in later_entries[first:]:
            received = entry[0]
            if received >= end:
                break
            if entry[1] is not None and entry[1] < fill.tau:
                continue
            examined += 1
            later_state = entry[3]
            side_levels = later_state.asks if buy else later_state.bids
            complete = later_state.asks_complete if buy else later_state.bids_complete
            side_ticks = _side_ticks(side_levels, "ask" if buy else "bid", not buy)
            if (
                side_ticks
                and not complete
                and (side_ticks[-1][0] <= star if buy else side_ticks[-1][0] >= star)
            ):
                outcome = "censored_unknown_retained"
                break
            remaining = _depth_through(side_ticks, star, not buy)
            if remaining < v_star:
                depleted = True
                last_depleted = received
            elif depleted:
                outcome = "recovered"
                recovered_at = received
                break
            elif examined == 1:
                # definitions.tex:327: recovery inside the first snapshot
                # interval is indistinguishable from no depletion; do not
                # attribute a later unrelated drop to this fill.
                outcome = "not_depleted"
                break
        if outcome is None:
            if examined == 0:
                outcome = "no_post_state_before_end"
            else:
                outcome = end_kind if depleted else "not_depleted"
        outcomes[outcome] += 1
        if outcome == "recovered":
            lower = last_depleted - fill.tau
            upper = recovered_at - fill.tau
            bounds.append((lower, upper))
            if upper <= RESILIENCE_RECOVERY_SECONDS:
                by_120["yes"] += 1
            elif lower >= RESILIENCE_RECOVERY_SECONDS:
                by_120["no"] += 1
            else:
                by_120["indeterminate"] += 1
    eligible = (
        outcomes["recovered"]
        + outcomes["censored_new_fill"]
        + outcomes["censored_window_end"]
    )
    return dict(
        n_fills=len(in_window),
        n_with_prevailing=prevailing_count,
        outcomes=dict(sorted(outcomes.items())),
        recovered_by_120=dict(sorted(by_120.items())),
        eligible_depleted=eligible,
        recovery_bounds=bounds,
    )


def post_token_window(states, fills, window, q=REFERENCE_SHARES, band=None) -> dict:
    """Book outcomes plus post-only fill, receipt and resilience descriptions
    for one token inside the 60-minute capture window."""
    gaps = window.gaps
    kept = []
    outside = 0
    for index, state in enumerate(states):
        received = state.received_at
        slot = math.floor((received - window.capture_start) / CHECKPOINT_SECONDS)
        if (
            not 0 <= slot < SCHEDULED_CHECKPOINTS
            or received >= window.coverage_end
            or _in_gap(received, gaps)
        ):
            outside += 1
            continue
        kept.append((received, index, slot, state, state_measures(state, q, band)))
    kept.sort(key=lambda e: (e[0], e[1]))
    chosen = {}
    valid_entries = []
    later_entries = []
    for received, _, slot, state, measures in kept:
        if measures["status"] == "valid":
            chosen.setdefault(slot, measures)
            valid_entries.append((received, state.book_ts, measures, state))
        if measures["status"] in ("valid", "one_sided", "empty"):
            later_entries.append((received, state.book_ts, measures, state))
    supported_slots = len(chosen)
    support_share = supported_slots / SCHEDULED_CHECKPOINTS
    supported = support_share >= BOOK_SUPPORT_SHARE
    out = dict(
        supported_slots=supported_slots,
        support_share=support_share,
        book_supported=supported,
        outside_window_states=outside,
        n_fills_in_window=sum(_fill_in_window(f, window) for f in fills),
        book=None,
        fills=None,
        resilience=None,
    )
    if not supported:
        return out
    ordered = [chosen[slot] for slot in sorted(chosen)]
    out["book"] = _book_outcomes(ordered)
    out["fills"] = _fill_part(fills, valid_entries, window)
    out["resilience"] = _resilience_part(fills, valid_entries, later_entries, window)
    return out


# --------------------------------------------------------------------------
# Non-outcome screens
# --------------------------------------------------------------------------


def validate_roster(window: Window) -> None:
    if not window.dispatched:
        if window.markets:
            raise RosterRuleViolation("a non-dispatched window cannot hold markets")
        return
    ids = [m.condition_id for m in window.markets]
    if len(set(ids)) != len(ids):
        raise RosterRuleViolation("duplicate condition ids in roster")
    if any(m.role not in ("treated", "comparator") for m in window.markets):
        raise RosterRuleViolation("unknown market role")
    treated = [m for m in window.markets if m.role == "treated"]
    comparators = [m for m in window.markets if m.role == "comparator"]
    if len(treated) > TREATED_LIMIT:
        raise RosterRuleViolation("more treated markets than the frozen limit")
    if len(comparators) > COMPARATOR_LIMIT:
        raise RosterRuleViolation("more comparators than the frozen limit")
    families = Counter(m.event_family for m in treated)
    if families and max(families.values()) > MAX_TREATED_PER_FAMILY:
        raise RosterRuleViolation("more treated markets in one family than allowed")


def contamination_screen(condition_id: str, window: Window) -> str:
    """Card "Event definition": no material change within 24 h before L or
    after t0. Unknown coverage is incomplete, never clean."""
    polls = sorted(window.reward_polls, key=lambda p: p[0])
    times = [p[0] for p in polls]
    if window.poll_L not in times or window.poll_t0 not in times:
        raise ValueError("poll L and t0 must both be reward poll times")
    start, end = (
        window.poll_L - CONTAMINATION_SECONDS,
        window.poll_t0 + (CONTAMINATION_SECONDS),
    )

    def contaminated(pairs):
        for (_, a), (_, b) in pairs:
            ta, tb = a.get(condition_id), b.get(condition_id)
            if ta is None or tb is None or material(ta, tb):
                return True
        return False

    pairs = list(zip(polls, polls[1:]))
    pre = [p for p in pairs if p[0][0] < window.poll_L and p[1][0] > start]
    post = [p for p in pairs if p[0][0] < end and p[1][0] > window.poll_t0]
    if contaminated(pre):
        return "contaminated_pre"
    if times[0] > start:
        return "screen_incomplete_pre"
    if contaminated(post):
        return "contaminated_post"
    if times[-1] < end:
        return "screen_incomplete_post"
    return "clean"


def _screen_details(market: Market, window: Window):
    reasons = []
    direction = None
    meta, why = binary_meta(market.gamma)
    if meta is None:
        reasons.append(f"metadata_ineligible:{why}")
    before, after = market.terms_before, market.terms_after
    if before is None or after is None:
        reasons.append("missing_terms")
    else:
        pair = {"before": before, "after": after}
        differs = any(before.get(k) != after.get(k) for k in set(before) | set(after))
        if market.role == "treated":
            event = rate_event(pair)
            if event is None:
                reasons.append("not_primary_rate_event")
            else:
                direction = event["direction"]
        elif not stable_reward_market(before, after, pair if differs else None):
            reasons.append("comparator_not_stable")
    if market.role == "comparator" and market.event_family in window.candidate_families:
        reasons.append("comparator_family_overlaps_candidate")
    contamination = contamination_screen(market.condition_id, window)
    if contamination != "clean":
        reasons.append(contamination)
    if market.lifecycle_screen == "fail":
        reasons.append("lifecycle_fail")
    elif market.lifecycle_screen in (None, "incomplete"):
        reasons.append("lifecycle_incomplete")
    elif market.lifecycle_screen != "pass":
        reasons.append("lifecycle_invalid")
    status = reasons[0] if reasons else "eligible"
    return status, reasons, direction


def screen_market(market: Market, window: Window):
    status, reasons, _ = _screen_details(market, window)
    return status, reasons


# --------------------------------------------------------------------------
# Estimation
# --------------------------------------------------------------------------


def window_contrast(treated_values, comparator_values) -> dict:
    """Treated mean minus comparator mean for one window (card "Aggregation")."""
    treated = [v for v in treated_values if v is not None]
    comparators = [v for v in comparator_values if v is not None]
    reasons = []
    if not treated:
        reasons.append("no_treated")
    if len(comparators) < MIN_COMPARATORS_PER_WINDOW:
        reasons.append("fewer_than_8_comparators")
    out = dict(
        contrast=None,
        reason=";".join(reasons) if reasons else None,
        n_treated=len(treated),
        n_comparators=len(comparators),
        treated_mean=float(sum(treated) / len(treated)) if treated else None,
        comparator_mean=(
            float(sum(comparators) / len(comparators)) if comparators else None
        ),
    )
    if not reasons:
        out["contrast"] = out["treated_mean"] - out["comparator_mean"]
    return out


def pooled_estimate(contrasts) -> float:
    """Unweighted mean over windows: every cluster gets equal weight."""
    return float(np.mean(np.asarray(contrasts, dtype=float)))


def cluster_bootstrap_ci(
    contrasts, replicates=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED
):
    """95% percentile bootstrap over event-window clusters (card "Inference")."""
    contrasts = np.asarray(contrasts, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(contrasts), size=(replicates, len(contrasts)))
    means = contrasts[idx].mean(axis=1)
    low, high = np.percentile(means, CI_PERCENTILES, method="linear")
    return float(low), float(high)


def day_cluster_bootstrap_ci(day_sums, day_counts):
    rng = np.random.default_rng(DAY_BOOTSTRAP_SEED)
    days = len(day_sums)
    idx = rng.integers(0, days, size=(BOOTSTRAP_REPLICATES, days))
    means = day_sums[idx].sum(axis=1) / day_counts[idx].sum(axis=1)
    return np.percentile(means, CI_PERCENTILES, method="linear").tolist()


def sign_flip_check(day_sums, windows):
    days = len(day_sums)
    exact = days <= SIGN_FLIP_EXACT_MAX_DAYS
    draws = (1 << days) if exact else SIGN_FLIP_DRAWS
    magn = abs(day_sums.sum() / windows)
    threshold = magn - 1e-12 * max(1, magn)
    if exact:
        shifts = np.arange(days)
    else:
        rng = np.random.default_rng(SIGN_FLIP_SEED)
    extreme = 0
    for start in range(0, draws, 4096):
        end = min(start + 4096, draws)
        if exact:
            bits = (np.arange(start, end)[:, None] >> shifts) & 1
        else:
            bits = rng.integers(0, 2, size=(end - start, days))
        reference = ((2 * bits - 1) * day_sums).sum(axis=1) / windows
        extreme += int(np.count_nonzero(np.abs(reference) >= threshold))
    return dict(
        label="sign-flip check (secondary)",
        method="exact" if exact else "monte_carlo",
        draws=draws,
        days=days,
        p=(extreme / draws) if exact else ((1 + extreme) / (1 + draws)),
        min_p=(2 / draws) if exact else (1 / (1 + draws)),
    )


def _both_exclude_zero(window_ci, day_ci):
    return all(low > 0 or high < 0 for low, high in (window_ci, day_ci))


def evaluate_cell(
    cells: Sequence[WindowCell],
    *,
    replicates=BOOTSTRAP_REPLICATES,
    seed=BOOTSTRAP_SEED,
    suppress_reason: str | None = None,
    main_spec: bool = False,
) -> dict:
    """Window contrasts, activation check and (only if activated) pooled estimate.

    Below the registered minimum (card "Minimum sample") only coverage counts
    are reported: no pooled estimate, interval or per-window magnitudes.
    ``suppress_reason`` forces that outcome-free output for cells gated behind
    an unactivated primary cell (decision 2026-12-02, consequence 2).
    """
    rows = []
    contributing = []
    by_day = {}
    families = set()
    treated_events = 0
    comparator_events = 0
    lifecycle_complete = True
    for cell in sorted(cells, key=lambda c: c.window_id):
        if cell.forced_reason is not None:
            rows.append(
                dict(
                    window_id=cell.window_id,
                    n_treated=0,
                    n_comparators=0,
                    treated_mean=None,
                    comparator_mean=None,
                    contrast=None,
                    reason=cell.forced_reason,
                    contributing=False,
                )
            )
            continue
        result = window_contrast([v for v, _ in cell.treated], list(cell.comparators))
        rows.append(
            dict(
                window_id=cell.window_id,
                contributing=result["contrast"] is not None,
                **result,
            )
        )
        if result["contrast"] is None:
            continue
        contributing.append(result)
        by_day.setdefault(cell.utc_day, []).append(result["contrast"])
        treated_events += result["n_treated"]
        comparator_events += result["n_comparators"]
        families.update(f for v, f in cell.treated if v is not None)
        lifecycle_complete = lifecycle_complete and cell.lifecycle_complete
    counts = [r["n_comparators"] for r in contributing]
    criteria = dict(
        clusters=dict(value=len(contributing), minimum=MIN_CLUSTERS),
        treated_events=dict(value=treated_events, minimum=MIN_TREATED_EVENTS),
        treated_families=dict(value=len(families), minimum=MIN_FAMILIES),
        comparators_per_window=dict(
            value=min(counts) if counts else None, minimum=MIN_COMPARATORS_PER_WINDOW
        ),
        lifecycle_complete=dict(value=lifecycle_complete, minimum=True),
    )
    criteria["clusters"]["pass"] = len(contributing) >= MIN_CLUSTERS
    criteria["treated_events"]["pass"] = treated_events >= MIN_TREATED_EVENTS
    criteria["treated_families"]["pass"] = len(families) >= MIN_FAMILIES
    criteria["comparators_per_window"]["pass"] = (
        bool(counts) and min(counts) >= MIN_COMPARATORS_PER_WINDOW
    )
    criteria["lifecycle_complete"]["pass"] = lifecycle_complete
    activated = suppress_reason is None and all(c["pass"] for c in criteria.values())
    status = "activated" if activated else "below_registered_minimum"
    if suppress_reason is not None:
        status = suppress_reason
    if not activated:
        rows = [
            dict(r, treated_mean=None, comparator_mean=None, contrast=None)
            for r in rows
        ]
    out = dict(
        status=status,
        estimate=None,
        ci95=None,
        day_ci95=None,
        different_from_zero=None,
        clusters=len(contributing),
        treated_events=treated_events,
        treated_families=len(families),
        comparator_events=comparator_events,
        comparators_per_window=dict(
            min=min(counts) if counts else None,
            median=float(np.median(counts)) if counts else None,
        ),
        meets_decision_target_40=len(contributing) >= DECISION_TARGET_CLUSTERS,
        activation=criteria,
        bootstrap=dict(
            replicates=replicates, seed=seed, method="percentile, numpy linear"
        ),
        window_contrasts=rows,
    )
    if activated:
        values = np.array([r["contrast"] for r in contributing], dtype=float)
        out["estimate"] = pooled_estimate(values)
        out["ci95"] = list(cluster_bootstrap_ci(values, replicates, seed))
        day_values = [by_day[day] for day in sorted(by_day)]
        day_sums = np.array([sum(values) for values in day_values])
        day_counts = np.array([len(values) for values in day_values])
        out["day_clusters"] = len(day_counts)
        out["windows_per_day"] = dict(
            min=int(day_counts.min()),
            median=float(np.median(day_counts)),
            max=int(day_counts.max()),
        )
        out["day_ci95"] = day_cluster_bootstrap_ci(day_sums, day_counts)
        out["different_from_zero"] = _both_exclude_zero(out["ci95"], out["day_ci95"])
        if main_spec:
            check = sign_flip_check(day_sums, len(contributing))
            if out["different_from_zero"] and check["p"] >= 0.05:
                check["interpretation"] = "small-sample check does not agree"
            out["sign_flip"] = check
    return out


def placebo_check(placebo: dict, main: dict) -> dict:
    """Rule E: the pre-poll placebo passes only if both co-primary main CIs
    exclude zero and |placebo| is strictly below both half of the day CI
    half-width and half of |main estimate|; otherwise it fails, which downgrades
    that main contrast to
    descriptive event-time evidence (card "Aggregation, inference and
    falsification").

    ``ratio`` is |placebo| / main CI half-width and ``ratio_to_estimate`` is
    |placebo| / |main estimate|, so a pass needs both below 0.5. A main
    estimate of zero or either main CI including zero makes the placebo
    uninformative: the ratios are reported but it neither passes nor fails.
    Without both an activated placebo estimate and activated main intervals
    the check is not evaluable. Neither uninformative nor not evaluable is
    ever a pass.
    """
    out = dict(
        rule=PLACEBO_RULE,
        main_ci_half_width=None,
        main_significant=None,
        ratio=None,
        ratio_to_estimate=None,
        passed=None,
        interpretation="not_evaluable",
    )
    if (
        placebo["estimate"] is None
        or main["estimate"] is None
        or main["ci95"] is None
        or main["day_ci95"] is None
    ):
        return out
    low, high = main["day_ci95"]
    half = (high - low) / 2
    size, effect = abs(placebo["estimate"]), abs(main["estimate"])
    significant = effect > 0 and _both_exclude_zero(main["ci95"], main["day_ci95"])
    out.update(
        main_ci_half_width=half,
        main_significant=significant,
        ratio=size / half if half > 0 else None,
        ratio_to_estimate=size / effect if effect > 0 else None,
    )
    if not significant:
        out["interpretation"] = "uninformative"
        return out
    passed = size < half / 2 and size < effect / 2
    out.update(
        passed=passed,
        interpretation="pass" if passed else "fail_main_downgraded_to_descriptive",
    )
    return out


# --------------------------------------------------------------------------
# Study runner
# --------------------------------------------------------------------------


def _median(values):
    return float(np.median(values)) if values else None


def _stats(values):
    if not values:
        return dict(n=0, min=None, median=None, max=None)
    return dict(n=len(values), min=min(values), median=_median(values), max=max(values))


def _band(market: Market):
    spread = (market.terms_before or {}).get("rewards_max_spread")
    return None if spread is None else float(spread) / 100


def _token_value(token_outcomes, supported, outcome):
    if not supported or token_outcomes is None:
        return None
    return token_outcomes.get(outcome)


def _metric_vector(post):
    """Flat token-level scalar metrics for post-only descriptive blocks."""
    out = {}
    fills = post["fills"]
    for h, row in fills["horizons"].items():
        for key in (
            "e_equal",
            "e_share",
            "r_equal",
            "r_share",
            "lambda_equal",
            "lambda_share",
            "unmatched_share",
            "censored_share",
        ):
            out[f"fill_{key}_{h}"] = row[key]
    for key, value in fills["receipts"].items():
        if key.endswith(("_equal", "_share")):
            out[f"receipt_{key}"] = value
    res = post["resilience"]
    outcomes = res["outcomes"]
    observed = res["n_with_prevailing"] - outcomes.get("no_post_state_before_end", 0)
    censored = sum(
        outcomes.get(k, 0)
        for k in ("censored_new_fill", "censored_window_end", "censored_gap")
    )
    depleted = outcomes.get("recovered", 0) + censored
    out["resilience_depletion_share"] = depleted / observed if observed else None
    out["resilience_censored_share"] = censored / depleted if depleted else None
    return out


def _count_vector(post):
    out = {}
    fills = post["fills"]
    out["fill_n"] = fills["n_fills"]
    out["fill_no_prevailing"] = fills["n_no_prevailing"]
    out["fill_near_boundary"] = fills["n_near_boundary"]
    out["fill_clock_ambiguous"] = fills["n_clock_ambiguous"]
    for h, row in fills["horizons"].items():
        for key in ("matched", "censored", "no_horizon", "interior_matched"):
            out[f"fill_{key}_{h}"] = row[key]
    receipts = fills["receipts"]
    out["receipt_columns_present_tokens"] = int(receipts["receipt_columns_present"])
    for key in ("n_receipt_matched", "n_taker_fee_rows", "n_maker_fee_rows"):
        out[f"receipt_{key}"] = receipts[key] or 0
    res = post["resilience"]
    out["resilience_n_with_prevailing"] = res["n_with_prevailing"]
    out["resilience_eligible_depleted"] = res["eligible_depleted"]
    for key, value in res["outcomes"].items():
        out[f"resilience_outcome_{key}"] = value
    for key, value in res["recovered_by_120"].items():
        out[f"resilience_by_120_{key}"] = value
    return out


def _process_market(market: Market, window: Window, direction) -> dict:
    band = _band(market)
    token_rows = []
    for token in market.tokens:
        baseline = baseline_token(token.baseline, window.poll_L, REFERENCE_SHARES, band)
        prior = baseline_token(token.prior, window.poll_prior, REFERENCE_SHARES, band)
        states = token.post_states()
        fills = token.fills()
        post = post_token_window(states, fills, window, REFERENCE_SHARES, band)
        del states, fills
        token_rows.append(dict(baseline=baseline, prior=prior, post=post))
    values = {}
    for outcome in OUTCOMES:
        per = {"baseline": [], "prior": [], "post": []}
        for row in token_rows:
            per["baseline"].append(
                _token_value(
                    row["baseline"]["outcomes"],
                    row["baseline"]["status"] == "ok",
                    outcome,
                )
            )
            per["prior"].append(
                _token_value(
                    row["prior"]["outcomes"],
                    row["prior"]["status"] == "ok",
                    outcome,
                )
            )
            per["post"].append(
                _token_value(
                    row["post"]["book"], row["post"]["book_supported"], outcome
                )
            )
        market_values = {
            k: (None if None in v else float(sum(v) / len(v))) for k, v in per.items()
        }
        base, prior, post = (
            market_values["baseline"],
            market_values["prior"],
            market_values["post"],
        )
        market_values["change"] = None if base is None or post is None else post - base
        market_values["placebo_change"] = (
            None if base is None or prior is None else base - prior
        )
        values[outcome] = market_values
    mids = [row["baseline"]["mid"] for row in token_rows]
    interior = all(
        m is not None and INTERIOR_MID[0] <= m <= INTERIOR_MID[1] for m in mids
    )
    metrics = {}
    counts = Counter()
    supported_tokens = [r["post"] for r in token_rows if r["post"]["book_supported"]]
    vectors = [_metric_vector(p) for p in supported_tokens]
    for key in sorted({k for v in vectors for k in v}):
        metrics[key] = _mean([v.get(key) for v in vectors])
    bounds = []
    for post in supported_tokens:
        counts.update(_count_vector(post))
        bounds.extend(post["resilience"]["recovery_bounds"])
    gamma = market.gamma
    rate = (market.terms_before or {}).get("rate_per_day")
    volume = gamma.get("volume24hr")
    return dict(
        window_id=window.window_id,
        condition_id=market.condition_id,
        role=market.role,
        direction=direction,
        family=market.event_family,
        interior=interior,
        values=values,
        metrics=metrics,
        counts=dict(counts),
        recovery_bounds=bounds,
        tokens=token_rows,
        log_rate_before=math.log(rate) if rate and rate > 0 else None,
        log_volume=math.log(float(volume)) if volume and float(volume) > 0 else None,
        fee_enabled=float(bool(gamma.get("feesEnabled"))),
        rate_before=rate,
    )


def _window_equal_mean(records, extract):
    per_window = {}
    for rec in records:
        value = extract(rec)
        if value is not None:
            per_window.setdefault(rec["window_id"], []).append(value)
    means = [float(sum(v) / len(v)) for v in per_window.values()]
    return (float(sum(means) / len(means)) if means else None), len(means)


def _program_rule_count(window: Window) -> int:
    count = 0
    for market in window.markets:
        before, after = market.terms_before, market.terms_after
        if before is None or after is None:
            continue
        if any(
            before.get(k) != after.get(k)
            for k in ("rewards_max_spread", "rewards_min_size")
        ):
            count += 1
    return count


def _groups(records):
    return {
        "cut_treated": [
            r for r in records if r["role"] == "treated" and r["direction"] == "cut"
        ],
        "increase_treated": [
            r
            for r in records
            if r["role"] == "treated" and r["direction"] == "increase"
        ],
        "comparator": [r for r in records if r["role"] == "comparator"],
    }


def _gate(name):
    """Direction whose primary gates a group; comparator descriptives follow
    the cut primary (dry-run audit item 5)."""
    return "increase" if name == "increase_treated" else "cut"


def _screen_counts(recs, reported):
    """The only fields a suppressed group prints (decision 2026-12-11 owner
    amendment): its status and the market and window counts of the
    screened-eligible markets it holds."""
    return dict(
        status="reported" if reported else SUPPRESSED,
        markets=len(recs),
        windows=len({r["window_id"] for r in recs}),
    )


def _suppressed_cell(result):
    """A cell of a suppressed or below-minimum direction (decision 2026-12-11
    owner amendment): status, window counts and pre-change cost support only.
    Counts of markets with defined values depend on post-change books and are
    blanked with every post-change measure."""
    return dict(
        status=result["status"],
        clusters=result["clusters"],
        meets_decision_target_40=result["meets_decision_target_40"],
        window_contrasts=[
            dict(
                window_id=r["window_id"],
                contributing=r["contributing"],
                reason=r["reason"],
            )
            for r in result["window_contrasts"]
        ],
        conditional_cost_support={
            k: v
            for k, v in result["conditional_cost_support"].items()
            if k in ("prior", "baseline")
        },
    )


def _group_blocks(records, primary_activated):
    groups = _groups(records)
    descriptive = {}
    for name, recs in groups.items():
        reported = primary_activated[_gate(name)]
        block = _screen_counts(recs, reported)
        if reported:
            metric_keys = sorted({k for r in recs for k in r["metrics"]})
            count_total = Counter()
            for r in recs:
                count_total.update(r["counts"])
            block["counts"] = dict(sorted(count_total.items()))
            block["window_equal_means"] = _window_equal_means(recs, metric_keys)
        descriptive[name] = block
    fills = {n: _pick(b, "fill_") for n, b in descriptive.items()}
    receipts = {n: _pick(b, "receipt_") for n, b in descriptive.items()}
    resilience = {}
    for direction in DIRECTIONS:
        treated = groups[f"{direction}_treated"]
        windows = {r["window_id"] for r in treated}
        # Decision 2026-12-11 rule 6: the minimum applies per direction; each
        # direction's comparator group is the eligible comparators of the
        # windows holding that direction's eligible treated markets.
        pair = dict(
            treated=treated,
            comparator=[r for r in groups["comparator"] if r["window_id"] in windows],
        )
        reported = primary_activated[direction]
        blocks = {
            name: _resilience_block(recs, reported) for name, recs in pair.items()
        }
        # Pooled magnitudes need both the direction's primary-cost gate and the
        # resilience minimum (card "Resilience decision"); otherwise coverage
        # counts only.
        status = resilience_status(blocks) if reported else SUPPRESSED
        if status == "activated":
            for name, recs in pair.items():
                keys = sorted(
                    {
                        k
                        for r in recs
                        for k in r["metrics"]
                        if k.startswith("resilience_")
                    }
                )
                blocks[name]["window_equal_means"] = _window_equal_means(recs, keys)
                blocks[name]["recovery_interval_seconds"] = _interval_quantiles(
                    [b for r in recs for b in r["recovery_bounds"]]
                )
        resilience[direction] = dict(status=status, **blocks)
    receipts_present = any(
        r["counts"].get("receipt_columns_present_tokens") for r in records
    )
    return dict(
        fills=dict(
            note="post-change descriptive only; no treated-minus-comparator contrast",
            groups=fills,
        ),
        receipts=dict(
            note="post-change descriptive only; fee units are collateral units per share",
            receipt_columns_present=bool(receipts_present),
            groups=receipts,
        ),
        resilience=dict(
            note="post-change descriptive only; no contrast, no confidence interval",
            rule=(
                "per direction: >= 20 eligible depleted episodes across >= 8 "
                "windows in the direction's treated group and in its comparator "
                "group, on top of the direction's primary-cost gate"
            ),
            directions=resilience,
        ),
    )


def _window_equal_means(recs, keys):
    out = {}
    for key in keys:
        mean, n_windows = _window_equal_mean(recs, lambda r, k=key: r["metrics"].get(k))
        out[key] = dict(value=mean, windows=n_windows)
    return out


def _resilience_block(recs, reported):
    """Resilience coverage of one group: episodes and distinct windows.

    While the direction's primary is suppressed only its screen counts are
    printed (decision 2026-12-02, consequence 2, and the 2026-12-11 owner
    amendments): episode, depletion, recovery and censoring counts are
    post-change outcomes.
    """
    if not reported:
        return _screen_counts(recs, reported)
    per_window = Counter()
    counts = Counter()
    for r in recs:
        counts.update(
            {k: v for k, v in r["counts"].items() if k.startswith("resilience_")}
        )
        eligible = r["counts"].get("resilience_eligible_depleted", 0)
        if eligible:
            per_window[r["window_id"]] += eligible
    return dict(
        **_screen_counts(recs, reported),
        eligible_depleted_episodes=sum(per_window.values()),
        windows_with_eligible_episodes=len(per_window),
        counts=dict(sorted(counts.items())),
    )


def _interval_quantiles(bounds):
    """Interval-censored recovery times: quartiles of the lower and upper bounds
    over recovered episodes (card "Resilience decision")."""
    out = dict(n=len(bounds), lower=None, upper=None)
    if bounds:
        for name, column in (("lower", 0), ("upper", 1)):
            q = np.percentile([b[column] for b in bounds], [25, 50, 75])
            out[name] = dict(p25=float(q[0]), p50=float(q[1]), p75=float(q[2]))
    return out


def resilience_status(groups: dict) -> str:
    """Card "Resilience decision": each group needs 20 eligible depleted
    episodes from 8 distinct windows, else coverage-only description. Called
    once per direction with its treated and comparator groups (decision
    2026-12-11 rule 6)."""
    activated = all(
        g["eligible_depleted_episodes"] >= RESILIENCE_MIN_EPISODES
        and g["windows_with_eligible_episodes"] >= RESILIENCE_MIN_CLUSTERS
        for g in groups.values()
    )
    return "activated" if activated else "infeasible_descriptive_coverage_only"


def _pick(block, prefix):
    out = dict(
        status=block["status"],
        markets=block["markets"],
        windows=block["windows"],
    )
    if "counts" in block:
        out["counts"] = {
            k: v for k, v in block["counts"].items() if k.startswith(prefix)
        }
    if "window_equal_means" in block:
        out["window_equal_means"] = {
            k: v for k, v in block["window_equal_means"].items() if k.startswith(prefix)
        }
    return out


def run_study(
    windows: Sequence[Window],
    *,
    synthetic: bool,
    bootstrap_seed: int = BOOTSTRAP_SEED,
    replicates: int = BOOTSTRAP_REPLICATES,
) -> dict:
    windows = sorted(windows, key=lambda w: w.window_id)
    utc_days = {
        w.window_id: datetime.fromtimestamp(w.poll_t0, tz=timezone.utc).date()
        for w in windows
    }
    for window in windows:
        validate_roster(window)

    # Stage 1: non-outcome screens. Nothing here may call post_states/fills.
    screens = {}
    for window in windows:
        for market in window.markets:
            screens[(window.window_id, market.condition_id)] = _screen_details(
                market, window
            )

    market_acct = {}
    for role in ("treated", "comparator"):
        first, every = Counter(), Counter()
        rostered = eligible = 0
        for window in windows:
            for market in window.markets:
                if market.role != role:
                    continue
                status, reasons, _ = screens[(window.window_id, market.condition_id)]
                rostered += 1
                if status == "eligible":
                    eligible += 1
                else:
                    first[status] += 1
                every.update(reasons)
        market_acct[role] = dict(
            rostered=rostered,
            eligible=eligible,
            excluded_by_first_reason=dict(sorted(first.items())),
            all_reason_counts=dict(sorted(every.items())),
        )

    # Stage 2: outcomes for screened-eligible markets, streamed per token.
    records = []
    for window in windows:
        for market in window.markets:
            status, _, direction = screens[(window.window_id, market.condition_id)]
            if status != "eligible":
                continue
            records.append(_process_market(market, window, direction))

    by_window = {}
    for rec in records:
        by_window.setdefault(rec["window_id"], []).append(rec)
    lifecycle_complete = {
        w.window_id: all(m.lifecycle_screen in ("pass", "fail") for m in w.markets)
        for w in windows
    }

    estimates = {}
    cell_accounting = {}
    primary_activated = {}
    order = [("cost_q100", "main")] + [
        (o, sp) for o in OUTCOMES for sp in SPECS if (o, sp) != ("cost_q100", "main")
    ]
    for direction in DIRECTIONS:
        estimates[direction] = {outcome: {} for outcome in OUTCOMES}
        primary_activated[direction] = False
        for outcome, spec in order:
            cells = []
            # Decision 2026-12-11 rule 2: the placebo uses exactly the windows
            # that contribute to the main contrast of the same direction and
            # outcome (main is always evaluated before placebo in ``order``).
            main_windows = (
                {
                    r["window_id"]
                    for r in estimates[direction][outcome]["main"]["window_contrasts"]
                    if r["contributing"]
                }
                if spec == "placebo"
                else None
            )
            for window in windows:
                if not window.dispatched:
                    cells.append(
                        WindowCell(
                            window.window_id,
                            (),
                            (),
                            True,
                            "not_dispatched",
                            utc_day=utc_days[window.window_id],
                        )
                    )
                    continue
                if spec == "excluding_legacy" and window.legacy_generic_roster:
                    cells.append(
                        WindowCell(
                            window.window_id,
                            (),
                            (),
                            True,
                            "legacy_excluded",
                            utc_day=utc_days[window.window_id],
                        )
                    )
                    continue
                if main_windows is not None and window.window_id not in main_windows:
                    cells.append(
                        WindowCell(
                            window.window_id,
                            (),
                            (),
                            True,
                            "not_in_main_contrast",
                            utc_day=utc_days[window.window_id],
                        )
                    )
                    continue
                treated, comparators = [], []
                for rec in by_window.get(window.window_id, []):
                    if spec == "interior" and not rec["interior"]:
                        continue
                    value = rec["values"][outcome][
                        "placebo_change" if spec == "placebo" else "change"
                    ]
                    if rec["role"] == "comparator":
                        comparators.append(value)
                    elif rec["direction"] == direction:
                        treated.append((value, rec["family"]))
                cells.append(
                    WindowCell(
                        window.window_id,
                        tuple(treated),
                        tuple(comparators),
                        lifecycle_complete[window.window_id],
                        utc_day=utc_days[window.window_id],
                    )
                )
            is_primary = (outcome, spec) == ("cost_q100", "main")
            result = evaluate_cell(
                cells,
                replicates=replicates,
                seed=bootstrap_seed,
                main_spec=spec == "main",
                suppress_reason=(
                    SUPPRESSED
                    if not is_primary and not primary_activated[direction]
                    else None
                ),
            )
            if is_primary:
                primary_activated[direction] = result["status"] == "activated"
            result["conditional_cost_support"] = _cost_support(
                by_window, result["window_contrasts"], direction, spec
            )
            if spec == "placebo":
                main_result = estimates[direction][outcome]["main"]
                result["placebo_check"] = placebo_check(result, main_result)
                # The downgrade acts on the main contrast, so it carries the flag.
                main_result["placebo_status"] = result["placebo_check"][
                    "interpretation"
                ]
            estimates[direction][outcome][spec] = result
            reasons = Counter(
                r["reason"] for r in result["window_contrasts"] if r["reason"]
            )
            cell_accounting[f"{direction}|{outcome}|{spec}"] = dict(
                contributing=[
                    r["window_id"]
                    for r in result["window_contrasts"]
                    if r["contributing"]
                ],
                non_contributing_by_reason=dict(sorted(reasons.items())),
            )
        if not primary_activated[direction]:
            for outcome, specs in estimates[direction].items():
                for spec, result in specs.items():
                    specs[spec] = _suppressed_cell(result)

    token_acct = _token_accounting(records, primary_activated)
    contamination = [
        t["baseline"]["contamination_seconds"]
        for r in records
        for t in r["tokens"]
        if t["baseline"]["contamination_seconds"] is not None
    ]
    program_rule = dict(
        status="not_in_frozen_rosters",
        count=0,
        rostered_with_spread_or_size_move=sum(_program_rule_count(w) for w in windows),
    )
    main = estimates["cut"]["cost_q100"]["main"]
    balance = _balance(by_window, main)
    descriptive = _group_blocks(records, primary_activated)
    skipped = Counter(w.skip_reason for w in windows if not w.dispatched)
    study = dict(
        pipeline_version=PIPELINE_VERSION,
        synthetic=synthetic,
        registered_parameters=registered_parameters(),
        identification_card=dict(
            path=CARD_PATH,
            sha256=hashlib.sha256((ROOT / CARD_PATH).read_bytes()).hexdigest(),
        ),
        estimates=estimates,
        accounting=dict(
            windows=dict(
                total=len(windows),
                dispatched=sum(w.dispatched for w in windows),
                skipped_at_freeze=dict(sorted(skipped.items())),
                legacy=sum(w.legacy_generic_roster for w in windows),
            ),
            cells=cell_accounting,
            markets=market_acct,
            tokens=token_acct,
            baseline_contamination_seconds=_stats(contamination),
            program_rule=program_rule,
        ),
        balance=balance,
        fills=descriptive["fills"],
        receipts=descriptive["receipts"],
        resilience=descriptive["resilience"],
    )
    if synthetic:
        study["label"] = SYNTHETIC_LABEL
    return study


def _cost_support(by_window, rows, direction, spec="main"):
    """Conditional-cost support over the markets and states the estimate uses:
    interior markets only for the interior cell, and the prior and baseline
    polls (not baseline and post) for the pre-poll placebo."""
    ids = {r["window_id"] for r in rows if r["contributing"]}
    periods = ("prior", "baseline") if spec == "placebo" else ("baseline", "post")
    tallies = {p: [0, 0] for p in periods}
    for window_id in ids:
        for rec in by_window.get(window_id, []):
            if rec["role"] == "treated" and rec["direction"] != direction:
                continue
            if spec == "interior" and not rec["interior"]:
                continue
            for token in rec["tokens"]:
                for period, tally in tallies.items():
                    tally[1] += 1
                    if period == "post":
                        book = token["post"]["book"]
                        ok = token["post"]["book_supported"]
                        tally[0] += int(ok and book["cost_q100"] is not None)
                    else:
                        snap = token[period]
                        tally[0] += int(
                            snap["status"] == "ok"
                            and snap["outcomes"]["cost_q100"] is not None
                        )
    return {p: t[0] / t[1] if t[1] else None for p, t in tallies.items()}


def _token_accounting(records, primary_activated):
    """Token accounting. Baseline and prior snapshot availability (pre-change,
    feeds eligibility) is pooled; every measure from post-change books or
    fills, and every depth status or exhaustion share, is reported per group
    and blanked while that group's direction is suppressed (decision
    2026-12-11 owner amendment)."""
    baseline, prior = Counter(), Counter()
    for rec in records:
        for token in rec["tokens"]:
            baseline[token["baseline"]["status"]] += 1
            prior[token["prior"]["status"]] += 1
    groups = {}
    for name, recs in _groups(records).items():
        reported = primary_activated[_gate(name)]
        groups[name] = _screen_counts(recs, reported)
        if reported:
            groups[name].update(_token_measures(recs))
    return dict(
        baseline_status=dict(sorted(baseline.items())),
        prior_status=dict(sorted(prior.items())),
        groups=groups,
    )


def _token_measures(records):
    supported = unsupported = 0
    unsupported_fills = 0
    cost_status = {
        "baseline": {"buy": Counter(), "sell": Counter()},
        "post": {"buy": Counter(), "sell": Counter()},
    }
    exhaustion = {
        "baseline": {"buy": [], "sell": []},
        "post": {"buy": [], "sell": []},
    }
    for rec in records:
        for token in rec["tokens"]:
            if token["baseline"]["status"] == "ok":
                for side in ("buy", "sell"):
                    status = token["baseline"][f"status_{side}"]
                    cost_status["baseline"][side][status] += 1
                    exhaustion["baseline"][side].append(
                        float(status == INSUFFICIENT_RETAINED)
                    )
            post = token["post"]
            if post["book_supported"]:
                supported += 1
                for side in ("buy", "sell"):
                    for status, n in post["book"]["status_counts"][side].items():
                        cost_status["post"][side][status] += n
                    exhaustion["post"][side].append(
                        post["book"][f"retained_exhaustion_{side}"]
                    )
            else:
                unsupported += 1
                unsupported_fills += post["n_fills_in_window"]
    return dict(
        fills_in_unsupported_token_windows=unsupported_fills,
        post=dict(supported=supported, unsupported=unsupported),
        cost_status={
            stage: {side: dict(sorted(c.items())) for side, c in sides.items()}
            for stage, sides in cost_status.items()
        },
        retained_exhaustion_share={
            stage: {side: _mean(v) for side, v in sides.items()}
            for stage, sides in exhaustion.items()
        },
    )


def _balance(by_window, main):
    if main["status"] != "activated":
        return dict(status="below_registered_minimum")
    contributing = {
        r["window_id"] for r in main["window_contrasts"] if r["contributing"]
    }
    recs = [
        r
        for wid in sorted(contributing)
        for r in by_window.get(wid, [])
        if (r["role"] == "comparator" or r["direction"] == "cut")
        and r["values"]["cost_q100"]["change"] is not None
    ]
    treated = [r for r in recs if r["role"] == "treated"]
    comparators = [r for r in recs if r["role"] == "comparator"]
    extractors = dict(
        log_rate_before=lambda r: r["log_rate_before"],
        log_volume24hr=lambda r: r["log_volume"],
        fee_enabled_share=lambda r: r["fee_enabled"],
        interior_share=lambda r: float(r["interior"]),
        baseline_cost_q100=lambda r: r["values"]["cost_q100"]["baseline"],
        baseline_spread=lambda r: r["values"]["spread"]["baseline"],
    )
    rows = {}
    for name, extract in extractors.items():
        t, _ = _window_equal_mean(treated, extract)
        c, _ = _window_equal_mean(comparators, extract)
        rows[name] = dict(
            treated=t,
            comparator=c,
            difference=None if t is None or c is None else t - c,
        )
    return dict(
        status="descriptive_no_tests",
        direction="cut",
        windows=len(contributing),
        rows=rows,
    )


# --------------------------------------------------------------------------
# JSON hygiene
# --------------------------------------------------------------------------


def jsonable(obj):
    """Finite floats rounded to 12 decimals, non-finite to None, numpy to python."""
    if isinstance(obj, (np.floating, float)):
        value = float(obj)
        return round(value, 12) if math.isfinite(value) else None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    return obj


def dumps(obj) -> str:
    return json.dumps(jsonable(obj), sort_keys=True, indent=1, allow_nan=False) + "\n"


def strip_window_contrasts(study: dict) -> dict:
    out = jsonable(study)
    for outcomes in out["estimates"].values():
        for specs in outcomes.values():
            for result in specs.values():
                result.pop("window_contrasts", None)
    return out
