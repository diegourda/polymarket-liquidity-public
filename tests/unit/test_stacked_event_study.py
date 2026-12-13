import csv
import dataclasses
import json
import math
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO))

import render_event_study_tables as renderer  # noqa: E402
import run_stacked_event_study as runner  # noqa: E402

from pmliq import stacked_event_study as ses  # noqa: E402

CS = 1_000_000.0
POLL_L = 500_000.0
POLL_T0 = POLL_L + 3600.0
HOUR = 3600.0


def state(bids, asks, received=0.0, ts=None, bc=True, ac=True):
    return ses.BookState(received, ts, tuple(bids), tuple(asks), bc, ac)


def terms(rate=200.0, spread=3.5, size=50.0):
    return dict(
        rate_per_day=rate,
        rewards_max_spread=spread,
        rewards_min_size=size,
        total_daily_rate=rate,
        reward_ids=["x"],
    )


def polls_for(cids, before, after, start=-26, end=26, overrides=None, absent=()):
    """Hourly polls from L+start h to t0+end h; terms change only across (L, t0)."""
    overrides = overrides or {}
    out = []
    for i in range(start, end + 2):
        if i <= 0:
            t = POLL_L + i * HOUR
        else:
            t = POLL_T0 + (i - 1) * HOUR
        row = {}
        for cid in cids:
            if (cid, t) in absent:
                continue
            row[cid] = overrides.get((cid, t), before if t <= POLL_L else after)
        out.append((t, row))
    return tuple(out)


def window_with(polls, markets=(), candidate_families=frozenset(), **kw):
    defaults = dict(
        window_id="W",
        poll_prior=POLL_L - HOUR,
        poll_L=POLL_L,
        poll_t0=POLL_T0,
        capture_start=CS,
        coverage_end=CS + 3600.0,
        gaps=(),
        legacy_generic_roster=False,
        dispatched=True,
        skip_reason=None,
        candidate_families=candidate_families,
        reward_polls=polls,
        markets=tuple(markets),
    )
    defaults.update(kw)
    return ses.Window(**defaults)


def boom():
    raise AssertionError("post-window data must not be touched")


def market(cid, role="treated", before=None, after=None, family=None, gamma=None, **kw):
    before = before or terms()
    after = after or before
    gamma = gamma or dict(
        conditionId=cid,
        active=True,
        closed=False,
        feesEnabled=True,
        volume24hr=10000.0,
        outcomes='["Yes","No"]',
        clobTokenIds='["a","b"]',
        events=[{"id": family or cid}],
    )
    tokens = tuple(
        ses.Token(f"{cid}-{n}", n, None, None, boom, boom) for n in ("YES", "NO")
    )
    return ses.Market(
        condition_id=cid,
        role=role,
        event_family=family or cid,
        gamma=gamma,
        terms_before=before,
        terms_after=after,
        lifecycle_screen=kw.get("lifecycle", "pass"),
        tokens=tokens,
        stratum="fee",
        category=None,
    )


def screen(m, polls=None, **kw):
    polls = polls or polls_for([m.condition_id], m.terms_before, m.terms_after)
    return ses.screen_market(m, window_with(polls, **kw))


def slot_states(window, bid=0.48, ask=0.52, skip=(), size=200.0, vary=False):
    out = []
    for k in range(ses.SCHEDULED_CHECKPOINTS):
        if k in skip:
            continue
        received = window.capture_start + 15 * k + 1.0
        b = bid + (0.001 * k if vary else 0.0)
        a = ask + (0.001 * k if vary else 0.0)
        out.append(state([(b, size)], [(a, size)], received, received - 0.2))
    return out


# --- 1-2: book-state measures ------------------------------------------------


def test_state_measures_hand_computed():
    s = state([(0.48, 50), (0.47, 100)], [(0.52, 30), (0.53, 100)])
    m = ses.state_measures(s, 100.0, band=0.025)
    assert m["status"] == "valid"
    assert m["mid"] == pytest.approx(0.50)
    assert m["spread"] == pytest.approx(0.04)
    assert m["c_buy"] == pytest.approx(0.027)
    assert m["c_sell"] == pytest.approx(0.025)
    assert m["depth_bid"] == 50
    assert m["depth_ask"] == 30


def test_retained_versus_displayed_insufficiency_and_band_boundary():
    bids = [(0.48, 10), (0.47, 10)]
    asks = [(0.52, 10), (0.53, 10)]
    displayed = ses.state_measures(state(bids, asks, bc=True, ac=True), 100.0)
    retained = ses.state_measures(state(bids, asks, bc=False, ac=False), 100.0)
    assert displayed["status_buy"] == "insufficient_displayed_depth"
    assert retained["status_buy"] == "insufficient_retained_depth"
    assert displayed["c_buy"] is None and retained["c_sell"] is None
    truncated = state(bids, asks, bc=False, ac=False)
    exact = ses.state_measures(truncated, 5.0, band=0.03)
    assert exact["band_measurable_bid"] and exact["band_measurable_ask"]
    short = ses.state_measures(truncated, 5.0, band=0.0301)
    assert not short["band_measurable_bid"] and short["depth_bid"] is None
    assert not short["band_measurable_ask"] and short["depth_ask"] is None
    complete = ses.state_measures(state(bids, asks), 5.0, band=0.0301)
    assert complete["band_measurable_bid"] and complete["depth_bid"] == 20


def test_state_statuses_and_corruption():
    assert ses.state_measures(state([], []))["status"] == "empty"
    assert ses.state_measures(state([(0.4, 1)], []))["status"] == "one_sided"
    assert ses.state_measures(state([(0.6, 1)], [(0.5, 1)]))["status"] == "crossed"
    locked = ses.state_measures(state([(0.5, 1)], [(0.5, 1)]))
    assert locked["status"] == "locked" and locked["c_buy"] is None
    for bad in (
        state([(1.0, 1)], [(0.5, 1)]),
        state([(0.4, 0.0)], [(0.5, 1)]),
        state([(0.4, float("nan"))], [(0.5, 1)]),
        state([(0.4, 1), (0.4, 1)], [(0.5, 1)]),
        state([(0.4, 1), (0.41, 1)], [(0.5, 1)]),
        state([(0.4, 1)], [(0.52, 1), (0.51, 1)]),
    ):
        with pytest.raises(ValueError):
            ses.state_measures(bad)


# --- 3: support --------------------------------------------------------------


def test_support_threshold_and_ignored_states():
    window = window_with(())
    keep = set(range(180))
    skip = set(range(240)) - keep
    ok = ses.post_token_window(slot_states(window, skip=skip), [], window)
    assert ok["supported_slots"] == 180 and ok["book_supported"]
    assert ok["book"]["cost_q100"] == pytest.approx(0.02)
    skip179 = set(range(240)) - set(range(179))
    extra = [
        state([(0.48, 200)], [(0.52, 200)], CS - 5, CS - 5.2),
        state([(0.48, 200)], [(0.52, 200)], CS + 3600.0, CS + 3599.8),
        state([(0.48, 200)], [(0.52, 200)], CS + 3700.0, CS + 3699.8),
    ]
    out = ses.post_token_window(slot_states(window, skip=skip179) + extra, [], window)
    assert out["supported_slots"] == 179 and not out["book_supported"]
    assert out["outside_window_states"] == 3
    assert out["book"] is None
    stopped = window_with((), coverage_end=CS + 1800.0)
    cut = ses.post_token_window(slot_states(stopped), [], stopped)
    assert cut["supported_slots"] == 120 and not cut["book_supported"]
    assert cut["book"] is None and cut["fills"] is None


# --- 4: baseline -------------------------------------------------------------


def test_baseline_statuses_and_contamination_seconds():
    s = state([(0.48, 200)], [(0.52, 200)], 120.0, 119.5)
    good = ses.Snapshot(POLL_L, s, 100.0, 112.5)
    out = ses.baseline_token(good, POLL_L, 100.0, 0.03)
    assert out["status"] == "ok" and out["contamination_seconds"] == 12.5
    assert out["outcomes"]["cost_q100"] == pytest.approx(0.02)
    earlier = ses.Snapshot(POLL_L - HOUR, s, 100.0, 112.5)
    assert ses.baseline_token(earlier, POLL_L)["status"] == "wrong_poll"
    assert ses.baseline_token(None, POLL_L)["status"] == "missing"
    unknown = ses.Snapshot(POLL_L, s, None, 112.5)
    assert ses.baseline_token(unknown, POLL_L)["status"] == "timing_unknown"
    assert ses.baseline_token(unknown, POLL_L)["contamination_seconds"] is None
    inverted = ses.Snapshot(POLL_L, s, 100.0, 90.0)
    result = ses.baseline_token(inverted, POLL_L)
    assert result["status"] == "timing_inconsistent"
    assert result["contamination_seconds"] == -10.0
    crossed = ses.Snapshot(POLL_L, state([(0.6, 1)], [(0.5, 1)]), 100.0, 112.5)
    assert ses.baseline_token(crossed, POLL_L)["status"] == "invalid_state"


