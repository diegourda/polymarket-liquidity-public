import gzip
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO))

import blind_collection_accounting as acct  # noqa: E402

from pmliq import stacked_event_study as ses  # noqa: E402

PILOT = "rwc-20261213T0716Z-r5-1"
START = datetime(2026, 12, 12, 0, 15, tzinfo=timezone.utc)
STAMPS = [
    (START + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(80)
]
L, T0 = STAMPS[30], STAMPS[31]
COMPARATORS = [f"C{k}" for k in range(1, 11)]
HOUR = 62 * 60


def rate(condition, i):
    if condition == "T1":
        return 100 if i <= 30 else 40
    if condition == "T2":
        return 80 if i <= 26 else 100 if i <= 30 else 40
    if condition == "T3":
        return 50 if i <= 30 else 100 if i <= 34 else 60
    if condition == "X1":
        return 200 if i <= 60 else 90
    k = int(condition[1:])
    if condition == "C9" and i >= 44:
        return 40 + k
    if condition == "C10" and i >= 32:
        return 32 + k
    return 30 + k


def terms(condition, i):
    value = float(rate(condition, i))
    return dict(
        rate_per_day=value,
        rewards_max_spread=4.5,
        rewards_min_size=50,
        total_daily_rate=value,
        reward_ids=["1"],
    )


def make_polls(count=80, markets=("T1", "T2", "T3", "X1", *COMPARATORS)):
    return {STAMPS[i]: {c: terms(c, i) for c in markets} for i in range(count)}


def record(condition, role, family, category, direction=None):
    out = dict(
        condition_id=condition,
        event_role=role,
        event_family=family,
        stratum="fee",
        category=category,
        reward_terms=terms(condition, 30),
    )
    if direction:
        out["event"] = dict(
            direction=direction,
            rate_before=float(rate(condition, 30)),
            rate_after=float(rate(condition, 31)),
        )
    return out


def make_rosters(selected=None, rule=acct.TARGETED):
    if selected is None:
        selected = [
            record("T1", "treated", "f1", "GPU Prices; NVIDIA; Tech", "cut"),
            record("T2", "treated", "f2", "GPU Prices; NVIDIA; Tech; H100", "cut"),
            record("T3", "treated", "f3", "Iran; Geopolitics", "increase"),
        ] + [record(c, "comparator", f"g{c}", "Sports") for c in COMPARATORS]
    roster = dict(
        rule_version=rule,
        change_previous_fetched_at=L,
        change_fetched_at=T0,
        event_counts=dict(treated_candidates=3),
        excluded_reasons={"volume_floor_or_invalid": 1},
        gamma_key_names=["bestBid", "spread"],
        selected=selected,
    )
    config = dict(
        pilot_id=PILOT,
        start_utc="2026-12-13T07:16:00Z",
        end_utc="2026-12-13T08:16:00Z",
        window_trigger="https://github.com/o/r/issues/1",
    )
    return {PILOT: dict(roster=roster, config=config)}


def rows_for(polls=None, rosters=None, stop=False, exclusions=None):
    screen = acct.Screen(polls or make_polls())
    shards = {PILOT: dict(stop_json=stop)}
    return acct.window_rows(rosters or make_rosters(), shards, screen, exclusions or {})


def test_each_rostered_market_gets_the_registered_screen_status():
    row = rows_for()[PILOT]
    status = {m["condition_id"]: m["screen"] for m in row["markets"]}

    assert row["status"] == "completed" and row["usable"]
    assert row["bracket_minutes"] == 60 and row["role_mismatch"] == 0
    assert status["T1"] == "clean"
    assert status["T2"] == "contaminated_pre"
    assert status["T3"] == "contaminated_post"
    assert status["C9"] == "contaminated_post"
    assert status["C10"] == "clean"
    assert acct.screen_counts(row) == {
        "cut": dict(rostered=2, clean=1, contaminated_pre=1),
        "increase": dict(rostered=1, contaminated_post=1),
        "comparator": dict(rostered=10, clean=9, contaminated_post=1),
    }


def test_status_comes_from_the_registered_function_unchanged():
    polls = make_polls()
    screen = acct.Screen(polls)
    window = SimpleNamespace(
        reward_polls=screen.reward_polls, poll_L=acct.epoch(L), poll_t0=acct.epoch(T0)
    )
    for condition in ("T1", "T2", "T3", "C9", "X1"):
        assert screen.status(condition, L, T0) == ses.contamination_screen(
            condition, window
        )


def test_upper_bound_needs_a_clean_event_and_eight_clean_comparators():
    polls = make_polls()
    bound = acct.upper_bound(rows_for(polls), "cut", polls)
    assert (bound["windows"], bound["events"], bound["families"], bound["days"]) == (
        1,
        1,
        1,
        1,
    )
    assert acct.upper_bound(rows_for(polls), "increase", polls)["windows"] == 0

    few = make_rosters()
    few[PILOT]["roster"]["selected"] = [
        r
        for r in few[PILOT]["roster"]["selected"]
        if r["condition_id"] not in ("C1", "C2")
    ]
    bound = acct.upper_bound(rows_for(polls, few), "cut", polls)
    assert (bound["windows"], bound["events"], bound["clean_events_any_window"]) == (
        0,
        0,
        1,
    )


def test_excluded_window_leaves_every_usable_count():
    polls = make_polls()
    rows = rows_for(polls, exclusions={PILOT: dict(reason="venue_wide_cut")})
    row = rows[PILOT]

    assert row["status"] == "completed" and row["excluded"] == "venue_wide_cut"
    assert not row["usable"]
    assert acct.upper_bound(rows, "cut", polls)["windows"] == 0
    assert acct.totals(rows, lambda r: r["usable"])["windows"] == 0
    assert acct.totals(rows, lambda r: True)["cut"]["clean"] == 1


def test_unknown_coverage_is_never_clean():
    row = rows_for(make_polls(50))[PILOT]
    status = {m["condition_id"]: m["screen"] for m in row["markets"]}

    assert status["T1"] == "screen_incomplete_post"
    assert status["C1"] == "screen_incomplete_post"
    assert status["C9"] == "contaminated_post"
    assert not acct.Screen(make_polls(50)).final(T0)
    assert acct.Screen(make_polls(80)).final(T0)


def test_window_status_follows_roster_and_shard_metadata():
    treated = record("T1", "treated", "f1", "A", "cut")
    comparators = [record(c, "comparator", c, "B") for c in COMPARATORS]

    assert rows_for(stop=True)[PILOT]["status"] == "stopped_early"
    assert (
        rows_for(rosters=make_rosters(comparators))[PILOT]["status"]
        == "skipped_at_freeze"
    )
    short = make_rosters([treated] + comparators[:7])
    assert rows_for(rosters=short)[PILOT]["status"] == "skipped_at_freeze"
    legacy = rows_for(rosters=make_rosters(rule="generic-v0"))[PILOT]
    assert legacy["status"] == "legacy" and not legacy["usable"]


def test_bracket_poll_missing_from_the_stored_tables_is_an_error():
    with pytest.raises(ValueError, match="not among the stored reward tables"):
        rows_for(make_polls(31))


def test_variant_screen_equals_the_registered_screen_at_registered_lengths():
    polls = make_polls()
    screen = acct.Screen(polls)
    for condition in ("T1", "T2", "T3", "X1", *COMPARATORS):
        assert acct.variant_screen(
            polls, condition, L, T0, acct.DAY, acct.DAY
        ) == screen.status(condition, L, T0)
    assert acct.variant_screen(polls, "T3", L, T0, acct.DAY, HOUR) == "clean"
    assert acct.variant_screen(polls, "T2", L, T0, 3600, HOUR) == "clean"


def test_settings_stats_count_large_moves_and_keep_pending_ones_apart():
    screen = acct.Screen(make_polls())
    pairs, events = acct.settings_stats(screen)
    bracket = next(p for p in pairs if (p["L"], p["t0"]) == (L, T0))
    by_market = {(e["condition_id"], e["t0"]): e["screen"] for e in events}

    assert (bracket["large_cut"], bracket["large_increase"]) == (2, 1)
    assert (
        bracket["final"]
        and bracket["gross_cut"] == 120
        and bracket["gross_increase"] == 50
    )
    assert by_market[("T1", T0)] == "clean"
    assert by_market[("X1", STAMPS[61])] == "screen_incomplete_post"
    assert not next(p for p in pairs if p["t0"] == STAMPS[61])["final"]

    table = acct.bracket_table(pairs, events, hours=tuple(range(24)))
    assert table["pairs"] == 55
    assert (
        table["by_band"]["out"]["clean_cut"] + table["by_band"]["in"]["clean_cut"] == 1
    )
    assert sum(row["large_cut"] for row in table["rows"]) == 3


def test_float_sums_do_not_depend_on_the_hash_seed():
    code = (
        "import sys; sys.path.insert(0, 'scripts'); sys.path.insert(0, '.');"
        "import blind_collection_accounting as a;"
        "t = lambda r: dict(rate_per_day=r, rewards_max_spread=4.5, rewards_min_size=50,"
        " total_daily_rate=r, reward_ids=['1']);"
        "ids = ['m%03d' % i for i in range(400)];"
        "p = {'2026-12-12T00:15:00Z': {c: t(10 + i / 7) for i, c in enumerate(ids)},"
        " '2026-12-12T01:15:00Z': {c: t(10 + i / 3) for i, c in enumerate(ids)}};"
        "pairs, events = a.settings_stats(a.Screen(p));"
        "print(repr(pairs[0]['gross_increase']), [e['condition_id'] for e in events][:5])"
    )
    outputs = set()
    for seed in ("1", "2", "3"):
        env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONDONTWRITEBYTECODE="1")
        done = subprocess.run(
            [sys.executable, "-c", code],
            cwd=REPO,
            env=env,
            capture_output=True,
            text=True,
        )
        assert done.returncode == 0, done.stderr
        outputs.add(done.stdout)
    assert len(outputs) == 1


