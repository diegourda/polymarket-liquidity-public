"""Unit and synthetic validation tests for pmliq.watcher_snapshot_study.

Strictly outcome-blind: every test uses hand-computed fixtures or synthetic
data only. Zero private snapshots or real outcome values are ever touched.
"""

from __future__ import annotations

import dataclasses
import gzip
import json
import math
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from pmliq import watcher_snapshot_study as wss  # noqa: E402

HOUR = 3600.0
POLL_L = 1_000_000.0
POLL_T0 = POLL_L + HOUR


def make_state(bids, asks, received=0.0, ts=None, bc=True, ac=True):
    return wss.BookState(received, ts, tuple(bids), tuple(asks), bc, ac)


def make_row(
    native=200.0,
    sponsored=0.0,
    max_spread=3.0,
    min_size=100.0,
    start_date="2099-01-01",
    extra_configs=None,
):
    configs = [dict(id="C1", rate_per_day=float(native), start_date=start_date)]
    if extra_configs:
        configs.extend(extra_configs)
    return dict(
        native_daily_rate=float(native),
        sponsored_daily_rate=float(sponsored),
        total_daily_rate=float(native + sponsored),
        rate_per_day=float(native),
        rewards_max_spread=float(max_spread),
        rewards_min_size=float(min_size),
        rewards_config=configs,
    )


def make_gamma(cid="0xabc", fee=True, family="FAM-1", tick="0.001", **extra):
    base = dict(
        conditionId=cid,
        active=True,
        closed=False,
        feesEnabled=fee,
        outcomes='["Yes","No"]',
        clobTokenIds='["tok-y","tok-n"]',
        orderPriceMinTickSize=tick,
        events=[
            dict(
                id=family,
                tags=[dict(id="t1", label="Tech", slug="tech", extraField="drop")],
                volume=123_456.0,
                liquidity=50_000.0,
            )
        ],
        bestBid=0.49,
        bestAsk=0.51,
        spread=0.02,
        lastTradePrice=0.50,
        oneHourPriceChange=0.03,
        liquidity=9999.0,
        liquidityNum=9999.0,
        liquidityClob=8888.0,
        competitive=0.92,
        volume=500_000.0,
        volume24hr=75_000.0,
        volume1wk=250_000.0,
        outcomePrices='["0.50","0.50"]',
    )
    base.update(extra)
    return base


# --------------------------------------------------------------------------
# 1. Blinding guard, blind coverage audit, and Gamma metadata allow-list
# --------------------------------------------------------------------------


def test_blinding_guard_refuses_real_paths_before_filesystem(monkeypatch):
    def _no_fs(*_args, **_kwargs):
        raise AssertionError("filesystem must never be touched before BlindingError")

    monkeypatch.setattr(Path, "exists", _no_fs)
    monkeypatch.setattr(Path, "stat", _no_fs)
    with pytest.raises(wss.BlindingError):
        wss.require_unblind_approval(["/nonexistent/private/books-20261211.json.gz"], False)
    with pytest.raises(wss.BlindingError):
        wss.load_real_watcher_panel(["/nonexistent/private/books-20261211.json.gz"])
    # Empty path list is allowed; approved path reaches NotImplementedError.
    wss.require_unblind_approval([], False)
    with pytest.raises(NotImplementedError):
        wss.load_real_watcher_panel(["/some/path"], unblind_approved=True)


