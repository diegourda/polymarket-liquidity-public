import gzip
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from pmliq import actions_minutes, reward_watch


def row(condition, rate=10.0, spread=3.5, size=50, config_id=1, start="2026-11-25"):
    return dict(
        condition_id=condition,
        rewards_max_spread=spread,
        rewards_min_size=size,
        total_daily_rate=rate,
        rewards_config=[dict(id=config_id, rate_per_day=rate, start_date=start)],
    )


def test_daily_reissue_with_same_terms_is_not_a_change():
    old = reward_watch.snapshot([row("a")], "t0")
    new = reward_watch.snapshot([row("a", config_id=2, start="2026-11-26")], "t1")
    assert reward_watch.diff(old, new)["changed"] == []


def test_rate_spread_and_size_changes_are_reported_with_before_and_after():
    old = reward_watch.snapshot([row("a"), row("b"), row("gone")], "t0")
    new = reward_watch.snapshot(
        [row("a", rate=5.0), row("b", spread=2, size=100), row("new")], "t1"
    )
    report = reward_watch.diff(old, new, watchlist={"b"})
    by_id = {c["condition_id"]: c for c in report["changed"]}
    assert by_id["a"]["fields"] == ["rate_per_day", "total_daily_rate"]
    assert by_id["a"]["before"]["rate_per_day"] == 10.0
    assert by_id["a"]["after"]["rate_per_day"] == 5.0
    assert by_id["b"]["fields"] == ["rewards_max_spread", "rewards_min_size"]
    assert by_id["b"]["watched"] and not by_id["a"]["watched"]
    assert (report["added"], report["removed"], report["watched_changed"]) == (1, 1, 1)
    assert (
        "| `b` | yes | yes | rewards_max_spread | 3.5 | 2 |"
        in reward_watch.markdown(report)
    )


def test_alert_threshold_but_watched_material_changes_always_alert():
    change = dict(material_changed=3, watched_material_changed=0)
    assert not reward_watch.should_alert(change, 25)
    assert reward_watch.should_alert(dict(change, watched_material_changed=1), 25)
    assert reward_watch.should_alert(dict(change, material_changed=25), 25)


def test_large_rate_capture_threshold_is_separate_from_material_alert():
    t = lambda rate, **kw: reward_watch.terms(row("a", rate=rate, **kw))  # noqa: E731
    assert reward_watch.large_rate(t(100), t(70))
    assert reward_watch.large_rate(t(100), t(140))
    assert not reward_watch.large_rate(t(100), t(90))
    assert not reward_watch.large_rate(t(40), t(20))
    assert not reward_watch.large_rate(t(100), t(70, spread=2))


def test_diff_counts_capture_eligible_rate_events():
    old = reward_watch.snapshot(
        [row("large", rate=100.0), row("small", rate=100.0)], "t0"
    )
    new = reward_watch.snapshot(
        [row("large", rate=70.0), row("small", rate=90.0)], "t1"
    )
    report = reward_watch.diff(old, new)
    assert report["large_rate_changed"] == 1
    assert {c["condition_id"]: c["large_rate"] for c in report["changed"]} == {
        "large": True,
        "small": False,
    }


def test_fetch_all_follows_cursor_to_end_marker_and_rejects_loops():
    bodies = {
        "": dict(data=[row("a")], next_cursor="Mg=="),
        "Mg==": dict(data=[row("b")], next_cursor="LTE="),
    }
    rows = reward_watch.fetch_all(lambda url: bodies[url.split("=", 1)[1]], spacing=0)
    assert [r["condition_id"] for r in rows] == ["a", "b"]
    with pytest.raises(ValueError, match="Repeating"):
        reward_watch.fetch_all(lambda url: dict(data=[], next_cursor="Mg=="), spacing=0)


def test_main_first_run_seeds_snapshot_then_alerts(tmp_path, monkeypatch):
    state, out = tmp_path / "state" / "s.json.gz", tmp_path / "out"
    args = [
        "--state",
        str(state),
        "--out",
        str(out),
        "--min-changed",
        "1",
        "--watchlist",
        str(tmp_path / "missing.json"),
    ]
    monkeypatch.setattr(reward_watch, "fetch_all", lambda: [row("a")])
    assert reward_watch.main(args) == dict(
        alert=False, reason="first_snapshot", markets=1
    )
    monkeypatch.setattr(reward_watch, "fetch_all", lambda: [row("a", rate=30.0)])
    assert reward_watch.main(args)["alert"] is True
    assert (
        json.loads((out / "report.json").read_text())["changed"][0]["condition_id"]
        == "a"
    )
    with gzip.open(state, "rt") as f:
        assert json.load(f)["markets"]["a"]["rate_per_day"] == 30.0