def test_venue_wide_rule_is_25_percent_of_the_total_rate_in_either_direction():
    def table(total):
        return {"A": dict(rate_per_day=float(total))}

    assert acct.venue_change_share(table(200), table(150)) == -0.25
    assert acct.venue_wide(table(200), table(150))
    assert acct.venue_wide(table(200), table(250))
    assert not acct.venue_wide(table(200), table(151))
    assert not acct.venue_wide(table(200), table(249))
    assert not acct.venue_wide({}, table(100))


def test_window_in_a_venue_wide_bracket_is_excluded_by_rule():
    polls = make_polls()
    for i, stamp in enumerate(STAMPS):
        if i <= 30:
            polls[stamp]["BIG"] = dict(terms("T1", 0), rate_per_day=5000.0)
    row = rows_for(polls)[PILOT]

    assert row["venue_wide"] and row["venue_change_share"] < -0.25
    assert row["excluded"] == "venue_wide_rate_change" and not row["usable"]
    assert acct.upper_bound({PILOT: row}, "cut", polls)["windows"] == 0
    pairs, _ = acct.settings_stats(acct.Screen(polls))
    assert [p["t0"] for p in pairs if p["venue_wide"]] == [T0]

    named = rows_for(polls, exclusions={PILOT: dict(reason="receipt_validation_read")})
    assert named[PILOT]["excluded"] == "receipt_validation_read"
    assert not rows_for()[PILOT]["venue_wide"]


