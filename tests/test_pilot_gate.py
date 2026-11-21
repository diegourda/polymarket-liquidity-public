import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.error import URLError

import pytest

from pmliq.annotate_triggers import JOB1, annotate
from pmliq.pilot_budget import budget_usage
from pmliq.pilot_gate import (
    collection_started,
    decide,
    epoch,
    evaluate,
    pages,
    projection,
    workflow_minutes,
)
from pmliq.pilot_trigger import trigger_provenance
from pmliq import pilot_gate


NOW = epoch("2026-11-21T14:00:00Z")
END = epoch("2026-11-23T12:00:00Z")


def run(
    run_id,
    start="2026-11-21T12:30:00Z",
    end="2026-11-21T13:00:00Z",
    status="completed",
    attempt=1,
):
    return dict(
        id=run_id,
        run_started_at=start,
        created_at=start,
        updated_at=end,
        status=status,
        run_attempt=attempt,
    )


@pytest.mark.parametrize(
    "event, manual, schedule",
    [
        ("schedule", False, "*/15 * * * *"),
        ("workflow_dispatch", True, None),
        ("push", False, None),
    ],
)
def test_trigger_fields(event, manual, schedule):
    result = trigger_provenance(
        dict(
            GITHUB_ACTIONS="true",
            GITHUB_EVENT_NAME=event,
            GITHUB_RUN_ID="44908766904",
            GITHUB_RUN_ATTEMPT="2",
            PILOT_TRIGGER_SCHEDULE="*/15 * * * *",
        )
    )
    assert result["trigger_event_name"] == event
    assert result["trigger_run_id"] == "44908766904"
    assert result["trigger_run_attempt"] == 2
    assert result["trigger_manual"] is manual
    assert result["trigger_schedule"] == schedule
    assert result["trigger_schedule_unknown"] is (schedule is None)


@pytest.mark.parametrize(
    "env",
    [{}, dict(GITHUB_EVENT_NAME="workflow_dispatch"), dict(GITHUB_ACTIONS="false")],
)
def test_trigger_outside_actions_is_unknown(env):
    result = trigger_provenance(env)
    assert all(
        v is True if k.endswith("_unknown") else v is None for k, v in result.items()
    )


def test_trigger_invalid_attempt_stays_unknown():
    result = trigger_provenance(dict(GITHUB_ACTIONS="true", GITHUB_RUN_ATTEMPT="bad"))
    assert (
        result["trigger_run_attempt"] is None and result["trigger_run_attempt_unknown"]
    )


def test_annotations_are_additive_and_idempotent(tmp_path):
    manifests = tmp_path / "run_manifests"
    manifests.mkdir()
    job2 = "a" * 32
    for run_id in (JOB1, job2):
        (manifests / f"{run_id}.json").write_text(
            json.dumps(dict(run_id=run_id, pilot_id="public-20261121"))
        )
    previous = tmp_path / "run_annotations" / f"{JOB1}.json"
    previous.parent.mkdir()
    previous.write_text('{"status":"fills_failed"}')
    old = previous.read_bytes()
    originals = {p: p.read_bytes() for p in manifests.iterdir()}
    assert len(annotate(tmp_path)) == 2
    assert annotate(tmp_path) == []
    assert previous.read_bytes() == old
    assert all(p.read_bytes() == value for p, value in originals.items())
    for path in previous.parent.glob("*.trigger.json"):
        record = json.loads(path.read_text())
        assert record["trigger_manual"] is True
        assert record["trigger_event_name"] == "workflow_dispatch"
        assert record["trigger_run_attempt"] is None
    (previous.parent / f"{job2}.trigger.json").write_text("{}")
    with pytest.raises(ValueError, match="Conflicting"):
        annotate(tmp_path)


def test_annotations_wait_for_both_committed_manifests(tmp_path):
    with pytest.raises(ValueError, match="Job 1"):
        annotate(tmp_path)
    folder = tmp_path / "run_manifests"
    folder.mkdir()
    (folder / f"{JOB1}.json").write_text(
        json.dumps(dict(run_id=JOB1, pilot_id="public-20261121"))
    )
    with pytest.raises(ValueError, match="exactly two"):
        annotate(tmp_path)
    assert not (tmp_path / "run_annotations").exists()