def test_audit_poll_coverage_blind_metrics_and_refusals(tmp_path):
    p1 = tmp_path / "rewards-20990101T000000Z.json.gz"
    p2 = tmp_path / "rewards-20990101T010000Z.json.gz"
    p3 = tmp_path / "rewards-20990101T040000Z.json.gz"
    with gzip.open(p1, "wt", encoding="utf-8") as h:
        json.dump(
            dict(
                fetched_at="2099-01-01T00:00:00Z",
                fetch_finished_epoch=1000.0,
                rows=[
                    dict(condition_id="c1", rate_per_day=100.0),
                    dict(condition_id="c2", rate_per_day=100.0),
                ],
            ),
            h,
        )
    with gzip.open(p2, "wt", encoding="utf-8") as h:
        json.dump(
            dict(
                fetched_at="2099-01-01T01:00:00Z",
                fetch_finished_epoch=4600.0,
                rows=[
                    dict(condition_id="c1", rate_per_day=100.0),
                    dict(condition_id="c2", rate_per_day=110.0),
                ],
            ),
            h,
        )
    with gzip.open(p3, "wt", encoding="utf-8") as h:
        json.dump(
            dict(
                fetched_at="2099-01-01T04:00:00Z",
                fetch_finished_epoch=15400.0,
                rows=[
                    dict(condition_id="c1", rate_per_day=50.0),
                    dict(condition_id="c2", rate_per_day=50.0),
                ],
            ),
            h,
        )
    presence = {
        "2099-01-01T00:00:00Z": dict(
            rewards_fetch_finished_epoch=1000.0,
            books_fetch_started_epoch=1004.0,
            tokens_requested=4,
            tokens_present=4,
            token_received_epochs={"t1": 1005.0, "t2": 1006.0, "t3": 1007.0, "t4": 1008.0},
        ),
        "2099-01-01T01:00:00Z": dict(
            rewards_fetch_finished_epoch=4600.0,
            books_fetch_started_epoch=4606.0,
            tokens_requested=4,
            tokens_present=3,
            token_received_epochs={"t1": 4607.0, "t2": 4609.0, "t3": 4611.0},
        ),
        "2099-01-01T04:00:00Z": dict(
            rewards_fetch_finished_epoch=15400.0,
            books_fetch_started_epoch=15403.0,
            tokens_requested=4,
            tokens_present=4,
        ),
    }
    report = wss.audit_poll_coverage_blind([p1, p2, p3], presence)
    assert report["mode"] == "blind_coverage_only"
    assert report["outcomes_read"] is False
    assert report["polls_audited"] == 3
    assert report["brackets_audited"] == 2
    assert report["hourly_brackets"] == 1
    assert report["sparse_brackets"] == 1
    assert report["venue_wide_brackets"] == 1
    assert report["brackets"][0]["venue_wide"] is False
    assert report["brackets"][1]["venue_wide"] is True
    assert report["token_availability_summary"]["min"] == pytest.approx(0.75)
    assert report["token_availability_summary"]["max"] == pytest.approx(1.0)
    assert report["poll_fetch_lag_seconds"]["median"] == pytest.approx(4.0)

    # Must refuse any books-* filename BEFORE opening.
    with pytest.raises(wss.BlindingError):
        wss.audit_poll_coverage_blind([tmp_path / "books-20990101T000000Z.json.gz"], {})

    # Must refuse any book/price/size key inside presence metadata.
    bad_presence = {
        "2099-01-01T00:00:00Z": dict(
            tokens_requested=2, tokens_present=2, bids=[[0.49, 100]]
        )
    }
    with pytest.raises(wss.BlindingError):
        wss.audit_poll_coverage_blind([p1], bad_presence)


def test_whitelist_gamma_metadata_strips_all_outcome_like_fields():
    raw = make_gamma()
    clean = wss.whitelist_gamma_metadata(raw)
    assert set(clean.keys()) <= wss.GAMMA_STRUCTURAL_ALLOWLIST
    assert clean["conditionId"] == "0xabc"
    assert clean["active"] is True
    assert clean["closed"] is False
    assert clean["feesEnabled"] is True
    assert clean["orderPriceMinTickSize"] == "0.001"
    for forbidden in (
        "bestBid",
        "bestAsk",
        "spread",
        "lastTradePrice",
        "oneHourPriceChange",
        "liquidity",
        "liquidityNum",
        "liquidityClob",
        "competitive",
        "volume",
        "volume24hr",
        "volume1wk",
        "outcomePrices",
    ):
        assert forbidden not in clean
    # Nested event dicts must also be stripped of volume/liquidity/etc.
    assert clean["events"] == [
        dict(id="FAM-1", tags=[dict(id="t1", label="Tech", slug="tech")])
    ]


# --------------------------------------------------------------------------
# 2. Exposure classification & venue-wide 25% exclusion rule
# --------------------------------------------------------------------------


def test_classify_rate_event_three_exposure_types_and_exclusions():
    # Allocation replacement: start_date changed.
    ev_alloc = wss.classify_rate_event(
        make_row(200.0, 0.0, start_date="2099-01-01"),
        make_row(120.0, 0.0, start_date="2099-01-02"),
    )
    assert ev_alloc is not None
    assert ev_alloc["exposure_type"] == "allocation_replacement"
    assert ev_alloc["direction"] == "cut"
    assert ev_alloc["rate_change"] == pytest.approx(-80.0)
    assert ev_alloc["start_date_changed"] is True

    # Sponsor change (cut): native unchanged, sponsored cut by $80 (80%).
    ev_spon_cut = wss.classify_rate_event(
        make_row(100.0, 100.0, start_date="2099-01-01"),
        make_row(100.0, 20.0, start_date="2099-01-02"),  # daily rollover still sponsor!
    )
    assert ev_spon_cut is not None
    assert ev_spon_cut["exposure_type"] == "sponsor_change"
    assert ev_spon_cut["direction"] == "cut"
    assert ev_spon_cut["sponsored_change"] == pytest.approx(-80.0)

    # Sponsor change (increase from 0 -> 50 on 100 native = +50% total).
    ev_spon_inc = wss.classify_rate_event(
        make_row(100.0, 0.0, start_date="2099-01-01"),
        make_row(100.0, 50.0, start_date="2099-01-01"),
    )
    assert ev_spon_inc is not None
    assert ev_spon_inc["exposure_type"] == "sponsor_change"
    assert ev_spon_inc["direction"] == "increase"

    # In-place drift: same start_date, native moved in place.
    ev_drift = wss.classify_rate_event(
        make_row(200.0, 0.0, start_date="2099-01-01"),
        make_row(140.0, 0.0, start_date="2099-01-01"),
    )
    assert ev_drift is not None
    assert ev_drift["exposure_type"] == "in_place_drift"
    assert ev_drift["direction"] == "cut"
    assert ev_drift["start_date_changed"] is False

    # Exclusions: rule change, below $25, below 20%, prior rate == 0.
    assert (
        wss.classify_rate_event(
            make_row(200.0, max_spread=3.0), make_row(100.0, max_spread=4.0)
        )
        is None
    )
    assert (
        wss.classify_rate_event(
            make_row(200.0, min_size=50.0), make_row(100.0, min_size=100.0)
        )
        is None
    )
    assert wss.classify_rate_event(make_row(50.0), make_row(30.0)) is None  # $20 < $25
    assert wss.classify_rate_event(make_row(500.0), make_row(450.0)) is None  # 10% < 20%
    assert wss.classify_rate_event(make_row(0.0), make_row(100.0)) is None


