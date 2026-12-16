"""Upgraded 24-hour Watcher-Snapshot Quote-Reward Study pipeline (Path A).

Operationalizes and upgrades the draft watcher-snapshot identification card
(``research/identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md``)
together with the proposed design upgrade
(``research/decisions/2026-12-11-watcher-snapshot-design-upgrade-proposed.md``)
and the co-primary small-cluster inference protocol
(``research/decisions/2026-12-11-stacked-sample-close-and-inference.md``).

Core scientific question:
    Does paying for quotes actually generate *executable* liquidity across the
    order book, or only mechanical *in-band compliance* at the touch?

Key design upgrades over the 60-minute capture design:
1. Like-for-like multi-poll snapshots: pre-window ``[-2.5h, L]`` (3 hourly polls),
   placebo-pre ``[-5.5h, -3h]`` (3 hourly polls), primary post ``[t0+0.5h, t0+3.5h]``
   (3 hourly polls, skipping ``t0``), secondary horizons ``6-12h`` and ``18-24h``,
   and full poll-by-poll event-time path ``k in [-6, ..., +6]``.
2. Exposure-type decomposition (Referee A2/A4): classifies large rate events into
   ``allocation_replacement``, ``sponsor_change``, and ``in_place_drift``, and
   excludes venue-wide brackets under the 25% total-rate rule.
3. Compliance vs. executable liquidity measurement (Referee B1/B2/B4/B5):
   exact doubled-tick integer math respecting top-20 retained-prefix semantics,
   separating mechanically rewarded outcomes (``spread``, ``spread_ticks``,
   ``in_band_depth``, ``cost_q100``) from deeper executable liquidity
   (``cost_q500``, ``cost_q1000``, ``cost_q2500``, ``cost_2x_min``,
   ``cost_5x_min``) and substitution outside the reward band
   (``out_of_band_depth``). Never imputes missing costs.
4. Missing-book attrition guard & bounds (Referee B3): reports treated-minus-
   comparator support, fillable, and defined-outcome differentials beside every
   estimate, flags ``support_diff_exceeds_10pp`` when ``|diff| > 0.10``, and
   provides Lee-style non-parametric trimming bounds as secondary sensitivity.
5. Co-primary small-cluster inference: bracket-clustered and UTC-day-clustered
   95% percentile bootstraps (10,000 replicates; both must exclude zero), plus
   labelled secondary checks: exact/MC day-level sign-flip randomization p-value
   and textbook day-clustered Student-t interval with ``G - 1`` degrees of
   freedom (pure stdlib + numpy; no scipy required).

Strict blinding: Gate 0 and Gate 2 remain OPEN and no real watcher book
snapshot may be read without explicit unblinding approval. The real-data loader
raises ``BlindingError`` before touching any filesystem path.
"""

from __future__ import annotations

import gzip
import json
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from .event_roster import (
    COMPARATOR_RATE_DOLLARS,
    RATE_EVENT_DOLLARS,
    RATE_EVENT_RELATIVE,
)
from .pmdata_book import SCALE, to_tick
from .reward_watch import MATERIAL_RATE_DOLLARS
from .stacked_event_study import (
    BOOTSTRAP_REPLICATES,
    BOOTSTRAP_SEED,
    CI_PERCENTILES,
    CONTAMINATION_SECONDS,
    FILLABLE,
    INSUFFICIENT_DISPLAYED,
    INSUFFICIENT_RETAINED,
    INTERIOR_MID,
    MIN_CLUSTERS,
    MIN_COMPARATORS_PER_WINDOW,
    MIN_FAMILIES,
    MIN_TREATED_EVENTS,
    SIZE_EPSILON,
    SUPPRESSED,
    BlindingError,
    BookState,
    Snapshot,
    dumps,
    jsonable,
)

PIPELINE_VERSION = "watcher-snapshot-study-v1"
DRAFT_CARD_PATH = (
    "research/identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md"
)
PROPOSED_UPGRADE_PATH = (
    "research/decisions/2026-12-11-watcher-snapshot-design-upgrade-proposed.md"
)
SYNTHETIC_LABEL = "SYNTHETIC / BLIND DRY RUN \u2014 NOT REAL RESULTS"

# Poll-window timing definitions (seconds).
HOUR_SECONDS = 3600.0
PRE_WINDOW_START_HOURS = -2.5
PRE_WINDOW_END_HOURS = 0.0
PLACEBO_PRE_START_HOURS = -5.5
PLACEBO_PRE_END_HOURS = -3.0
POST_PRIMARY_START_HOURS = 0.5
POST_PRIMARY_END_HOURS = 3.5
POST_SECONDARY_HORIZONS = {
    "post_6_12h": (6.0, 12.0),
    "post_18_24h": (18.0, 24.0),
}
HORIZONS = ("post_primary", "post_6_12h", "post_18_24h")
PATH_OFFSETS = tuple(range(-6, 7))  # k in [-6, ..., -1, 0, +1, ..., +6]
PATH_MATCH_TOLERANCE_SECONDS = 1800.0
HOURLY_BRACKET_MAX_SECONDS = 5400.0

# Support, venue-wide, and sample-minimum parameters.
MIN_VALID_POLLS_IN_3 = 2
MIN_SUPPORT_FRACTION = 2.0 / 3.0
VENUE_WIDE_THRESHOLD = 0.25
SUPPORT_DIFF_GUARD = 0.10
MIN_BRACKETS = MIN_CLUSTERS  # 24
MIN_COMPARATORS_PER_BRACKET = MIN_COMPARATORS_PER_WINDOW  # 8
DECISION_TARGET_BRACKETS = 40
DECISION_TARGET_DAYS = 20

# Inference parameters (matching 2026-12-11-stacked-sample-close-and-inference.md).
BRACKET_BOOTSTRAP_SEED = BOOTSTRAP_SEED  # 20261127
DAY_BOOTSTRAP_SEED = 20261211
SIGN_FLIP_SEED = 20261212
SIGN_FLIP_ENUM_MAX_G = 20
SIGN_FLIP_MC_DRAWS = 100_000
SIGN_FLIP_TIE_RTOL = 1e-12

# Measurement parameters.
FIXED_WALK_SIZES = (100.0, 500.0, 1000.0, 2500.0)
MIN_SIZE_MULTIPLIERS = (2, 5)
OUT_OF_BAND_OUTER_STEP = 0.05
OUT_OF_BAND_OUTER_CAP = 0.10

# Outcome taxonomy separating first-stage compliance from executable liquidity.
COMPLIANCE_OUTCOMES = ("spread", "spread_ticks", "in_band_depth", "cost_q100")
EXECUTABLE_OUTCOMES = (
    "cost_q500",
    "cost_q1000",
    "cost_q2500",
    "cost_2x_min",
    "cost_5x_min",
    "out_of_band_depth",
)
FILLABLE_OUTCOMES = (
    "fillable_q100",
    "fillable_q500",
    "fillable_q1000",
    "fillable_q2500",
    "fillable_2x_min",
    "fillable_5x_min",
)
OUTCOMES = COMPLIANCE_OUTCOMES + EXECUTABLE_OUTCOMES + FILLABLE_OUTCOMES
PRIMARY_OUTCOME = "cost_q100"
WALK_KEYS = ("q100", "q500", "q1000", "q2500", "2x_min", "5x_min")

DIRECTIONS = ("cut", "increase")
EXPOSURE_TYPES = ("allocation_replacement", "sponsor_change", "in_place_drift")
EXPOSURE_STRATA = ("all_clean",) + EXPOSURE_TYPES
FEE_STRATA = ("fee", "no-fee")

# Strict Gamma structural allow-list (never keeps outcome-like or post-t0 fields).
GAMMA_STRUCTURAL_ALLOWLIST = frozenset(
    {
        "conditionId",
        "active",
        "closed",
        "outcomes",
        "clobTokenIds",
        "feesEnabled",
        "events",
        "orderPriceMinTickSize",
    }
)
GAMMA_EVENT_ALLOWLIST = frozenset({"id", "tags"})
GAMMA_TAG_ALLOWLIST = frozenset({"id", "label", "slug"})

# Keys that MUST NEVER appear in blind coverage inputs (book prices/sizes/quotes).
FORBIDDEN_BLIND_KEYS = frozenset(
    {
        "books",
        "bids",
        "asks",
        "price",
        "size",
        "spread",
        "mid",
        "bestBid",
        "bestAsk",
        "lastTradePrice",
        "outcomePrices",
    }
)

PLACEBO_RULE = (
    "pass only if the main contrast is non-zero with both co-primary 95% CIs "
    "(bracket-clustered and UTC-day-clustered) excluding zero, and |placebo| is "
    "strictly below both half the day-clustered CI half-width and half of "
    "|main estimate|; uninformative if main is zero or either co-primary CI "
    "includes zero"
)


@dataclass(frozen=True)
class WatcherToken:
    """One outcome token with its sequence of watcher snapshots across polls."""

    token_id: str
    outcome: str
    snapshots: tuple[Snapshot, ...]


@dataclass(frozen=True)
class WatcherMarket:
    """One market evaluated in a watcher poll bracket."""

    condition_id: str
    role: str  # "treated" | "comparator"
    event_family: str
    gamma: dict[str, Any]
    raw_before: dict[str, Any] | None
    raw_after: dict[str, Any] | None
    lifecycle_screen: str | None  # strict "pass" required for eligibility
    tokens: tuple[WatcherToken, ...]
    category: str | None = None
    volume24hr_pre_L: float | None = None


@dataclass(frozen=True)
class WatcherBracket:
    """One watcher poll bracket (L -> t0) and its surrounding poll history."""

    bracket_id: str
    poll_L: float
    poll_t0: float
    reward_polls: tuple[tuple[float, Mapping[str, Mapping[str, Any]]], ...]
    markets: tuple[WatcherMarket, ...]
    utc_day: str | None = None
    poll_cadence: str = "hourly"  # "hourly" | "sparse"
    candidate_families: frozenset[str] = frozenset()
    excluded_reason: str | None = None
    venue_before_markets: Mapping[str, Mapping[str, Any]] | None = None
    venue_after_markets: Mapping[str, Mapping[str, Any]] | None = None


def registered_parameters() -> dict[str, Any]:
    return dict(
        pipeline_version=PIPELINE_VERSION,
        draft_card_path=DRAFT_CARD_PATH,
        proposed_upgrade_path=PROPOSED_UPGRADE_PATH,
        rate_event_dollars=RATE_EVENT_DOLLARS,
        rate_event_relative=RATE_EVENT_RELATIVE,
        material_rate_dollars=MATERIAL_RATE_DOLLARS,
        comparator_rate_dollars=COMPARATOR_RATE_DOLLARS,
        contamination_seconds=CONTAMINATION_SECONDS,
        venue_wide_threshold=VENUE_WIDE_THRESHOLD,
        support_diff_guard=SUPPORT_DIFF_GUARD,
        pre_window_hours=[PRE_WINDOW_START_HOURS, PRE_WINDOW_END_HOURS],
        placebo_pre_window_hours=[PLACEBO_PRE_START_HOURS, PLACEBO_PRE_END_HOURS],
        post_primary_window_hours=[POST_PRIMARY_START_HOURS, POST_PRIMARY_END_HOURS],
        post_secondary_horizons={
            k: list(v) for k, v in POST_SECONDARY_HORIZONS.items()
        },
        path_offsets=list(PATH_OFFSETS),
        min_valid_polls_in_3=MIN_VALID_POLLS_IN_3,
        min_brackets=MIN_BRACKETS,
        min_treated_events=MIN_TREATED_EVENTS,
        min_families=MIN_FAMILIES,
        min_comparators_per_bracket=MIN_COMPARATORS_PER_BRACKET,
        decision_target_brackets=DECISION_TARGET_BRACKETS,
        decision_target_days=DECISION_TARGET_DAYS,
        bootstrap_replicates=BOOTSTRAP_REPLICATES,
        bracket_bootstrap_seed=BRACKET_BOOTSTRAP_SEED,
        day_bootstrap_seed=DAY_BOOTSTRAP_SEED,
        sign_flip_seed=SIGN_FLIP_SEED,
        sign_flip_enum_max_g=SIGN_FLIP_ENUM_MAX_G,
        sign_flip_mc_draws=SIGN_FLIP_MC_DRAWS,
        ci_percentiles=list(CI_PERCENTILES),
        fixed_walk_sizes=list(FIXED_WALK_SIZES),
        min_size_multipliers=list(MIN_SIZE_MULTIPLIERS),
        out_of_band_outer_step=OUT_OF_BAND_OUTER_STEP,
        out_of_band_outer_cap=OUT_OF_BAND_OUTER_CAP,
        interior_mid=list(INTERIOR_MID),
        price_scale=SCALE,
        compliance_outcomes=list(COMPLIANCE_OUTCOMES),
        executable_outcomes=list(EXECUTABLE_OUTCOMES),
        fillable_outcomes=list(FILLABLE_OUTCOMES),
        exposure_strata=list(EXPOSURE_STRATA),
        fee_strata=list(FEE_STRATA),
    )


# --------------------------------------------------------------------------
# 1. Strict blinding guard, coverage-only audit, and Gamma allow-list
# --------------------------------------------------------------------------


def require_unblind_approval(paths: Any, unblind_approved: bool) -> None:
    """Refuse any real-data path unless unblinding is explicitly approved.

    Touches ZERO filesystem state before raising so private or missing paths
    cannot leak through an ``exists()`` or ``stat()`` error.
    """
    if paths and not unblind_approved:
        raise BlindingError(
            "Real watcher snapshot paths were supplied without explicit "
            "unblinding approval. Gate 0 and Gate 2 remain OPEN and the "
            f"watcher-snapshot card ({DRAFT_CARD_PATH}) is not registered."
        )


def load_real_watcher_panel(paths: Any, *, unblind_approved: bool = False) -> Any:
    """Real-data entry point: raises BlindingError before touching disk."""
    require_unblind_approval(paths, unblind_approved)
    raise NotImplementedError(
        "Raw watcher-snapshot panel builder is intentionally not implemented "
        "until the design card is registered and independently reviewed."
    )


def _check_no_forbidden_keys(obj: Any, context: str) -> None:
    """Ensure a blind coverage input contains zero price/size/book-level fields."""
    if isinstance(obj, Mapping):
        for key, value in obj.items():
            if str(key) in FORBIDDEN_BLIND_KEYS:
                raise BlindingError(
                    f"Forbidden outcome/book key {key!r} found in blind "
                    f"coverage input ({context}). Never pass prices or sizes "
                    "into blind coverage audits."
                )
            _check_no_forbidden_keys(value, context)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _check_no_forbidden_keys(item, context)