def test_bootstrap_from_raw_rewards_asset_seeds_state(tmp_path):
    raw = tmp_path / "rewards.json.gz"
    state = tmp_path / "state" / "snapshot.json.gz"
    with gzip.open(raw, "wt") as f:
        json.dump(dict(fetched_at="2026-12-01T04:44:45Z", rows=[row("a")]), f)
    assert reward_watch.main(
        ["--bootstrap-from-raw", str(raw), "--state", str(state)]
    ) == dict(bootstrapped=True, markets=1)
    assert reward_watch.load(state)["markets"]["a"]["rate_per_day"] == 10.0


def test_select_newest_state_skips_missing_or_corrupt_candidates(tmp_path):
    older = tmp_path / "older.json.gz"
    newer = tmp_path / "newer.json.gz"
    corrupt = tmp_path / "corrupt.json.gz"
    selected = tmp_path / "state" / "snapshot.json.gz"
    reward_watch.write_snapshot(
        older, reward_watch.snapshot([row("a")], "2026-12-01T04:00:00Z")
    )
    reward_watch.write_snapshot(
        newer, reward_watch.snapshot([row("b")], "2026-12-01T05:00:00Z")
    )
    corrupt.write_bytes(b"not gzip")
    assert reward_watch.main(
        [
            "--select-newest-state",
            str(tmp_path / "missing.json.gz"),
            str(corrupt),
            str(older),
            str(newer),
            "--state",
            str(selected),
        ]
    ) == dict(bootstrapped=True, fetched_at="2026-12-01T05:00:00Z", markets=1)
    assert "b" in reward_watch.load(selected)["markets"]


def test_raw_snapshots_record_reward_to_book_fetch_times(tmp_path, monkeypatch):
    state, out, raw = tmp_path / "state.json.gz", tmp_path / "out", tmp_path / "raw"
    monkeypatch.setattr(reward_watch, "fetch_all", lambda: [row("a")])
    monkeypatch.setattr(
        reward_watch, "books_snapshot", lambda *a, **k: {"books": [], "source": "books"}
    )
    args = [
        "--state",
        str(state),
        "--out",
        str(out),
        "--raw-dir",
        str(raw),
        "--watchlist",
        str(tmp_path / "missing.json"),
    ]
    reward_watch.main(args)
    rewards_file = next(raw.glob("rewards-*.json.gz"))
    books_file = next(raw.glob("books-*.json.gz"))
    with gzip.open(rewards_file, "rt") as handle:
        rewards = json.load(handle)
    with gzip.open(books_file, "rt") as handle:
        books = json.load(handle)
    assert rewards["fetch_started_at"] <= rewards["fetch_finished_at"]
    assert books["rewards_fetch_finished_at"] == rewards["fetch_finished_at"]
    assert books["books_fetch_started_at"] <= books["books_fetch_finished_at"]


def test_job_minutes_rounds_up_per_job_and_reserves_running_jobs():
    jobs = [
        dict(
            run_id=1,
            started_at="2026-11-01T00:00:00Z",
            completed_at="2026-11-01T00:00:05Z",
        ),
        dict(
            run_id=1,
            started_at="2026-11-01T00:00:00Z",
            completed_at="2026-11-01T00:30:01Z",
        ),
        dict(run_id=2, started_at="2026-11-01T01:00:00Z", completed_at=None),
        dict(run_id=3, started_at=None, completed_at=None),
        dict(run_id=9, started_at="2026-11-01T01:00:00Z", completed_at=None),
    ]
    assert (
        actions_minutes.job_minutes(jobs, current_run_id=9, running_job_minutes=360)
        == 1 + 31 + 360
    )


def test_minutes_gate_blocks_when_segment_would_cross_ceiling():
    assert actions_minutes.decide(1400, 350, 1800)["allowed"] is True
    assert actions_minutes.decide(1451, 350, 1800)["allowed"] is False


def test_material_ignores_drift_but_keeps_small_real_rate_changes():
    t = lambda rate, **kw: reward_watch.terms(row("a", rate=rate, **kw))  # noqa: E731
    for a, b in ((28, 27), (64, 66), (2, 5)):
        assert not reward_watch.material(t(a), t(b))
    for a, b in ((100, 90), (245, 200), (340, 385), (40, 30), (385, 365)):
        assert reward_watch.material(t(a), t(b))
    assert reward_watch.material(t(20.0), t(20.0, spread=2))