def test_is_venue_wide_bracket_25_percent_both_directions():
    before = {"a": {"rate_per_day": 600.0}, "b": {"rate_per_day": 400.0}}
    # Exact 25% down and up both count.
    assert wss.is_venue_wide_bracket(
        before, {"a": {"rate_per_day": 450.0}, "b": {"rate_per_day": 300.0}}
    )
    assert wss.is_venue_wide_bracket(
        before, {"a": {"rate_per_day": 750.0}, "b": {"rate_per_day": 500.0}}
    )
    # 24.9% down or up does not trigger.
    assert not wss.is_venue_wide_bracket(
        before, {"a": {"rate_per_day": 451.0}, "b": {"rate_per_day": 300.0}}
    )
    assert not wss.is_venue_wide_bracket(
        before, {"a": {"rate_per_day": 749.0}, "b": {"rate_per_day": 500.0}}
    )
    # Sequence input also works.
    assert wss.is_venue_wide_bracket(
        [{"rate_per_day": 100.0}], [{"rate_per_day": 130.0}]
    )


def test_contamination_screen_catches_sponsor_moves():
    # Native rate is flat ($100), but sponsored rate jumps $20 -> $30 inside -24h.
    base = make_row(100.0, 20.0)
    spon_bump = make_row(100.0, 30.0)
    after = make_row(50.0, 20.0)
    times = [POLL_L + i * HOUR for i in range(-25, 1)] + [
        POLL_T0 + j * HOUR for j in range(0, 26)
    ]
    polls = []
    for t in times:
        if t == POLL_L - 5 * HOUR:
            polls.append((t, {"m1": spon_bump}))
        elif t <= POLL_L:
            polls.append((t, {"m1": base}))
        else:
            polls.append((t, {"m1": after}))
    br = wss.WatcherBracket("B1", POLL_L, POLL_T0, tuple(polls), ())
    assert wss.material_including_sponsor(base, spon_bump) is True
    assert wss.watcher_contamination_screen("m1", br) == "contaminated_pre"


# --------------------------------------------------------------------------
# 3. Exact doubled-tick book-state measures & retained-depth exhaustion
# --------------------------------------------------------------------------