def test_schedule_helpers():
    assert acct.slot_label("2026-12-07T20:21:08Z") == "19:15"
    assert acct.slot_label("2026-12-07T00:40:00Z") == "19:15"
    assert acct.slot_label("2026-12-07T08:15:25Z") == "08:15"
    assert acct.slot_label("2026-12-07T20:21:08Z", tuple(range(24))) == "20:15"
    assert acct.in_band("2026-12-07T08:15:25Z") and acct.in_band("2026-12-07T12:29:00Z")
    assert not acct.in_band("2026-12-07T12:30:00Z") and not acct.in_band(
        "2026-12-07T19:15:00Z"
    )


def test_poisson_interval_is_exact_for_one_event():
    low, high = acct.poisson_interval(1, 6)
    assert low == pytest.approx(0.02532 / 6, rel=1e-3)
    assert high == pytest.approx(5.5716 / 6, rel=1e-3)
    assert acct.poisson_interval(0, 5)[0] == 0


def test_exclusions_must_name_an_existing_decision_record(tmp_path):
    path = tmp_path / "exclusions.json"
    entry = dict(
        pilot_id=PILOT, reason="venue_wide_cut", decision="research/decisions/none.md"
    )
    path.write_text(json.dumps(dict(windows=[entry])))
    with pytest.raises(ValueError, match="missing decision record"):
        acct.load_exclusions(path)

    shipped = acct.load_exclusions(acct.EXCLUSIONS)
    assert set(shipped) == {"rwc-20261204T0845Z-r47300272564-1", "rwc-20261130T0955Z"}
    assert {row["reason"] for row in shipped.values()} == {
        "receipt_validation_read",
        "venue_wide_cut",
    }


