"""Sum row counts and capture spans over the 48 h pilot's run manifests.

Reads only the immutable run manifests at a pinned `data`-branch commit with
`git show`; no raw rows are read or written. Counts are coverage metadata, not
outcomes. Fill rows are de-duplicated by `trade_key` within a logical run only,
so the summed fill count may include the same execution seen by two jobs.
"""

from datetime import datetime
import json
import subprocess
import sys

DATA_COMMIT = "7f926bf41ba95c566b5c196053b8b6a116b32c07"
MANIFEST_DIR = "data/run_manifests/"


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def main(commit=DATA_COMMIT):
    paths = git("ls-tree", "--name-only", commit, MANIFEST_DIR).split()
    manifests = [json.loads(git("show", f"{commit}:{p}")) for p in paths]
    captured = [m for m in manifests if m.get("capture_started_at") and m.get("capture_finished_at")]
    span = sum((datetime.fromisoformat(m["capture_finished_at"])
                - datetime.fromisoformat(m["capture_started_at"])).total_seconds() for m in captured)
    totals = {}
    for m in manifests:
        for key, value in (m.get("row_counts") or {}).items():
            totals[key] = totals.get(key, 0) + (value or 0)
    print(json.dumps({
        "data_commit": commit,
        "manifests": len(manifests),
        "manifests_with_capture_bounds": len(captured),
        "summed_capture_seconds": round(span, 6),
        "summed_fill_rows": totals.get("fills", 0),
        "row_count_totals": dict(sorted(totals.items())),
    }, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