def test_watcher_state_measures_hand_computed_and_partition():
    # Mid = 0.500; spread = 0.020 (20 ticks of 0.001, 2 ticks of 0.01).
    # Band = 0.030 => in-band bids [0.470, 0.490], asks [0.510, 0.530].
    # Outer = min(0.030 + 0.050, 0.100) = 0.080 =>
    #   out-of-band bids [0.420, 0.470), asks (0.530, 0.580].
    bids = [
        (0.49, 100.0),  # in-band
        (0.48, 200.0),  # in-band
        (0.47, 150.0),  # exact band edge -> IN-BAND
        (0.46, 300.0),  # strictly outside band -> OUT-OF-BAND
        (0.42, 400.0),  # exact outer edge -> OUT-OF-BAND
        (0.40, 500.0),  # outside outer edge -> neither
    ]
    asks = [
        (0.51, 100.0),  # in-band
        (0.52, 300.0),  # in-band
        (0.53, 100.0),  # exact band edge -> IN-BAND
        (0.55, 500.0),  # strictly outside band -> OUT-OF-BAND
        (0.58, 300.0),  # exact outer edge -> OUT-OF-BAND
        (0.60, 500.0),  # outside outer edge -> neither
    ]
    m = wss.watcher_state_measures(
        make_state(bids, asks), band=0.03, min_size=200.0, tick_size=0.01
    )
    assert m["status"] == "valid"
    assert m["mid"] == pytest.approx(0.50)
    assert m["spread"] == pytest.approx(0.02)
    assert m["spread_ticks"] == pytest.approx(2.0)

    # In-band depth: bids 100+200+150=450, asks 100+300+100=500 -> mean 475.
    assert m["in_band_depth_bid"] == pytest.approx(450.0)
    assert m["in_band_depth_ask"] == pytest.approx(500.0)
    assert m["in_band_depth"] == pytest.approx(475.0)

    # Out-of-band depth: bids 300+400=700, asks 500+300=800 -> mean 750.
    assert m["out_of_band_depth_bid"] == pytest.approx(700.0)
    assert m["out_of_band_depth_ask"] == pytest.approx(800.0)
    assert m["out_of_band_depth"] == pytest.approx(750.0)
    assert m["out_of_band_outer_edge"] == pytest.approx(0.08)

    # Exact partition property: in_band + out_of_band == total within outer cap.
    assert m["in_band_depth_bid"] + m["out_of_band_depth_bid"] == pytest.approx(1150.0)
    assert m["in_band_depth_ask"] + m["out_of_band_depth_ask"] == pytest.approx(1300.0)

    # Walk costs:
    # C(100): buy 100@0.51 -> 0.01; sell 100@0.49 -> 0.01; avg 0.01.
    assert m["walks"]["q100"]["cost"] == pytest.approx(0.01)
    # 2x min_size = 400:
    #   buy: 100@0.51 + 300@0.52 -> avg 0.5175 -> c_buy = 0.0175
    #   sell: 100@0.49 + 200@0.48 + 100@0.47 -> avg 0.48 -> c_sell = 0.02
    assert m["walks"]["2x_min"]["q"] == pytest.approx(400.0)
    assert m["walks"]["2x_min"]["c_buy"] == pytest.approx(0.0175)
    assert m["walks"]["2x_min"]["c_sell"] == pytest.approx(0.02)
    assert m["walks"]["2x_min"]["cost"] == pytest.approx(0.01875)
    # 5x min_size = 1000 == q1000:
    assert m["walks"]["5x_min"]["q"] == pytest.approx(1000.0)
    assert m["walks"]["5x_min"]["cost"] == pytest.approx(m["walks"]["q1000"]["cost"])
    # Monotonicity across increasing sizes.
    assert (
        m["walks"]["q100"]["cost"]
        <= m["walks"]["2x_min"]["cost"]
        <= m["walks"]["q500"]["cost"]
        <= m["walks"]["q1000"]["cost"]
    )
    # q2500 exceeds total 1650 bids and 1800 asks -> displayed exhaustion, never 0.
    assert m["walks"]["q2500"]["cost"] is None
    assert m["walks"]["q2500"]["status_buy"] == wss.INSUFFICIENT_DISPLAYED
    assert m["walks"]["q2500"]["status_sell"] == wss.INSUFFICIENT_DISPLAYED


def test_retained_prefix_exhaustion_and_outer_edge_measurability():
    # Top-20 truncated book (complete=False) reaching only 0.45 / 0.55 with 200 shares/side.
    bids = [(0.49, 100.0), (0.45, 100.0)]
    asks = [(0.51, 100.0), (0.55, 100.0)]
    trunc = make_state(bids, asks, bc=False, ac=False)
    m = wss.watcher_state_measures(trunc, band=0.03, min_size=100.0, tick_size=0.001)
    assert m["spread_ticks"] == pytest.approx(20.0)
    # q100 fills, q500 hits retained depth limit (NOT insufficient_displayed_depth!).
    assert m["walks"]["q100"]["status_buy"] == wss.FILLABLE
    assert m["walks"]["q500"]["cost"] is None
    assert m["walks"]["q500"]["status_buy"] == wss.INSUFFICIENT_RETAINED
    assert m["walks"]["q500"]["status_sell"] == wss.INSUFFICIENT_RETAINED
    # Band = 0.03 (0.47..0.53) IS reached by worst retained levels (0.45, 0.55).
    assert m["in_band_measurable_bid"] is True
    assert m["in_band_measurable_ask"] is True
    assert m["in_band_depth"] == pytest.approx(100.0)
    # Outer edge = 0.08 (0.42..0.58) is NOT reached by 0.45/0.55 -> None!
    assert m["out_of_band_measurable_bid"] is False
    assert m["out_of_band_measurable_ask"] is False
    assert m["out_of_band_depth"] is None

    # Extending worst retained level exactly to 0.42 / 0.58 makes out-of-band measurable!
    trunc_edge = make_state(
        [(0.49, 100.0), (0.45, 100.0), (0.42, 50.0)],
        [(0.51, 100.0), (0.55, 100.0), (0.58, 70.0)],
        bc=False,
        ac=False,
    )
    m2 = wss.watcher_state_measures(trunc_edge, band=0.03)
    assert m2["out_of_band_measurable_bid"] is True
    assert m2["out_of_band_measurable_ask"] is True
    assert m2["out_of_band_depth_bid"] == pytest.approx(150.0)
    assert m2["out_of_band_depth_ask"] == pytest.approx(170.0)
    assert m2["out_of_band_depth"] == pytest.approx(160.0)


# --------------------------------------------------------------------------
# 4. Small-cluster inference: Student-t, co-primary bootstraps, sign-flip
# --------------------------------------------------------------------------