def gamma_archives():
    codes = {c: "fee" for c in ("T1", "T2", "T3", *COMPARATORS)}
    codes["X1"] = "volume_floor_or_invalid"
    codes["Z1"] = "inactive_or_closed"
    early = dict(received_first=STAMPS[20], received_last=STAMPS[20], codes=dict(codes))
    late = dict(
        received_first=STAMPS[40],
        received_last=STAMPS[40],
        codes=dict(codes, T1="no-fee"),
    )
    own = dict(received_first=T0, received_last=T0, codes=codes)
    return {"early": early, "late": late, PILOT: own}


def test_gamma_sizing_reads_eligibility_from_the_nearest_archives():
    screen = acct.Screen(make_polls())
    pairs, events = acct.settings_stats(screen)
    gamma = gamma_archives()
    row = next(
        r for r in acct.gamma_sizing(pairs, events, gamma, screen) if r["t0"] == T0
    )

    assert (
        row["clean_cut"],
        row["eligible_cut_previous"],
        row["eligible_cut_both"],
    ) == (1, 1, 1)
    assert (row["hours_since_previous_archive"], row["hours_to_next_archive"]) == (
        10.0,
        0.0,
    )
    assert row["eligible_stable_clean_markets"] == 9
    sums = acct.gamma_totals([row])["regular_out_band"]
    assert sums["brackets_with_cut_and_8_comparators"] == 1 and sums["days"] == 1
    assert acct.gamma_totals([row], skip={(L, T0)}) == {}

    gamma["early"]["codes"]["T1"] = "volume_floor_or_invalid"
    row = next(
        r for r in acct.gamma_sizing(pairs, events, gamma, screen) if r["t0"] == T0
    )
    assert (row["eligible_cut_previous"], row["eligible_cut_next"]) == (0, 1)
    assert "eligible_stable_clean_markets" not in row


def write_cache(cache, polls):
    (cache / "baselines").mkdir(parents=True)
    for stamp, table in polls.items():
        rows = [
            dict(
                condition_id=condition,
                rewards_config=[
                    dict(
                        rate_per_day=t["rate_per_day"], id="1", start_date="2026-12-01"
                    )
                ],
                rewards_max_spread=t["rewards_max_spread"],
                rewards_min_size=t["rewards_min_size"],
                total_daily_rate=t["total_daily_rate"],
            )
            for condition, t in table.items()
        ]
        if stamp == L:
            rows.append(rows[0])
        name = f"rewards-{acct.stamp_of(stamp)}.json.gz"
        with gzip.open(cache / "baselines" / name, "wt") as handle:
            json.dump(dict(fetched_at=stamp, rows=rows), handle)
    changed = [
        dict(
            condition_id=c,
            before=polls[L].get(c, terms("T1", 30)),
            after=polls[T0].get(c, terms("T1", 31)),
        )
        for c in ("T1", "T2", "T3", "Z1")
    ]
    with gzip.open(
        cache / "baselines" / f"changes-{acct.stamp_of(T0)}.json.gz", "wt"
    ) as handle:
        json.dump(dict(changed=changed), handle)
    (cache / "rosters.json").write_text(json.dumps(make_rosters()))
    (cache / "shards.json").write_text(json.dumps({PILOT: dict(stop_json=False)}))
    (cache / "capture_runs.json").write_text(json.dumps(dict(public=[], private=[])))
    (cache / "gamma_eligibility.json").write_text(json.dumps(gamma_archives()))


def test_summary_runs_end_to_end_on_a_cache_and_honours_as_of(tmp_path):
    write_cache(tmp_path, make_polls())
    summary, detail = acct.summarise(tmp_path)

    assert summary["polls"]["count"] == 80 and summary["role_mismatches"] == 0
    assert summary["dispatch"]["by_status"] == {"completed": 1}
    assert summary["upper_bound"]["cut"]["windows"] == 1
    assert summary["gamma"]["acceptance"] == dict(
        shards_checked=1, agree=1, differences=[]
    )
    assert summary["duplicate_rows"]["per_table"]["max"] == 1
    assert summary["future_dated_configs"]["future_dated"] == 0
    assert summary["gamma_key_names"] == ["bestBid", "spread"]
    assert "condition_id" not in json.dumps(summary)
    assert detail["windows"][PILOT]["markets"][0]["condition_id"] == "T1"

    early, _ = acct.summarise(tmp_path, as_of=STAMPS[49])
    assert early["polls"]["count"] == 50
    assert early["upper_bound"]["cut"]["windows"] == 0