def test_alert_counts_material_changes_only():
    old = reward_watch.snapshot([row(str(i)) for i in range(3)], "t0")
    drift = reward_watch.snapshot([row(str(i), rate=12.0) for i in range(3)], "t1")
    report = reward_watch.diff(old, drift)
    assert len(report["changed"]) == 3 and report["material_changed"] == 0
    assert not reward_watch.should_alert(report, 1)


def test_sponsor_material_tracks_sponsored_component_and_diff_exposes_it():
    def mk(native, total):
        return dict(
            rate_per_day=native,
            rewards_max_spread=3.5,
            rewards_min_size=50,
            total_daily_rate=total,
            reward_ids=["1"],
        )

    assert reward_watch.sponsor_material(mk(100.0, 100.0), mk(100.0, 125.0))
    assert not reward_watch.material(mk(100.0, 100.0), mk(100.0, 125.0))
    assert not reward_watch.sponsor_material(mk(100.0, 100.0), mk(100.0, 103.0))
    assert not reward_watch.sponsor_material(mk(100.0, 100.0), mk(60.0, 60.0))
    assert reward_watch.material(mk(100.0, 100.0), mk(60.0, 60.0))
    assert reward_watch.sponsor_material(mk(100.0, 100.0), mk(102.0, 132.0))
    assert reward_watch.sponsor_material(mk(100.0, 120.0), mk(120.0, 120.0))
    assert not reward_watch.sponsor_material(mk(100.0, None), mk(100.0, 150.0))
    assert not reward_watch.sponsor_material(mk(100.0, 150.0), mk(100.0, None))
    assert not reward_watch.sponsor_material(mk(100.0, None), mk(100.0, None))

    r_sponsor_before = row("sp", rate=100.0)
    r_sponsor_after = dict(row("sp", rate=100.0), total_daily_rate=130.0)
    r_native_before = row("nat", rate=100.0)
    r_native_after = row("nat", rate=60.0)
    old = reward_watch.snapshot([r_sponsor_before, r_native_before], "t0")
    new = reward_watch.snapshot([r_sponsor_after, r_native_after], "t1")
    report = reward_watch.diff(old, new)
    by_id = {c["condition_id"]: c for c in report["changed"]}
    assert by_id["sp"]["material"] is False
    assert by_id["sp"]["sponsor_material"] is True
    assert by_id["nat"]["material"] is True
    assert by_id["nat"]["sponsor_material"] is False
    assert report["material_changed"] == 1
    assert report["sponsor_material_changed"] == 1


def test_event_config_window_starts_at_dispatch_and_is_bounded():
    from datetime import datetime, timezone

    from pmliq import event_capture

    template = json.loads(open("configs/event/reward-change.json").read())
    now = datetime(2026, 12, 3, 14, 7, 42, tzinfo=timezone.utc)
    config = event_capture.derive(template, now, 60, "issue-url")
    assert config["pilot_id"] == "rwc-20261203T1407Z"
    assert (config["start_utc"], config["end_utc"]) == (
        "2026-12-03T14:07:00Z",
        "2026-12-03T15:07:00Z",
    )
    assert (
        "max_window_minutes" not in config and config["window_trigger"] == "issue-url"
    )
    unique = event_capture.derive(template, now, 60, "issue-url", "12345")
    assert unique["pilot_id"] == "rwc-20261203T1407Z-r12345"
    for bad in (29, 61):
        with pytest.raises(ValueError):
            event_capture.derive(template, now, bad, "manual")


def test_event_config_passes_collector_validation(tmp_path):
    from datetime import datetime, timezone

    from pmliq import event_capture
    from pmliq.pilot_config import load_config

    template = json.loads(open("configs/event/reward-change.json").read())
    path = tmp_path / "c.json"
    path.write_text(
        json.dumps(event_capture.derive(template, datetime.now(timezone.utc), 60, "m"))
    )
    assert load_config(path)["budget_ceiling_minutes"] <= 1800


def test_event_config_disables_only_the_global_change_stop(tmp_path):
    from datetime import datetime, timezone

    from pmliq import event_capture
    from pmliq.pilot_config import load_config

    template = json.loads(open("configs/event/reward-change.json").read())
    path = tmp_path / "c.json"
    path.write_text(
        json.dumps(event_capture.derive(template, datetime.now(timezone.utc), 60, "m"))
    )
    assert load_config(path)["global_change_stop_enabled"] is False


