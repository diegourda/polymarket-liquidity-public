"""Continuously dispatch logical reward-watcher polls from one public Actions runner.

GitHub cron is the recovery path, not the timing mechanism. A chain run wakes for
each logical slot, dispatches reward-watch.yml with force=false, and hands off to
another chain run before the hosted-runner job limit. Public-repository Actions
usage does not consume billed private-repository minutes.
"""

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from pmliq.watch_schedule import latest_slot, next_slot, parse_instant

API = "https://api.github.com"
WATCH_WORKFLOW = "reward-watch.yml"
CHAIN_WORKFLOW = "reward-watch-chain.yml"
WATCHDOG_WORKFLOW = "reward-watch-watchdog.yml"
LIVE_RUN_STATUSES = frozenset(
    {"in_progress", "queued", "pending", "requested", "waiting"}
)
FAILURE_CONCLUSIONS = frozenset({"failure", "timed_out", "startup_failure"})
CRASH_LOOP_FAILURES = 3
CRASH_LOOP_WINDOW_SECONDS = 15 * 60


def utcnow():
    return datetime.now(timezone.utc)


def _api_headers(token):
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "polymarket-reward-watch-chain",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def get_json(owner_repo, path, token):
    request = urllib.request.Request(
        f"{API}/repos/{owner_repo}/{path}",
        method="GET",
        headers=_api_headers(token),
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:500].decode(errors="replace")
        raise RuntimeError(f"GitHub API {exc.code}: {detail}") from exc


def post_json(owner_repo, path, token, payload):
    request = urllib.request.Request(
        f"{API}/repos/{owner_repo}/{path}",
        data=json.dumps(payload).encode(),
        method="POST",
        headers=_api_headers(token),
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:500].decode(errors="replace")
        raise RuntimeError(f"GitHub API {exc.code}: {detail}") from exc


def list_workflow_runs(owner_repo, workflow, token, per_page=10):
    result = get_json(
        owner_repo,
        f"actions/workflows/{workflow}/runs?per_page={per_page}",
        token,
    )
    return result.get("workflow_runs", [])


def assess_workflow_health(
    runs,
    now,
    crash_loop_failures=CRASH_LOOP_FAILURES,
    crash_loop_window_seconds=CRASH_LOOP_WINDOW_SECONDS,
):
    for run in runs:
        if run.get("status") in LIVE_RUN_STATUSES:
            return dict(state="live", live_run_id=run.get("id"))

    now_utc = now.astimezone(timezone.utc)
    recent_failures = 0
    for run in runs:
        if run.get("conclusion") not in FAILURE_CONCLUSIONS:
            break
        stamp = run.get("updated_at") or run.get("created_at")
        if not stamp:
            break
        age = (now_utc - parse_instant(stamp)).total_seconds()
        if age > crash_loop_window_seconds:
            break
        recent_failures += 1

    if recent_failures >= crash_loop_failures:
        return dict(state="crash_loop", recent_failures=recent_failures)
    return dict(state="missing", recent_failures=recent_failures)


def dispatch_workflow(owner_repo, workflow, token, ref="main", inputs=None):
    result = post_json(
        owner_repo,
        f"actions/workflows/{workflow}/dispatches",
        token,
        {
            "ref": ref,
            "inputs": inputs or {},
            "return_run_details": True,
        },
    )
    return result.get("workflow_run_id")


def send_wake(data_repo, token, title, body, source="reward-watch-chain"):
    post_json(
        data_repo,
        "dispatches",
        token,
        {
            "event_type": "devin-wake",
            "client_payload": {
                "title": title,
                "body": body,
                "source": source,
            },
        },
    )


def attempt(description, fn, sleep=time.sleep, attempts=3, delay_seconds=20):
    last = None
    for _ in range(attempts):
        try:
            return fn()
        except Exception as exc:  # reported through the wake path or runner log
            last = exc
            sleep(delay_seconds)
    raise RuntimeError(f"{description} failed after {attempts} attempts: {last}")


