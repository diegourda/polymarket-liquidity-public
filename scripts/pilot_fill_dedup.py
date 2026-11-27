"""Count cross-job distinct `trade_key` values in the 48 h pilot's fill parts.

Reads only the `trade_key` and `run_id` columns of the immutable fill parts at a
pinned `data`-branch commit with `git cat-file`; no prices, sizes or outcomes are
read, and nothing is written. Fill parts from runs without a pilot run manifest
(the earlier pre-pilot collection) are counted separately and excluded. The raw row total is checked against the summed
run-manifest fill counts (scripts/pilot_manifest_counts.py).
"""

import csv
import gzip
import io
import json
import subprocess
import sys

DATA_COMMIT = "7f926bf41ba95c566b5c196053b8b6a116b32c07"
FILLS_DIR = "data/fills/"
MANIFEST_DIR = "data/run_manifests/"


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def main(commit=DATA_COMMIT):
    manifests = [json.loads(git("show", f"{commit}:{p}"))
                 for p in git("ls-tree", "--name-only", commit, MANIFEST_DIR).decode().split()]
    pilot_runs = {m["run_id"] for m in manifests}
    paths = [p for p in git("ls-tree", "-r", "--name-only", commit, FILLS_DIR).decode().split()
             if p.endswith(".csv.gz")]
    rows, keys, runs, missing_key, other_rows = 0, set(), {}, 0, 0
    for path in paths:
        text = gzip.decompress(git("cat-file", "blob", f"{commit}:{path}")).decode("utf-8")
        for row in csv.DictReader(io.StringIO(text)):
            if row.get("run_id") not in pilot_runs:
                other_rows += 1
                continue
            rows += 1
            key = row.get("trade_key") or None
            if key is None:
                missing_key += 1
                continue
            keys.add(key)
            runs.setdefault(row.get("run_id"), set()).add(key)
    within_run_distinct = sum(len(v) for v in runs.values())
    print(json.dumps({
        "data_commit": commit,
        "fill_parts": len(paths),
        "pilot_manifests": len(manifests),
        "rows_from_runs_without_a_pilot_manifest": other_rows,
        "fill_rows": rows,
        "rows_without_trade_key": missing_key,
        "runs_with_fills": len(runs),
        "sum_within_run_distinct_trade_keys": within_run_distinct,
        "cross_run_distinct_trade_keys": len(keys),
    }, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