def test_band_window_runs_to_band_end_capped_and_zero_outside():
    from datetime import datetime, timezone

    from pmliq import event_capture

    template = dict(max_window_minutes=60, capture_band_utc=["08:00", "12:30"])
    at = lambda h, m: datetime(2026, 12, 3, h, m, 30, tzinfo=timezone.utc)  # noqa: E731
    assert event_capture.band_window(template, at(8, 15)) == 60
    assert event_capture.band_window(template, at(11, 15)) == 60
    assert event_capture.band_window(template, at(12, 10)) == 0
    assert event_capture.band_window(template, at(7, 59)) == 0
    assert event_capture.band_window(template, at(14, 15)) == 0


def test_shipped_template_has_no_band_and_captures_at_every_hour():
    from datetime import datetime, timezone

    from pmliq import event_capture

    template = json.loads(open("configs/event/reward-change.json").read())
    assert template["capture_band_utc"] is None
    for hour in range(24):
        now = datetime(2026, 12, 12, hour, 16, 30, tzinfo=timezone.utc)
        assert event_capture.band_window(template, now) == 60


def test_trim_keeps_touch_levels_and_records_totals():
    book = dict(
        asset_id="t",
        bids=[dict(price=str(p / 100)) for p in range(1, 6)],
        asks=[dict(price=str(p / 100)) for p in range(99, 94, -1)],
    )
    kept = reward_watch.trim(book, 2)
    assert [b["price"] for b in kept["bids"]] == ["0.04", "0.05"]
    assert [a["price"] for a in kept["asks"]] == ["0.96", "0.95"]
    assert (kept["bids_levels_total"], kept["asks_levels_total"]) == (5, 5)


def test_books_snapshot_batches_tokens_and_reports_gaps(monkeypatch):
    monkeypatch.setattr(reward_watch, "BOOK_BATCH", 2)
    markets = dict(
        data=[
            dict(condition_id="a", tokens=[dict(token_id="a1"), dict(token_id="a2")]),
            dict(condition_id="b", tokens=[dict(token_id="b1"), dict(token_id="b2")]),
            dict(condition_id="unrewarded", tokens=[dict(token_id="x")]),
        ],
        next_cursor="LTE=",
    )
    calls = []

    def post(url, body):
        calls.append([t["token_id"] for t in body])
        return [
            dict(asset_id=t["token_id"], bids=[], asks=[])
            for t in body
            if t["token_id"] != "b2"
        ]

    snap = reward_watch.books_snapshot(
        {"a", "b", "c"}, get=lambda url: markets, post=post, spacing=0
    )
    assert calls == [["a1", "a2"], ["b1", "b2"]]
    assert snap["conditions_without_tokens"] == ["c"]
    assert snap["tokens_without_book"] == ["b2"]
    assert len(snap["books"]) == 3


def test_paced_ceiling_spreads_capture_budget_over_the_month():
    from datetime import datetime, timezone

    at = lambda d: datetime(2026, 12, d, tzinfo=timezone.utc).timestamp()  # noqa: E731
    assert actions_minutes.paced_ceiling(1240, at(1), 140) == 140
    assert actions_minutes.paced_ceiling(1240, at(16), 140) == 600 + 140
    assert actions_minutes.paced_ceiling(1240, at(31), 140) == 1240
    assert not actions_minutes.decide(
        141, 140, actions_minutes.paced_ceiling(1240, at(1), 140)
    )["allowed"]


def test_watch_schedule_latest_slot_is_hourly_all_day_and_crosses_midnight():
    from datetime import datetime, timezone

    from pmliq import watch_schedule

    at = lambda h, m, day=3: datetime(2026, 12, day, h, m, tzinfo=timezone.utc)  # noqa: E731
    fmt = lambda dt: dt.isoformat().replace("+00:00", "Z")  # noqa: E731
    assert watch_schedule.POLL_HOURS == tuple(range(24))
    assert fmt(watch_schedule.latest_slot(at(8, 14))) == "2026-12-03T07:15:00Z"
    assert fmt(watch_schedule.latest_slot(at(8, 15))) == "2026-12-03T08:15:00Z"
    assert fmt(watch_schedule.latest_slot(at(12, 30))) == "2026-12-03T12:15:00Z"
    assert fmt(watch_schedule.latest_slot(at(21, 40))) == "2026-12-03T21:15:00Z"
    assert fmt(watch_schedule.latest_slot(at(0, 10, day=4))) == "2026-12-03T23:15:00Z"