def ensure_workflow_running(
    repo,
    workflow,
    token,
    list_runs=list_workflow_runs,
    dispatch=dispatch_workflow,
    now=utcnow,
    sleep=time.sleep,
    alert=None,
    alert_title=None,
):
    runs = attempt(
        f"{workflow} run lookup",
        lambda: list_runs(repo, workflow, token),
        sleep=sleep,
    )
    health = assess_workflow_health(runs, now())
    if health["state"] == "live":
        return dict(action="already_running", run_id=health["live_run_id"])
    if health["state"] == "crash_loop":
        if alert is not None:
            alert(
                alert_title or f"{workflow} crash loop",
                f"{workflow} failed {health['recent_failures']} times within "
                f"{CRASH_LOOP_WINDOW_SECONDS // 60} minutes; backing off restart",
            )
        return dict(action="backoff", recent_failures=health["recent_failures"])

    def start():
        run_id = dispatch(repo, workflow, token)
        if not run_id:
            raise RuntimeError(f"{workflow} dispatch response carried no run id")
        return run_id

    run_id = attempt(f"{workflow} dispatch", start, sleep=sleep)
    return dict(action="restarted", run_id=run_id)


def _handoff(repo, workflow, token, dispatch, sleep, notify, label):
    handoff_error = None
    for _ in range(15):
        try:
            run_id = dispatch(repo, workflow, token)
            if run_id:
                return run_id
            handoff_error = "dispatch response carried no run id"
        except Exception as exc:  # keep retrying inside the job-time margin
            handoff_error = str(exc)
        sleep(60)
    notify(f"{label} handoff failed", str(handoff_error))
    raise RuntimeError(f"{label.lower()} handoff failed: {handoff_error}")


def run_chain(
    repo,
    token,
    shift_minutes,
    once=False,
    peer_workflow=None,
    list_runs=list_workflow_runs,
    dispatch=dispatch_workflow,
    now=utcnow,
    sleep=time.sleep,
    monotonic=time.monotonic,
    alert=None,
):
    deadline = monotonic() + shift_minutes * 60
    dispatches = []

    def watcher():
        return dispatch(repo, WATCH_WORKFLOW, token, inputs={"force": False})

    def notify(title, body):
        if alert is not None:
            alert(title, body)

    def check_peer():
        if not peer_workflow or once:
            return
        try:
            outcome = ensure_workflow_running(
                repo,
                peer_workflow,
                token,
                list_runs=list_runs,
                dispatch=dispatch,
                now=now,
                sleep=sleep,
            )
            if outcome["action"] == "restarted":
                dispatches.append(("peer", outcome["run_id"]))
        except Exception as exc:  # peer health never blocks primary polling
            print(json.dumps({"peer_check_error": str(exc), "workflow": peer_workflow}))

    startup_time = now()
    startup_error = None
    try:
        run_id = attempt("watcher dispatch", watcher, sleep=sleep)
        dispatches.append(("watcher", run_id))
    except Exception as exc:
        startup_error = exc
        notify("Reward watcher chain cannot dispatch", str(exc))

    last_slot_dispatched = None if startup_error else latest_slot(startup_time)
    check_peer()
    failed_slots = set()
    while True:
        if once:
            if startup_error:
                raise RuntimeError(f"startup watcher dispatch failed: {startup_error}")
            return dict(dispatches=dispatches, once=True)
        remaining = deadline - monotonic()
        if remaining <= 0:
            run_id = _handoff(
                repo,
                CHAIN_WORKFLOW,
                token,
                dispatch,
                sleep,
                notify,
                "Reward watcher chain",
            )
            return dict(dispatches=dispatches, successor=run_id)

        current = now()
        slot = latest_slot(current)
        if slot != last_slot_dispatched:
            try:
                run_id = attempt("watcher dispatch", watcher, sleep=sleep)
                dispatches.append(("watcher", run_id))
                last_slot_dispatched = slot
                failed_slots.discard(slot)
                check_peer()
                sleep(20)
            except Exception as exc:
                if slot not in failed_slots:
                    notify("Reward watcher chain cannot dispatch", str(exc))
                    failed_slots.add(slot)
                sleep(60)
            continue
        wait = (next_slot(current) - current).total_seconds()
        sleep(min(max(wait - 0.5, 1), max(remaining, 1)))