def test_student_t_quantile_textbook_accuracy():
    # Exact analytic values for df=1 (Cauchy) and df=2, plus standard textbook
    # 97.5th percentiles (two-sided 95% critical values) for df=5, 10, 20, 39.
    reference = [
        (1, math.tan(0.475 * math.pi)),
        (2, math.sqrt(2.0 / (4.0 * 0.025 * 0.975) - 2.0)),
        (5, 2.570581835636314),
        (10, 2.228138851986273),
        (20, 2.085963447265836),
        (39, 2.022690920036760),
    ]
    for df, expected in reference:
        got = wss.student_t_quantile(0.975, df)
        assert abs(got - expected) < 1e-10
        assert abs(wss.student_t_cdf(got, df) - 0.975) < 1e-12
        # Symmetry: quantile(0.025) == -quantile(0.975).
        assert abs(wss.student_t_quantile(0.025, df) + got) < 1e-12


def test_day_t_interval_matches_textbook_formula_and_handles_small_g():
    vals = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    days = ["2099-01-01", "2099-01-02", "2099-01-03", "2099-01-04", "2099-01-05", "2099-01-06"]
    res = wss.day_t_interval(vals, days)
    mean = sum(vals) / 6.0
    s = math.sqrt(sum((v - mean) ** 2 for v in vals) / 5.0)
    se_expected = s / math.sqrt(6.0)
    t_crit = wss.student_t_quantile(0.975, 5)
    assert res["G"] == 6
    assert res["df"] == 5
    assert res["se"] == pytest.approx(se_expected, rel=1e-12)
    assert res["t_crit"] == pytest.approx(t_crit, rel=1e-12)
    assert res["ci95"][0] == pytest.approx(mean - t_crit * se_expected, rel=1e-12)
    assert res["ci95"][1] == pytest.approx(mean + t_crit * se_expected, rel=1e-12)

    # Single day (df = 0) degrades gracefully with None interval.
    single = wss.day_t_interval([1.0, 2.0], ["2099-01-01", "2099-01-01"])
    assert single["ci95"] is None and single["df"] == 0


def test_coprimary_bootstraps_and_exact_vs_mc_sign_flip():
    # Correlated brackets within days: 8 days × 3 identical brackets/day.
    day_vals = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    contrasts = [v for v in day_vals for _ in range(3)]
    days = [f"2099-01-{i+1:02d}" for i in range(8) for _ in range(3)]

    ci_b = wss.bracket_bootstrap_ci(contrasts, replicates=5000, seed=wss.BRACKET_BOOTSTRAP_SEED)
    day_out = wss.day_bootstrap_ci(contrasts, days, replicates=5000, seed=wss.DAY_BOOTSTRAP_SEED)
    ci_d = day_out["ci95"]
    # Day-clustered CI must be noticeably wider than bracket CI under within-day correlation!
    assert (ci_d[1] - ci_d[0]) > 1.3 * (ci_b[1] - ci_b[0])
    assert day_out["G"] == 8
    assert day_out["brackets_per_day"] == dict(min=3, median=3.0, max=3)

    # Zero-endpoint rule: exact 0.0 counts as including zero.
    assert wss.ci_excludes_zero([0.0, 1.0]) is False
    assert wss.ci_excludes_zero([-1.0, 0.0]) is False
    assert wss.ci_excludes_zero([0.0001, 1.0]) is True

    # Exact sign-flip enumeration for G = 4 (all positive -> only + + + + and - - - - hit |T|).
    sf4 = wss.day_sign_flip_pvalue(
        [1.0, 2.0, 3.0, 4.0], ["d1", "d2", "d3", "d4"]
    )
    assert sf4["method"] == "exact_enumeration"
    assert sf4["draws"] == 16
    assert sf4["min_possible_p"] == pytest.approx(2.0 / 16.0)
    assert sf4["p_value"] == pytest.approx(2.0 / 16.0)

    # Monte Carlo sign-flip for G = 25 > 20.
    vals25 = [float(i + 1) for i in range(25)]
    days25 = [f"2099-01-{i+1:02d}" for i in range(25)]
    sf25 = wss.day_sign_flip_pvalue(vals25, days25, mc_draws=10_000, seed=wss.SIGN_FLIP_SEED)
    assert sf25["method"] == "monte_carlo"
    assert sf25["G"] == 25
    assert sf25["draws"] == 10_000
    assert sf25["p_value"] == pytest.approx(1.0 / 10_001.0)


# --------------------------------------------------------------------------
# 5. Lee trimming bounds, 10pp support guard, and screening rules
# --------------------------------------------------------------------------


def test_lee_trimming_bounds_exact_and_monotonic():
    # Equal support -> zero width, equals difference in means.
    eq = wss.lee_trimming_bounds([1.0, 2.0], 2, [0.0, 1.0], 2)
    assert eq["trimmed_group"] == "none"
    assert eq["lower"] == pytest.approx(1.0)
    assert eq["upper"] == pytest.approx(1.0)

    # Comparator has 100% support (4/4), treated has 50% support (2/4).
    # Trim 50% of comparator [0, 1, 2, 10]:
    #   keep top 2 -> mean(2, 10)=6 -> lower = 5 - 6 = -1
    #   keep bottom 2 -> mean(0, 1)=0.5 -> upper = 5 - 0.5 = 4.5
    b = wss.lee_trimming_bounds([4.0, 6.0], 4, [0.0, 1.0, 2.0, 10.0], 4)
    assert b["trimmed_group"] == "comparator"
    assert b["trim_fraction"] == pytest.approx(0.5)
    assert b["lower"] == pytest.approx(-1.0)
    assert b["upper"] == pytest.approx(4.5)
    naive = 5.0 - 3.25
    assert b["lower"] <= naive <= b["upper"]

    # Treated has higher support (4/4 vs 2/4): trims treated tails.
    bt = wss.lee_trimming_bounds([0.0, 2.0, 4.0, 10.0], 4, [1.0, 3.0], 4)
    assert bt["trimmed_group"] == "treated"
    assert bt["lower"] == pytest.approx(1.0 - 2.0)  # mean(0,2) - 2 = -1
    assert bt["upper"] == pytest.approx(7.0 - 2.0)  # mean(4,10) - 2 = 5