def test_watch_schedule_due_only_for_latest_unpolled_slot():
    from datetime import datetime, timezone

    from pmliq import watch_schedule

    now = datetime(2026, 12, 3, 9, 16, tzinfo=timezone.utc)
    assert watch_schedule.assess("2026-12-03T08:20:00Z", now)["due"] is True
    assert watch_schedule.assess("2026-12-03T09:15:00Z", now)["due"] is False
    delayed = datetime(2026, 12, 3, 10, 1, tzinfo=timezone.utc)
    assert watch_schedule.assess("2026-12-03T08:20:00Z", delayed)["due"] is True
    assert (
        watch_schedule.assess("2026-12-03T08:20:00Z", delayed)["slot"]
        == "2026-12-03T09:15:00Z"
    )


def test_watch_schedule_missing_state_is_unknown_and_outputs_strings(tmp_path):
    from pmliq import watch_schedule

    output = tmp_path / "github-output"
    result = watch_schedule.main(
        [
            "--state",
            str(tmp_path / "missing.json.gz"),
            "--github-output",
            str(output),
        ]
    )
    assert result == {"due": None, "reason": "missing_state"}
    assert "due=unknown" in output.read_text()


def test_watch_schedule_unreadable_state_is_unknown(tmp_path):
    from datetime import datetime, timezone

    from pmliq import watch_schedule

    corrupt = tmp_path / "snapshot.json.gz"
    corrupt.write_bytes(b"not gzip")
    assert watch_schedule.assess_state_file(corrupt, datetime.now(timezone.utc)) == {
        "due": None,
        "reason": "unreadable_state",
    }


def test_backup_dispatcher_independently_retries_each_logical_watch_slot():
    from pathlib import Path
    import re

    backup = Path(".github/workflows/reward-watch-backup.yml").read_text()
    primary = Path(".github/workflows/reward-watch.yml").read_text()
    cron = re.search(r"- cron: '([^']+)'", backup).group(1)
    minutes, hours = cron.split()[:2]
    assert minutes == "16,21,26"
    assert hours == "*"
    assert "-F 'inputs[force]=false'" in backup
    assert "-F return_run_details=true" in backup
    assert "reward-watch-chain.yml/dispatches" in backup
    assert "id: dispatch\n        if: always()" in backup
    assert re.search(
        r"force:\n\s+description:.*\n\s+type: boolean\n\s+default: true", primary
    )


def test_watch_schedule_next_slot_rolls_within_and_across_days():
    from datetime import datetime, timezone

    from pmliq import watch_schedule

    at = lambda h, m, day=3: datetime(2026, 12, day, h, m, tzinfo=timezone.utc)  # noqa: E731
    fmt = lambda dt: dt.isoformat().replace("+00:00", "Z")  # noqa: E731
    assert fmt(watch_schedule.next_slot(at(8, 14))) == "2026-12-03T08:15:00Z"
    assert fmt(watch_schedule.next_slot(at(8, 15))) == "2026-12-03T09:15:00Z"
    assert fmt(watch_schedule.next_slot(at(19, 15))) == "2026-12-03T20:15:00Z"
    assert fmt(watch_schedule.next_slot(at(23, 15))) == "2026-12-04T00:15:00Z"


def test_watch_chain_dispatches_startup_poll_and_hands_off():
    from pmliq import watch_chain

    calls = []
    sleeps = []

    def dispatch(repo, workflow, token, ref="main", inputs=None):
        calls.append((workflow, inputs))
        return len(calls)

    clock = iter([100.0, 100.0, 100.0, 19300.0, 19300.0])
    result = watch_chain.run_chain(
        "owner/repo",
        "token",
        shift_minutes=320,
        dispatch=dispatch,
        sleep=lambda seconds: sleeps.append(seconds),
        monotonic=lambda: next(clock),
    )
    assert calls[0] == ("reward-watch.yml", {"force": False})
    assert calls[-1] == ("reward-watch-chain.yml", None)
    assert result["successor"] == len(calls)


def test_watch_chain_retries_current_slot_after_startup_dispatch_failure():
    from datetime import datetime, timezone

    from pmliq import watch_chain

    calls = []
    failures = [True]

    def dispatch(repo, workflow, token, ref="main", inputs=None):
        calls.append((workflow, inputs))
        if failures and failures[0]:
            failures.pop(0)
            raise RuntimeError("temporary API failure")
        return len(calls)

    times = iter([datetime(2026, 12, 3, 8, 20, tzinfo=timezone.utc)] * 4)
    clock = iter([100.0, 100.0, 100.0, 19300.0, 19300.0])
    result = watch_chain.run_chain(
        "owner/repo",
        "token",
        shift_minutes=320,
        dispatch=dispatch,
        now=lambda: next(times),
        sleep=lambda seconds: None,
        monotonic=lambda: next(clock),
    )
    watcher_calls = [c for c in calls if c[0] == "reward-watch.yml"]
    assert len(watcher_calls) == 2
    assert result["successor"] == len(calls)