# --- 5: contamination --------------------------------------------------------


def test_contamination_thresholds_and_spans():
    cid = "c1"
    before = terms()
    t_pre = POLL_L - 10 * HOUR

    def shifted(rate=None, spread=None):
        return terms(
            rate if rate is not None else before["rate_per_day"],
            spread if spread is not None else before["rewards_max_spread"],
        )

    def run(overrides, polls=None, absent=()):
        polls = polls or polls_for(
            [cid], before, before, overrides=overrides, absent=absent
        )
        return ses.contamination_screen(cid, window_with(polls))

    assert run({(cid, t_pre): shifted(rate=205.0)}) == "contaminated_pre"
    assert run({(cid, t_pre): shifted(rate=204.99)}) == "clean"
    assert run({(cid, t_pre): shifted(spread=4.5)}) == "contaminated_pre"
    post = POLL_T0 + 5 * HOUR
    assert run({(cid, post): shifted(rate=205.0)}) == "contaminated_post"
    bracket = polls_for([cid], before, terms(400.0))
    assert run({}, polls=bracket) == "clean"
    assert run({}, absent={(cid, POLL_T0 + 2 * HOUR)}) == "contaminated_post"
    spanning = [
        (POLL_L - 30 * HOUR, {cid: before}),
        (POLL_L - 20 * HOUR, {cid: terms(210.0)}),
        (POLL_L, {cid: terms(210.0)}),
        (POLL_T0, {cid: terms(210.0)}),
        (POLL_T0 + 30 * HOUR, {cid: terms(210.0)}),
    ]
    assert run({}, polls=tuple(spanning)) == "contaminated_pre"
    short_pre = polls_for([cid], before, before, start=-10)
    assert run({}, polls=short_pre) == "screen_incomplete_pre"
    short_post = polls_for([cid], before, before, end=10)
    assert run({}, polls=short_post) == "screen_incomplete_post"
    with pytest.raises(ValueError):
        ses.contamination_screen(
            cid,
            window_with(
                (
                    (POLL_L - 1, {cid: before}),
                    (POLL_T0, {cid: before}),
                )
            ),
        )


# --- 6: eligibility thresholds ----------------------------------------------


def test_rate_event_and_comparator_thresholds():
    def treated(before, after):
        m = market("t", "treated", terms(before), terms(after))
        return screen(m)[0]

    assert treated(125.0, 100.0) == "eligible"
    assert treated(125.0, 100.01) == "not_primary_rate_event"
    assert treated(200.0, 160.02) == "not_primary_rate_event"
    assert treated(200.0, 159.99) == "eligible"
    assert treated(0.0, 100.0) == "not_primary_rate_event"
    assert treated(200.0, 210.0) == "not_primary_rate_event"
    assert treated(200.0, 226.0) == "not_primary_rate_event"
    assert treated(200.0, 250.0) == "eligible"

    def comparator(before, after):
        m = market("c", "comparator", terms(before), terms(after))
        return screen(m)[0]

    assert comparator(200.0, 204.99) == "eligible"
    assert comparator(200.0, 205.0) == "comparator_not_stable"
    assert comparator(200.0, 210.0) == "comparator_not_stable"
    assert comparator(200.0, 200.0) == "eligible"
    spread_move = market("c", "comparator", terms(200.0, 3.5), terms(200.0, 4.5))
    assert screen(spread_move)[0] == "comparator_not_stable"
    overlap = market("c", "comparator", family="F1")
    status, reasons = screen(overlap, candidate_families=frozenset({"F1"}))
    assert status == "comparator_family_overlaps_candidate"
    closed = dict(
        conditionId="c",
        active=True,
        closed=True,
        feesEnabled=True,
        volume24hr=10000.0,
        outcomes='["Yes","No"]',
        clobTokenIds='["a","b"]',
    )
    status, reasons = screen(market("c", "comparator", gamma=closed))
    assert status == "metadata_ineligible:inactive_or_closed"
    status, reasons = screen(market("c", "comparator", lifecycle=None))
    assert status == "lifecycle_incomplete"
    assert screen(market("c", "comparator", lifecycle="incomplete"))[0] == (
        "lifecycle_incomplete"
    )
    assert screen(market("c", "comparator", lifecycle="fail"))[0] == "lifecycle_fail"
    for bad_lifecycle in ("pending", "FAIL", "PASS", ""):
        assert screen(market("c", "comparator", lifecycle=bad_lifecycle))[0] == (
            "lifecycle_invalid"
        )
    gone = dataclasses.replace(market("c", "treated", terms(200.0)), terms_after=None)
    assert (
        screen(gone, polls=polls_for(["c"], terms(), terms()))[1][0] == "missing_terms"
    )


def test_lifecycle_incomplete_or_invalid_blocks_window_lifecycle_complete(synth):
    cfg, specs, _, _ = synth
    for bad_status in ("incomplete", "pending", "FAIL"):
        windows = runner.build_windows(cfg, specs, "null")
        target = windows[0]
        # Replace one comparator's lifecycle_screen with a non-pass/fail value;
        # the window still has >= 8 eligible comparators, so only lifecycle_complete
        # can block activation.
        comp_idx = next(
            i for i, m in enumerate(target.markets) if m.role == "comparator"
        )
        updated = list(target.markets)
        updated[comp_idx] = dataclasses.replace(
            updated[comp_idx], lifecycle_screen=bad_status
        )
        windows[0] = dataclasses.replace(target, markets=tuple(updated))
        study = ses.run_study(windows, synthetic=True, replicates=50)
        main = study["estimates"]["cut"]["cost_q100"]["main"]
        assert main["status"] == "below_registered_minimum"
        expected_reason = (
            "lifecycle_incomplete"
            if bad_status == "incomplete"
            else "lifecycle_invalid"
        )
        assert (
            study["accounting"]["markets"]["comparator"]["all_reason_counts"][
                expected_reason
            ]
            == 1
        )


# --- 7: roster validation ----------------------------------------------------


def test_validate_roster_caps():
    def build(n, families):
        return window_with(
            (),
            markets=[market(f"m{i}", "treated", family=families(i)) for i in range(n)],
        )

    ses.validate_roster(build(3, lambda i: "F"))
    with pytest.raises(ses.RosterRuleViolation):
        ses.validate_roster(build(4, lambda i: "F"))
    with pytest.raises(ses.RosterRuleViolation):
        ses.validate_roster(build(21, lambda i: f"F{i}"))
    ses.validate_roster(build(20, lambda i: f"F{i}"))
    dup = window_with((), markets=[market("m"), market("m", family="G")])
    with pytest.raises(ses.RosterRuleViolation):
        ses.validate_roster(dup)
    unknown = window_with((), markets=[market("m", "weird")])
    with pytest.raises(ses.RosterRuleViolation):
        ses.validate_roster(unknown)
    skipped = window_with((), markets=[market("m")], dispatched=False)
    with pytest.raises(ses.RosterRuleViolation):
        ses.validate_roster(skipped)
    comparators = window_with(
        (), markets=[market(f"c{i}", "comparator") for i in range(41)]
    )
    with pytest.raises(ses.RosterRuleViolation):
        ses.validate_roster(comparators)


# --- 8-9: estimator and activation -------------------------------------------


def cells(clusters, treated_per=3, families=None, comparators=8, **kw):
    out = []
    for k in range(clusters):
        treated = tuple(
            (
                0.1 * k,
                f"F{(k * treated_per + i) % families}" if families else f"W{k}F{i}",
            )
            for i in range(treated_per)
        )
        out.append(
            ses.WindowCell(
                f"W{k:03d}",
                treated,
                tuple([0.0] * comparators),
                utc_day=date(2026, 11, 1) + timedelta(days=k),
                **kw,
            )
        )
    return out