def test_strict_lifecycle_and_venue_wide_and_suppression():
    brs = wss.generate_synthetic_watcher_brackets(
        "null", n_brackets=2, n_days=2, seed=42, include_secondary_horizons=False
    )
    br0 = brs[0]
    m0 = br0.markets[0]
    # Strict lifecycle_screen == "pass".
    assert wss.screen_watcher_market(m0, br0)["status"] == "eligible"
    for bad_lc, expected in [
        ("fail", "lifecycle_fail"),
        (None, "lifecycle_incomplete"),
        ("pending", "lifecycle_invalid"),
    ]:
        bad_m = dataclasses.replace(m0, lifecycle_screen=bad_lc)
        assert wss.screen_watcher_market(bad_m, br0)["status"] == expected

    # Venue-wide bracket excluded; sparse bracket separated; below minimum suppressed.
    vw_br = dataclasses.replace(
        brs[0],
        venue_before_markets={"x": {"rate_per_day": 1000.0}},
        venue_after_markets={"x": {"rate_per_day": 600.0}},
    )
    sparse_br = dataclasses.replace(brs[1], poll_cadence="sparse")
    res = wss.run_watcher_study(
        [vw_br, sparse_br], synthetic=True, replicates=500, sign_flip_draws=500
    )
    assert res["accounting"]["brackets"]["venue_wide_excluded"] == 1
    assert res["accounting"]["brackets"]["sparse_poll_separate"] == 1
    assert res["accounting"]["brackets"]["usable_hourly"] == 0
    assert res["estimates"]["cut"]["cost_q100"]["main"]["status"] == "below_registered_minimum"
    assert res["estimates"]["cut"]["cost_q100"]["main"]["estimate"] is None
    assert res["estimates"]["cut"]["spread"]["main"]["status"] == wss.SUPPRESSED
    assert res["event_time_paths"]["cut"]["status"] == wss.SUPPRESSED


def test_single_token_mirror_diagnostic():
    brs = wss.generate_synthetic_watcher_brackets(
        "real_liquidity_effect",
        n_brackets=24,
        n_days=20,
        treated_per_bracket=3,
        comparators_per_bracket=8,
        seed=101,
        include_secondary_horizons=False,
    )
    # Blank NO token snapshots on the first treated market of every bracket.
    modified = []
    for br in brs:
        mkts = list(br.markets)
        m0 = mkts[0]
        empty_no = dataclasses.replace(m0.tokens[1], snapshots=())
        mkts[0] = dataclasses.replace(m0, tokens=(m0.tokens[0], empty_no))
        modified.append(dataclasses.replace(br, markets=tuple(mkts)))

    both_req = wss.run_watcher_study(
        modified, synthetic=True, require_both_tokens=True, replicates=500, sign_flip_draws=500
    )
    single_ok = wss.run_watcher_study(
        modified, synthetic=True, require_both_tokens=False, replicates=500, sign_flip_draws=500
    )
    assert both_req["accounting"]["single_token_drop_count"] == 24
    # With require_both_tokens=True, 24 treated markets drop (72 -> 48 < 60 minimum).
    assert both_req["estimates"]["cut"]["cost_q100"]["main"]["status"] == "below_registered_minimum"
    # With require_both_tokens=False, all 72 treated markets are recovered!
    assert single_ok["estimates"]["cut"]["cost_q100"]["main"]["status"] == "activated"
    assert single_ok["estimates"]["cut"]["cost_q100"]["main"]["treated_events"] == 72


# --------------------------------------------------------------------------
# 6. End-to-end synthetic scenario recovery & thinning-book guard tests
# --------------------------------------------------------------------------