def test_watch_chain_once_fails_when_startup_dispatch_fails():
    import pytest

    from pmliq import watch_chain

    def dispatch(repo, workflow, token, ref="main", inputs=None):
        raise RuntimeError("temporary API failure")

    with pytest.raises(RuntimeError, match="startup watcher dispatch failed"):
        watch_chain.run_chain(
            "owner/repo",
            "token",
            shift_minutes=320,
            once=True,
            dispatch=dispatch,
            sleep=lambda seconds: None,
            monotonic=lambda: 100.0,
        )


def test_once_chain_runs_do_not_share_production_concurrency_group():
    from pathlib import Path

    chain = Path(".github/workflows/reward-watch-chain.yml").read_text()
    assert "reward-watch-chain-${{ inputs.once == true && 'once' || 'main' }}" in chain


def test_raw_releases_are_per_utc_day_and_a_blocking_cap_alerts():
    from pathlib import Path

    watch = Path(".github/workflows/reward-watch.yml").read_text()
    capture = Path(".github/workflows/capture.yml").read_text()
    template = json.loads(Path("configs/event/reward-change.json").read_text())

    store = watch.split("id: store", 1)[1].split("- name: Record the change", 1)[0]
    assert 'tag="reward-baselines-${stamp:0:8}-raw"' in store
    assert 'tag="reward-baselines-$(date' not in store
    assert '["baseline_release_cap_bytes"]' in store
    assert "if: steps.store.outputs.stored == 'false'" in store
    assert "ALERT_TITLE" in store and "repos/$DATA_REPO/dispatches" in store

    polls_a_day, bytes_a_poll, headroom = 24, 5_000_000, 4
    assert (
        template["baseline_release_cap_bytes"] >= headroom * polls_a_day * bytes_a_poll
    )
    assert template["raw_cap_bytes"] == 2_000_000_000

    daily, monthly = (
        '"reward-baselines-${stamp:0:8}-raw"',
        '"reward-baselines-${stamp:0:6}-raw"',
    )
    assert f"for tag in {daily} {monthly}; do" in capture
    assert capture.count("fetch_poll ") == 2
    assert (
        'export RELEASE_TAG="reward-change-captures-${BASH_REMATCH[1]}-raw"' in capture
    )


def test_public_capture_issue_body_uses_only_allowlisted_counts(tmp_path):
    workflow = Path(".github/workflows/reward-watch.yml").read_text()
    dispatch_step = workflow.split("- name: Record the change", 1)[1].split(
        "- name: Store watcher state", 1
    )[0]
    script = textwrap.dedent(dispatch_step.split("run: |\n", 1)[1])
    body_command = next(line for line in script.splitlines() if "> body.md" in line)
    assert "--body-file body.md" in script and "reward-report/report.md" not in script
    report = tmp_path / "reward-report"
    report.mkdir()
    (report / "report.md").write_text("0xprivate | rewards_min_size | 50 | 75")
    (report / "result.json").write_text(
        json.dumps(
            dict(
                changed=9,
                material_changed=4,
                watched_changed=1,
                large_rate_changed=3,
                condition_id="0xprivate",
                rate_per_day=75,
            )
        )
    )
    subprocess.run(
        body_command.replace("python ", f"{sys.executable} ", 1),
        shell=True,
        cwd=tmp_path,
        env={"PYTHONPATH": str(Path.cwd())},
        check=True,
    )
    assert (tmp_path / "body.md").read_text() == (
        "- Changed markets: 9\n"
        "- Materially changed markets: 4\n"
        "- Watched markets changed: 1\n"
        "- Markets with capture-eligible rate changes: 3\n"
    )