def test_window_contrast_and_equal_window_weights():
    a = ses.window_contrast([1.0] * 10, [0.0] * 8)
    b = ses.window_contrast([3.0], [0.0] * 8)
    assert a["contrast"] == 1.0 and b["contrast"] == 3.0
    assert ses.pooled_estimate([a["contrast"], b["contrast"]]) == 2.0
    short = ses.window_contrast([1.0, None], [0.0] * 7 + [None])
    assert short["contrast"] is None and short["reason"] == "fewer_than_8_comparators"
    both = ses.window_contrast([None], [0.0])
    assert both["reason"] == "no_treated;fewer_than_8_comparators"


def test_bootstrap_matches_manual_and_is_deterministic():
    values = np.array([0.1, -0.2, 0.05, 0.3, 0.0, 0.12])
    rng = np.random.default_rng(ses.BOOTSTRAP_SEED)
    idx = rng.integers(0, 6, size=(1000, 6))
    low, high = np.percentile(values[idx].mean(axis=1), [2.5, 97.5], method="linear")
    got = ses.cluster_bootstrap_ci(values, replicates=1000)
    assert got == (float(low), float(high))
    assert got == ses.cluster_bootstrap_ci(values, replicates=1000)
    assert ses.cluster_bootstrap_ci([0.2] * 5, replicates=200) == (
        pytest.approx(0.2),
        pytest.approx(0.2),
    )
    result = ses.evaluate_cell(cells(24, 3), replicates=300)
    assert result["status"] == "activated"
    contrasts = np.array([0.1 * k for k in range(24)])
    assert result["estimate"] == pytest.approx(contrasts.mean())
    assert result["ci95"] == list(ses.cluster_bootstrap_ci(contrasts, 300))
    assert result["day_ci95"] == pytest.approx(
        ses.cluster_bootstrap_ci(contrasts, seed=ses.DAY_BOOTSTRAP_SEED)
    )


def test_day_cluster_bootstrap_keeps_unequal_days_window_weighted():
    original = cells(24, 3)
    day = date(2026, 12, 11)
    grouped = [
        dataclasses.replace(cell, utc_day=day + timedelta(days=(i >= 23)))
        for i, cell in enumerate(original)
    ]
    result = ses.evaluate_cell(grouped, main_spec=True)
    values = np.array([r["contrast"] for r in result["window_contrasts"]])
    rng = np.random.default_rng(20261211)
    idx = rng.integers(0, 2, size=(10_000, 2))
    mean_by_draw = [
        np.concatenate([np.split(values, [23])[d] for d in pair]).mean() for pair in idx
    ]
    assert result["estimate"] == pytest.approx(values.mean())
    assert result["day_ci95"] == pytest.approx(np.percentile(mean_by_draw, [2.5, 97.5]))
    assert result["day_clusters"] == 2
    assert result["windows_per_day"] == dict(min=1, median=12.0, max=23)
    assert result["different_from_zero"] is True
    assert result["sign_flip"]["p"] == 0.5
    assert result["sign_flip"]["interpretation"] == "small-sample check does not agree"


def test_sign_flip_ties_and_exact_sampling_boundary():
    ties = ses.sign_flip_check(np.array([1.0, 1e-13]), 2)
    assert ties["p"] == 1.0
    exact = ses.sign_flip_check(np.ones(20), 40)
    assert exact["method"] == "exact"
    assert exact["draws"] == 2**20
    assert exact["p"] == exact["min_p"] == 2 / 2**20
    sums = np.array([17.0] + [1.0] * 18 + [-2.0, -1.0])
    rng = np.random.default_rng(20261212)
    signs = 2 * rng.integers(0, 2, size=(100_000, 21)) - 1
    extreme = np.count_nonzero(np.abs((signs * sums).sum(axis=1)) >= abs(sums.sum()))
    sampled = ses.sign_flip_check(sums, 25)
    assert sampled["method"] == "monte_carlo"
    assert sampled["draws"] == 100_000
    assert sampled["min_p"] == 1 / 100_001
    assert sampled["p"] == (1 + extreme) / 100_001