def test_synthetic_scenario_compliance_only_recovery():
    brs = wss.generate_synthetic_watcher_brackets(
        "compliance_only", n_brackets=28, n_days=21, seed=20261215
    )
    res = wss.run_watcher_study(
        brs, synthetic=True, replicates=2000, sign_flip_draws=5000
    )
    assert res["pipeline_version"] == "watcher-snapshot-study-v1"
    assert res["label"] == wss.SYNTHETIC_LABEL

    cut = res["estimates"]["cut"]
    # First-stage compliance outcomes move strongly & pass placebo.
    assert cut["in_band_depth"]["main"]["estimate"] < -150.0
    assert cut["in_band_depth"]["main"]["different_from_zero"] is True
    assert cut["in_band_depth"]["main"]["placebo_status"] == "pass"

    assert cut["cost_q100"]["main"]["estimate"] > 0.003
    assert cut["cost_q100"]["main"]["different_from_zero"] is True
    assert cut["cost_q100"]["main"]["placebo_status"] == "pass"

    assert cut["spread_ticks"]["main"]["estimate"] > 6.0
    assert cut["spread_ticks"]["main"]["different_from_zero"] is True

    # Substitution: out_of_band_depth INCREASES sharply!
    assert cut["out_of_band_depth"]["main"]["estimate"] > 150.0
    assert cut["out_of_band_depth"]["main"]["different_from_zero"] is True
    assert cut["out_of_band_depth"]["main"]["placebo_status"] == "pass"

    # Deeper executable liquidity C(1000) is a clean NULL!
    assert abs(cut["cost_q1000"]["main"]["estimate"]) < 0.0005
    assert cut["cost_q1000"]["main"]["different_from_zero"] is False

    # Secondary horizons (6-12h, 18-24h) and exposure/fee strata populated.
    assert cut["cost_q100"]["post_6_12h"]["estimate"] > 0.003
    assert cut["cost_q100"]["post_18_24h"]["estimate"] > 0.003
    for exp_key in wss.EXPOSURE_STRATA:
        assert res["exposure_strata"]["cut"][exp_key]["cost_q100"]["estimate"] > 0.003
    for fee_key in wss.FEE_STRATA:
        assert res["fee_strata"]["cut"][fee_key]["cost_q100"]["estimate"] > 0.003

    # Event-time path k in [-6..+6] is flat pre-L and jumps at k >= +1.
    path = {row["k"]: row["estimate"] for row in res["event_time_paths"]["cut"]["cost_q100"]}
    assert set(path.keys()) == set(wss.PATH_OFFSETS)
    assert all(abs(path[k]) < 0.0005 for k in range(-6, 0))
    assert all(path[k] > 0.003 for k in range(1, 7))


def test_synthetic_scenario_real_liquidity_effect_recovery():
    brs = wss.generate_synthetic_watcher_brackets(
        "real_liquidity_effect", n_brackets=28, n_days=21, seed=20261215
    )
    res = wss.run_watcher_study(
        brs, synthetic=True, replicates=2000, sign_flip_draws=5000
    )
    cut = res["estimates"]["cut"]
    # Costs rise across the entire size ladder (touch AND deep book).
    assert cut["cost_q100"]["main"]["estimate"] > 0.004
    assert cut["cost_q500"]["main"]["estimate"] > 0.011
    assert cut["cost_q1000"]["main"]["estimate"] > 0.013
    assert cut["cost_5x_min"]["main"]["estimate"] > 0.011
    for o in ("cost_q100", "cost_q500", "cost_q1000", "cost_5x_min"):
        assert cut[o]["main"]["different_from_zero"] is True
        assert cut[o]["main"]["placebo_status"] == "pass"
        assert cut[o]["main"]["secondary_checks"]["sign_flip"]["p_value"] < 0.01
        assert cut[o]["main"]["secondary_checks"]["day_t_interval"]["p_value"] < 0.01

    # Both in-band AND out-of-band depth fall sharply (no substitution).
    assert cut["in_band_depth"]["main"]["estimate"] < -200.0
    assert cut["out_of_band_depth"]["main"]["estimate"] < -800.0
    assert cut["out_of_band_depth"]["main"]["different_from_zero"] is True


def test_synthetic_scenario_null_and_pretrend_recovery():
    brs_null = wss.generate_synthetic_watcher_brackets(
        "null", n_brackets=28, n_days=21, seed=20261215, include_secondary_horizons=False
    )
    res_null = wss.run_watcher_study(
        brs_null, synthetic=True, replicates=2000, sign_flip_draws=5000
    )
    for o in ("spread", "in_band_depth", "cost_q100", "cost_q500", "cost_q1000", "out_of_band_depth"):
        cell = res_null["estimates"]["cut"][o]["main"]
        assert cell["different_from_zero"] is False
        assert cell["placebo_status"] == "uninformative"

    brs_pre = wss.generate_synthetic_watcher_brackets(
        "pretrend", n_brackets=28, n_days=21, seed=20261215, include_secondary_horizons=False
    )
    res_pre = wss.run_watcher_study(
        brs_pre, synthetic=True, replicates=2000, sign_flip_draws=5000
    )
    for o in ("spread", "in_band_depth", "cost_q100", "cost_q500", "cost_q1000", "out_of_band_depth"):
        cell = res_pre["estimates"]["cut"][o]["main"]
        assert cell["placebo_status"] == "fail_main_downgraded_to_descriptive"
    # Pre-period path shows clear upward drift before L (k = -6 -> -1).
    pre_path = {row["k"]: row["estimate"] for row in res_pre["event_time_paths"]["cut"]["cost_q100"]}
    assert pre_path[-6] < pre_path[-4] < pre_path[-1] < pre_path[1]