def test_assess_workflow_health_detects_live_missing_and_crash_loop():
    from datetime import datetime, timezone

    from pmliq import watch_chain

    now = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)

    assert watch_chain.assess_workflow_health(
        [{"id": 7, "status": "in_progress", "conclusion": None}], now
    ) == {"state": "live", "live_run_id": 7}

    assert watch_chain.assess_workflow_health(
        [{"id": 8, "status": "queued", "conclusion": None}], now
    ) == {"state": "live", "live_run_id": 8}

    # Single recent failure (e.g. GitHub runner internal error) must restart.
    assert watch_chain.assess_workflow_health(
        [
            {
                "id": 9,
                "status": "completed",
                "conclusion": "failure",
                "updated_at": "2026-12-16T09:59:00Z",
            },
            {
                "id": 8,
                "status": "completed",
                "conclusion": "success",
                "updated_at": "2026-12-16T04:30:00Z",
            },
        ],
        now,
    ) == {"state": "missing", "recent_failures": 1}

    # Three consecutive failures within 15 minutes trigger crash-loop backoff.
    assert watch_chain.assess_workflow_health(
        [
            {
                "id": 12,
                "status": "completed",
                "conclusion": "failure",
                "updated_at": "2026-12-16T09:58:00Z",
            },
            {
                "id": 11,
                "status": "completed",
                "conclusion": "failure",
                "updated_at": "2026-12-16T09:55:00Z",
            },
            {
                "id": 10,
                "status": "completed",
                "conclusion": "timed_out",
                "updated_at": "2026-12-16T09:50:00Z",
            },
        ],
        now,
    ) == {"state": "crash_loop", "recent_failures": 3}

    # Failures older than the 15-minute window allow a fresh retry.
    assert watch_chain.assess_workflow_health(
        [
            {
                "id": 12,
                "status": "completed",
                "conclusion": "failure",
                "updated_at": "2026-12-16T09:40:00Z",
            },
            {
                "id": 11,
                "status": "completed",
                "conclusion": "failure",
                "updated_at": "2026-12-16T09:38:00Z",
            },
            {
                "id": 10,
                "status": "completed",
                "conclusion": "failure",
                "updated_at": "2026-12-16T09:35:00Z",
            },
        ],
        now,
    ) == {"state": "missing", "recent_failures": 0}


def test_run_watchdog_restarts_dead_chain_and_hands_off():
    from datetime import datetime, timezone

    from pmliq import watch_chain

    now = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)
    run_snapshots = iter(
        [
            [
                {
                    "id": 101,
                    "status": "completed",
                    "conclusion": "failure",
                    "updated_at": "2026-12-16T09:55:00Z",
                }
            ],
            [{"id": 201, "status": "in_progress", "conclusion": None}],
        ]
    )
    dispatches = []
    sleeps = []

    def list_runs(repo, workflow, token):
        assert workflow == watch_chain.CHAIN_WORKFLOW
        return next(run_snapshots)

    def dispatch(repo, workflow, token, ref="main", inputs=None):
        dispatches.append(workflow)
        return 200 + len(dispatches)

    clock = iter([0.0, 900.0, 17400.0])
    result = watch_chain.run_watchdog(
        "owner/repo",
        "token",
        shift_minutes=290,
        check_interval_minutes=15,
        list_runs=list_runs,
        dispatch=dispatch,
        now=lambda: now,
        sleep=sleeps.append,
        monotonic=lambda: next(clock),
    )
    assert dispatches == [
        watch_chain.CHAIN_WORKFLOW,
        watch_chain.WATCHDOG_WORKFLOW,
    ]
    assert result["restarts"] == [201]
    assert result["successor"] == 202
    assert sleeps == [900]


def test_run_watchdog_backs_off_on_crash_loop_and_alerts_once():
    from datetime import datetime, timezone

    from pmliq import watch_chain

    now = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)
    crash_runs = [
        {
            "id": i,
            "status": "completed",
            "conclusion": "failure",
            "updated_at": "2026-12-16T09:58:00Z",
        }
        for i in (3, 2, 1)
    ]
    dispatches = []
    alerts = []

    def dispatch(repo, workflow, token, ref="main", inputs=None):
        dispatches.append(workflow)
        return 500 + len(dispatches)

    clock = iter([0.0, 900.0, 17400.0])
    result = watch_chain.run_watchdog(
        "owner/repo",
        "token",
        shift_minutes=290,
        check_interval_minutes=15,
        list_runs=lambda repo, wf, tok: crash_runs,
        dispatch=dispatch,
        now=lambda: now,
        sleep=lambda _: None,
        monotonic=lambda: next(clock),
        alert=lambda title, body: alerts.append((title, body)),
    )
    assert dispatches == [watch_chain.WATCHDOG_WORKFLOW]
    assert result["restarts"] == []
    assert len(alerts) == 1
    assert "crash loop" in alerts[0][0]