def test_gate_ignores_current_run_and_recent_noop_ticks():
    runs = [
        run(1),
        run(2, start="2026-11-21T13:45:00Z", end="2026-11-21T13:45:20Z"),
        run(3, status="in_progress"),
    ]
    old = {"1": epoch("2026-11-21T12:30:00Z")}
    result = decide(runs, old, NOW, END, "3", used=31)
    assert result["collect"] and result["reason"] == "collection_due"
    assert not decide(runs, {**old, "2": NOW - 900}, NOW, END, "3", 31)["collect"]
    assert not decide(runs + [run(4, status="in_progress")], old, NOW, END, "3", 31)[
        "collect"
    ]


def test_gate_70_minute_boundary_and_future_tick_reservation():
    runs = [run(1, start="2026-11-21T12:50:00Z"), run(2, status="in_progress")]
    starts = {"1": epoch("2026-11-21T12:50:00Z")}
    assert decide(runs, starts, NOW, END, 2, 0)["collect"]
    assert not decide(runs, starts, NOW - 1, END, 2, 0)["collect"]
    remaining = projection(NOW, END)["ticks"]
    assert decide([], {}, NOW, END, 2, 1800 - 35 - remaining)["collect"]
    assert not decide([], {}, NOW, END, 2, 1800 - 34 - remaining)["collect"]


def test_minutes_count_noops_actual_duration_and_reruns():
    runs = [
        run(1),
        run(2, start="2026-11-21T13:45:00Z", end="2026-11-21T13:45:20Z"),
        run(3, status="in_progress"),
    ]
    jobs = {
        "1": [
            dict(
                started_at=runs[0]["run_started_at"], completed_at=runs[0]["updated_at"]
            )
        ],
        "2": [
            dict(
                started_at=runs[1]["run_started_at"], completed_at=runs[1]["updated_at"]
            )
        ],
    }
    assert workflow_minutes(runs, 3, jobs) == 31
    assert workflow_minutes(runs, 3, jobs, current_attempt=2) == 66
    runs[0]["run_attempt"] = 2
    jobs["1"].append(dict(jobs["1"][0]))
    assert workflow_minutes(runs, 3, jobs) == 61
    assert workflow_minutes([run(1)], 3, {"1": []}) == 1
    assert projection(NOW, END) == dict(
        ticks=184, collection_jobs=37, skipped_ticks=147, minutes=1442
    )
    assert projection(END, END)["minutes"] == 0


def test_capture_step_detection_does_not_treat_noops_as_capture():
    step = dict(name="Capture pilot data", status="completed", conclusion="skipped")
    assert not collection_started([dict(steps=[step])])
    step["conclusion"] = "success"
    assert collection_started([dict(steps=[step])])
    step["name"] = (
        "Run python -m pmliq pilot --config configs/pilot/public.json --minutes 30"
    )
    assert collection_started([dict(steps=[step])])
    assert not collection_started([])


def test_gate_pagination_and_error_cases():
    calls = []

    def fetch(url):
        calls.append(url)
        return {"jobs": [{"id": i} for i in range(100)] if len(calls) == 1 else []}

    assert len(pages("/jobs", "jobs", fetch)) == 100
    assert len(calls) == 2
    with pytest.raises(ValueError):
        pages("/jobs", "jobs", lambda url: {"jobs": [{"id": i} for i in range(100)]})
    with pytest.raises(ValueError, match="Incomplete"):
        pages("/jobs", "jobs", lambda _: dict(jobs=[], total_count=2))


@pytest.mark.parametrize(
    "billing,recent_capture", [(None, False), (1700, False), (None, True)]
)
def test_gate_evaluation_uses_workflow_job_history(billing, recent_capture):
    config = json.loads(
        (Path(__file__).parents[1] / "configs/pilot/public.json").read_text()
    )
    env = dict(GITHUB_REPOSITORY="owner/repo", GITHUB_RUN_ID="3")
    calls = []

    def fetch(url):
        calls.append(url)
        if "/settings/billing/" in url:
            return {} if billing is None else dict(total_minutes_used=billing)
        if "/workflows/" in url:
            return dict(
                workflow_runs=[
                    run(1),
                    run(2, start="2026-11-21T13:45:00Z", end="2026-11-21T13:45:20Z"),
                    run(3, status="in_progress"),
                ]
            )
        return dict(
            jobs=[
                dict(
                    id=1,
                    started_at="2026-11-21T12:30:00Z"
                    if "/runs/1/" in url
                    else "2026-11-21T13:45:00Z",
                    completed_at="2026-11-21T13:00:00Z"
                    if "/runs/1/" in url
                    else "2026-11-21T13:45:20Z",
                    steps=[
                        dict(
                            name="Capture pilot data",
                            status="completed",
                            conclusion="success"
                            if "/runs/1/" in url or recent_capture
                            else "skipped",
                        )
                    ],
                )
            ]
        )

    result = evaluate(config, env, NOW, fetch)
    assert result["collect"] is (billing is None and not recent_capture)
    assert result["used_minutes"] == (31 if billing is None else billing)
    assert result["account_minutes_unknown"] is (billing is None)
    assert len([c for c in calls if "/jobs?" in c]) == 2
    assert all("filter=all" in c for c in calls if "/jobs?" in c)
    assert not evaluate(config, {}, END, lambda _: pytest.fail("API outside window"))[
        "collect"
    ]


