"""Month-to-date Actions minutes for this repository, as a pre-capture gate.

Standard library only. Counts every workflow's jobs this calendar month,
each rounded up to a whole minute as GitHub bills them; a job still running
counts as ``running_job_minutes``. The integration token cannot read the
account billing API, so other repositories' usage stays UNKNOWN and the
ceiling must leave headroom for it.
"""

import argparse
import calendar
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlencode

try:
    from .pilot_gate import epoch, fetch_json, pages
except ImportError:  # run as a script before dependency setup
    from pilot_gate import epoch, fetch_json, pages


def job_minutes(jobs, current_run_id, running_job_minutes):
    minutes = 0
    for job in jobs:
        if not job.get("started_at") or str(job.get("run_id")) == str(current_run_id):
            continue
        if not job.get("completed_at"):
            minutes += running_job_minutes
            continue
        seconds = epoch(job["completed_at"]) - epoch(job["started_at"])
        if seconds < 0:
            raise ValueError("Invalid job interval")
        minutes += max(1, math.ceil(seconds / 60))
    return minutes


def month_minutes(
    repo, now, fetch, current_run_id=None, running_job_minutes=360, workflow=None
):
    month = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-01")
    scope = f"workflows/{workflow}/runs" if workflow else "runs"
    path = f"/repos/{repo}/actions/{scope}?" + urlencode(dict(created=">=" + month))
    runs = pages(path, "workflow_runs", fetch)

    def load(run):
        return pages(
            f"/repos/{repo}/actions/runs/{run['id']}/jobs?filter=all", "jobs", fetch
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [job for batch in pool.map(load, runs) for job in batch]
    return job_minutes(jobs, current_run_id, running_job_minutes)


def paced_ceiling(budget, now, needed):
    """Spread a monthly budget: allow what has accrued so far plus one window."""
    t = datetime.fromtimestamp(now, timezone.utc)
    days = calendar.monthrange(t.year, t.month)[1]
    elapsed = (t.day - 1 + (t.hour * 3600 + t.minute * 60 + t.second) / 86400) / days
    return min(budget, math.floor(budget * elapsed) + needed)


def decide(used, needed, ceiling):
    return dict(
        allowed=used + needed <= ceiling,
        used_minutes=used,
        needed_minutes=needed,
        ceiling_minutes=ceiling,
        other_repositories_minutes="UNKNOWN",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--needed", type=int, required=True)
    parser.add_argument("--ceiling", type=int, required=True)
    parser.add_argument("--workflow", help="Count only this workflow file's runs")
    parser.add_argument(
        "--pace", action="store_true", help="Pro-rate --ceiling over the month"
    )
    args = parser.parse_args(argv)
    token = os.environ["GITHUB_TOKEN"]
    now = time.time()
    ceiling = (
        paced_ceiling(args.ceiling, now, args.needed) if args.pace else args.ceiling
    )
    deadline = time.monotonic() + 120
    used = month_minutes(
        os.environ["GITHUB_REPOSITORY"],
        now,
        lambda path: fetch_json(path, token, deadline),
        os.environ.get("GITHUB_RUN_ID"),
        workflow=args.workflow,
    )
    result = dict(
        decide(used, args.needed, ceiling),
        workflow=args.workflow,
        monthly_budget_minutes=args.ceiling,
        paced=args.pace,
    )
    print(json.dumps(result))
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a") as f:
            f.write(f"allowed={'true' if result['allowed'] else 'false'}\n")
            f.write(f"used_minutes={used}\n")
    return result


if __name__ == "__main__":
    main()