def test_run_chain_ensures_peer_watchdog_without_failing_on_peer_error():
    from datetime import datetime, timezone

    from pmliq import watch_chain

    now = datetime(2026, 12, 16, 10, 20, 0, tzinfo=timezone.utc)
    dispatches = []

    def dispatch(repo, workflow, token, ref="main", inputs=None):
        dispatches.append((workflow, inputs))
        return len(dispatches)

    clock = iter([100.0, 100.0, 19300.0])
    result = watch_chain.run_chain(
        "owner/repo",
        "token",
        shift_minutes=320,
        peer_workflow=watch_chain.WATCHDOG_WORKFLOW,
        list_runs=lambda repo, wf, tok: [],
        dispatch=dispatch,
        now=lambda: now,
        sleep=lambda _: None,
        monotonic=lambda: next(clock),
    )
    assert dispatches == [
        (watch_chain.WATCH_WORKFLOW, {"force": False}),
        (watch_chain.WATCHDOG_WORKFLOW, None),
        (watch_chain.CHAIN_WORKFLOW, None),
    ]
    assert ("peer", 2) in result["dispatches"]

    # Peer lookup failure must not abort primary polling or handoff.
    dispatches.clear()
    clock = iter([100.0, 100.0, 19300.0])
    result = watch_chain.run_chain(
        "owner/repo",
        "token",
        shift_minutes=320,
        peer_workflow=watch_chain.WATCHDOG_WORKFLOW,
        list_runs=lambda repo, wf, tok: (_ for _ in ()).throw(RuntimeError("api down")),
        dispatch=dispatch,
        now=lambda: now,
        sleep=lambda _: None,
        monotonic=lambda: next(clock),
    )
    assert dispatches == [
        (watch_chain.WATCH_WORKFLOW, {"force": False}),
        (watch_chain.CHAIN_WORKFLOW, None),
    ]
    assert result["successor"] == 2


def test_run_chain_does_not_skip_slot_crossed_during_startup_peer_check():
    from datetime import datetime, timezone

    from pmliq import watch_chain

    # Startup watcher runs at 10:14:55Z; peer check crosses 10:15:00Z.
    times = iter(
        [
            datetime(2026, 12, 16, 10, 14, 55, tzinfo=timezone.utc),
            datetime(2026, 12, 16, 10, 15, 5, tzinfo=timezone.utc),
            datetime(2026, 12, 16, 10, 15, 10, tzinfo=timezone.utc),
        ]
    )
    dispatches = []

    def dispatch(repo, workflow, token, ref="main", inputs=None):
        dispatches.append((workflow, inputs))
        return len(dispatches)

    clock = iter([0.0, 10.0, 19300.0])
    result = watch_chain.run_chain(
        "owner/repo",
        "token",
        shift_minutes=320,
        peer_workflow=watch_chain.WATCHDOG_WORKFLOW,
        list_runs=lambda repo, wf, tok: [{"id": 9, "status": "in_progress"}],
        dispatch=dispatch,
        now=lambda: next(times),
        sleep=lambda _: None,
        monotonic=lambda: next(clock),
    )
    watcher_calls = [c for c in dispatches if c[0] == watch_chain.WATCH_WORKFLOW]
    assert len(watcher_calls) == 2
    assert result["successor"] == len(dispatches)


def test_polling_chain_recovery_workflows_are_wired_together():
    import re

    chain_text = Path(".github/workflows/reward-watch-chain.yml").read_text()
    watchdog_text = Path(".github/workflows/reward-watch-watchdog.yml").read_text()
    backup_text = Path(".github/workflows/reward-watch-backup.yml").read_text()

    chain_name = re.search(r"^name:\s*(.+)$", chain_text, re.M).group(1).strip()
    watchdog_name = re.search(r"^name:\s*(.+)$", watchdog_text, re.M).group(1).strip()

    wf_run_block = re.search(r"workflow_run:\n((?:\s+.*\n)+)", backup_text).group(1)
    assert f"- {chain_name}" in wf_run_block
    assert f"- {watchdog_name}" in wf_run_block
    assert "types: [completed]" in wf_run_block

    assert "--peer-workflow reward-watch-watchdog.yml" in chain_text
    assert (
        "reward-watch-watchdog-${{ inputs.once == true && 'once' || 'main' }}"
        in watchdog_text
    )
    assert (
        "--mode watchdog --shift-minutes 290 --check-interval-minutes 15"
        in watchdog_text
    )
    assert "reward-watch-watchdog.yml/dispatches" in backup_text
    assert "crash_loop" in backup_text
    assert "(once)" in chain_text
    assert "(once)" in watchdog_text
    assert "!endsWith(github.event.workflow_run.display_title, '(once)')" in backup_text
