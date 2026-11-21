"""Conservative Actions-minute guard, no billing mutation or paid resources."""

import math
import os
from datetime import datetime

import requests


def gate_budget(used, source):
    observed = os.getenv("PILOT_GATE_USED_MINUTES")
    future = os.getenv("PILOT_GATE_FUTURE_TICK_MINUTES")
    if observed is None and future is None:
        return used, source
    if observed is None or future is None:
        raise ValueError("Incomplete Actions gate budget")
    values = [float(observed), float(future)]
    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError("Invalid Actions gate budget")
    return max(used, values[0]) + values[1], source + "+gate_history_and_future_ticks"


def budget_usage(runs, now_utc, request=None):
    request = request or requests.get
    owner = os.getenv("GITHUB_REPOSITORY_OWNER")
    token = os.getenv("GITHUB_TOKEN")
    if owner and token:
        for kind in ("users", "orgs"):
            try:
                response = request(
                    f"https://api.github.com/{kind}/{owner}/settings/billing/actions",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/vnd.github+json",
                    },
                    timeout=5,
                )
                if response.status_code == 200:
                    body = response.json()
                    used = float(body["total_minutes_used"])
                    if math.isfinite(used) and used >= 0:
                        return gate_budget(used, "github_billing_api")
            except (requests.RequestException, ValueError, KeyError, TypeError):
                pass
    month = now_utc[:7]
    used = 0
    reservations = {}
    for row in runs:
        if not row.get("logger_version", "").startswith("pilot-") or not row.get(
            "started_at", ""
        ).startswith(month):
            continue
        if row.get("budget_reserved_minutes"):
            # Reserve the whole 35-min ceiling, including setup/push and crashes.
            reservations[row["run_id"]] = max(
                reservations.get(row["run_id"], 0),
                float(row["budget_reserved_minutes"]),
            )
        elif row.get("finished_at"):
            duration = (
                datetime.fromisoformat(row["finished_at"])
                - datetime.fromisoformat(row["started_at"])
            ).total_seconds()
            reservations[row["run_id"]] = max(
                reservations.get(row["run_id"], 0), math.ceil(max(0, duration) / 60) + 5
            )
    used = sum(reservations.values())
    return gate_budget(used, "runs_log_reserved_minutes_other_workflows_UNKNOWN")


def allowed(used, reserve=35, ceiling=1800):
    return used + reserve <= ceiling