def test_activation_thresholds_block_estimate_and_bootstrap(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("bootstrap must not run below the registered minimum")

    monkeypatch.setattr(ses, "cluster_bootstrap_ci", forbidden)
    monkeypatch.setattr(ses, "day_cluster_bootstrap_ci", forbidden)
    monkeypatch.setattr(ses, "sign_flip_check", forbidden)
    result = ses.evaluate_cell(cells(23, 3))
    assert result["status"] == "below_registered_minimum"
    assert result["estimate"] is None and result["ci95"] is None
    assert result["clusters"] == 23
    eleven = ses.evaluate_cell(cells(24, 3, families=11))
    assert eleven["treated_families"] == 11
    assert eleven["status"] == "below_registered_minimum"
    n59 = [
        ses.WindowCell(
            c.window_id,
            c.treated[: (3 if i < 11 else 2)],
            c.comparators,
            utc_day=c.utc_day,
        )
        for i, c in enumerate(cells(24, 3))
    ]
    r59 = ses.evaluate_cell(n59)
    assert r59["treated_events"] == 59
    assert r59["status"] == "below_registered_minimum"
    seven = cells(24, 3)
    seven[0] = ses.WindowCell(
        "W000", seven[0].treated, tuple([0.0] * 7), True, utc_day=seven[0].utc_day
    )
    result = ses.evaluate_cell(seven)
    assert result["clusters"] == 23
    assert result["status"] == "below_registered_minimum"
    assert result["window_contrasts"][0]["reason"] == "fewer_than_8_comparators"
    blocked = cells(24, 3)
    blocked[5] = ses.WindowCell(
        "W005",
        blocked[5].treated,
        blocked[5].comparators,
        False,
        utc_day=blocked[5].utc_day,
    )
    result = ses.evaluate_cell(blocked)
    assert result["status"] == "below_registered_minimum"
    assert result["activation"]["lifecycle_complete"]["pass"] is False
    assert result["meets_decision_target_40"] is False


# --- synthetic fixture -------------------------------------------------------


@pytest.fixture(scope="module")
def synth():
    cfg = runner.SyntheticConfig(
        contributing_windows=24,
        cut_candidates=5,
        increase_candidates=0,
        comparator_candidates=18,
        treated_family_sizes=(2, 2, 1),
        mc_reps=2,
    )
    specs = runner.build_window_specs(cfg)
    summary, studies = runner.execute_synthetic(cfg)
    return cfg, specs, summary, studies


def test_synthetic_exact_recovery_accounting_and_roster(synth):
    cfg, specs, summary, studies = synth
    checks = summary["recovery_checks"]
    for name in (
        "effect_minus_null_cut_main_cost_q100",
        "effect_minus_null_cut_main_spread",
        "effect_minus_null_cut_main_fillable_q100",
        "pretrend_minus_null_cut_placebo_cost_q100",
        "pretrend_minus_null_cut_main_cost_q100",
    ):
        assert checks[name]["pass"], checks[name]
        assert checks[name]["abs_error"] <= 1e-9
    assert checks["accounting_equals_injection_plan"] == {"pass": True, "diff": []}
    main = studies["null"]["estimates"]["cut"]["cost_q100"]["main"]
    assert main["status"] == "activated"
    assert main["treated_events"] >= 60 and main["treated_families"] >= 12
    assert studies["null"]["synthetic"] is True
    assert summary["label"] == ses.SYNTHETIC_LABEL
    for wspec in specs:
        if not wspec.dispatched:
            continue
        families = {}
        for s in wspec.rostered:
            if s.role == "treated":
                families[s.family] = families.get(s.family, 0) + 1
            else:
                assert s.family not in wspec.candidate_families
        assert max(families.values()) <= ses.MAX_TREATED_PER_FAMILY
    skipped = [w for w in specs if not w.dispatched]
    assert [w.skip_reason for w in skipped] == ["no_treated_market_at_freeze"]


# --- 10b: placebo and interpretation flags ----------------------------------


def test_placebo_needs_both_margins_and_an_informative_main():
    def check(value, estimate, ci):
        return ses.placebo_check(
            dict(estimate=value), dict(estimate=estimate, ci95=ci, day_ci95=ci)
        )

    # CI margin binds: half-width 1.0 gives 0.5; |estimate| / 2 gives 1.0.
    ci_binds = (2.0, [1.0, 3.0])
    at = check(0.5, *ci_binds)
    assert at["main_ci_half_width"] == 1.0 and at["main_significant"] is True
    assert at["ratio"] == 0.5 and at["ratio_to_estimate"] == 0.25
    assert at["passed"] is False
    assert at["interpretation"] == "fail_main_downgraded_to_descriptive"
    inside = check(-0.25, *ci_binds)
    assert inside["passed"] is True and inside["interpretation"] == "pass"
    # Estimate margin binds: half-width 2.0 gives 1.0; |estimate| / 2 gives 0.5.
    estimate_binds = (1.0, [0.5, 4.5])
    edge = check(0.5, *estimate_binds)
    assert edge["ratio"] == 0.25 and edge["ratio_to_estimate"] == 0.5
    assert edge["passed"] is False
    assert check(0.375, *estimate_binds)["passed"] is True
    # A significant negative main uses |estimate|.
    assert check(0.4, -2.0, [-3.0, -1.0])["passed"] is True
    assert check(-0.6, -2.0, [-3.0, -1.0])["passed"] is False
    # Uninformative main: CI includes zero, touches zero, or the estimate is zero.
    for estimate, ci in ((0.25, [-0.25, 0.75]), (0.5, [0.0, 1.0]), (0.0, [-1.0, 1.0])):
        out = check(0.01, estimate, ci)
        assert out["interpretation"] == "uninformative"
        assert out["passed"] is None and out["main_significant"] is False
        assert out["ratio"] == pytest.approx(0.01 / ((ci[1] - ci[0]) / 2))
    assert check(0.01, -0.5, [-1.0, 0.0])["interpretation"] == "uninformative"
    assert check(0.01, 0.0, [-1.0, 1.0])["ratio_to_estimate"] is None
    assert check(5.0, 0.25, [-0.25, 0.75])["interpretation"] == "uninformative"
    # Not evaluable without a placebo estimate or a main interval.
    for value, estimate, ci in ((None, 2.0, [1.0, 3.0]), (0.1, None, None)):
        out = check(value, estimate, ci)
        assert out["interpretation"] == "not_evaluable"
        assert out["passed"] is None and out["main_significant"] is None
        assert out["ratio"] is None and out["ratio_to_estimate"] is None
        assert out["main_ci_half_width"] is None
    # A zero-width significant interval leaves no margin, so nothing passes.
    flat = check(0.0, 0.2, [0.2, 0.2])
    assert flat["passed"] is False and flat["ratio"] is None


def test_placebo_uses_day_margin_and_needs_both_intervals_to_exclude_zero():
    placebo = dict(estimate=0.3)
    main = dict(estimate=2.0, ci95=[1.0, 3.0], day_ci95=[1.5, 2.5])
    check = ses.placebo_check(placebo, main)
    assert check["main_ci_half_width"] == 0.5 and check["passed"] is False
    for key in ("ci95", "day_ci95"):
        check = ses.placebo_check(placebo, dict(main, **{key: [0.0, 3.0]}))
        assert check["main_significant"] is False
        assert check["interpretation"] == "uninformative"


def test_placebo_flags_follow_the_synthetic_scenarios(synth):
    studies = synth[3]
    expected = dict(
        null="uninformative",
        effect="pass",
        pretrend="fail_main_downgraded_to_descriptive",
    )
    for scenario, interpretation in expected.items():
        estimates = studies[scenario]["estimates"]["cut"]["cost_q100"]
        check = estimates["placebo"]["placebo_check"]
        placebo, main = estimates["placebo"]["estimate"], estimates["main"]
        low, high = main["day_ci95"]
        assert "sign_flip" in main and "sign_flip" not in estimates["placebo"]
        assert check["ratio"] == pytest.approx(abs(placebo) / ((high - low) / 2))
        assert check["ratio_to_estimate"] == pytest.approx(
            abs(placebo) / abs(main["estimate"])
        )
        assert check["interpretation"] == interpretation
        assert main["placebo_status"] == interpretation
    null_low, null_high = studies["null"]["estimates"]["cut"]["cost_q100"]["main"][
        "ci95"
    ]
    assert null_low <= 0 <= null_high
    study = studies["null"]
    assert study["accounting"]["program_rule"]["status"] == "not_in_frozen_rosters"
    for block in ("fills", "receipts", "resilience"):
        text = json.dumps(study[block])
        assert '"ci95"' not in text and '"estimate"' not in text


def test_placebo_uses_exactly_the_main_contrast_windows(synth):
    cfg, specs, summary, studies = synth
    study = studies["null"]
    cells = study["accounting"]["cells"]
    for outcome in ses.OUTCOMES:
        main = cells[f"cut|{outcome}|main"]
        placebo = cells[f"cut|{outcome}|placebo"]
        assert placebo["contributing"] == main["contributing"]
        assert (
            study["estimates"]["cut"][outcome]["placebo"]["clusters"]
            == study["estimates"]["cut"][outcome]["main"]["clusters"]
        )
    assert len(cells["cut|cost_q100|main"]["contributing"]) == cfg.contributing_windows
    assert cells["cut|cost_q100|placebo"]["non_contributing_by_reason"] == {
        "not_dispatched": 1,
        "not_in_main_contrast": 2,
    }
    # The stopped window has defined L-1 -> L changes for a full placebo cell
    # but no supported post window, so only the restriction removes it.
    stopped = next(w for w in specs if w.kind == "stopped")
    window = runner.build_windows(cfg, [stopped], "null")[0]
    records = [
        ses._process_market(m, window, "cut" if m.role == "treated" else None)
        for m in window.markets
        if ses.screen_market(m, window)[0] == "eligible"
    ]
    values = [r["values"]["cost_q100"] for r in records]
    assert all(v["change"] is None for v in values)
    defined = [
        r["role"] for r, v in zip(records, values) if v["placebo_change"] is not None
    ]
    assert "treated" in defined
    assert defined.count("comparator") >= ses.MIN_COMPARATORS_PER_WINDOW
    assert stopped.window_id not in cells["cut|cost_q100|placebo"]["contributing"]


def test_cost_support_follows_the_estimate_sample():
    def snap(cost):
        return dict(status="ok", outcomes=dict(cost_q100=cost))

    def token(prior, base, post):
        return dict(
            prior=snap(prior),
            baseline=snap(base),
            post=dict(book_supported=True, book=dict(cost_q100=post)),
        )

    by_window = {
        "W": [
            dict(
                role="treated",
                direction="cut",
                interior=True,
                tokens=[token(None, 0.1, 0.1)],
            ),
            dict(
                role="treated",
                direction="cut",
                interior=False,
                tokens=[token(0.1, 0.1, None)],
            ),
        ]
    }
    rows = [dict(window_id="W", contributing=True)]
    assert ses._cost_support(by_window, rows, "cut", "main") == dict(
        baseline=1.0, post=0.5
    )
    assert ses._cost_support(by_window, rows, "cut", "interior") == dict(
        baseline=1.0, post=1.0
    )
    assert ses._cost_support(by_window, rows, "cut", "placebo") == dict(
        prior=0.5, baseline=1.0
    )


# --- 11: Monte Carlo ---------------------------------------------------------


def test_small_monte_carlo_is_deterministic_and_unbiased():
    mc = runner.monte_carlo(7, 60, replicates=2000)
    for key in ("delta_0", "delta_0.005"):
        block = mc[key]
        assert abs(block["bias"]) <= 4 * block["mc_se"]
    again = runner.monte_carlo(7, 3, replicates=200)
    assert again == runner.monte_carlo(7, 3, replicates=200)


# --- 12: leakage -------------------------------------------------------------


def test_screens_never_touch_post_data_and_ignore_perturbation(synth):
    cfg, specs, summary, studies = synth
    windows = runner.build_windows(cfg, specs[:3], "null")
    for window in windows:
        for m in window.markets:
            exploding = ses.Market(
                **{
                    **m.__dict__,
                    "tokens": tuple(
                        ses.Token(
                            t.token_id, t.outcome, t.baseline, t.prior, boom, boom
                        )
                        for t in m.tokens
                    ),
                }
            )
            assert ses.screen_market(exploding, window) == ses.screen_market(m, window)

    def stripped(window):
        markets = []
        for m in window.markets:
            tokens = tuple(
                ses.Token(
                    t.token_id, t.outcome, t.baseline, t.prior, lambda: [], lambda: []
                )
                for t in m.tokens
            )
            markets.append(ses.Market(**{**m.__dict__, "tokens": tokens}))
        return ses.Window(**{**window.__dict__, "markets": tuple(markets)})

    full = ses.run_study(windows, synthetic=True, replicates=50)
    empty = ses.run_study([stripped(w) for w in windows], synthetic=True, replicates=50)
    assert full["accounting"]["markets"] == empty["accounting"]["markets"]
    assert full["accounting"]["windows"] == empty["accounting"]["windows"]
    assert (
        full["accounting"]["tokens"]["baseline_status"]
        == empty["accounting"]["tokens"]["baseline_status"]
    )
    effect = studies["effect"]["accounting"]["markets"]
    assert effect == studies["null"]["accounting"]["markets"]


# --- 13: blinding ------------------------------------------------------------


def test_blinding_guard_and_runner_refusal(tmp_path, capsys, monkeypatch):
    missing = tmp_path / "does-not-exist"
    with pytest.raises(ses.BlindingError) as info:
        ses.require_unblind_approval([str(missing)], False)
    assert "--unblind-approved" in str(info.value)
    assert ses.CARD_PATH in str(info.value)

    def guarded(*args, **kwargs):
        raise AssertionError("filesystem touched before the blinding error")

    with monkeypatch.context() as patch:
        patch.setattr(os, "stat", guarded)
        patch.setattr(os, "listdir", guarded)
        patch.setattr("builtins.open", guarded)
        with pytest.raises(ses.BlindingError):
            ses.require_unblind_approval(["x"], False)
    ses.require_unblind_approval([], False)
    with pytest.raises(SystemExit) as exit_info:
        runner.main(["--capture-dir", str(missing)])
    assert exit_info.value.code != 0
    assert "--unblind-approved" in capsys.readouterr().err
    with pytest.raises(SystemExit) as guard:
        runner.main(
            ["--synthetic", "--out", str(REPO / "paper" / "manuscript" / "synthetic")]
        )
    assert "paper/manuscript" in str(guard.value)
    assert not (REPO / "paper" / "manuscript" / "synthetic").exists()
    with pytest.raises(NotImplementedError, match="builder"):
        runner.main(["--capture-dir", str(missing), "--unblind-approved"])
    with pytest.raises(NotImplementedError):
        ses.load_real_panel([str(missing)], unblind_approved=True)


def test_runner_refuses_to_overwrite_without_approval(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("simulation ran before the overwrite check")

    monkeypatch.setattr(runner, "execute_synthetic", forbidden)
    readme = tmp_path / "README.md"
    readme.write_text("not a synthetic run\n", encoding="utf-8")
    for flag in (False, True):
        args = runner.build_parser().parse_args(["--synthetic", "--out", str(tmp_path)])
        args.overwrite_synthetic = flag
        with pytest.raises(SystemExit):
            runner.run_synthetic(args)
    assert readme.read_text(encoding="utf-8") == "not a synthetic run\n"


def test_renderer_reads_event_time_beside_the_summary(tmp_path, monkeypatch):
    summary_path = tmp_path / "run" / "summary.json"
    summary_path.parent.mkdir()
    summary_path.write_text(json.dumps(dict(synthetic=True)), encoding="utf-8")
    seen = []

    def load(path):
        seen.append(Path(path))
        raise RuntimeError("stop")

    monkeypatch.setattr(renderer, "load_event_time", load)
    with pytest.raises(RuntimeError):
        renderer.main(["--summary", str(summary_path), "--out", str(tmp_path / "o")])
    assert seen == [summary_path.parent / "event_time.csv"]


# --- 14: deterministic JSON --------------------------------------------------


def test_summary_json_is_deterministic():
    cfg = runner.SyntheticConfig(
        contributing_windows=1,
        cut_candidates=5,
        increase_candidates=0,
        comparator_candidates=18,
        treated_family_sizes=(2, 2, 1),
        mc_reps=2,
    )
    first, _ = runner.execute_synthetic(cfg)
    second, _ = runner.execute_synthetic(cfg)
    a, b = ses.dumps(first), ses.dumps(second)
    assert a == b and "\r" not in a
    parsed = json.loads(a)
    assert parsed["synthetic"] is True
    assert parsed["label"] == ses.SYNTHETIC_LABEL
    assert "window_contrasts" not in a


# --- 15: deterministic LaTeX -------------------------------------------------


def test_latex_is_deterministic_and_watermarked(synth, tmp_path):
    summary = synth[2]
    for scenario in renderer.SCENARIOS:
        data = dict(
            summary["scenarios"][scenario],
            registered_parameters=summary["registered_parameters"],
        )
        for render in (
            renderer.render_main,
            renderer.render_balance,
            renderer.render_accounting,
        ):
            text = render(scenario, data)
            assert text == render(scenario, data)
            assert "\r" not in text
            assert text.splitlines()[0] == (
                "% Generated by scripts/render_event_study_tables.py; do not edit."
            )
            assert "SYNTHETIC DRY RUN -- NOT REAL RESULTS" in text
            assert "\\textbf{SYNTHETIC DRY RUN --- NOT REAL RESULTS}" in text
            assert (
                f"SYNTHETIC DRY RUN (scenario: {scenario}) --- not real results."
                in text
            )
    summary_path = tmp_path / "summary.json"
    summary_path.write_text(ses.dumps(summary), encoding="utf-8")
    with pytest.raises(SystemExit):
        renderer.main(
            [
                "--summary",
                str(summary_path),
                "--event-time",
                str(tmp_path / "event_time.csv"),
                "--out",
                str(REPO / "paper" / "manuscript" / "tables" / "synthetic"),
            ]
        )
    real = dict(summary, synthetic=False)
    real_path = tmp_path / "real.json"
    real_path.write_text(json.dumps(real), encoding="utf-8")
    with pytest.raises(SystemExit) as info:
        renderer.main(["--summary", str(real_path), "--out", str(tmp_path / "o")])
    assert "approved unblinding" in str(info.value)
    assert not (tmp_path / "o").exists()


def test_render_saved_summary_without_day_inference(synth, tmp_path):
    summary = json.loads(ses.dumps(synth[2]))
    rows = runner.event_time_rows(summary["scenarios"])
    summary["pipeline_version"] = "stacked-event-study-v2"
    params = summary["registered_parameters"]
    for key in tuple(params):
        if key.startswith(("day_bootstrap_", "sign_flip_")):
            del params[key]
    for scenario in summary["scenarios"].values():
        for outcomes in scenario["estimates"].values():
            for specs in outcomes.values():
                for cell in specs.values():
                    for key in (
                        "day_ci95",
                        "day_clusters",
                        "windows_per_day",
                        "different_from_zero",
                        "sign_flip",
                    ):
                        cell.pop(key, None)
    summary_path = tmp_path / "summary.json"
    summary_path.write_text(ses.dumps(summary), encoding="utf-8")
    runner.write_csv(
        tmp_path / "event_time.csv",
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
        ],
        [row[:-2] for row in rows],
    )
    out = tmp_path / "rendered"
    assert renderer.main(["--summary", str(summary_path), "--out", str(out)]) == 0
    effect = out / "tables" / "effect"
    main = (effect / "stacked_main.tex").read_text()
    assert r"W: [" in main and r"\\D: ---" in main
    assert "co-primary inference are not reported" in main
    assert "Different from zero" not in main
    assert (
        "main window-clustered" in (effect / "stacked_pretrend_balance.tex").read_text()
    )
    assert (out / "figures" / "effect" / "event_time_cost_q100.png").is_file()


# --- 16: receipts ------------------------------------------------------------


def fill(tau, side="BUY", price=0.52, size=100.0, receipt=None, key="t"):
    return ses.Fill(int(tau), tau + 5.0, side, price, size, f"{key}{tau}", receipt)


def test_receipt_absent_and_mixed_statuses():
    window = window_with(())
    states = slot_states(window)
    plain = [fill(CS + 15 * k + 5) for k in range(4)]
    out = ses.post_token_window(states, plain, window)["fills"]["receipts"]
    assert out["receipt_columns_present"] is False
    assert all(v is None for k, v in out.items() if k != "receipt_columns_present")
    matched = dict(
        match_status="matched", taker_fee_raw=1_000_000, maker_fee_total_raw=0
    )
    null_fee = dict(
        match_status="matched", taker_fee_raw=None, maker_fee_total_raw=None
    )
    ambiguous = dict(
        match_status="ambiguous", taker_fee_raw=None, maker_fee_total_raw=None
    )
    mixed = [
        fill(CS + 5, receipt=matched),
        fill(CS + 20, receipt=null_fee),
        fill(CS + 35, receipt=ambiguous),
        fill(CS + 50, receipt=None),
    ]
    out = ses.post_token_window(states, mixed, window)["fills"]["receipts"]
    assert out["receipt_columns_present"] is True
    assert out["receipt_match_share"] == 0.5
    assert out["n_taker_fee_rows"] == 1
    assert out["taker_fee_per_share_equal"] == pytest.approx(0.01)
    assert out["maker_fee_per_share_equal"] == 0.0
    assert out["n_maker_fee_rows"] == 1
    assert out["e_fee_equal"] == pytest.approx(0.02 + 0.01)
    none_only = [fill(CS + 5, receipt=null_fee)]
    out = ses.post_token_window(states, none_only, window)["fills"]["receipts"]
    assert out["taker_fee_per_share_equal"] is None
    assert out["n_taker_fee_rows"] == 0


# --- 17: fills ---------------------------------------------------------------


def horizon(out, h=120):
    return out["fills"]["horizons"][str(h)]


def test_prevailing_two_clock_rule_and_tolerance():
    window = window_with(())
    states = slot_states(window, vary=True)
    base = ses.post_token_window(states, [fill(CS + 160)], window)
    assert base["fills"]["n_no_prevailing"] == 0
    mid10 = 0.50 + 0.001 * 10
    assert horizon(base)["e_equal"] == pytest.approx(0.52 - mid10)
    before_state = ses.post_token_window(states, [fill(CS + 150)], window)
    assert horizon(before_state)["e_equal"] == pytest.approx(0.52 - (0.50 + 0.001 * 9))
    future = list(states)
    future[10] = state(
        [(0.48, 200)], [(0.52, 200)], CS + 15 * 10 + 1.0, CS + 15 * 10 + 20.0
    )
    fallback = ses.post_token_window(future, [fill(CS + 160)], window)
    assert fallback["fills"]["n_no_prevailing"] == 0
    assert fallback["fills"]["n_clock_ambiguous"] == 1
    assert horizon(fallback)["e_equal"] == pytest.approx(0.52 - (0.50 + 0.001 * 9))
    assert base["fills"]["n_clock_ambiguous"] == 0
    thin = [
        x
        for x in slot_states(window, vary=True, skip=(8, 9))
        if x.received_at != CS + 151
    ]
    thin.append(future[10])
    none_left = ses.post_token_window(thin, [fill(CS + 160)], window)
    assert none_left["fills"]["n_no_prevailing"] == 1
    assert none_left["fills"]["n_clock_ambiguous"] == 1
    gone = slot_states(window, vary=True, skip=range(11, 16))
    too_old = ses.post_token_window(gone, [fill(CS + 15 * 14)], window)
    assert too_old["fills"]["n_no_prevailing"] == 1
    near = ses.post_token_window(gone, [fill(CS + 15 * 10 + 14)], window)
    assert near["fills"]["n_no_prevailing"] == 0


def test_horizon_tolerance_censoring_and_identity():
    window = window_with(())
    states = slot_states(window, vary=True)
    fills = [
        fill(CS + 15 * k + 5, side="BUY" if k % 2 else "SELL", price=0.50)
        for k in range(5, 12)
    ]
    out = ses.post_token_window(states, fills, window)
    row = horizon(out)
    assert row["matched"] == 7 and row["interior_matched"] == 7
    assert row["e_equal"] == pytest.approx(row["r_equal"] + row["lambda_equal"])
    assert row["e_share"] == pytest.approx(row["r_share"] + row["lambda_share"])
    sparse = slot_states(window, vary=True, skip=range(20, 30))
    gap_fill = ses.post_token_window(sparse, [fill(CS + 15 * 12 + 5)], window)
    assert horizon(gap_fill)["no_horizon"] == 1 and horizon(gap_fill)["matched"] == 0
    late = ses.post_token_window(states, [fill(CS + 3500)], window)
    assert horizon(late)["censored"] == 1
    assert horizon(late, 900)["censored"] == 1
    gapped = window_with((), gaps=((CS + 1000.0, CS + 1010.0),))
    crossing = ses.post_token_window(
        slot_states(gapped, vary=True), [fill(CS + 900)], gapped
    )
    assert horizon(crossing)["censored"] == 1
    before_end = ses.post_token_window(states, [fill(CS + 3460)], window)
    assert horizon(before_end)["matched"] == 1
    assert horizon(before_end)["censored"] == 0
    late_gap = window_with((), gaps=((CS + 1030.0, CS + 1040.0),))
    before_gap = ses.post_token_window(
        slot_states(late_gap, vary=True), [fill(CS + 900)], late_gap
    )
    assert horizon(before_gap)["matched"] == 1
    assert horizon(before_gap)["censored"] == 0
    boundary = slot_states(window, bid=0.02, ask=0.06)
    near_edge = ses.post_token_window(boundary, [fill(CS + 100)], window)
    assert near_edge["fills"]["n_near_boundary"] == 1
    assert horizon(near_edge)["interior_matched"] == 0
    assert horizon(near_edge)["e_equal"] is None
    assert horizon(near_edge)["unmatched_share"] == 1.0


def test_fills_with_receipt_at_or_after_coverage_end_are_excluded():
    window = window_with(())
    states = slot_states(window, vary=True)
    in_time = ses.Fill(int(CS + 100), CS + 105.0, "BUY", 0.52, 100.0, "ok")
    at_cutoff = ses.Fill(
        int(CS + 3590), window.coverage_end, "BUY", 0.52, 100.0, "at_end"
    )
    late_catchup = ses.Fill(
        int(CS + 105), window.coverage_end + 10.0, "BUY", 0.52, 100.0, "late"
    )
    out = ses.post_token_window(states, [in_time, at_cutoff, late_catchup], window)
    assert out["n_fills_in_window"] == 1
    assert out["fills"]["n_fills"] == 1
    assert out["resilience"]["n_fills"] == 1
    # Unsupported token window must enforce the same receipt cutoff on n_fills_in_window.
    unsupported = ses.post_token_window(
        slot_states(window, skip=range(100)), [in_time, at_cutoff, late_catchup], window
    )
    assert not unsupported["book_supported"]
    assert unsupported["n_fills_in_window"] == 1
    # A late-received fill must not censor an earlier in-window resilience episode.
    dep = depleted_states(window, (11, 12))
    earlier = ses.Fill(int(CS + 160), CS + 165.0, "BUY", 0.52, 100.0, "early")
    late_same_side = ses.Fill(
        int(CS + 170), window.coverage_end + 5.0, "BUY", 0.52, 100.0, "late_same"
    )
    res = ses.post_token_window(dep, [earlier, late_same_side], window)["resilience"]
    assert res["n_fills"] == 1
    assert res["outcomes"] == {"recovered": 1}


# --- 18: resilience ----------------------------------------------------------


def depleted_states(window, depleted_slots, recovered_slot=None):
    states = slot_states(window, size=100.0)
    for k in depleted_slots:
        received = window.capture_start + 15 * k + 1.0
        states[k] = state([(0.48, 100.0)], [(0.53, 100.0)], received, received - 0.2)
    return states


def test_resilience_recovery_interval_and_censoring():
    window = window_with(())
    states = depleted_states(window, (11, 12))
    out = ses.post_token_window(states, [fill(CS + 160)], window)["resilience"]
    assert out["outcomes"] == {"recovered": 1}
    assert out["eligible_depleted"] == 1
    assert out["recovered_by_120"] == {"yes": 1}
    two = ses.post_token_window(states, [fill(CS + 160), fill(CS + 185)], window)[
        "resilience"
    ]
    assert two["outcomes"] == {"censored_new_fill": 1, "not_depleted": 1}
    assert out["recovery_bounds"] == [(21.0, 36.0)]
    same_second = ses.post_token_window(
        states, [fill(CS + 160), fill(CS + 160)], window
    )["resilience"]
    assert same_second["outcomes"] == {"no_post_state_before_end": 1, "recovered": 1}
    assert same_second["eligible_depleted"] == 1
    quartiles = ses._interval_quantiles([(10.0, 20.0), (20.0, 40.0), (30.0, 60.0)])
    assert quartiles["n"] == 3 and quartiles["lower"]["p50"] == 20.0
    assert quartiles["upper"]["p25"] == 30.0 and quartiles["upper"]["p75"] == 50.0
    gapped = window_with((), gaps=((CS + 175.0, CS + 185.0),))
    gap_out = ses.post_token_window(
        depleted_states(gapped, (11, 12)), [fill(CS + 160)], gapped
    )["resilience"]
    assert gap_out["outcomes"] == {"censored_gap": 1}
    assert gap_out["eligible_depleted"] == 0
    slow = depleted_states(window, range(11, 30))
    late = ses.post_token_window(slow, [fill(CS + 160)], window)["resilience"]
    assert late["outcomes"] == {"recovered": 1}
    assert late["recovered_by_120"] == {"no": 1}
    straddle = depleted_states(window, range(11, 19))
    mid = ses.post_token_window(straddle, [fill(CS + 160)], window)["resilience"]
    assert mid["recovered_by_120"] == {"indeterminate": 1}
    never = ses.post_token_window(
        depleted_states(window, range(11, 240)), [fill(CS + 160)], window
    )["resilience"]
    assert never["outcomes"] == {"censored_window_end": 1}
    assert never["eligible_depleted"] == 1
    unknown_state = list(states)
    received = CS + 15 * 11 + 1.0
    unknown_state[11] = state(
        [(0.48, 100.0)], [(0.51, 10.0)], received, received - 0.2, True, False
    )
    unknown = ses.post_token_window(unknown_state, [fill(CS + 160)], window)[
        "resilience"
    ]
    assert unknown["outcomes"] == {"censored_unknown_retained": 1}
    assert unknown["eligible_depleted"] == 0


def test_resilience_does_not_attribute_later_unrelated_drop_to_earlier_fill():
    window = window_with(())
    # Slot 11 (first post-fill state after tau=CS+160) is NOT depleted; slots
    # 20-21 drop minutes later (unrelated cancellation) and slot 22 restores.
    later_drop = depleted_states(window, (20, 21))
    out = ses.post_token_window(later_drop, [fill(CS + 160)], window)["resilience"]
    assert out["outcomes"] == {"not_depleted": 1}
    assert out["eligible_depleted"] == 0
    assert out["recovery_bounds"] == []
    assert out["recovered_by_120"] == {}
    # A pre-fill REST snapshot received just after tau (book_ts < tau) must be
    # skipped rather than masking a real depletion on the first post-fill state.
    dep = list(depleted_states(window, (11, 12)))
    dep.append(
        state([(0.48, 100.0)], [(0.52, 100.0)], CS + 160.2, CS + 159.8)
    )
    out_late_rx = ses.post_token_window(dep, [fill(CS + 160)], window)["resilience"]
    assert out_late_rx["outcomes"] == {"recovered": 1}
    assert out_late_rx["eligible_depleted"] == 1


def test_resilience_activation_needs_twenty_episodes_in_eight_windows():
    def groups(episodes, windows):
        return {
            name: dict(
                eligible_depleted_episodes=episodes,
                windows_with_eligible_episodes=windows,
            )
            for name in ("treated", "comparator")
        }

    assert ses.resilience_status(groups(20, 8)) == "activated"
    assert (
        ses.resilience_status(groups(19, 8)) == "infeasible_descriptive_coverage_only"
    )
    assert (
        ses.resilience_status(groups(20, 7)) == "infeasible_descriptive_coverage_only"
    )
    mixed = groups(20, 8)
    mixed["comparator"]["eligible_depleted_episodes"] = 19
    assert ses.resilience_status(mixed) == "infeasible_descriptive_coverage_only"


def resilience_record(role, window, episodes, direction=None):
    return dict(
        role=role,
        direction=direction,
        window_id=window,
        metrics={"resilience_depletion_share": 0.5, "resilience_censored_share": 0.25},
        counts={
            "resilience_eligible_depleted": episodes,
            "resilience_outcome_recovered": episodes,
            "resilience_by_120_yes": episodes,
        },
        recovery_bounds=[(1.0, 15.0)] * episodes,
    )


def test_resilience_minimum_is_per_direction_with_own_comparators():
    cut_windows = [f"C{k}" for k in range(8)]
    increase_windows = ["I0", "I1"]
    records = (
        [resilience_record("treated", w, 3, "cut") for w in cut_windows]
        + [resilience_record("comparator", w, 3) for w in cut_windows]
        + [resilience_record("treated", w, 30, "increase") for w in increase_windows]
        + [resilience_record("comparator", w, 30) for w in increase_windows]
    )
    gates = {"cut": True, "increase": True}
    out = ses._group_blocks(records, gates)["resilience"]["directions"]
    cut, increase = out["cut"], out["increase"]
    assert cut["status"] == "activated"
    for name in ("treated", "comparator"):
        assert cut[name]["eligible_depleted_episodes"] == 24
        assert cut[name]["windows_with_eligible_episodes"] == 8
        means = cut[name]["window_equal_means"]
        assert means["resilience_depletion_share"] == dict(value=0.5, windows=8)
        assert cut[name]["recovery_interval_seconds"]["n"] == 24
    # Each direction's comparators come from its own windows only: the 60
    # increase-window comparator episodes neither count for cuts nor give the
    # two-window increase pair its eight windows.
    assert cut["comparator"]["markets"] == 8
    assert increase["comparator"]["markets"] == 2
    assert increase["comparator"]["eligible_depleted_episodes"] == 60
    assert increase["status"] == "infeasible_descriptive_coverage_only"
    for name in ("treated", "comparator"):
        assert "window_equal_means" not in increase[name]
        assert "recovery_interval_seconds" not in increase[name]
    # A joint minimum over all groups would have let increases veto cuts.
    joint = dict(cut=cut["treated"], increase=increase["treated"])
    assert ses.resilience_status(joint) == "infeasible_descriptive_coverage_only"
    gated = ses._group_blocks(records, {"cut": True, "increase": False})
    gated = gated["resilience"]["directions"]
    assert gated["cut"]["status"] == "activated"
    assert gated["increase"]["status"] == ses.SUPPRESSED
    for name in ("treated", "comparator"):
        assert gated["increase"][name]["status"] == ses.SUPPRESSED
    reverse = ses._group_blocks(records, {"cut": False, "increase": True})
    reverse = reverse["resilience"]["directions"]
    assert reverse["cut"]["status"] == ses.SUPPRESSED
    assert "window_equal_means" not in reverse["cut"]["comparator"]
    assert reverse["increase"]["status"] == "infeasible_descriptive_coverage_only"


def test_suppressed_resilience_prints_screen_counts_only():
    windows = [f"C{k}" for k in range(8)]
    records = [resilience_record("treated", w, 3, "cut") for w in windows] + [
        resilience_record("comparator", w, 3) for w in windows
    ]
    suppressed = ses._group_blocks(records, {"cut": False, "increase": False})
    pair = suppressed["resilience"]["directions"]["cut"]
    assert pair["status"] == ses.SUPPRESSED
    for name in ("treated", "comparator"):
        assert pair[name] == dict(status=ses.SUPPRESSED, markets=8, windows=8)
    # The same groups print their outcome counts once the primary is activated.
    shown = ses._group_blocks(records, {"cut": True, "increase": False})
    block = shown["resilience"]["directions"]["cut"]["treated"]
    assert block["eligible_depleted_episodes"] == 24
    assert block["counts"]["resilience_outcome_recovered"] == 24
    assert block["counts"]["resilience_by_120_yes"] == 24


# --- 19: both tokens required ------------------------------------------------


def test_market_value_requires_both_tokens():
    window = window_with(
        (),
        poll_prior=POLL_L - HOUR,
    )
    snap = lambda poll: ses.Snapshot(  # noqa: E731
        poll,
        state([(0.48, 200)], [(0.52, 200)], poll + 30, poll + 29.9),
        poll + 10,
        poll + 30,
    )
    good = ses.Token(
        "a",
        "Yes",
        snap(POLL_L),
        snap(POLL_L - HOUR),
        lambda: slot_states(window),
        lambda: [],
    )
    both = ses.Market(
        "m",
        "treated",
        "F",
        {"feesEnabled": True, "volume24hr": 1.0},
        terms(200.0, 3.5),
        terms(100.0, 3.5),
        "pass",
        (
            good,
            ses.Token(
                "b",
                "No",
                snap(POLL_L),
                snap(POLL_L - HOUR),
                lambda: slot_states(window),
                lambda: [],
            ),
        ),
        "fee",
        None,
    )
    rec = ses._process_market(both, window, "cut")
    assert rec["values"]["cost_q100"]["post"] == pytest.approx(0.02)
    assert rec["values"]["cost_q100"]["change"] is not None
    sparse = ses.Token(
        "b",
        "No",
        snap(POLL_L),
        snap(POLL_L - HOUR),
        lambda: slot_states(window, skip=range(100)),
        lambda: [],
    )
    one = ses.Market(**{**both.__dict__, "tokens": (good, sparse)})
    rec = ses._process_market(one, window, "cut")
    for outcome in ses.OUTCOMES:
        assert rec["values"][outcome]["post"] is None
        assert rec["values"][outcome]["change"] is None
    assert rec["tokens"][1]["post"]["book"] is None


# --- 20: figure --------------------------------------------------------------


def test_figure_is_written(synth, tmp_path):
    pytest.importorskip("matplotlib")
    rows = [
        dict(
            zip(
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
                ["" if v is None else str(v) for v in row],
            )
        )
        for row in runner.event_time_rows(synth[2]["scenarios"])
    ]
    path = tmp_path / "fig" / "event_time_cost_q100.png"
    renderer.render_figure("null", rows, path, "event_time.csv", "scripts/x.py")
    assert path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_csv_rows_carry_label_and_lf(synth, tmp_path):
    rows = runner.event_time_rows(synth[2]["scenarios"])
    assert all(r[0] == "SYNTHETIC" for r in rows)
    assert {r[4] for r in rows} == {-1, 0, 1}
    path = tmp_path / "e.csv"
    runner.write_csv(path, ["a"] * 13, rows)
    assert b"\r" not in path.read_bytes()
    with path.open(newline="") as handle:
        assert len(list(csv.reader(handle))) == len(rows) + 1
    assert math.isfinite(1.0)


# --- suppression below the registered minimum --------------------------------

FORBIDDEN = {
    "estimate",
    "ci95",
    "day_ci95",
    "different_from_zero",
    "sign_flip",
    "treated_mean",
    "comparator_mean",
    "contrast",
    "ratio",
    "ratio_to_estimate",
    "main_ci_half_width",
    "main_significant",
    "passed",
}


def walk(obj, path=""):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in FORBIDDEN:
                assert value is None, f"{path}/{key}"
            if key == "window_equal_means":
                assert not value, f"{path}/{key}"
            walk(value, f"{path}/{key}")
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            walk(value, f"{path}[{i}]")


def test_below_minimum_study_reports_counts_only(monkeypatch):
    cfg = runner.SyntheticConfig(
        contributing_windows=3,
        cut_candidates=5,
        increase_candidates=0,
        comparator_candidates=18,
        treated_family_sizes=(2, 2, 1),
    )
    specs = runner.build_window_specs(cfg)

    def forbidden(*args, **kwargs):
        raise AssertionError("bootstrap must not run below the registered minimum")

    monkeypatch.setattr(ses, "cluster_bootstrap_ci", forbidden)
    study = ses.run_study(runner.build_windows(cfg, specs, "null"), synthetic=True)
    walk(study)
    walk(ses.strip_window_contrasts(study))
    cut = study["estimates"]["cut"]
    assert cut["cost_q100"]["main"]["status"] == "below_registered_minimum"
    assert cut["spread"]["main"]["status"] == ses.SUPPRESSED
    assert cut["cost_q100"]["placebo"]["status"] == ses.SUPPRESSED
    assert cut["spread"]["main"]["clusters"] >= 0
    rows = cut["cost_q100"]["main"]["window_contrasts"]
    assert any(r["contributing"] for r in rows)
    assert study["balance"]["status"] == "below_registered_minimum"
    for block in ("fills", "receipts"):
        for group in study[block]["groups"].values():
            assert group["status"] == ses.SUPPRESSED
            assert "window_equal_means" not in group
    for pair in study["resilience"]["directions"].values():
        assert pair["status"] == ses.SUPPRESSED
    assert study["resilience"]["directions"]["cut"]["treated"]["windows"] > 0
    csv_rows = runner.window_contrast_rows(
        {"null": study, "effect": study, "pretrend": study}
    )
    assert all(r[8] is None and r[9] is None and r[10] is None for r in csv_rows)


SUPPRESSED_CELL_KEYS = {
    "status",
    "clusters",
    "meets_decision_target_40",
    "window_contrasts",
    "conditional_cost_support",
}
SUPPRESSED_GROUP_KEYS = {"status", "markets", "windows"}
LEAKED_FIELDS = (
    "fill_",
    "fills_in_unsupported",
    "receipt_n",
    "resilience_",
    "cost_status",
    "retained_exhaustion",
    '"post"',
    "treated_events",
    "n_treated",
    "treated_mean",
    "placebo_check",
)


def test_suppressed_direction_prints_only_status_window_and_screen_counts():
    # Decision 2026-12-11 owner amendment: both directions below the minimum.
    cfg = runner.SyntheticConfig(
        contributing_windows=3,
        cut_candidates=5,
        increase_candidates=3,
        comparator_candidates=18,
        treated_family_sizes=(2, 2, 1),
    )
    specs = runner.build_window_specs(cfg)
    windows = runner.build_windows(cfg, specs, "null")
    study = ses.jsonable(ses.run_study(windows, synthetic=True, replicates=50))
    tokens = study["accounting"]["tokens"]
    for direction in ses.DIRECTIONS:
        cells = study["estimates"][direction]
        assert cells["cost_q100"]["main"]["status"] == "below_registered_minimum"
        for outcome in ses.OUTCOMES:
            for spec in ses.SPECS:
                cell = cells[outcome][spec]
                assert set(cell) == SUPPRESSED_CELL_KEYS
                for row in cell["window_contrasts"]:
                    assert set(row) == {"window_id", "contributing", "reason"}
                pre_change = (
                    {"prior", "baseline"} if spec == "placebo" else {"baseline"}
                )
                assert set(cell["conditional_cost_support"]) == pre_change
        group = f"{direction}_treated"
        resilience = study["resilience"]["directions"][direction]
        assert set(resilience) == {"status", "treated", "comparator"}
        for block in (
            study["fills"]["groups"][group],
            study["receipts"]["groups"][group],
            tokens["groups"][group],
            resilience["treated"],
            resilience["comparator"],
        ):
            assert set(block) == SUPPRESSED_GROUP_KEYS
            assert block["status"] == ses.SUPPRESSED and block["markets"] > 0
    # Comparator fills, receipts and token measures follow the cut primary.
    for block in (
        study["fills"]["groups"]["comparator"],
        study["receipts"]["groups"]["comparator"],
        tokens["groups"]["comparator"],
    ):
        assert set(block) == SUPPRESSED_GROUP_KEYS
    assert set(tokens) == {"baseline_status", "prior_status", "groups"}
    text = json.dumps(
        [study[k] for k in ("estimates", "fills", "receipts", "resilience")] + [tokens]
    )
    for field in LEAKED_FIELDS:
        assert field not in text, field


def test_gated_groups_are_reported_when_primary_activated(synth):
    study = synth[3]["null"]
    assert study["fills"]["groups"]["cut_treated"]["status"] == "reported"
    assert study["fills"]["groups"]["comparator"]["status"] == "reported"
    assert study["fills"]["groups"]["increase_treated"]["status"] == ses.SUPPRESSED
    lam = study["fills"]["groups"]["cut_treated"]["window_equal_means"]
    assert lam["fill_lambda_equal_120"]["value"] is not None
    # Cut-only fixture: the absent increase sample no longer vetoes the cut
    # resilience description (decision 2026-12-11 rule 6).
    resilience = study["resilience"]["directions"]
    cut = resilience["cut"]
    assert cut["status"] == "activated"
    for name in ("treated", "comparator"):
        block = cut[name]
        assert block["eligible_depleted_episodes"] >= ses.RESILIENCE_MIN_EPISODES
        assert block["windows_with_eligible_episodes"] >= ses.RESILIENCE_MIN_CLUSTERS
        share = block["window_equal_means"]["resilience_depletion_share"]
        assert share["value"] is not None
        assert block["recovery_interval_seconds"]["n"] > 0
    increase = resilience["increase"]
    assert increase["status"] == ses.SUPPRESSED
    for name in ("treated", "comparator"):
        assert increase[name] == dict(status=ses.SUPPRESSED, markets=0, windows=0)
    walk(study["estimates"]["increase"])
    assert study["estimates"]["increase"]["spread"]["main"]["status"] == ses.SUPPRESSED
    # Mixed gating: suppressed increases are reduced, activated cuts are not.
    for outcome in ses.OUTCOMES:
        for spec in ses.SPECS:
            assert set(study["estimates"]["increase"][outcome][spec]) == (
                SUPPRESSED_CELL_KEYS
            )
    assert "treated_events" in study["estimates"]["cut"]["cost_q100"]["main"]
    groups = study["accounting"]["tokens"]["groups"]
    assert set(groups["increase_treated"]) == SUPPRESSED_GROUP_KEYS
    assert "post" in groups["cut_treated"] and "post" in groups["comparator"]