def run_watchdog(
    repo,
    token,
    shift_minutes,
    check_interval_minutes=15,
    target_workflow=CHAIN_WORKFLOW,
    self_workflow=WATCHDOG_WORKFLOW,
    once=False,
    list_runs=list_workflow_runs,
    dispatch=dispatch_workflow,
    now=utcnow,
    sleep=time.sleep,
    monotonic=time.monotonic,
    alert=None,
):
    deadline = monotonic() + shift_minutes * 60
    interval_seconds = max(check_interval_minutes * 60, 1)
    restarts = []
    alerted_outage = False

    def notify(title, body):
        if alert is not None:
            alert(title, body)

    while True:
        try:
            outcome = ensure_workflow_running(
                repo,
                target_workflow,
                token,
                list_runs=list_runs,
                dispatch=dispatch,
                now=now,
                sleep=sleep,
            )
            if outcome["action"] == "restarted":
                restarts.append(outcome["run_id"])
                alerted_outage = False
            elif outcome["action"] == "already_running":
                alerted_outage = False
            elif outcome["action"] == "backoff":
                if not alerted_outage:
                    notify(
                        "Reward watcher polling chain in crash loop",
                        f"{target_workflow} failed {outcome['recent_failures']} times "
                        f"within {CRASH_LOOP_WINDOW_SECONDS // 60} minutes; "
                        "watchdog is backing off restarts",
                    )
                    alerted_outage = True
        except Exception as exc:
            if not alerted_outage:
                notify("Reward watcher chain watchdog cannot restart chain", str(exc))
                alerted_outage = True

        if once:
            return dict(restarts=restarts, once=True)

        remaining = deadline - monotonic()
        if remaining <= 0:
            run_id = _handoff(
                repo,
                self_workflow,
                token,
                dispatch,
                sleep,
                notify,
                "Reward watcher chain watchdog",
            )
            return dict(restarts=restarts, successor=run_id)

        sleep(min(interval_seconds, max(remaining, 1)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--mode",
        choices=("chain", "watchdog", "ensure"),
        default="chain",
    )
    parser.add_argument("--shift-minutes", type=int, default=320)
    parser.add_argument("--check-interval-minutes", type=int, default=15)
    parser.add_argument("--peer-workflow", default="")
    parser.add_argument("--target-workflow", default=CHAIN_WORKFLOW)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    repo = os.environ.get("GITHUB_REPOSITORY", "diegourda/polymarket-liquidity-public")
    token = os.environ["GH_TOKEN"]
    data_repo = os.environ.get("DATA_REPO", "diegourda/polymarket-liquidity")
    data_token = os.environ.get("DATA_REPO_TOKEN", "")
    source = (
        "reward-watch-watchdog" if args.mode == "watchdog" else "reward-watch-chain"
    )

    def alert(title, body):
        if data_token:
            try:
                send_wake(data_repo, data_token, title, body, source=source)
            except Exception as exc:
                print(json.dumps({"wake_alert_error": str(exc)}))
        print(json.dumps({"wake_alert": title, "body": body}))

    if args.mode == "watchdog":
        result = run_watchdog(
            repo,
            token,
            args.shift_minutes,
            check_interval_minutes=args.check_interval_minutes,
            target_workflow=args.target_workflow,
            once=args.once,
            alert=alert,
        )
    elif args.mode == "ensure":
        result = ensure_workflow_running(
            repo,
            args.target_workflow,
            token,
            alert=alert,
        )
    else:
        result = run_chain(
            repo,
            token,
            args.shift_minutes,
            once=args.once,
            peer_workflow=args.peer_workflow or None,
            alert=alert,
        )
    print(json.dumps(result, default=str, sort_keys=True))
    return result


if __name__ == "__main__":
    main()
