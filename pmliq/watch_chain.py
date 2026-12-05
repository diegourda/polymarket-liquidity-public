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

from pmliq.watch_schedule import latest_slot, next_slot

API = "https://api.github.com"
WATCH_WORKFLOW = "reward-watch.yml"
CHAIN_WORKFLOW = "reward-watch-chain.yml"


def utcnow():
    return datetime.now(timezone.utc)


def post_json(owner_repo, path, token, payload):
    request = urllib.request.Request(
        f"{API}/repos/{owner_repo}/{path}",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "polymarket-reward-watch-chain",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:500].decode(errors="replace")
        raise RuntimeError(f"GitHub API {exc.code}: {detail}") from exc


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


def send_wake(data_repo, token, title, body):
    post_json(
        data_repo,
        "dispatches",
        token,
        {
            "event_type": "devin-wake",
            "client_payload": {
                "title": title,
                "body": body,
                "source": "reward-watch-chain",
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


def run_chain(
    repo,
    token,
    shift_minutes,
    once=False,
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

    def successor():
        return dispatch(repo, CHAIN_WORKFLOW, token)

    def notify(title, body):
        if alert is not None:
            alert(title, body)

    startup_error = None
    try:
        run_id = attempt("watcher dispatch", watcher, sleep=sleep)
        dispatches.append(("watcher", run_id))
    except Exception as exc:
        startup_error = exc
        notify("Reward watcher chain cannot dispatch", str(exc))

    last_slot_dispatched = None if startup_error else latest_slot(now())
    failed_slots = set()
    while True:
        if once:
            if startup_error:
                raise RuntimeError(f"startup watcher dispatch failed: {startup_error}")
            return dict(dispatches=dispatches, once=True)
        remaining = deadline - monotonic()
        if remaining <= 0:
            handoff_error = None
            for _ in range(15):
                try:
                    run_id = dispatch(repo, CHAIN_WORKFLOW, token)
                    if run_id:
                        return dict(dispatches=dispatches, successor=run_id)
                    handoff_error = "dispatch response carried no run id"
                except Exception as exc:  # keep retrying inside the job-time margin
                    handoff_error = str(exc)
                sleep(60)
            notify("Reward watcher chain handoff failed", str(handoff_error))
            raise RuntimeError(f"chain handoff failed: {handoff_error}")

        current = now()
        slot = latest_slot(current)
        if slot != last_slot_dispatched:
            try:
                run_id = attempt("watcher dispatch", watcher, sleep=sleep)
                dispatches.append(("watcher", run_id))
                last_slot_dispatched = slot
                failed_slots.discard(slot)
                sleep(20)
            except Exception as exc:
                if slot not in failed_slots:
                    notify("Reward watcher chain cannot dispatch", str(exc))
                    failed_slots.add(slot)
                sleep(60)
            continue
        wait = (next_slot(current) - current).total_seconds()
        sleep(min(max(wait - 0.5, 1), max(remaining, 1)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shift-minutes", type=int, default=320)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    repo = os.environ.get("GITHUB_REPOSITORY", "diegourda/polymarket-liquidity-public")
    token = os.environ["GH_TOKEN"]
    data_repo = os.environ.get("DATA_REPO", "diegourda/polymarket-liquidity")
    data_token = os.environ.get("DATA_REPO_TOKEN", "")

    def alert(title, body):
        if data_token:
            try:
                send_wake(data_repo, data_token, title, body)
            except Exception as exc:
                print(json.dumps({"wake_alert_error": str(exc)}))
        print(json.dumps({"wake_alert": title, "body": body}))

    result = run_chain(
        repo,
        token,
        args.shift_minutes,
        once=args.once,
        alert=alert,
    )
    print(json.dumps(result, default=str, sort_keys=True))
    return result


if __name__ == "__main__":
    main()