def _parse_epoch(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        v = float(value)
        return v if math.isfinite(v) else None
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def _load_blind_reward_poll(entry: Path | str | Mapping[str, Any]) -> dict[str, Any]:
    """Read reward-table metadata only; refuse any book-snapshot path."""
    if isinstance(entry, Mapping):
        _check_no_forbidden_keys(entry, "reward_poll_record")
        payload = dict(entry)
    else:
        path = Path(entry)
        name = path.name.lower()
        if name.startswith("books-") or "books" in name:
            raise BlindingError(
                f"Refused book-snapshot path {path.name!r} inside "
                "audit_poll_coverage_blind. Only reward tables and "
                "presence/timing indices are allowed."
            )
        if path.suffix == ".gz":
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                payload = json.load(handle)
        else:
            payload = json.loads(path.read_text(encoding="utf-8"))
        _check_no_forbidden_keys(payload, path.name)

    fetched_at = payload.get("fetched_at")
    poll_epoch = _parse_epoch(
        payload.get("poll_epoch")
        if payload.get("poll_epoch") is not None
        else fetched_at
    )
    if poll_epoch is None:
        raise ValueError("Reward poll metadata lacks a valid fetched_at or poll_epoch")

    markets: dict[str, dict[str, Any]] = {}
    if isinstance(payload.get("markets"), Mapping):
        for cid, row in payload["markets"].items():
            markets[str(cid)] = dict(row)
    elif isinstance(payload.get("rows"), Sequence):
        for row in payload["rows"]:
            cid = row.get("condition_id")
            if cid is not None:
                markets[str(cid)] = dict(row)
    else:
        raise ValueError("Reward poll metadata lacks 'markets' or 'rows'")

    return dict(
        fetched_at=str(fetched_at) if fetched_at is not None else str(poll_epoch),
        poll_epoch=poll_epoch,
        rewards_fetch_finished_epoch=_parse_epoch(
            payload.get("fetch_finished_epoch")
            if payload.get("fetch_finished_epoch") is not None
            else payload.get("rewards_fetch_finished_epoch")
        ),
        markets=markets,
    )


def audit_poll_coverage_blind(
    reward_poll_paths: Sequence[Path | str | Mapping[str, Any]],
    book_presence_index: Mapping[str, Mapping[str, Any]],
    *,
    venue_wide_threshold: float = VENUE_WIDE_THRESHOLD,
) -> dict[str, Any]:
    """Compute token snapshot availability, fetch lags, and venue-wide flags.

    STRICTLY BLIND: inspects reward-table metadata and presence/timing entries
    only. Refuses any ``books-*`` path or any payload containing price, size,
    bid, ask, spread, or quote keys with ``BlindingError``.
    """
    _check_no_forbidden_keys(book_presence_index, "book_presence_index")
    polls = [_load_blind_reward_poll(p) for p in reward_poll_paths]
    polls.sort(key=lambda r: r["poll_epoch"])

    poll_rows = []
    all_lags: list[float] = []
    token_lags: list[float] = []
    availabilities: list[float] = []
    missing_timing_polls = 0
    inconsistent_timing_polls = 0

    for poll in polls:
        stamp = poll["fetched_at"]
        presence = book_presence_index.get(stamp)
        if presence is None:
            poll_rows.append(
                dict(
                    fetched_at=stamp,
                    poll_epoch=poll["poll_epoch"],
                    rewarded_markets=len(poll["markets"]),
                    book_index_present=False,
                    tokens_requested=None,
                    tokens_present=None,
                    token_availability=None,
                    poll_fetch_lag_seconds=None,
                    token_lag_median_seconds=None,
                    timing_status="missing_book_index",
                )
            )
            missing_timing_polls += 1
            continue

        req = presence.get("tokens_requested")
        present = presence.get("tokens_present")
        if present is None and isinstance(presence.get("token_received_epochs"), Mapping):
            present = len(presence["token_received_epochs"])
        availability = (
            float(present) / float(req)
            if req is not None and present is not None and req > 0
            else None
        )
        if availability is not None:
            availabilities.append(availability)

        rew_done = _parse_epoch(
            presence.get("rewards_fetch_finished_epoch")
            if presence.get("rewards_fetch_finished_epoch") is not None
            else poll["rewards_fetch_finished_epoch"]
        )
        book_start = _parse_epoch(presence.get("books_fetch_started_epoch"))
        book_done = _parse_epoch(presence.get("books_fetch_finished_epoch"))
        ref_book = book_start if book_start is not None else book_done

        poll_lag = None
        timing_status = "ok"
        if rew_done is None or ref_book is None:
            timing_status = "timing_unknown"
            missing_timing_polls += 1
        elif ref_book < rew_done:
            timing_status = "timing_inconsistent"
            inconsistent_timing_polls += 1
            poll_lag = ref_book - rew_done
        else:
            poll_lag = ref_book - rew_done
            all_lags.append(poll_lag)

        per_token = presence.get("token_received_epochs")
        poll_token_lags = []
        if isinstance(per_token, Mapping) and rew_done is not None:
            for ts_val in per_token.values():
                ep = _parse_epoch(ts_val)
                if ep is not None and ep >= rew_done:
                    lag = ep - rew_done
                    poll_token_lags.append(lag)
                    token_lags.append(lag)

        poll_rows.append(
            dict(
                fetched_at=stamp,
                poll_epoch=poll["poll_epoch"],
                rewarded_markets=len(poll["markets"]),
                book_index_present=True,
                tokens_requested=int(req) if req is not None else None,
                tokens_present=int(present) if present is not None else None,
                token_availability=availability,
                poll_fetch_lag_seconds=poll_lag,
                token_lag_median_seconds=(
                    float(np.median(poll_token_lags)) if poll_token_lags else None
                ),
                timing_status=timing_status,
            )
        )

    brackets = []
    for before, after in zip(polls, polls[1:]):
        gap_seconds = after["poll_epoch"] - before["poll_epoch"]
        share_change = venue_rate_change_share(before["markets"], after["markets"])
        vw = is_venue_wide_bracket(
            before["markets"], after["markets"], threshold=venue_wide_threshold
        )
        brackets.append(
            dict(
                poll_L=before["fetched_at"],
                poll_t0=after["fetched_at"],
                bracket_seconds=gap_seconds,
                cadence=(
                    "hourly" if gap_seconds <= HOURLY_BRACKET_MAX_SECONDS else "sparse"
                ),
                venue_rate_change_share=share_change,
                venue_wide=vw,
            )
        )

    return dict(
        mode="blind_coverage_only",
        outcomes_read=False,
        polls_audited=len(polls),
        brackets_audited=len(brackets),
        venue_wide_brackets=sum(b["venue_wide"] for b in brackets),
        hourly_brackets=sum(b["cadence"] == "hourly" for b in brackets),
        sparse_brackets=sum(b["cadence"] == "sparse" for b in brackets),
        missing_timing_polls=missing_timing_polls,
        inconsistent_timing_polls=inconsistent_timing_polls,
        token_availability_summary=_summary_stats(availabilities),
        poll_fetch_lag_seconds=_summary_stats(all_lags),
        token_fetch_lag_seconds=_summary_stats(token_lags),
        polls=poll_rows,
        brackets=brackets,
    )


def whitelist_gamma_metadata(gamma: Mapping[str, Any] | None) -> dict[str, Any]:
    """Strip EVERY outcome-like and post-t0 field from a Gamma market dict.

    Uses a strict structural allow-list rather than a deny-list so that
    ``bestBid``, ``bestAsk``, ``spread``, ``lastTradePrice``,
    ``oneHourPriceChange``, ``liquidity*``, ``competitive``, ``volume*``,
    ``outcomePrices``, and any future market-state fields can never survive.
    """
    if not isinstance(gamma, Mapping):
        return {}
    out: dict[str, Any] = {}
    for key in GAMMA_STRUCTURAL_ALLOWLIST:
        if key not in gamma:
            continue
        if key == "events":
            raw_events = gamma.get("events")
            clean_events = []
            if isinstance(raw_events, Sequence) and not isinstance(
                raw_events, (str, bytes)
            ):
                for ev in raw_events:
                    if not isinstance(ev, Mapping):
                        continue
                    clean_ev: dict[str, Any] = {}
                    if "id" in ev:
                        clean_ev["id"] = ev["id"]
                    if "tags" in ev:
                        raw_tags = ev.get("tags")
                        clean_tags = []
                        if isinstance(raw_tags, Sequence) and not isinstance(
                            raw_tags, (str, bytes)
                        ):
                            for tag in raw_tags:
                                if isinstance(tag, Mapping):
                                    clean_tags.append(
                                        {
                                            tk: tag[tk]
                                            for tk in GAMMA_TAG_ALLOWLIST
                                            if tk in tag
                                        }
                                    )
                                elif isinstance(tag, str):
                                    clean_tags.append(tag)
                        clean_ev["tags"] = clean_tags
                    clean_events.append(clean_ev)
            out["events"] = clean_events
        else:
            out[key] = gamma[key]
    return out


# --------------------------------------------------------------------------
# 2. Exposure classification & venue-wide exclusion (Referee A2, A4, A5)
# --------------------------------------------------------------------------


def _finite_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    v = float(val)
    if not math.isfinite(v):
        raise ValueError(f"Non-finite numeric value: {val!r}")
    return v


def _extract_reward_components(row: Mapping[str, Any]) -> dict[str, Any]:
    """Parse native, sponsored, total daily rates, rules, and config start dates."""
    configs = row.get("rewards_config") or []
    config_sum = sum(_finite_float(c.get("rate_per_day"), 0.0) for c in configs)
    if row.get("native_daily_rate") is not None:
        native = _finite_float(row["native_daily_rate"])
    elif row.get("rate_per_day") is not None:
        native = _finite_float(row["rate_per_day"])
    else:
        native = config_sum

    sponsored = _finite_float(row.get("sponsored_daily_rate"), 0.0)
    if row.get("total_daily_rate") is not None:
        total = _finite_float(row["total_daily_rate"])
    else:
        total = native + sponsored

    if configs:
        start_dates = tuple(c.get("start_date") for c in configs)
    elif "start_date" in row:
        start_dates = (row.get("start_date"),)
    else:
        start_dates = ()

    return dict(
        native=native,
        sponsored=sponsored,
        total=total,
        max_spread=row.get("rewards_max_spread"),
        min_size=row.get("rewards_min_size"),
        config_count=len(configs),
        start_dates=start_dates,
    )


def classify_rate_event(
    before_row: Mapping[str, Any] | None,
    after_row: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Classify a large reward-rate event into one of three exposure types.

    A qualifying large rate event requires:
    * unchanged ``rewards_max_spread`` and ``rewards_min_size``;
    * prior daily rate > 0;
    * total rate move ``|delta| >= $25/day`` and ``>= 20%`` of prior rate.

    Classifications:
    * ``"sponsor_change"`` — ``sponsored_daily_rate`` moved by at least
      ``$25/day`` and ``>= 20%`` (relative to prior sponsored rate if > 0, else
      relative to prior total rate), and dominates any concurrent native move.
    * ``"allocation_replacement"`` — config ``start_date`` changed (or config
      was added/removed), representing a discrete batch/reallocation event.
    * ``"in_place_drift"`` — same ``start_date``, native rate changed in place.
    """
    if before_row is None or after_row is None:
        return None
    try:
        b = _extract_reward_components(before_row)
        a = _extract_reward_components(after_row)
    except (TypeError, ValueError):
        return None

    if b["max_spread"] != a["max_spread"] or b["min_size"] != a["min_size"]:
        return None

    total_before, total_after = b["total"], a["total"]
    if total_before <= 0:
        return None

    total_delta = total_after - total_before
    abs_total = abs(total_delta)
    if (
        abs_total + 1e-12 < RATE_EVENT_DOLLARS
        or abs_total + 1e-12 < RATE_EVENT_RELATIVE * total_before
    ):
        return None

    native_delta = a["native"] - b["native"]
    sponsored_delta = a["sponsored"] - b["sponsored"]
    abs_native = abs(native_delta)
    abs_sponsored = abs(sponsored_delta)

    sponsor_ref = b["sponsored"] if b["sponsored"] > 0 else total_before
    sponsor_large = (
        abs_sponsored + 1e-12 >= RATE_EVENT_DOLLARS
        and abs_sponsored + 1e-12 >= RATE_EVENT_RELATIVE * sponsor_ref
    )
    native_material = abs_native + 1e-12 >= MATERIAL_RATE_DOLLARS

    start_date_changed = (
        b["config_count"] != a["config_count"] or b["start_dates"] != a["start_dates"]
    )

    mixed_components = bool(sponsor_large and native_material)
    if sponsor_large and (not native_material or abs_sponsored >= abs_native):
        exposure_type = "sponsor_change"
    elif start_date_changed:
        exposure_type = "allocation_replacement"
    else:
        exposure_type = "in_place_drift"

    return dict(
        exposure_type=exposure_type,
        direction="cut" if total_delta < 0 else "increase",
        rate_before=total_before,
        rate_after=total_after,
        rate_change=total_delta,
        abs_rate_change=abs_total,
        relative_change=total_delta / total_before,
        native_before=b["native"],
        native_after=a["native"],
        native_change=native_delta,
        sponsored_before=b["sponsored"],
        sponsored_after=a["sponsored"],
        sponsored_change=sponsored_delta,
        start_date_changed=start_date_changed,
        mixed_components=mixed_components,
    )


def material_including_sponsor(
    before_row: Mapping[str, Any], after_row: Mapping[str, Any]
) -> bool:
    """True when rules changed or native, sponsored, or total rate moved >= $5."""
    b = _extract_reward_components(before_row)
    a = _extract_reward_components(after_row)
    if b["max_spread"] != a["max_spread"] or b["min_size"] != a["min_size"]:
        return True
    return (
        abs(a["native"] - b["native"]) + 1e-12 >= MATERIAL_RATE_DOLLARS
        or abs(a["sponsored"] - b["sponsored"]) + 1e-12 >= MATERIAL_RATE_DOLLARS
        or abs(a["total"] - b["total"]) + 1e-12 >= MATERIAL_RATE_DOLLARS
    )


def is_stable_comparator(
    before_row: Mapping[str, Any] | None, after_row: Mapping[str, Any] | None
) -> bool:
    """True when rules are unchanged and native/sponsored/total each move < $5."""
    if before_row is None or after_row is None:
        return False
    try:
        b = _extract_reward_components(before_row)
        a = _extract_reward_components(after_row)
    except (TypeError, ValueError):
        return False
    if b["max_spread"] != a["max_spread"] or b["min_size"] != a["min_size"]:
        return False
    return (
        abs(a["native"] - b["native"]) < COMPARATOR_RATE_DOLLARS
        and abs(a["sponsored"] - b["sponsored"]) < COMPARATOR_RATE_DOLLARS
        and abs(a["total"] - b["total"]) < COMPARATOR_RATE_DOLLARS
    )


def _venue_row_rate(row: Mapping[str, Any]) -> float:
    if row.get("rate_per_day") is not None:
        return _finite_float(row["rate_per_day"])
    if row.get("native_daily_rate") is not None:
        return _finite_float(row["native_daily_rate"])
    configs = row.get("rewards_config") or []
    if configs:
        return sum(_finite_float(c.get("rate_per_day"), 0.0) for c in configs)
    return _finite_float(row.get("total_daily_rate"), 0.0)


def _iter_market_rows(
    markets: Mapping[str, Mapping[str, Any]] | Sequence[Mapping[str, Any]],
) -> Sequence[Mapping[str, Any]]:
    if isinstance(markets, Mapping):
        return list(markets.values())
    return list(markets)


def venue_rate_change_share(
    before_markets: Mapping[str, Mapping[str, Any]] | Sequence[Mapping[str, Any]],
    after_markets: Mapping[str, Mapping[str, Any]] | Sequence[Mapping[str, Any]],
) -> float | None:
    """Relative change in total displayed ``rate_per_day`` across all rewarded markets."""
    low = sum(_venue_row_rate(r) for r in _iter_market_rows(before_markets))
    high = sum(_venue_row_rate(r) for r in _iter_market_rows(after_markets))
    if low <= 0:
        return None
    return (high - low) / low


def is_venue_wide_bracket(
    before_markets: Mapping[str, Mapping[str, Any]] | Sequence[Mapping[str, Any]],
    after_markets: Mapping[str, Mapping[str, Any]] | Sequence[Mapping[str, Any]],
    threshold: float = VENUE_WIDE_THRESHOLD,
) -> bool:
    """Owner's 25% venue-wide exclusion rule (both directions, exact boundary inclusive)."""
    low = sum(_venue_row_rate(r) for r in _iter_market_rows(before_markets))
    high = sum(_venue_row_rate(r) for r in _iter_market_rows(after_markets))
    if low <= 0:
        return False
    return abs(high - low) + 1e-12 * low >= threshold * low


# --------------------------------------------------------------------------
# 3. Book-state measures: Compliance vs. Executable Liquidity (exact integer ticks)
# --------------------------------------------------------------------------


def _validate_side_ticks(
    levels: Sequence[tuple[float, float]], name: str, descending: bool
) -> list[tuple[int, float]]:
    out: list[tuple[int, float]] = []
    previous: int | None = None
    for price, size in levels:
        if not (math.isfinite(price) and 0.0 < price < 1.0):
            raise ValueError(f"{name} price {price!r} outside (0, 1)")
        if not (math.isfinite(size) and size > 0.0):
            raise ValueError(f"{name} size {size!r} is not positive and finite")
        tick = to_tick(price)
        if previous is not None and (
            tick >= previous if descending else tick <= previous
        ):
            raise ValueError(f"{name} levels are duplicated or not best-first")
        previous = tick
        out.append((tick, float(size)))
    return out


def _walk_exact(
    levels: Sequence[tuple[int, float]], q: float, complete: bool
) -> tuple[float | None, str]:
    """Walk sorted integer-tick levels for ``q`` shares; return avg tick and status."""
    remaining = float(q)
    weighted_ticks = 0.0
    for tick, size in levels:
        take = min(size, remaining)
        weighted_ticks += tick * take
        remaining -= take
        if remaining <= SIZE_EPSILON:
            return weighted_ticks / float(q), FILLABLE
    return None, (INSUFFICIENT_DISPLAYED if complete else INSUFFICIENT_RETAINED)


def watcher_state_measures(
    state: BookState,
    *,
    band: float | None = None,
    min_size: float | None = None,
    tick_size: float | None = None,
    fixed_sizes: Sequence[float] = FIXED_WALK_SIZES,
    min_size_multipliers: Sequence[int] = MIN_SIZE_MULTIPLIERS,
    outer_step: float = OUT_OF_BAND_OUTER_STEP,
    outer_cap: float = OUT_OF_BAND_OUTER_CAP,
) -> dict[str, Any]:
    """Compute displayed compliance and executable liquidity metrics for one state.

    Uses exact doubled-tick integer math (``SCALE = 10_000``) and strictly
    respects top-20 retained-prefix semantics (``bids_complete``,
    ``asks_complete``). Missing walks or unmeasurable bands return ``None``
    (never zero) with explicit status flags (``insufficient_retained_depth`` vs
    ``insufficient_displayed_depth``). Corrupt levels raise ``ValueError``.
    """
    bids = _validate_side_ticks(state.bids, "bid", descending=True)
    asks = _validate_side_ticks(state.asks, "ask", descending=False)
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

    walk_specs: list[tuple[str, float | None]] = [
        (f"q{int(round(q))}", float(q)) for q in fixed_sizes
    ]
    valid_min = (
        float(min_size)
        if min_size is not None and math.isfinite(float(min_size)) and float(min_size) > 0
        else None
    )
    for mult in min_size_multipliers:
        walk_specs.append((f"{mult}x_min", mult * valid_min if valid_min else None))

    out: dict[str, Any] = dict(
        status=status,
        mid=None,
        spread=None,
        spread_ticks=None,
        in_band_depth=None,
        in_band_depth_bid=None,
        in_band_depth_ask=None,
        in_band_measurable_bid=False,
        in_band_measurable_ask=False,
        out_of_band_depth=None,
        out_of_band_depth_bid=None,
        out_of_band_depth_ask=None,
        out_of_band_measurable_bid=False,
        out_of_band_measurable_ask=False,
        out_of_band_outer_edge=None,
        walks={},
    )
    for key, q_val in walk_specs:
        out["walks"][key] = dict(
            q=q_val,
            c_buy=None,
            c_sell=None,
            cost=None,
            status_buy=None,
            status_sell=None,
        )

    if status != "valid":
        return out

    best_bid, best_ask = bids[0][0], asks[0][0]
    mid2 = best_bid + best_ask  # exact doubled-tick integer
    spread_int = best_ask - best_bid
    out["mid"] = mid2 / (2.0 * SCALE)
    out["spread"] = spread_int / SCALE

    if tick_size is not None:
        ts = float(tick_size)
        if not (math.isfinite(ts) and 0.0 < ts < 1.0):
            raise ValueError(f"Invalid tick_size {tick_size!r}")
        market_tick = to_tick(ts)
        if market_tick <= 0:
            raise ValueError(f"tick_size {tick_size!r} below SCALE precision")
        out["spread_ticks"] = spread_int / market_tick

    for key, q_val in walk_specs:
        if q_val is None:
            continue
        avg_buy, status_buy = _walk_exact(asks, q_val, state.asks_complete)
        avg_sell, status_sell = _walk_exact(bids, q_val, state.bids_complete)
        c_buy = (
            (2.0 * avg_buy - mid2) / (2.0 * SCALE) if avg_buy is not None else None
        )
        c_sell = (
            (mid2 - 2.0 * avg_sell) / (2.0 * SCALE) if avg_sell is not None else None
        )
        cost = (
            (c_buy + c_sell) / 2.0
            if c_buy is not None and c_sell is not None
            else None
        )
        out["walks"][key] = dict(
            q=q_val,
            c_buy=c_buy,
            c_sell=c_sell,
            cost=cost,
            status_buy=status_buy,
            status_sell=status_sell,
        )

    if band is not None:
        band_f = float(band)
        if not (math.isfinite(band_f) and band_f > 0.0):
            raise ValueError(f"Invalid reward band {band!r}")
        delta2 = 2 * to_tick(band_f)

        # In-band depth: |p - mid| <= band  <=>  2*t >= mid2 - delta2 (bids),
        #                                        2*t <= mid2 + delta2 (asks).
        in_bid_ok = state.bids_complete or (2 * bids[-1][0] <= mid2 - delta2)
        in_ask_ok = state.asks_complete or (2 * asks[-1][0] >= mid2 + delta2)
        out["in_band_measurable_bid"] = in_bid_ok
        out["in_band_measurable_ask"] = in_ask_ok
        if in_bid_ok:
            out["in_band_depth_bid"] = float(
                sum(s for t, s in bids if 2 * t >= mid2 - delta2)
            )
        if in_ask_ok:
            out["in_band_depth_ask"] = float(
                sum(s for t, s in asks if 2 * t <= mid2 + delta2)
            )
        if in_bid_ok and in_ask_ok:
            out["in_band_depth"] = (
                out["in_band_depth_bid"] + out["in_band_depth_ask"]
            ) / 2.0

        # Out-of-band depth: band < |p - mid| <= min(band + outer_step, outer_cap).
        outer_edge = min(band_f + outer_step, outer_cap)
        outer2 = 2 * to_tick(outer_edge)
        if outer2 > delta2:
            out["out_of_band_outer_edge"] = outer2 / (2.0 * SCALE)
            oob_bid_ok = state.bids_complete or (2 * bids[-1][0] <= mid2 - outer2)
            oob_ask_ok = state.asks_complete or (2 * asks[-1][0] >= mid2 + outer2)
            out["out_of_band_measurable_bid"] = oob_bid_ok
            out["out_of_band_measurable_ask"] = oob_ask_ok
            if oob_bid_ok:
                out["out_of_band_depth_bid"] = float(
                    sum(
                        s
                        for t, s in bids
                        if mid2 - outer2 <= 2 * t < mid2 - delta2
                    )
                )
            if oob_ask_ok:
                out["out_of_band_depth_ask"] = float(
                    sum(
                        s
                        for t, s in asks
                        if mid2 + delta2 < 2 * t <= mid2 + outer2
                    )
                )
            if oob_bid_ok and oob_ask_ok:
                out["out_of_band_depth"] = (
                    out["out_of_band_depth_bid"] + out["out_of_band_depth_ask"]
                ) / 2.0

    return out


# --------------------------------------------------------------------------
# 4. Exact small-cluster & co-primary inference (stdlib + numpy only)
# --------------------------------------------------------------------------


def _betacf(a: float, b: float, x: float) -> float:
    """Modified Lentz continued fraction for the incomplete beta function."""
    max_iter = 200
    eps = 3e-15
    fpmin = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            return h
    return h


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b) to <1e-13 accuracy."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    bt = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_cdf(t_val: float, df: int | float) -> float:
    """Exact Student-t cumulative distribution function for df >= 1."""
    if df < 1:
        raise ValueError(f"Degrees of freedom must be >= 1, got {df}")
    if not math.isfinite(t_val):
        return 1.0 if t_val > 0 else 0.0
    if t_val == 0.0:
        return 0.5
    nu = float(df)
    x = nu / (nu + t_val * t_val)
    ib = _regularized_incomplete_beta(nu / 2.0, 0.5, x)
    return 1.0 - 0.5 * ib if t_val > 0.0 else 0.5 * ib


def student_t_quantile(p: float, df: int | float) -> float:
    """Exact Student-t inverse CDF (quantile) accurate to <1e-12 for df >= 1."""
    if not (0.0 < p < 1.0):
        raise ValueError(f"Probability must be in (0, 1), got {p}")
    if df < 1:
        raise ValueError(f"Degrees of freedom must be >= 1, got {df}")
    if p == 0.5:
        return 0.0
    if p < 0.5:
        return -student_t_quantile(1.0 - p, df)
    low, high = 0.0, 1.0
    while student_t_cdf(high, df) < p:
        high *= 2.0
    for _ in range(90):
        mid = 0.5 * (low + high)
        if student_t_cdf(mid, df) < p:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


def bracket_bootstrap_ci(
    contrasts: Sequence[float],
    replicates: int = BOOTSTRAP_REPLICATES,
    seed: int = BRACKET_BOOTSTRAP_SEED,
) -> tuple[float, float]:
    """Co-primary interval 1: 95% percentile bootstrap over brackets."""
    arr = np.asarray(contrasts, dtype=float)
    if arr.size == 0:
        raise ValueError("Cannot bootstrap empty contrasts")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(replicates, arr.size))
    means = arr[idx].mean(axis=1)
    low, high = np.percentile(means, CI_PERCENTILES, method="linear")
    return float(low), float(high)


