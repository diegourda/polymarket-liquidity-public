"""Pre-setup Actions gate. Standard library only; never acquires venue data."""

import argparse
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def epoch(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timezone required")
    return parsed.timestamp()


def projection(now, end):
    ticks = math.ceil(max(0, end - now) / 900)
    jobs = math.ceil(ticks / 5)
    return dict(
        ticks=ticks,
        collection_jobs=jobs,
        skipped_ticks=ticks - jobs,
        minutes=jobs * 35 + ticks - jobs,
    )


def workflow_minutes(runs, current_id, jobs_by_run, current_attempt=1):
    if current_attempt < 1:
        raise ValueError("Invalid current run attempt")
    used = max(0, current_attempt - 1) * 35
    for run in runs:
        if str(run["id"]) == str(current_id):
            continue
        minutes = 0
        for job in jobs_by_run[str(run["id"])]:
            if not job.get("started_at"):
                continue
            if not job.get("completed_at"):
                minutes += 35
                continue
            seconds = epoch(job["completed_at"]) - epoch(job["started_at"])
            if seconds < 0:
                raise ValueError("Invalid job interval")
            minutes += max(1, math.ceil(seconds / 60))
        used += max(1, minutes)
    return used


def collection_started(jobs):
    for job in jobs:
        for step in job["steps"]:
            name = step["name"]
            capture = name == "Capture pilot data" or name.startswith(
                "Run python -m pmliq pilot"
            )
            if (
                capture
                and step["status"] in ("in_progress", "completed")
                and step.get("conclusion") != "skipped"
            ):
                return True
    return False


def decide(runs, collectors, now, end, current_id, used, ceiling=1800, reserve=35):
    others = [r for r in runs if str(r["id"]) != str(current_id)]
    future_ticks = projection(now, end)["ticks"]
    result = dict(collect=False, used_minutes=used, future_tick_minutes=future_ticks)
    if any(r["status"] == "in_progress" for r in others):
        return dict(result, reason="another_run_in_progress")
    if any(start > now - 70 * 60 for start in collectors.values()):
        return dict(result, reason="collection_started_within_70_minutes")
    if used + reserve + future_ticks > ceiling:
        return dict(result, reason="budget_including_future_ticks_exhausted")
    return dict(result, collect=True, reason="collection_due")


def fetch_json(path, token, deadline):
    timeout = min(3, deadline - time.monotonic())
    if timeout <= 0:
        raise TimeoutError("Gate deadline")
    request = Request(
        "https://api.github.com" + path,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def pages(path, key, fetch):
    rows, seen = [], set()
    for page in range(1, 51):
        body = fetch(
            path
            + ("&" if "?" in path else "?")
            + urlencode(dict(per_page=100, page=page))
        )
        batch = body[key]
        if not isinstance(batch, list) or any(row["id"] in seen for row in batch):
            raise ValueError("Invalid or repeating API page")
        seen.update(row["id"] for row in batch)
        rows.extend(batch)
        if len(batch) < 100:
            if body.get("total_count", len(rows)) > len(rows):
                raise ValueError("Incomplete API history")
            return rows
    raise ValueError("History page cap reached")


def evaluate(config, env, now, fetch):
    if not epoch(config["start_utc"]) <= now < epoch(config["end_utc"]):
        return dict(collect=False, reason="outside_configured_window")
    repo, current = env["GITHUB_REPOSITORY"], env["GITHUB_RUN_ID"]
    current_attempt = int(env.get("GITHUB_RUN_ATTEMPT", "1"))
    if current_attempt < 1:
        raise ValueError("Invalid current run attempt")
    month = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-01")
    path = f"/repos/{repo}/actions/workflows/collect.yml/runs?" + urlencode(
        dict(created=">=" + month)
    )
    runs = pages(path, "workflow_runs", fetch)
    if any(str(r["id"]) != str(current) and r["status"] == "in_progress" for r in runs):
        return dict(collect=False, reason="another_run_in_progress")

    def load_jobs(run):
        if str(run["id"]) == str(current):
            jobs = []
            for attempt in range(1, current_attempt):
                jobs.extend(
                    pages(
                        f"/repos/{repo}/actions/runs/{current}/attempts/{attempt}/jobs",
                        "jobs",
                        fetch,
                    )
                )
        else:
            jobs = pages(
                f"/repos/{repo}/actions/runs/{run['id']}/jobs?filter=all", "jobs", fetch
            )
        return str(run["id"]), jobs

    history_runs = [r for r in runs if str(r["id"]) != str(current)]
    if current_attempt > 1:
        history_runs.append(dict(id=current))
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs_by_run = dict(pool.map(load_jobs, history_runs))
    used = workflow_minutes(runs, current, jobs_by_run, current_attempt)
    account_used = None
    owner = repo.split("/")[0]
    for kind in ("users", "orgs"):
        try:
            value = float(
                fetch(f"/{kind}/{owner}/settings/billing/actions")["total_minutes_used"]
            )
            if math.isfinite(value) and value >= 0:
                account_used = value
                break
        except (HTTPError, URLError, KeyError, TypeError, ValueError, TimeoutError):
            continue
    used = max(used, account_used) if account_used is not None else used
    collectors = {}
    for run_id, jobs in jobs_by_run.items():
        starts = [epoch(job["started_at"]) for job in jobs if collection_started([job])]
        if starts:
            collectors[run_id] = max(starts)
    result = decide(
        runs,
        collectors,
        now,
        epoch(config["end_utc"]),
        current,
        used,
        config["budget_ceiling_minutes"],
        config["budget_reserve_minutes"],
    )
    return dict(
        result,
        used_minutes_unknown=False,
        account_minutes_used=account_used,
        account_minutes_unknown=account_used is None,
        budget_source="github_billing_and_workflow_history"
        if account_used is not None
        else "workflow_history_other_workflows_UNKNOWN",
        remaining_projection=projection(now, epoch(config["end_utc"])),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/pilot/public.json")
    args = parser.parse_args()
    try:
        deadline = time.monotonic() + 40
        config = json.loads(Path(args.config).read_text())
        result = evaluate(
            config,
            os.environ,
            datetime.now(timezone.utc).timestamp(),
            lambda path: fetch_json(path, os.environ["GITHUB_TOKEN"], deadline),
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = dict(
            collect=False,
            reason="gate_unavailable_" + type(exc).__name__,
            used_minutes=None,
            used_minutes_unknown=True,
        )
    print(json.dumps(result, sort_keys=True))
    output = os.getenv("GITHUB_OUTPUT")
    if output:
        with open(output, "a") as handle:
            for key in ("collect", "used_minutes", "future_tick_minutes"):
                value = result.get(key)
                value = (
                    str(value).lower()
                    if isinstance(value, bool)
                    else ""
                    if value is None
                    else value
                )
                handle.write(f"{key}={value}\n")


if __name__ == "__main__":
    main()