def test_synthetic_thinning_book_10pp_guard_and_lee_bounds():
    brs_clean = wss.generate_synthetic_watcher_brackets(
        "real_liquidity_effect",
        n_brackets=28,
        n_days=21,
        treated_per_bracket=4,
        seed=20261215,
        thinning_prob=0.0,
        include_secondary_horizons=False,
    )
    res_clean = wss.run_watcher_study(
        brs_clean, synthetic=True, replicates=1000, sign_flip_draws=2000
    )
    true_effect = res_clean["estimates"]["cut"]["cost_q100"]["main"]["estimate"]

    brs_thin = wss.generate_synthetic_watcher_brackets(
        "real_liquidity_effect",
        n_brackets=28,
        n_days=21,
        treated_per_bracket=4,
        seed=20261215,
        thinning_prob=0.25,
        include_secondary_horizons=False,
    )
    res_thin = wss.run_watcher_study(
        brs_thin, synthetic=True, replicates=1000, sign_flip_draws=2000
    )
    cell = res_thin["estimates"]["cut"]["cost_q100"]["main"]
    assert cell["status"] == "activated"
    diag = cell["support_diagnostics"]
    assert diag["defined_outcome_share"]["difference"] < -0.10
    assert diag["support_diff_exceeds_10pp"] is True
    assert diag["defined_outcome_diff_exceeds_10pp"] is True
    assert cell["interpretation_status"] == "printed_not_interpreted_support_diff_exceeds_10pp"
    lee = cell["lee_trimming_bounds"]["pooled"]
    assert lee["trimmed_group"] == "comparator"
    assert lee["trim_fraction"] > 0.10
    assert lee["lower"] <= cell["estimate"] <= lee["upper"]
    assert lee["lower"] <= true_effect <= lee["upper"]


def test_watcher_state_measures_invalid_and_corrupt_books():
    assert wss.watcher_state_measures(make_state([], []))["status"] == "empty"
    assert wss.watcher_state_measures(make_state([(0.4, 10.0)], []))["status"] == "one_sided"
    assert (
        wss.watcher_state_measures(make_state([(0.6, 10.0)], [(0.5, 10.0)]))["status"]
        == "crossed"
    )
    locked = wss.watcher_state_measures(make_state([(0.5, 10.0)], [(0.5, 10.0)]))
    assert locked["status"] == "locked"
    assert locked["walks"]["q100"]["cost"] is None
    assert locked["in_band_depth"] is None
    assert locked["out_of_band_depth"] is None

    for bad in (
        make_state([(1.0, 10.0)], [(0.5, 10.0)]),
        make_state([(0.0, 10.0)], [(0.5, 10.0)]),
        make_state([(0.4, 0.0)], [(0.5, 10.0)]),
        make_state([(0.4, float("nan"))], [(0.5, 10.0)]),
        make_state([(0.4, 10.0), (0.4, 5.0)], [(0.5, 10.0)]),
        make_state([(0.4, 10.0), (0.41, 5.0)], [(0.5, 10.0)]),
        make_state([(0.4, 10.0)], [(0.52, 10.0), (0.51, 5.0)]),
    ):
        with pytest.raises(ValueError):
            wss.watcher_state_measures(bad)


def test_watcher_placebo_check_all_branches_and_json_hygiene():
    # Not evaluable when missing estimate or day CI.
    assert wss.watcher_placebo_check({"estimate": None}, {"estimate": 0.01})["interpretation"] == "not_evaluable"

    # Uninformative if EITHER co-primary CI includes zero (even if the other excludes zero!).
    main_one_ci_zero = dict(
        estimate=0.01, ci95_bracket=[0.002, 0.018], ci95_day=[-0.001, 0.021]
    )
    chk_uninf = wss.watcher_placebo_check({"estimate": 0.0005}, main_one_ci_zero)
    assert chk_uninf["main_significant"] is False
    assert chk_uninf["interpretation"] == "uninformative"
    assert chk_uninf["passed"] is None

    # Pass uses DAY CI half-width (not bracket CI!).
    main_sig = dict(
        estimate=0.01, ci95_bracket=[0.009, 0.011], ci95_day=[0.006, 0.014]
    )
    # day half-width = 0.004 -> half = 0.002; |main|/2 = 0.005.
    chk_pass = wss.watcher_placebo_check({"estimate": 0.0019}, main_sig)
    assert chk_pass["passed"] is True
    assert chk_pass["interpretation"] == "pass"

    chk_fail = wss.watcher_placebo_check({"estimate": 0.0021}, main_sig)
    assert chk_fail["passed"] is False
    assert chk_fail["interpretation"] == "fail_main_downgraded_to_descriptive"

    # Strict JSON serialization (no NaN / Inf).
    brs = wss.generate_synthetic_watcher_brackets(
        "null", n_brackets=2, n_days=2, comparators_per_bracket=8, include_secondary_horizons=False
    )
    study = wss.run_watcher_study(brs, synthetic=True, replicates=200, sign_flip_draws=200)
    serialized = wss.dumps(study)
    parsed = json.loads(serialized)
    assert parsed["pipeline_version"] == wss.PIPELINE_VERSION