def day_bootstrap_ci(
    contrasts: Sequence[float],
    utc_days: Sequence[str],
    replicates: int = BOOTSTRAP_REPLICATES,
    seed: int = DAY_BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Co-primary interval 2: 95% percentile bootstrap over UTC days of t0.

    Matches Rule C of ``2026-12-11-stacked-sample-close-and-inference.md``:
    draws ``G`` days with replacement; each drawn day brings all of its
    brackets; replicate value is total contrast sum divided by total bracket
    count drawn.
    """
    if len(contrasts) != len(utc_days) or not contrasts:
        raise ValueError("contrasts and utc_days must be non-empty and equal length")
    by_day: dict[str, list[float]] = {}
    for val, day in zip(contrasts, utc_days):
        by_day.setdefault(str(day), []).append(float(val))
    days_sorted = sorted(by_day)
    day_sums = np.array([sum(by_day[d]) for d in days_sorted], dtype=float)
    day_counts = np.array([len(by_day[d]) for d in days_sorted], dtype=float)
    g = len(days_sorted)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(replicates, g))
    rep_means = day_sums[idx].sum(axis=1) / day_counts[idx].sum(axis=1)
    low, high = np.percentile(rep_means, CI_PERCENTILES, method="linear")
    counts_list = [int(c) for c in day_counts]
    return dict(
        ci95=[float(low), float(high)],
        G=g,
        brackets_per_day=dict(
            min=min(counts_list),
            median=float(np.median(counts_list)),
            max=max(counts_list),
        ),
        replicates=replicates,
        seed=seed,
        method="day_cluster_percentile_numpy_linear",
    )


def ci_excludes_zero(ci: Sequence[float] | None) -> bool:
    """True strictly when both endpoints share a sign (0.0 counts as including zero)."""
    if ci is None or len(ci) != 2:
        return False
    low, high = float(ci[0]), float(ci[1])
    return low > 0.0 or high < 0.0


def day_sign_flip_pvalue(
    contrasts: Sequence[float],
    utc_days: Sequence[str],
    *,
    mc_draws: int = SIGN_FLIP_MC_DRAWS,
    seed: int = SIGN_FLIP_SEED,
    enum_max_g: int = SIGN_FLIP_ENUM_MAX_G,
) -> dict[str, Any]:
    """Secondary small-sample check 1: day-level sign-flip randomization p-value.

    Matches Rule F of ``2026-12-11-stacked-sample-close-and-inference.md``:
    * Exact enumeration over all ``2^G`` sign vectors when ``G <= 20``;
    * ``100,000`` Monte Carlo draws with seed ``20261212`` when ``G > 20`` with
      ``p = (1 + count) / (mc_draws + 1)``.
    """
    if len(contrasts) != len(utc_days) or not contrasts:
        raise ValueError("contrasts and utc_days must be non-empty and equal length")
    by_day: dict[str, list[float]] = {}
    for val, day in zip(contrasts, utc_days):
        by_day.setdefault(str(day), []).append(float(val))
    days_sorted = sorted(by_day)
    day_sums = np.array([sum(by_day[d]) for d in days_sorted], dtype=float)
    n_brackets = float(len(contrasts))
    g = len(days_sorted)

    obs_t = float(day_sums.sum() / n_brackets)
    abs_t = abs(obs_t)
    threshold = abs_t - SIGN_FLIP_TIE_RTOL * max(1.0, abs_t)

    if g <= enum_max_g:
        g_hi = g // 2

        def _all_signed_sums(vec: np.ndarray) -> np.ndarray:
            k = vec.size
            if k == 0:
                return np.array([0.0], dtype=float)
            bits = (
                (np.arange(1 << k, dtype=np.uint32)[:, None] >> np.arange(k)) & 1
            ).astype(np.int8)
            signs = 2 * bits - 1
            return signs @ vec

        sums_hi = _all_signed_sums(day_sums[:g_hi])
        sums_lo = _all_signed_sums(day_sums[g_hi:])
        # Broadcast (2^g_hi, 2^g_lo): at most 1024 x 1024 = 1M entries for G <= 20.
        t_stars = np.abs(sums_hi[:, None] + sums_lo[None, :]) / n_brackets
        hits = int(np.count_nonzero(t_stars >= threshold))
        total = 1 << g
        p_val = hits / total
        return dict(
            label="sign-flip check (secondary)",
            p_value=float(p_val),
            G=g,
            method="exact_enumeration",
            draws=total,
            min_possible_p=float(2.0 / total),
            seed=None,
        )

    rng = np.random.default_rng(seed)
    chunk = 25_000
    hits = 0
    done = 0
    while done < mc_draws:
        take = min(chunk, mc_draws - done)
        signs = rng.integers(0, 2, size=(take, g), dtype=np.int8) * 2 - 1
        t_stars = np.abs(signs @ day_sums) / n_brackets
        hits += int(np.count_nonzero(t_stars >= threshold))
        done += take
    p_val = (1 + hits) / (mc_draws + 1)
    return dict(
        label="sign-flip check (secondary)",
        p_value=float(p_val),
        G=g,
        method="monte_carlo",
        draws=mc_draws,
        min_possible_p=float(1.0 / (mc_draws + 1)),
        seed=seed,
    )


def day_t_interval(
    contrasts: Sequence[float],
    utc_days: Sequence[str],
    *,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Secondary small-sample check 2: textbook day-clustered t_{G-1} interval.

    Uses the standard CR1 cluster-robust variance estimator around the
    unweighted bracket mean ``theta = (1/N) sum_b c_b``:
        ``Var_CR1(theta) = (G / (G - 1)) * (1 / N^2) * sum_d (S_d - n_d * theta)^2``.
    When every day holds the same number of brackets, this equals ``s^2 / G``
    identically. Critical value uses exact Student-t with ``G - 1`` df.
    """
    if len(contrasts) != len(utc_days) or not contrasts:
        raise ValueError("contrasts and utc_days must be non-empty and equal length")
    by_day: dict[str, list[float]] = {}
    for val, day in zip(contrasts, utc_days):
        by_day.setdefault(str(day), []).append(float(val))
    g = len(by_day)
    n_brackets = float(len(contrasts))
    theta = float(sum(contrasts) / n_brackets)
    df = g - 1
    if df < 1:
        return dict(
            label="day-clustered t_{G-1} interval (secondary)",
            G=g,
            df=df,
            se=None,
            t_crit=None,
            ci95=None,
            p_value=None,
        )
    u_sq = sum(
        (sum(vals) - len(vals) * theta) ** 2 for vals in by_day.values()
    )
    var_cr1 = (g / df) * u_sq / (n_brackets * n_brackets)
    se = math.sqrt(max(0.0, var_cr1))
    t_crit = student_t_quantile(1.0 - alpha / 2.0, df)
    low, high = theta - t_crit * se, theta + t_crit * se
    if se > 0.0:
        t_stat = abs(theta) / se
        p_val = 2.0 * (1.0 - student_t_cdf(t_stat, df))
    else:
        p_val = 0.0 if theta != 0.0 else 1.0
    return dict(
        label="day-clustered t_{G-1} interval (secondary)",
        G=g,
        df=df,
        se=float(se),
        t_crit=float(t_crit),
        ci95=[float(low), float(high)],
        p_value=float(p_val),
    )


# --------------------------------------------------------------------------
# 5. Lee-style non-parametric trimming bounds (Referee B3 sensitivity)
# --------------------------------------------------------------------------


def _trimmed_tail_means(values: Sequence[float], keep_fraction: float) -> tuple[float, float]:
    """Exact fractional lower and upper kept-tail means for empirical trimming."""
    ordered = sorted(float(v) for v in values)
    n = len(ordered)
    if n == 0:
        raise ValueError("Cannot trim empty array")
    keep = min(max(float(keep_fraction), 0.0), 1.0)
    m = keep * n
    if m <= 0.0:
        return ordered[0], ordered[-1]
    if m >= n:
        mean_all = sum(ordered) / n
        return mean_all, mean_all

    def _keep_lowest(seq: list[float], mass: float) -> float:
        k = int(math.floor(mass))
        rem = mass - k
        total = sum(seq[:k])
        if k < len(seq) and rem > 0.0:
            total += rem * seq[k]
        return total / mass

    lower_mean = _keep_lowest(ordered, m)
    upper_mean = _keep_lowest(list(reversed(ordered)), m)
    return lower_mean, upper_mean


def lee_trimming_bounds(
    treated_observed: Sequence[float],
    treated_eligible: int,
    comparator_observed: Sequence[float],
    comparator_eligible: int,
) -> dict[str, Any]:
    """Lee (2009) style non-parametric trimming bounds for differential support.

    Trims the higher-support group by the excess support fraction ``q`` so both
    groups share the same effective selection rate, yielding worst-case lower
    and upper bounds on ``E[Y_T] - E[Y_C]`` under monotonicity of selection.
    """
    n_t = len(treated_observed)
    n_c = len(comparator_observed)
    if (
        treated_eligible <= 0
        or comparator_eligible <= 0
        or n_t == 0
        or n_c == 0
    ):
        return dict(
            lower=None,
            upper=None,
            trimmed_group=None,
            trim_fraction=None,
            p_treated=n_t / treated_eligible if treated_eligible > 0 else None,
            p_comparator=(
                n_c / comparator_eligible if comparator_eligible > 0 else None
            ),
        )
    p_t = n_t / treated_eligible
    p_c = n_c / comparator_eligible
    mean_t = float(sum(treated_observed) / n_t)
    mean_c = float(sum(comparator_observed) / n_c)

    if abs(p_t - p_c) <= 1e-12:
        diff = mean_t - mean_c
        return dict(
            lower=diff,
            upper=diff,
            trimmed_group="none",
            trim_fraction=0.0,
            p_treated=p_t,
            p_comparator=p_c,
        )
    if p_c > p_t:
        # Comparators have higher support (e.g. cut markets thinned out).
        keep = p_t / p_c
        trim_frac = 1.0 - keep
        c_low, c_high = _trimmed_tail_means(comparator_observed, keep)
        return dict(
            lower=mean_t - c_high,
            upper=mean_t - c_low,
            trimmed_group="comparator",
            trim_fraction=trim_frac,
            p_treated=p_t,
            p_comparator=p_c,
        )
    # Treated has higher support.
    keep = p_c / p_t
    trim_frac = 1.0 - keep
    t_low, t_high = _trimmed_tail_means(treated_observed, keep)
    return dict(
        lower=t_low - mean_c,
        upper=t_high - mean_c,
        trimmed_group="treated",
        trim_fraction=trim_frac,
        p_treated=p_t,
        p_comparator=p_c,
    )


# --------------------------------------------------------------------------
# 6. Non-outcome screens (contamination + whitelisted Gamma + lifecycle)
# --------------------------------------------------------------------------


def watcher_contamination_screen(
    condition_id: str, bracket: WatcherBracket
) -> str:
    """±24h material-change screen including native AND sponsor rate moves."""
    polls = sorted(bracket.reward_polls, key=lambda p: p[0])
    times = [p[0] for p in polls]
    if bracket.poll_L not in times or bracket.poll_t0 not in times:
        raise ValueError("poll_L and poll_t0 must both appear in reward_polls")
    start = bracket.poll_L - CONTAMINATION_SECONDS
    end = bracket.poll_t0 + CONTAMINATION_SECONDS

    def _contaminated(pairs: list[tuple[Any, Any]]) -> bool:
        for (_, a), (_, b) in pairs:
            ra, rb = a.get(condition_id), b.get(condition_id)
            if ra is None or rb is None or material_including_sponsor(ra, rb):
                return True
        return False

    pairs = list(zip(polls, polls[1:]))
    pre = [p for p in pairs if p[0][0] < bracket.poll_L and p[1][0] > start]
    post = [p for p in pairs if p[0][0] < end and p[1][0] > bracket.poll_t0]
    if _contaminated(pre):
        return "contaminated_pre"
    if times[0] > start:
        return "screen_incomplete_pre"
    if _contaminated(post):
        return "contaminated_post"
    if times[-1] < end:
        return "screen_incomplete_post"
    return "clean"


def _parse_structural_gamma(
    gamma: Mapping[str, Any], *, volume_floor: float | None = None, volume_pre_L: float | None = None
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate structural binary YES/NO metadata on WHITELISTED Gamma fields only."""
    clean = whitelist_gamma_metadata(gamma)
    try:
        if clean.get("active") is not True or clean.get("closed") is not False:
            return None, "inactive_or_closed"
        if type(clean.get("feesEnabled")) is not bool:
            return None, "unknown_fee_flag"
        cid = clean.get("conditionId")
        if not cid:
            return None, "missing_condition"
        outcomes = clean["outcomes"]
        tokens = clean["clobTokenIds"]
        outcomes = json.loads(outcomes) if isinstance(outcomes, str) else outcomes
        tokens = json.loads(tokens) if isinstance(tokens, str) else tokens
        if (
            len(outcomes) != 2
            or len(tokens) != 2
            or {str(x).lower() for x in outcomes} != {"yes", "no"}
        ):
            return None, "not_binary_yes_no"
        if volume_floor is not None:
            if (
                volume_pre_L is None
                or not math.isfinite(float(volume_pre_L))
                or float(volume_pre_L) < volume_floor
            ):
                return None, "volume_floor_or_invalid"
        tick_raw = clean.get("orderPriceMinTickSize")
        tick_size = None
        if tick_raw is not None:
            ts = float(tick_raw)
            if math.isfinite(ts) and 0.0 < ts < 1.0:
                tick_size = ts
        events = clean.get("events") or []
        event_id = (
            str(events[0].get("id"))
            if events and isinstance(events[0], Mapping) and events[0].get("id") is not None
            else str(cid)
        )
        return (
            dict(
                condition_id=str(cid),
                stratum="fee" if clean["feesEnabled"] else "no-fee",
                tick_size=tick_size,
                event_family=event_id,
                whitelisted_gamma=clean,
            ),
            None,
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return None, "invalid_gamma_metadata"


def screen_watcher_market(
    market: WatcherMarket,
    bracket: WatcherBracket,
    *,
    volume_floor: float | None = None,
) -> dict[str, Any]:
    """Apply all non-outcome eligibility screens to one market in a bracket."""
    reasons: list[str] = []
    meta, meta_why = _parse_structural_gamma(
        market.gamma, volume_floor=volume_floor, volume_pre_L=market.volume24hr_pre_L
    )
    if meta is None:
        reasons.append(f"metadata_ineligible:{meta_why}")

    direction: str | None = None
    exposure_type: str | None = None
    event_info: dict[str, Any] | None = None

    if market.role not in ("treated", "comparator"):
        reasons.append("unknown_role")
    elif market.raw_before is None or market.raw_after is None:
        reasons.append("missing_terms")
    elif market.role == "treated":
        event_info = classify_rate_event(market.raw_before, market.raw_after)
        if event_info is None:
            reasons.append("not_primary_rate_event")
        else:
            direction = event_info["direction"]
            exposure_type = event_info["exposure_type"]
    else:
        if not is_stable_comparator(market.raw_before, market.raw_after):
            reasons.append("comparator_not_stable")
        if market.event_family in bracket.candidate_families:
            reasons.append("comparator_family_overlaps_candidate")

    contam = watcher_contamination_screen(market.condition_id, bracket)
    if contam != "clean":
        reasons.append(contam)

    if market.lifecycle_screen == "fail":
        reasons.append("lifecycle_fail")
    elif market.lifecycle_screen is None:
        reasons.append("lifecycle_incomplete")
    elif market.lifecycle_screen != "pass":
        reasons.append("lifecycle_invalid")

    return dict(
        status=reasons[0] if reasons else "eligible",
        reasons=reasons,
        direction=direction,
        exposure_type=exposure_type,
        event=event_info,
        stratum=meta["stratum"] if meta else None,
        tick_size=meta["tick_size"] if meta else None,
    )


# --------------------------------------------------------------------------
# 7. Multi-poll window measurement & event-time panel construction
# --------------------------------------------------------------------------


def _mean_defined(values: Sequence[float | None]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    return float(sum(clean) / len(clean)) if clean else None


def _summary_stats(values: Sequence[float]) -> dict[str, Any]:
    if not values:
        return dict(n=0, min=None, median=None, p95=None, max=None)
    arr = np.asarray(values, dtype=float)
    return dict(
        n=int(arr.size),
        min=float(arr.min()),
        median=float(np.median(arr)),
        p95=float(np.percentile(arr, 95, method="linear")),
        max=float(arr.max()),
    )


def _evaluate_snapshot(
    snap: Snapshot,
    *,
    band: float | None,
    min_size: float | None,
    tick_size: float | None,
) -> dict[str, Any]:
    if snap.state is None:
        return dict(status="missing", lag_seconds=None, measures=None)
    fetched = snap.rewards_fetch_finished_epoch
    received = snap.book_received_epoch
    if fetched is None or received is None:
        return dict(status="timing_unknown", lag_seconds=None, measures=None)
    lag = received - fetched
    if received < fetched:
        return dict(status="timing_inconsistent", lag_seconds=lag, measures=None)
    measures = watcher_state_measures(
        snap.state, band=band, min_size=min_size, tick_size=tick_size
    )
    if measures["status"] != "valid":
        return dict(
            status=f"invalid_{measures['status']}", lag_seconds=lag, measures=measures
        )
    return dict(status="ok", lag_seconds=lag, measures=measures)


def _aggregate_token_measures(measures_list: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate valid watcher states inside one token window."""
    n = len(measures_list)
    out: dict[str, Any] = dict(
        spread=_mean_defined([m["spread"] for m in measures_list]),
        spread_ticks=_mean_defined([m["spread_ticks"] for m in measures_list]),
        in_band_depth=_mean_defined([m["in_band_depth"] for m in measures_list]),
        out_of_band_depth=_mean_defined(
            [m["out_of_band_depth"] for m in measures_list]
        ),
        mid=_mean_defined([m["mid"] for m in measures_list]),
        retained_exhaustion={},
        displayed_exhaustion={},
        walk_status_counts={},
    )
    for key in WALK_KEYS:
        buys = [
            m["walks"][key]["c_buy"]
            for m in measures_list
            if m["walks"][key]["c_buy"] is not None
        ]
        sells = [
            m["walks"][key]["c_sell"]
            for m in measures_list
            if m["walks"][key]["c_sell"] is not None
        ]
        mean_b = float(sum(buys) / len(buys)) if buys else None
        mean_s = float(sum(sells) / len(sells)) if sells else None
        out[f"cost_{key}"] = (
            (mean_b + mean_s) / 2.0
            if mean_b is not None and mean_s is not None
            else None
        )

        fill_sides: list[float | None] = []
        ret_exh_sides: list[float] = []
        disp_exh_sides: list[float] = []
        side_counts: dict[str, dict[str, int]] = {}
        for side in ("buy", "sell"):
            statuses = [
                m["walks"][key][f"status_{side}"]
                for m in measures_list
                if m["walks"][key][f"status_{side}"] is not None
            ]
            side_counts[side] = dict(sorted(Counter(statuses).items()))
            if not statuses:
                fill_sides.append(None)
                continue
            ret_exh_sides.append(
                sum(s == INSUFFICIENT_RETAINED for s in statuses) / len(statuses)
            )
            disp_exh_sides.append(
                sum(s == INSUFFICIENT_DISPLAYED for s in statuses) / len(statuses)
            )
            kept = [s for s in statuses if s != INSUFFICIENT_RETAINED]
            fill_sides.append(
                sum(s == FILLABLE for s in kept) / len(kept) if kept else None
            )
        out[f"fillable_{key}"] = (
            float(sum(fill_sides) / 2.0)
            if len(fill_sides) == 2 and None not in fill_sides
            else None
        )
        out["retained_exhaustion"][key] = (
            float(sum(ret_exh_sides) / len(ret_exh_sides)) if ret_exh_sides else None
        )
        out["displayed_exhaustion"][key] = (
            float(sum(disp_exh_sides) / len(disp_exh_sides))
            if disp_exh_sides
            else None
        )
        out["walk_status_counts"][key] = side_counts
    out["n_valid_states"] = n
    return out


def _window_bounds(bracket: WatcherBracket) -> dict[str, tuple[float, float]]:
    bounds = dict(
        pre=(
            bracket.poll_L + PRE_WINDOW_START_HOURS * HOUR_SECONDS,
            bracket.poll_L + PRE_WINDOW_END_HOURS * HOUR_SECONDS,
        ),
        placebo_pre=(
            bracket.poll_L + PLACEBO_PRE_START_HOURS * HOUR_SECONDS,
            bracket.poll_L + PLACEBO_PRE_END_HOURS * HOUR_SECONDS,
        ),
        post_primary=(
            bracket.poll_t0 + POST_PRIMARY_START_HOURS * HOUR_SECONDS,
            bracket.poll_t0 + POST_PRIMARY_END_HOURS * HOUR_SECONDS,
        ),
    )
    for name, (lo_h, hi_h) in POST_SECONDARY_HORIZONS.items():
        bounds[name] = (
            bracket.poll_t0 + lo_h * HOUR_SECONDS,
            bracket.poll_t0 + hi_h * HOUR_SECONDS,
        )
    return bounds


def _evaluate_token_windows(
    token: WatcherToken,
    bracket: WatcherBracket,
    *,
    band: float | None,
    min_size: float | None,
    tick_size: float | None,
) -> dict[str, Any]:
    """Evaluate all poll windows and event-time offsets for one token."""
    evaluated = [
        (
            snap.poll_at,
            _evaluate_snapshot(snap, band=band, min_size=min_size, tick_size=tick_size),
        )
        for snap in sorted(token.snapshots, key=lambda s: s.poll_at)
    ]

    # Poll-L fetch lag (baseline contamination diagnostic).
    lag_L = None
    for poll_at, ev in evaluated:
        if abs(poll_at - bracket.poll_L) <= 1.0:
            lag_L = ev["lag_seconds"]
            break

    windows_out: dict[str, dict[str, Any]] = {}
    for w_name, (lo, hi) in _window_bounds(bracket).items():
        in_win = [ev for poll_at, ev in evaluated if lo <= poll_at <= hi]
        valid = [ev["measures"] for ev in in_win if ev["status"] == "ok"]
        if w_name in ("pre", "placebo_pre", "post_primary"):
            required = MIN_VALID_POLLS_IN_3
        else:
            required = max(
                MIN_VALID_POLLS_IN_3,
                math.ceil(len(in_win) * MIN_SUPPORT_FRACTION),
            )
        supported = len(valid) >= required and len(in_win) >= MIN_VALID_POLLS_IN_3
        windows_out[w_name] = dict(
            polls_in_window=len(in_win),
            valid_polls=len(valid),
            required_polls=required,
            supported=supported,
            outcomes=_aggregate_token_measures(valid) if supported else None,
        )

    # Poll-by-poll event-time path k in [-6, ..., -1, 0, +1, ..., +6].
    path_out: dict[int, dict[str, Any] | None] = {}
    for k in PATH_OFFSETS:
        target = (
            bracket.poll_L + (k + 1) * HOUR_SECONDS
            if k < 0
            else bracket.poll_t0 + k * HOUR_SECONDS
        )
        best = None
        best_dist = PATH_MATCH_TOLERANCE_SECONDS + 1.0
        for poll_at, ev in evaluated:
            dist = abs(poll_at - target)
            if dist <= PATH_MATCH_TOLERANCE_SECONDS and dist < best_dist:
                best = ev
                best_dist = dist
        if best is not None and best["status"] == "ok":
            path_out[k] = _aggregate_token_measures([best["measures"]])
        else:
            path_out[k] = None

    return dict(
        token_id=token.token_id,
        outcome=token.outcome,
        lag_L_seconds=lag_L,
        windows=windows_out,
        path=path_out,
    )


def _combine_tokens_window(
    token_results: Sequence[dict[str, Any]],
    w_name: str,
    *,
    require_both_tokens: bool,
) -> dict[str, Any]:
    supported_tokens = [
        t["windows"][w_name] for t in token_results if t["windows"][w_name]["supported"]
    ]
    n_tokens = len(token_results)
    n_supported = len(supported_tokens)
    window_supported = (
        n_supported == n_tokens and n_tokens > 0
        if require_both_tokens
        else n_supported >= 1
    )
    single_token_only = n_tokens == 2 and n_supported == 1
    if not window_supported:
        return dict(
            supported=False,
            single_token_only=single_token_only,
            values={o: None for o in OUTCOMES},
            mid=None,
            retained_exhaustion={k: None for k in WALK_KEYS},
            displayed_exhaustion={k: None for k in WALK_KEYS},
        )
    values = {}
    for o in OUTCOMES:
        tok_vals = [w["outcomes"][o] for w in supported_tokens]
        if require_both_tokens:
            values[o] = (
                None if None in tok_vals else float(sum(tok_vals) / len(tok_vals))
            )
        else:
            values[o] = _mean_defined(tok_vals)
    mids = [w["outcomes"]["mid"] for w in supported_tokens]
    mid = None if (require_both_tokens and None in mids) else _mean_defined(mids)
    ret_exh = {
        k: _mean_defined([w["outcomes"]["retained_exhaustion"][k] for w in supported_tokens])
        for k in WALK_KEYS
    }
    disp_exh = {
        k: _mean_defined([w["outcomes"]["displayed_exhaustion"][k] for w in supported_tokens])
        for k in WALK_KEYS
    }
    return dict(
        supported=True,
        single_token_only=single_token_only,
        values=values,
        mid=mid,
        retained_exhaustion=ret_exh,
        displayed_exhaustion=disp_exh,
    )


def _process_watcher_market(
    market: WatcherMarket,
    bracket: WatcherBracket,
    screen_info: dict[str, Any],
    *,
    require_both_tokens: bool,
) -> dict[str, Any]:
    raw_before = market.raw_before or {}
    max_spread = raw_before.get("rewards_max_spread")
    band = float(max_spread) / 100.0 if max_spread is not None else None
    min_size_raw = raw_before.get("rewards_min_size")
    min_size = float(min_size_raw) if min_size_raw is not None else None
    tick_size = screen_info["tick_size"]

    token_results = [
        _evaluate_token_windows(
            tok, bracket, band=band, min_size=min_size, tick_size=tick_size
        )
        for tok in market.tokens
    ]
    window_names = ("pre", "placebo_pre") + HORIZONS
    combined = {
        w: _combine_tokens_window(
            token_results, w, require_both_tokens=require_both_tokens
        )
        for w in window_names
    }

    # Event-time path values per offset k relative to pre-window mean.
    path_changes: dict[str, dict[int, float | None]] = {o: {} for o in OUTCOMES}
    for k in PATH_OFFSETS:
        present = [t["path"][k] for t in token_results if t["path"][k] is not None]
        ok = (
            len(present) == len(token_results) and len(token_results) > 0
            if require_both_tokens
            else len(present) >= 1
        )
        for o in OUTCOMES:
            pre_val = combined["pre"]["values"][o]
            if not ok or pre_val is None:
                path_changes[o][k] = None
                continue
            vals_k = [p[o] for p in present]
            if require_both_tokens and None in vals_k:
                path_changes[o][k] = None
            else:
                mk = _mean_defined(vals_k)
                path_changes[o][k] = None if mk is None else mk - pre_val

    pre_mid = combined["pre"]["mid"]
    interior = (
        pre_mid is not None and INTERIOR_MID[0] <= pre_mid <= INTERIOR_MID[1]
    )

    changes: dict[str, dict[str, float | None]] = {}
    for o in OUTCOMES:
        pre_v = combined["pre"]["values"][o]
        plac_v = combined["placebo_pre"]["values"][o]
        row = dict(
            pre=pre_v,
            placebo_pre=plac_v,
            placebo=(
                None if pre_v is None or plac_v is None else pre_v - plac_v
            ),
        )
        for h in HORIZONS:
            post_v = combined[h]["values"][o]
            row[h] = None if pre_v is None or post_v is None else post_v - pre_v
            row[f"level_{h}"] = post_v
        changes[o] = row

    lags_L = [
        t["lag_L_seconds"] for t in token_results if t["lag_L_seconds"] is not None
    ]
    return dict(
        bracket_id=bracket.bracket_id,
        utc_day=_bracket_utc_day(bracket),
        condition_id=market.condition_id,
        role=market.role,
        direction=screen_info["direction"],
        exposure_type=screen_info["exposure_type"],
        stratum=screen_info["stratum"],
        family=market.event_family,
        tick_size=tick_size,
        interior=interior,
        windows=combined,
        changes=changes,
        path_changes=path_changes,
        lag_L_seconds=lags_L,
        single_token_drop_primary=bool(
            combined["pre"]["single_token_only"]
            or combined["post_primary"]["single_token_only"]
        ),
    )


def _bracket_utc_day(bracket: WatcherBracket) -> str:
    if bracket.utc_day is not None:
        return str(bracket.utc_day)
    return datetime.fromtimestamp(bracket.poll_t0, tz=UTC).strftime("%Y-%m-%d")


# --------------------------------------------------------------------------
# 8. Cell estimation, missing-book guard, placebo rule, and full study runner
# --------------------------------------------------------------------------


def _walk_key_for_outcome(outcome: str) -> str | None:
    if outcome.startswith("cost_"):
        return outcome[len("cost_") :]
    if outcome.startswith("fillable_"):
        return outcome[len("fillable_") :]
    return None


def _evaluate_watcher_cell(
    bracket_ids: Sequence[str],
    bracket_days: Mapping[str, str],
    by_bracket: Mapping[str, list[dict[str, Any]]],
    *,
    direction: str,
    outcome: str,
    change_key: str,
    post_window_key: str,
    pre_window_key: str = "pre",
    exposure_filter: str | None = None,
    fee_filter: str | None = None,
    interior_only: bool = False,
    allowed_brackets: set[str] | None = None,
    is_primary_cell: bool = False,
    suppress_reason: str | None = None,
    min_brackets: int = MIN_BRACKETS,
    min_treated_events: int = MIN_TREATED_EVENTS,
    min_families: int = MIN_FAMILIES,
    min_comparators: int = MIN_COMPARATORS_PER_BRACKET,
    replicates: int = BOOTSTRAP_REPLICATES,
    bracket_seed: int = BRACKET_BOOTSTRAP_SEED,
    day_seed: int = DAY_BOOTSTRAP_SEED,
    sign_flip_seed: int = SIGN_FLIP_SEED,
    sign_flip_draws: int = SIGN_FLIP_MC_DRAWS,
    lifecycle_complete_by_bracket: Mapping[str, bool],
) -> dict[str, Any]:
    """Evaluate one cell with co-primary inference, support guard, and Lee bounds."""
    rows = []
    contributing_contrasts: list[float] = []
    contributing_days: list[str] = []
    families: set[str] = set()
    treated_events = 0
    comparator_events = 0
    comparator_counts: list[int] = []
    lifecycle_complete = True

    # Missing-book support diagnostics accumulators.
    t_win_rates: list[float] = []
    c_win_rates: list[float] = []
    t_def_rates: list[float] = []
    c_def_rates: list[float] = []
    t_fill_rates: list[float] = []
    c_fill_rates: list[float] = []
    t_ret_exh: list[float] = []
    c_ret_exh: list[float] = []
    t_disp_exh: list[float] = []
    c_disp_exh: list[float] = []

    # Lee trimming accumulators (pooled across eligible brackets and bracket-mean).
    pooled_t_obs: list[float] = []
    pooled_c_obs: list[float] = []
    pooled_t_elig = 0
    pooled_c_elig = 0
    bracket_lee_lows: list[float] = []
    bracket_lee_highs: list[float] = []

    walk_key = _walk_key_for_outcome(outcome)

    for bid in sorted(bracket_ids):
        if allowed_brackets is not None and bid not in allowed_brackets:
            rows.append(
                dict(
                    bracket_id=bid,
                    utc_day=bracket_days[bid],
                    contributing=False,
                    reason="not_in_main_contrast",
                    n_treated=0,
                    n_comparators=0,
                    treated_mean=None,
                    comparator_mean=None,
                    contrast=None,
                )
            )
            continue

        recs = by_bracket.get(bid, [])
        t_recs = [
            r
            for r in recs
            if r["role"] == "treated"
            and r["direction"] == direction
            and (exposure_filter is None or r["exposure_type"] == exposure_filter)
            and (fee_filter is None or r["stratum"] == fee_filter)
            and (not interior_only or r["interior"])
        ]
        c_recs = [
            r
            for r in recs
            if r["role"] == "comparator"
            and (fee_filter is None or r["stratum"] == fee_filter)
            and (not interior_only or r["interior"])
        ]

        t_vals = [r["changes"][outcome][change_key] for r in t_recs]
        c_vals = [r["changes"][outcome][change_key] for r in c_recs]
        t_defined = [v for v in t_vals if v is not None]
        c_defined = [v for v in c_vals if v is not None]

        # Record support & thinning diagnostics on every bracket that has eligible
        # treated markets and at least min_comparators eligible comparators.
        if t_recs and len(c_recs) >= min_comparators:
            pooled_t_elig += len(t_recs)
            pooled_c_elig += len(c_recs)
            pooled_t_obs.extend(t_defined)
            pooled_c_obs.extend(c_defined)

            t_win_rates.append(
                sum(
                    r["windows"][pre_window_key]["supported"]
                    and r["windows"][post_window_key]["supported"]
                    for r in t_recs
                )
                / len(t_recs)
            )
            c_win_rates.append(
                sum(
                    r["windows"][pre_window_key]["supported"]
                    and r["windows"][post_window_key]["supported"]
                    for r in c_recs
                )
                / len(c_recs)
            )
            t_def_rates.append(len(t_defined) / len(t_recs))
            c_def_rates.append(len(c_defined) / len(c_recs))
            if walk_key is not None:
                fk = f"fillable_{walk_key}"
                t_f = _mean_defined(
                    [r["windows"][post_window_key]["values"][fk] for r in t_recs]
                )
                c_f = _mean_defined(
                    [r["windows"][post_window_key]["values"][fk] for r in c_recs]
                )
                if t_f is not None:
                    t_fill_rates.append(t_f)
                if c_f is not None:
                    c_fill_rates.append(c_f)
                t_re = _mean_defined(
                    [
                        r["windows"][post_window_key]["retained_exhaustion"][walk_key]
                        for r in t_recs
                    ]
                )
                c_re = _mean_defined(
                    [
                        r["windows"][post_window_key]["retained_exhaustion"][walk_key]
                        for r in c_recs
                    ]
                )
                if t_re is not None:
                    t_ret_exh.append(t_re)
                if c_re is not None:
                    c_ret_exh.append(c_re)
                t_de = _mean_defined(
                    [
                        r["windows"][post_window_key]["displayed_exhaustion"][walk_key]
                        for r in t_recs
                    ]
                )
                c_de = _mean_defined(
                    [
                        r["windows"][post_window_key]["displayed_exhaustion"][walk_key]
                        for r in c_recs
                    ]
                )
                if t_de is not None:
                    t_disp_exh.append(t_de)
                if c_de is not None:
                    c_disp_exh.append(c_de)

        reasons = []
        if not t_defined:
            reasons.append("no_treated")
        if len(c_defined) < min_comparators:
            reasons.append(f"fewer_than_{min_comparators}_comparators")
        if reasons:
            rows.append(
                dict(
                    bracket_id=bid,
                    utc_day=bracket_days[bid],
                    contributing=False,
                    reason=";".join(reasons),
                    n_treated=len(t_defined),
                    n_comparators=len(c_defined),
                    treated_mean=None,
                    comparator_mean=None,
                    contrast=None,
                )
            )
            continue

        t_mean = float(sum(t_defined) / len(t_defined))
        c_mean = float(sum(c_defined) / len(c_defined))
        contrast = t_mean - c_mean
        rows.append(
            dict(
                bracket_id=bid,
                utc_day=bracket_days[bid],
                contributing=True,
                reason=None,
                n_treated=len(t_defined),
                n_comparators=len(c_defined),
                treated_mean=t_mean,
                comparator_mean=c_mean,
                contrast=contrast,
            )
        )
        contributing_contrasts.append(contrast)
        contributing_days.append(bracket_days[bid])
        treated_events += len(t_defined)
        comparator_events += len(c_defined)
        comparator_counts.append(len(c_defined))
        families.update(
            r["family"]
            for r in t_recs
            if r["changes"][outcome][change_key] is not None
        )
        lifecycle_complete = lifecycle_complete and lifecycle_complete_by_bracket[bid]

        b_lee = lee_trimming_bounds(t_defined, len(t_recs), c_defined, len(c_recs))
        if b_lee["lower"] is not None and b_lee["upper"] is not None:
            bracket_lee_lows.append(b_lee["lower"])
            bracket_lee_highs.append(b_lee["upper"])

    n_contrib = len(contributing_contrasts)
    n_days = len(set(contributing_days))

    criteria = dict(
        brackets=dict(
            value=n_contrib, minimum=min_brackets, **{"pass": n_contrib >= min_brackets}
        ),
        treated_events=dict(
            value=treated_events,
            minimum=min_treated_events,
            **{"pass": treated_events >= min_treated_events},
        ),
        treated_families=dict(
            value=len(families),
            minimum=min_families,
            **{"pass": len(families) >= min_families},
        ),
        comparators_per_bracket=dict(
            value=min(comparator_counts) if comparator_counts else None,
            minimum=min_comparators,
            **{
                "pass": bool(comparator_counts)
                and min(comparator_counts) >= min_comparators
            },
        ),
        lifecycle_complete=dict(
            value=lifecycle_complete, minimum=True, **{"pass": lifecycle_complete}
        ),
    )
    meets_primary_minimums = all(c["pass"] for c in criteria.values())

    # Primary cell requires full registered minimums; secondary / subgroup cells
    # (gated behind an activated primary) can report when >= 2 brackets exist,
    # transparently recording meets_primary_minimums.
    if suppress_reason is not None:
        reported = False
        status = suppress_reason
    elif is_primary_cell:
        reported = meets_primary_minimums
        status = "activated" if reported else "below_registered_minimum"
    else:
        reported = n_contrib >= 2 and lifecycle_complete
        if meets_primary_minimums:
            status = "activated"
        elif reported:
            status = "subgroup_reported"
        else:
            status = "insufficient_brackets"

    # Support diagnostics (blanked if suppressed to avoid post-outcome leakage).
    win_t = _mean_defined(t_win_rates)
    win_c = _mean_defined(c_win_rates)
    def_t = _mean_defined(t_def_rates)
    def_c = _mean_defined(c_def_rates)
    fill_t = _mean_defined(t_fill_rates)
    fill_c = _mean_defined(c_fill_rates)
    win_diff = None if win_t is None or win_c is None else win_t - win_c
    def_diff = None if def_t is None or def_c is None else def_t - def_c
    fill_diff = None if fill_t is None or fill_c is None else fill_t - fill_c
    defined_exceeds_10pp = bool(
        def_diff is not None and abs(def_diff) > SUPPORT_DIFF_GUARD
    )
    any_exceeds_10pp = any(
        d is not None and abs(d) > SUPPORT_DIFF_GUARD
        for d in (win_diff, def_diff, fill_diff)
    )

    if not reported:
        rows = [
            dict(r, treated_mean=None, comparator_mean=None, contrast=None)
            for r in rows
        ]

    out: dict[str, Any] = dict(
        status=status,
        meets_primary_minimums=meets_primary_minimums,
        meets_target_40_brackets_20_days=(
            n_contrib >= DECISION_TARGET_BRACKETS and n_days >= DECISION_TARGET_DAYS
        ),
        estimate=None,
        ci95_bracket=None,
        ci95_day=None,
        day_cluster_info=None,
        different_from_zero=None,
        secondary_checks=None,
        interpretation_status=None,
        brackets=n_contrib,
        utc_days=n_days,
        treated_events=treated_events if reported else None,
        treated_families=len(families) if reported else None,
        comparator_events=comparator_events if reported else None,
        comparators_per_bracket=dict(
            min=min(comparator_counts) if comparator_counts else None,
            median=float(np.median(comparator_counts)) if comparator_counts else None,
        )
        if reported
        else None,
        activation=criteria,
        support_diagnostics=None,
        lee_trimming_bounds=None,
        bracket_contrasts=rows,
    )

    if not reported:
        return out

    est = float(np.mean(np.asarray(contributing_contrasts, dtype=float)))
    ci_b = list(bracket_bootstrap_ci(contributing_contrasts, replicates, bracket_seed))
    day_info = day_bootstrap_ci(
        contributing_contrasts, contributing_days, replicates, day_seed
    )
    ci_d = day_info["ci95"]
    diff_zero = ci_excludes_zero(ci_b) and ci_excludes_zero(ci_d)

    sf = day_sign_flip_pvalue(
        contributing_contrasts,
        contributing_days,
        mc_draws=sign_flip_draws,
        seed=sign_flip_seed,
    )
    sf["disagrees_with_coprimary"] = bool(diff_zero and sf["p_value"] >= 0.05)
    t_int = day_t_interval(contributing_contrasts, contributing_days)

    pooled_lee = lee_trimming_bounds(
        pooled_t_obs, pooled_t_elig, pooled_c_obs, pooled_c_elig
    )
    bracket_mean_lee = dict(
        lower=_mean_defined(bracket_lee_lows),
        upper=_mean_defined(bracket_lee_highs),
        brackets_with_bounds=len(bracket_lee_lows),
    )

    if defined_exceeds_10pp:
        interp = "printed_not_interpreted_support_diff_exceeds_10pp"
    elif diff_zero:
        interp = "different_from_zero_both_coprimary_cis_exclude_zero"
    else:
        interp = "not_distinguishable_from_zero"

    out.update(
        estimate=est,
        ci95_bracket=ci_b,
        ci95_day=ci_d,
        day_cluster_info=day_info,
        different_from_zero=diff_zero,
        interpretation_status=interp,
        secondary_checks=dict(
            sign_flip=sf,
            day_t_interval=t_int,
        ),
        support_diagnostics=dict(
            window_support=dict(
                treated=win_t, comparator=win_c, difference=win_diff
            ),
            fillable_share=dict(
                treated=fill_t, comparator=fill_c, difference=fill_diff
            ),
            defined_outcome_share=dict(
                treated=def_t, comparator=def_c, difference=def_diff
            ),
            retained_exhaustion_share=dict(
                treated=_mean_defined(t_ret_exh),
                comparator=_mean_defined(c_ret_exh),
            ),
            displayed_exhaustion_share=dict(
                treated=_mean_defined(t_disp_exh),
                comparator=_mean_defined(c_disp_exh),
            ),
            support_diff_exceeds_10pp=any_exceeds_10pp,
            defined_outcome_diff_exceeds_10pp=defined_exceeds_10pp,
            guard_threshold=SUPPORT_DIFF_GUARD,
        ),
        lee_trimming_bounds=dict(
            label="Lee-style non-parametric trimming bounds (secondary sensitivity)",
            pooled=pooled_lee,
            bracket_mean=bracket_mean_lee,
        ),
    )
    return out


def watcher_placebo_check(placebo: dict[str, Any], main: dict[str, Any]) -> dict[str, Any]:
    """Rule E placebo check using the day-clustered co-primary CI margin."""
    out: dict[str, Any] = dict(
        rule=PLACEBO_RULE,
        main_day_ci_half_width=None,
        main_significant=None,
        ratio=None,
        ratio_to_estimate=None,
        passed=None,
        interpretation="not_evaluable",
    )
    if (
        placebo.get("estimate") is None
        or main.get("estimate") is None
        or main.get("ci95_day") is None
        or main.get("ci95_bracket") is None
    ):
        return out
    low_d, high_d = main["ci95_day"]
    half_d = (high_d - low_d) / 2.0
    size = abs(float(placebo["estimate"]))
    effect = abs(float(main["estimate"]))
    significant = bool(
        effect > 0.0
        and ci_excludes_zero(main["ci95_bracket"])
        and ci_excludes_zero(main["ci95_day"])
    )
    out.update(
        main_day_ci_half_width=half_d,
        main_significant=significant,
        ratio=size / half_d if half_d > 0 else None,
        ratio_to_estimate=size / effect if effect > 0 else None,
    )
    if not significant:
        out["interpretation"] = "uninformative"
        return out
    passed = size < half_d / 2.0 and size < effect / 2.0
    out.update(
        passed=passed,
        interpretation="pass" if passed else "fail_main_downgraded_to_descriptive",
    )
    return out


def _compute_event_time_path(
    bracket_ids: Sequence[str],
    by_bracket: Mapping[str, list[dict[str, Any]]],
    *,
    direction: str,
    outcome: str,
    min_comparators: int = MIN_COMPARATORS_PER_BRACKET,
) -> list[dict[str, Any]]:
    """Descriptive poll-by-poll bracket contrast for k in [-6, ..., +6]."""
    path = []
    for k in PATH_OFFSETS:
        contrasts = []
        for bid in sorted(bracket_ids):
            recs = by_bracket.get(bid, [])
            t_vals = [
                r["path_changes"][outcome][k]
                for r in recs
                if r["role"] == "treated"
                and r["direction"] == direction
                and r["path_changes"][outcome][k] is not None
            ]
            c_vals = [
                r["path_changes"][outcome][k]
                for r in recs
                if r["role"] == "comparator"
                and r["path_changes"][outcome][k] is not None
            ]
            if t_vals and len(c_vals) >= min_comparators:
                contrasts.append(
                    float(sum(t_vals) / len(t_vals))
                    - float(sum(c_vals) / len(c_vals))
                )
        path.append(
            dict(
                k=k,
                brackets=len(contrasts),
                estimate=(
                    float(sum(contrasts) / len(contrasts)) if contrasts else None
                ),
            )
        )
    return path


def _venue_tables_for_bracket(
    bracket: WatcherBracket,
) -> tuple[Mapping[str, Mapping[str, Any]], Mapping[str, Mapping[str, Any]]]:
    if (
        bracket.venue_before_markets is not None
        and bracket.venue_after_markets is not None
    ):
        return bracket.venue_before_markets, bracket.venue_after_markets
    poll_map = {t: rows for t, rows in bracket.reward_polls}
    return poll_map.get(bracket.poll_L, {}), poll_map.get(bracket.poll_t0, {})


def run_watcher_study(
    brackets: Sequence[WatcherBracket],
    *,
    synthetic: bool,
    require_both_tokens: bool = True,
    volume_floor: float | None = None,
    venue_wide_threshold: float = VENUE_WIDE_THRESHOLD,
    min_brackets: int = MIN_BRACKETS,
    min_treated_events: int = MIN_TREATED_EVENTS,
    min_families: int = MIN_FAMILIES,
    min_comparators: int = MIN_COMPARATORS_PER_BRACKET,
    replicates: int = BOOTSTRAP_REPLICATES,
    bracket_seed: int = BRACKET_BOOTSTRAP_SEED,
    day_seed: int = DAY_BOOTSTRAP_SEED,
    sign_flip_seed: int = SIGN_FLIP_SEED,
    sign_flip_draws: int = SIGN_FLIP_MC_DRAWS,
) -> dict[str, Any]:
    """Run the full watcher-snapshot event-study pipeline on prepared brackets."""
    ordered = sorted(brackets, key=lambda b: b.bracket_id)

    # Stage 1: Bracket-level venue-wide, cadence, and exclusion screens.
    bracket_status: dict[str, dict[str, Any]] = {}
    usable_hourly: list[WatcherBracket] = []
    sparse_brackets: list[WatcherBracket] = []
    for br in ordered:
        v_before, v_after = _venue_tables_for_bracket(br)
        v_share = venue_rate_change_share(v_before, v_after)
        vw = is_venue_wide_bracket(v_before, v_after, threshold=venue_wide_threshold)
        if br.excluded_reason is not None:
            reason = br.excluded_reason
        elif vw:
            reason = "venue_wide_rate_change"
        elif br.poll_cadence != "hourly":
            reason = "sparse_poll_period"
            sparse_brackets.append(br)
        else:
            reason = None
            usable_hourly.append(br)
        bracket_status[br.bracket_id] = dict(
            bracket_id=br.bracket_id,
            utc_day=_bracket_utc_day(br),
            poll_cadence=br.poll_cadence,
            venue_rate_change_share=v_share,
            venue_wide=vw,
            excluded_reason=reason,
            usable_primary=reason is None,
        )

    # Stage 2: Market-level non-outcome screens (strict blinding to book states).
    market_acct = {}
    screens: dict[tuple[str, str], dict[str, Any]] = {}
    exposure_counts: Counter[str] = Counter()
    for br in usable_hourly:
        for market in br.markets:
            info = screen_watcher_market(market, br, volume_floor=volume_floor)
            screens[(br.bracket_id, market.condition_id)] = info
            if info["status"] == "eligible" and info["exposure_type"] is not None:
                exposure_counts[info["exposure_type"]] += 1

    for role in ("treated", "comparator"):
        first: Counter[str] = Counter()
        every: Counter[str] = Counter()
        total = eligible = 0
        for br in usable_hourly:
            for market in br.markets:
                if market.role != role:
                    continue
                total += 1
                info = screens[(br.bracket_id, market.condition_id)]
                if info["status"] == "eligible":
                    eligible += 1
                else:
                    first[info["status"]] += 1
                every.update(info["reasons"])
        market_acct[role] = dict(
            candidates=total,
            eligible=eligible,
            excluded_by_first_reason=dict(sorted(first.items())),
            all_reason_counts=dict(sorted(every.items())),
        )

    # Stage 3: Book-snapshot measurement for screened-eligible markets.
    records = []
    for br in usable_hourly:
        for market in br.markets:
            info = screens[(br.bracket_id, market.condition_id)]
            if info["status"] != "eligible":
                continue
            records.append(
                _process_watcher_market(
                    market, br, info, require_both_tokens=require_both_tokens
                )
            )

    by_bracket: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        by_bracket.setdefault(rec["bracket_id"], []).append(rec)

    usable_ids = [br.bracket_id for br in usable_hourly]
    bracket_days = {br.bracket_id: _bracket_utc_day(br) for br in usable_hourly}
    lifecycle_complete_by_bracket = {
        br.bracket_id: all(m.lifecycle_screen is not None for m in br.markets)
        for br in usable_hourly
    }

    # Stage 4: Primary, placebo, secondary-horizon, exposure-strata, and fee-strata estimates.
    estimates: dict[str, Any] = {}
    exposure_breakdowns: dict[str, Any] = {}
    fee_breakdowns: dict[str, Any] = {}
    event_time_paths: dict[str, Any] = {}
    primary_activated: dict[str, bool] = {}

    for direction in DIRECTIONS:
        estimates[direction] = {}
        # Evaluate PRIMARY_OUTCOME first to gate every other cell of this direction.
        ordered_outcomes = [PRIMARY_OUTCOME] + [
            o for o in OUTCOMES if o != PRIMARY_OUTCOME
        ]
        primary_activated[direction] = False

        for outcome in ordered_outcomes:
            is_prim = outcome == PRIMARY_OUTCOME
            suppress = (
                SUPPRESSED if not is_prim and not primary_activated[direction] else None
            )
            main_res = _evaluate_watcher_cell(
                usable_ids,
                bracket_days,
                by_bracket,
                direction=direction,
                outcome=outcome,
                change_key="post_primary",
                post_window_key="post_primary",
                is_primary_cell=is_prim,
                suppress_reason=suppress,
                min_brackets=min_brackets,
                min_treated_events=min_treated_events,
                min_families=min_families,
                min_comparators=min_comparators,
                replicates=replicates,
                bracket_seed=bracket_seed,
                day_seed=day_seed,
                sign_flip_seed=sign_flip_seed,
                sign_flip_draws=sign_flip_draws,
                lifecycle_complete_by_bracket=lifecycle_complete_by_bracket,
            )
            if is_prim:
                primary_activated[direction] = main_res["status"] == "activated"

            gate_suppress = (
                None if primary_activated[direction] else SUPPRESSED
            )
            main_brackets = {
                r["bracket_id"]
                for r in main_res["bracket_contrasts"]
                if r["contributing"]
            }

            placebo_res = _evaluate_watcher_cell(
                usable_ids,
                bracket_days,
                by_bracket,
                direction=direction,
                outcome=outcome,
                change_key="placebo",
                post_window_key="pre",
                pre_window_key="placebo_pre",
                allowed_brackets=main_brackets,
                suppress_reason=gate_suppress,
                min_brackets=min_brackets,
                min_treated_events=min_treated_events,
                min_families=min_families,
                min_comparators=min_comparators,
                replicates=replicates,
                bracket_seed=bracket_seed,
                day_seed=day_seed,
                sign_flip_seed=sign_flip_seed,
                sign_flip_draws=sign_flip_draws,
                lifecycle_complete_by_bracket=lifecycle_complete_by_bracket,
            )
            placebo_res["placebo_check"] = watcher_placebo_check(placebo_res, main_res)
            main_res["placebo_status"] = placebo_res["placebo_check"]["interpretation"]

            interior_res = _evaluate_watcher_cell(
                usable_ids,
                bracket_days,
                by_bracket,
                direction=direction,
                outcome=outcome,
                change_key="post_primary",
                post_window_key="post_primary",
                interior_only=True,
                suppress_reason=gate_suppress,
                min_brackets=min_brackets,
                min_treated_events=min_treated_events,
                min_families=min_families,
                min_comparators=min_comparators,
                replicates=replicates,
                bracket_seed=bracket_seed,
                day_seed=day_seed,
                sign_flip_seed=sign_flip_seed,
                sign_flip_draws=sign_flip_draws,
                lifecycle_complete_by_bracket=lifecycle_complete_by_bracket,
            )

            horizons_dict = dict(
                main=main_res,
                placebo=placebo_res,
                interior=interior_res,
            )
            for h_name in POST_SECONDARY_HORIZONS:
                horizons_dict[h_name] = _evaluate_watcher_cell(
                    usable_ids,
                    bracket_days,
                    by_bracket,
                    direction=direction,
                    outcome=outcome,
                    change_key=h_name,
                    post_window_key=h_name,
                    suppress_reason=gate_suppress,
                    min_brackets=min_brackets,
                    min_treated_events=min_treated_events,
                    min_families=min_families,
                    min_comparators=min_comparators,
                    replicates=replicates,
                    bracket_seed=bracket_seed,
                    day_seed=day_seed,
                    sign_flip_seed=sign_flip_seed,
                    sign_flip_draws=sign_flip_draws,
                    lifecycle_complete_by_bracket=lifecycle_complete_by_bracket,
                )
            estimates[direction][outcome] = horizons_dict

        # Exposure-type strata breakdowns (all_clean, allocation_replacement,
        # sponsor_change, in_place_drift) on primary horizon.
        gate_suppress = None if primary_activated[direction] else SUPPRESSED
        exposure_breakdowns[direction] = {}
        for exp_stratum in EXPOSURE_STRATA:
            exp_filter = None if exp_stratum == "all_clean" else exp_stratum
            exposure_breakdowns[direction][exp_stratum] = {
                outcome: _evaluate_watcher_cell(
                    usable_ids,
                    bracket_days,
                    by_bracket,
                    direction=direction,
                    outcome=outcome,
                    change_key="post_primary",
                    post_window_key="post_primary",
                    exposure_filter=exp_filter,
                    suppress_reason=gate_suppress,
                    min_brackets=min_brackets,
                    min_treated_events=min_treated_events,
                    min_families=min_families,
                    min_comparators=min_comparators,
                    replicates=replicates,
                    bracket_seed=bracket_seed,
                    day_seed=day_seed,
                    sign_flip_seed=sign_flip_seed,
                    sign_flip_draws=sign_flip_draws,
                    lifecycle_complete_by_bracket=lifecycle_complete_by_bracket,
                )
                for outcome in OUTCOMES
            }

        # Fee-stratum heterogeneity (fee vs no-fee).
        fee_breakdowns[direction] = {}
        for f_stratum in FEE_STRATA:
            fee_breakdowns[direction][f_stratum] = {
                outcome: _evaluate_watcher_cell(
                    usable_ids,
                    bracket_days,
                    by_bracket,
                    direction=direction,
                    outcome=outcome,
                    change_key="post_primary",
                    post_window_key="post_primary",
                    fee_filter=f_stratum,
                    suppress_reason=gate_suppress,
                    min_brackets=min_brackets,
                    min_treated_events=min_treated_events,
                    min_families=min_families,
                    min_comparators=min_comparators,
                    replicates=replicates,
                    bracket_seed=bracket_seed,
                    day_seed=day_seed,
                    sign_flip_seed=sign_flip_seed,
                    sign_flip_draws=sign_flip_draws,
                    lifecycle_complete_by_bracket=lifecycle_complete_by_bracket,
                )
                for outcome in OUTCOMES
            }

        # Poll-by-poll event-time paths (suppressed if primary not activated).
        if primary_activated[direction]:
            event_time_paths[direction] = {
                outcome: _compute_event_time_path(
                    usable_ids,
                    by_bracket,
                    direction=direction,
                    outcome=outcome,
                    min_comparators=min_comparators,
                )
                for outcome in OUTCOMES
            }
        else:
            event_time_paths[direction] = dict(status=SUPPRESSED)

    # Diagnostics: poll-L fetch lag and single-token mirror drops (Referee B7).
    all_lags_L = [lag for rec in records for lag in rec["lag_L_seconds"]]
    single_token_drops = sum(rec["single_token_drop_primary"] for rec in records)

    study: dict[str, Any] = dict(
        pipeline_version=PIPELINE_VERSION,
        synthetic=synthetic,
        require_both_tokens=require_both_tokens,
        registered_parameters=registered_parameters(),
        estimates=estimates,
        exposure_strata=exposure_breakdowns,
        fee_strata=fee_breakdowns,
        event_time_paths=event_time_paths,
        accounting=dict(
            brackets=dict(
                total=len(ordered),
                usable_hourly=len(usable_hourly),
                sparse_poll_separate=len(sparse_brackets),
                venue_wide_excluded=sum(
                    b["venue_wide"] for b in bracket_status.values()
                ),
                excluded_by_reason=dict(
                    sorted(
                        Counter(
                            b["excluded_reason"]
                            for b in bracket_status.values()
                            if b["excluded_reason"] is not None
                        ).items()
                    )
                ),
                details=list(bracket_status.values()),
            ),
            markets=market_acct,
            eligible_by_exposure_type=dict(sorted(exposure_counts.items())),
            poll_L_fetch_lag_seconds=_summary_stats(all_lags_L),
            single_token_drop_count=single_token_drops,
        ),
    )
    if synthetic:
        study["label"] = SYNTHETIC_LABEL
    return study


# --------------------------------------------------------------------------
# 9. Synthetic dry-run generator (Scenarios A, B, C, D + thinning injection)
# --------------------------------------------------------------------------


def _build_synthetic_book(
    *,
    mid: float,
    offsets_and_sizes: Sequence[tuple[float, float]],
    received_at: float,
    bids_complete: bool = True,
    asks_complete: bool = True,
    one_sided: bool = False,
) -> BookState:
    """Build a valid, strictly ordered BookState symmetric around ``mid``."""
    bids: list[tuple[float, float]] = []
    asks: list[tuple[float, float]] = []
    seen_b: set[int] = set()
    seen_a: set[int] = set()
    for off, sz in offsets_and_sizes:
        if sz <= 0.0:
            continue
        pb = round(mid - off, 4)
        pa = round(mid + off, 4)
        if 0.001 <= pb < 0.999 and not one_sided:
            tb = to_tick(pb)
            if tb not in seen_b:
                seen_b.add(tb)
                bids.append((tb / SCALE, float(sz)))
        if 0.001 < pa <= 0.999:
            ta = to_tick(pa)
            if ta not in seen_a:
                seen_a.add(ta)
                asks.append((ta / SCALE, float(sz)))
    bids.sort(key=lambda x: -x[0])
    asks.sort(key=lambda x: x[0])
    return BookState(
        received_at=received_at,
        book_ts=received_at - 0.1,
        bids=tuple(bids),
        asks=tuple(asks),
        bids_complete=bids_complete,
        asks_complete=asks_complete,
    )


def _raw_reward_row(
    native: float,
    sponsored: float = 0.0,
    max_spread: float = 3.0,
    min_size: float = 100.0,
    start_date: str = "2099-01-01",
) -> dict[str, Any]:
    return dict(
        native_daily_rate=float(native),
        sponsored_daily_rate=float(sponsored),
        total_daily_rate=float(native + sponsored),
        rate_per_day=float(native),
        rewards_max_spread=float(max_spread),
        rewards_min_size=float(min_size),
        rewards_config=[
            dict(id="SYN", rate_per_day=float(native), start_date=start_date)
        ],
    )


def generate_synthetic_watcher_brackets(
    scenario: str,
    *,
    n_brackets: int = 28,
    n_days: int = 21,
    treated_per_bracket: int = 3,
    comparators_per_bracket: int = 16,
    seed: int = 20261215,
    thinning_prob: float = 0.0,
    include_secondary_horizons: bool = True,
) -> tuple[WatcherBracket, ...]:
    """Generate synthetic 24-hour watcher-snapshot brackets for blind validation.

    Scenarios (all cuts on ``rewards_max_spread = 3.0`` cents, ``min_size = 100``):
    * ``"compliance_only"``:
      Cut reduces ``in_band_depth`` (~-200 shares) and widens ``spread`` /
      ``cost_q100`` (~+0.004), while makers redeploy liquidity just outside the
      band so ``out_of_band_depth`` INCREASES (~+200 shares) and ``cost_q1000``
      is essentially unchanged (~0.00004).
    * ``"real_liquidity_effect"``:
      Cut reduces liquidity across the entire book: ``cost_q100``, ``cost_q500``,
      ``cost_q1000``, and ``cost_5x_min`` all rise sharply, and BOTH
      ``in_band_depth`` and ``out_of_band_depth`` fall sharply.
    * ``"null"``:
      Zero treatment effect across all outcomes.
    * ``"pretrend"``:
      Treated markets already widen monotonically from ``k = -6`` through ``+6``
      before the cut, cleanly caught by both the pre-path and placebo check.
    """
    valid_scenarios = (
        "compliance_only",
        "real_liquidity_effect",
        "null",
        "pretrend",
    )
    if scenario not in valid_scenarios:
        raise ValueError(f"Unknown scenario {scenario!r}; expected {valid_scenarios}")

    rng = np.random.default_rng(seed)
    dose_rng = np.random.default_rng(seed + 999)
    base_epoch = int(datetime(2099, 1, 1, 8, 0, 0, tzinfo=UTC).timestamp())
    exposure_cycle = ("allocation_replacement", "sponsor_change", "in_place_drift")

    # Poll offsets needed for snapshots: k in [-6..+6], plus 6..12h & 18..24h.
    snap_offsets = list(range(-6, 7))
    if include_secondary_horizons:
        snap_offsets.extend([7, 8, 9, 10, 11, 12, 18, 19, 20, 21, 22, 23, 24])
    snap_offsets = sorted(set(snap_offsets))

    brackets: list[WatcherBracket] = []
    for b in range(n_brackets):
        day_idx = b % n_days
        slot_in_day = b // n_days
        poll_L = float(
            base_epoch + day_idx * 86400 + (1 + 4 * slot_in_day) * 3600
        )
        poll_t0 = poll_L + HOUR_SECONDS
        utc_day = datetime.fromtimestamp(poll_t0, tz=UTC).strftime("%Y-%m-%d")
        bracket_id = f"WB-{b:03d}-{utc_day}"

        # Build ±24h hourly reward polls around (L, t0).
        poll_times = [poll_L + i * HOUR_SECONDS for i in range(-25, 1)] + [
            poll_t0 + j * HOUR_SECONDS for j in range(0, 26)
        ]

        # Common bracket-level shock (cancels in DiD) and realistic bracket-level
        # dose heterogeneity across cuts of varying magnitudes.
        bracket_post_shift = float(rng.normal(0.0, 0.0005))
        dose = float(dose_rng.uniform(0.75, 1.25))

        markets: list[WatcherMarket] = []
        poll_rows: dict[float, dict[str, dict[str, Any]]] = {
            t: {} for t in poll_times
        }
        cand_families: set[str] = set()

        total_markets = treated_per_bracket + comparators_per_bracket
        for m_idx in range(total_markets):
            is_treated = m_idx < treated_per_bracket
            role = "treated" if is_treated else "comparator"
            cid = f"0x{b:04x}{m_idx:04x}"
            family = (
                f"TFAM-{(b * treated_per_bracket + m_idx) % max(16, treated_per_bracket * 6):03d}"
                if is_treated
                else f"CFAM-{m_idx:03d}"
            )
            if is_treated:
                cand_families.add(family)

            fee_enabled = (m_idx % 2 == 0)
            exp_type = exposure_cycle[(b + m_idx) % len(exposure_cycle)]
            if is_treated:
                if exp_type == "allocation_replacement":
                    r_before = _raw_reward_row(
                        200.0, 0.0, 3.0, 100.0, start_date="2099-01-01"
                    )
                    r_after = _raw_reward_row(
                        100.0, 0.0, 3.0, 100.0, start_date="2099-01-02"
                    )
                elif exp_type == "sponsor_change":
                    r_before = _raw_reward_row(
                        100.0, 100.0, 3.0, 100.0, start_date="2099-01-01"
                    )
                    r_after = _raw_reward_row(
                        100.0, 20.0, 3.0, 100.0, start_date="2099-01-01"
                    )
                else:  # in_place_drift
                    r_before = _raw_reward_row(
                        200.0, 0.0, 3.0, 100.0, start_date="2099-01-01"
                    )
                    r_after = _raw_reward_row(
                        120.0, 0.0, 3.0, 100.0, start_date="2099-01-01"
                    )
            else:
                r_before = _raw_reward_row(
                    150.0, 0.0, 3.0, 100.0, start_date="2099-01-01"
                )
                r_after = _raw_reward_row(
                    150.0, 0.0, 3.0, 100.0, start_date="2099-01-01"
                )

            for t in poll_times:
                poll_rows[t][cid] = r_before if t <= poll_L else r_after

            # Include synthetic outcome-like keys in Gamma to prove they get stripped.
            gamma = dict(
                conditionId=cid,
                active=True,
                closed=False,
                feesEnabled=fee_enabled,
                outcomes='["Yes","No"]',
                clobTokenIds=json.dumps([f"{cid}-yes", f"{cid}-no"]),
                orderPriceMinTickSize="0.001",
                events=[
                    dict(
                        id=family,
                        tags=[dict(id="1", label="Synthetic", slug="synthetic")],
                        volume=999_999.0,
                        liquidity=500_000.0,
                    )
                ],
                bestBid=0.49,
                bestAsk=0.51,
                spread=0.02,
                lastTradePrice=0.50,
                oneHourPriceChange=0.01,
                liquidityNum=123_456.0,
                competitive=0.95,
                volume24hr=50_000.0,
            )

            base_mid = float(rng.uniform(0.35, 0.65))
            # Decide whether this treated market suffers synthetic book thinning post-cut.
            thinned_market = bool(
                is_treated and thinning_prob > 0.0 and rng.random() < thinning_prob
            )

            tokens_built: list[WatcherToken] = []
            for tok_idx, outcome_lbl in enumerate(("YES", "NO")):
                tok_mid = base_mid if tok_idx == 0 else (1.0 - base_mid)
                snaps: list[Snapshot] = []
                for k in snap_offsets:
                    poll_at = (
                        poll_L + (k + 1) * HOUR_SECONDS
                        if k < 0
                        else poll_t0 + k * HOUR_SECONDS
                    )
                    is_post = k >= 1
                    noise_off = float(rng.normal(0.0, 0.0005))
                    noise_sz = float(rng.normal(0.0, 8.0))
                    common_off = bracket_post_shift if is_post else 0.0

                    # Baseline book structure (band = 0.030, outer = 0.080):
                    #   In-band: 0.010 (160), 0.020 (200), 0.028 (180) -> 540 shares
                    #   Out-of-band: 0.045 (600), 0.060 (900), 0.075 (1500) -> 3000 shares
                    #   Baseline C(100)=0.010, C(500)=0.01904, C(1000)=0.03134.
                    levels: list[tuple[float, float]] = [
                        (max(0.003, 0.010 + common_off + noise_off), max(20.0, 160.0 + noise_sz)),
                        (max(0.014, 0.020 + common_off), max(20.0, 200.0 + noise_sz)),
                        (0.028, max(20.0, 180.0 + noise_sz)),
                        (0.045, max(50.0, 600.0 + 2.0 * noise_sz)),
                        (0.060, max(50.0, 900.0 + 2.0 * noise_sz)),
                        (0.075, max(100.0, 1500.0 + 3.0 * noise_sz)),
                    ]

                    if is_treated and scenario == "compliance_only" and is_post:
                        # Makers pull 200*dose shares from inside band & redeploy
                        # outside band at p_oob so C(1000) stays invariant (~0.03134)
                        # while spread/C(100) widen, in_band falls -200*dose, and
                        # out_of_band increases +200*dose (pure substitution).
                        s0 = 160.0 - 50.0 * dose
                        s1 = 200.0 - 80.0 * dose
                        s2 = 180.0 - 70.0 * dose
                        p0 = 0.010 + 0.004 * dose
                        in_cost = s0 * p0 + s1 * 0.020 + s2 * 0.028
                        rem_at_045 = (1000.0 - (s0 + s1 + s2) - 500.0) * 0.045
                        p_oob = (31.34 - in_cost - rem_at_045) / 500.0
                        levels = [
                            (max(0.005, p0 + common_off + noise_off), max(20.0, s0 + noise_sz)),
                            (max(0.018, 0.020 + common_off), max(20.0, s1 + noise_sz)),
                            (0.028, max(20.0, s2 + noise_sz)),
                            (p_oob, max(50.0, 500.0 + noise_sz)),
                            (0.045, max(50.0, 100.0 + 200.0 * dose + noise_sz)),
                            (0.060, max(50.0, 900.0 + 2.0 * noise_sz)),
                            (0.075, max(100.0, 1500.0 + 3.0 * noise_sz)),
                        ]
                    elif is_treated and scenario == "real_liquidity_effect" and is_post:
                        # Genuine liquidity withdrawal across the entire book.
                        levels = [
                            (max(0.005, 0.010 + 0.005 * dose + common_off + noise_off), max(20.0, 160.0 - 70.0 * dose + noise_sz)),
                            (max(0.019, 0.020 + 0.002 * dose + common_off), max(20.0, 200.0 - 90.0 * dose + noise_sz)),
                            (0.028, max(20.0, 180.0 - 80.0 * dose + noise_sz)),
                            (0.045 + 0.005 * dose, max(50.0, 600.0 - 250.0 * dose + noise_sz)),
                            (0.060 + 0.008 * dose, max(50.0, 900.0 - 350.0 * dose + noise_sz)),
                            (0.075, max(100.0, 1500.0 - 400.0 * dose + 2.0 * noise_sz)),
                        ]
                    elif is_treated and scenario == "pretrend":
                        # Steady widening and depth erosion from k = -6 onward
                        # (pre-existing divergence caught by pre-path & placebo).
                        step = max(0, min(k + 6, 12))
                        trend = 0.0008 * step
                        depth_drop = 8.0 * step
                        levels = [
                            (max(0.003, 0.010 + trend + common_off + noise_off), max(20.0, 160.0 - 0.3 * depth_drop + noise_sz)),
                            (max(0.015, 0.019 + 0.6 * trend + common_off), max(20.0, 200.0 - 0.4 * depth_drop + noise_sz)),
                            (0.028, max(20.0, 180.0 - 0.3 * depth_drop + noise_sz)),
                            (0.045 + 0.5 * trend, max(50.0, 600.0 - 1.5 * depth_drop + 2.0 * noise_sz)),
                            (0.060 + 0.5 * trend, max(50.0, 900.0 - 1.5 * depth_drop + 2.0 * noise_sz)),
                            (0.075, max(100.0, 1500.0 + 3.0 * noise_sz)),
                        ]

                    # Thinning injection: post-cut thinned treated markets go one-sided
                    # (dropping out of the cost sample with worst liquidity!).
                    drop_one_sided = bool(thinned_market and is_post)
                    book = _build_synthetic_book(
                        mid=tok_mid,
                        offsets_and_sizes=levels,
                        received_at=poll_at + 12.0,
                        one_sided=drop_one_sided,
                    )
                    snaps.append(
                        Snapshot(
                            poll_at=poll_at,
                            state=book,
                            rewards_fetch_finished_epoch=poll_at + 5.0,
                            book_received_epoch=poll_at + 12.0,
                        )
                    )
                tokens_built.append(
                    WatcherToken(
                        token_id=f"{cid}-{outcome_lbl.lower()}",
                        outcome=outcome_lbl,
                        snapshots=tuple(snaps),
                    )
                )

            markets.append(
                WatcherMarket(
                    condition_id=cid,
                    role=role,
                    event_family=family,
                    gamma=gamma,
                    raw_before=r_before,
                    raw_after=r_after,
                    lifecycle_screen="pass",
                    tokens=tuple(tokens_built),
                    category="Synthetic",
                    volume24hr_pre_L=50_000.0,
                )
            )

        brackets.append(
            WatcherBracket(
                bracket_id=bracket_id,
                poll_L=poll_L,
                poll_t0=poll_t0,
                utc_day=utc_day,
                poll_cadence="hourly",
                reward_polls=tuple((t, poll_rows[t]) for t in poll_times),
                markets=tuple(markets),
                candidate_families=frozenset(cand_families),
            )
        )

    return tuple(brackets)


__all__ = [
    "BRACKET_BOOTSTRAP_SEED",
    "COMPLIANCE_OUTCOMES",
    "DAY_BOOTSTRAP_SEED",
    "DIRECTIONS",
    "DRAFT_CARD_PATH",
    "EXECUTABLE_OUTCOMES",
    "EXPOSURE_STRATA",
    "EXPOSURE_TYPES",
    "FEE_STRATA",
    "FILLABLE_OUTCOMES",
    "FIXED_WALK_SIZES",
    "GAMMA_STRUCTURAL_ALLOWLIST",
    "HORIZONS",
    "MIN_SIZE_MULTIPLIERS",
    "OUTCOMES",
    "PATH_OFFSETS",
    "PIPELINE_VERSION",
    "PRIMARY_OUTCOME",
    "PROPOSED_UPGRADE_PATH",
    "SIGN_FLIP_SEED",
    "SUPPORT_DIFF_GUARD",
    "SYNTHETIC_LABEL",
    "VENUE_WIDE_THRESHOLD",
    "BlindingError",
    "BookState",
    "Snapshot",
    "WatcherBracket",
    "WatcherMarket",
    "WatcherToken",
    "audit_poll_coverage_blind",
    "bracket_bootstrap_ci",
    "ci_excludes_zero",
    "classify_rate_event",
    "day_bootstrap_ci",
    "day_sign_flip_pvalue",
    "day_t_interval",
    "dumps",
    "generate_synthetic_watcher_brackets",
    "is_stable_comparator",
    "is_venue_wide_bracket",
    "jsonable",
    "lee_trimming_bounds",
    "load_real_watcher_panel",
    "material_including_sponsor",
    "registered_parameters",
    "require_unblind_approval",
    "run_watcher_study",
    "screen_watcher_market",
    "student_t_cdf",
    "student_t_quantile",
    "venue_rate_change_share",
    "watcher_contamination_screen",
    "watcher_placebo_check",
    "watcher_state_measures",
    "whitelist_gamma_metadata",
]