@pytest.mark.parametrize("attempt", [2, 3])
@pytest.mark.parametrize("age_minutes,capture", [(69, True), (70, True), (69, False)])
def test_rerun_cooldown_includes_only_earlier_attempts(attempt, age_minutes, capture):
    config = json.loads(
        (Path(__file__).parents[1] / "configs/pilot/public.json").read_text()
    )
    env = dict(
        GITHUB_REPOSITORY="owner/repo",
        GITHUB_RUN_ID="3",
        GITHUB_RUN_ATTEMPT=str(attempt),
    )
    calls = []
    start = pilot_gate.datetime.fromtimestamp(
        NOW - age_minutes * 60, pilot_gate.timezone.utc
    ).isoformat()

    def fetch(url):
        calls.append(url)
        if "/workflows/" in url:
            return dict(workflow_runs=[run(3, status="in_progress", attempt=attempt)])
        if "/settings/billing/" in url:
            return {}
        previous = next(
            (i for i in range(1, attempt) if f"/attempts/{i}/jobs?" in url), None
        )
        assert previous is not None, "Must never fetch the current attempt's jobs"
        return dict(
            jobs=[]
            if previous != 1
            else [
                dict(
                    id=123,
                    started_at=start,
                    completed_at=start,
                    steps=[
                        dict(
                            name="Capture pilot data",
                            status="completed",
                            conclusion="success" if capture else "skipped",
                        )
                    ],
                )
            ]
        )

    result = evaluate(config, env, NOW, fetch)
    assert result["collect"] is (age_minutes >= 70 or not capture)
    if not result["collect"]:
        assert result["reason"] == "collection_started_within_70_minutes"
    assert len([url for url in calls if "/attempts/" in url]) == attempt - 1
    assert result["used_minutes"] == (attempt - 1) * 35


def test_collector_budget_includes_gate_ticks(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setenv("PILOT_GATE_USED_MINUTES", "101")
    monkeypatch.setenv("PILOT_GATE_FUTURE_TICK_MINUTES", "184")
    used, source = budget_usage([], "2026-11-21T14:00:00Z")
    assert used == 285 and "gate_history_and_future_ticks" in source


def test_gate_script_runs_without_site_packages(tmp_path):
    config = tmp_path / "window.json"
    config.write_text(
        json.dumps(
            dict(start_utc="2000-01-01T00:00:00Z", end_utc="2000-01-02T00:00:00Z")
        )
    )
    output = tmp_path / "outputs"
    script = Path(__file__).parents[1] / "pmliq/pilot_gate.py"
    result = subprocess.run(
        [sys.executable, "-S", str(script), "--config", str(config)],
        env={**os.environ, "GITHUB_OUTPUT": str(output)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["reason"] == "outside_configured_window"
    assert "collect=false" in output.read_text()


def test_gate_api_errors_fail_closed_without_fake_zero(tmp_path, monkeypatch, capsys):
    def unavailable(*args, **kwargs):
        raise URLError("offline fixture")

    output = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(sys, "argv", ["pilot_gate"])
    monkeypatch.setattr(pilot_gate, "evaluate", unavailable)
    pilot_gate.main()
    result = json.loads(capsys.readouterr().out)
    assert not result["collect"]
    assert result["used_minutes"] is None and result["used_minutes_unknown"]
    assert "collect=false" in output.read_text()
    with pytest.raises(TimeoutError):
        pilot_gate.fetch_json("/unused", "offline-fake", -1)
