"""Append owner-attested trigger annotations after both pilot jobs are committed."""

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .pilot_trigger import trigger_provenance


JOB1 = "136fc794fc97417aa073de0069248aa2"


def annotate(root, job2_run_id=None):
    root = Path(root)
    manifests = {}
    for path in (root / "run_manifests").glob("*.json"):
        record = json.loads(path.read_text())
        if record.get("pilot_id") == "public-20261121":
            manifests[record["run_id"]] = record
    if JOB1 not in manifests:
        raise ValueError("Job 1 immutable manifest must be present")
    candidates = set(manifests) - {JOB1}
    if job2_run_id is None:
        if len(candidates) != 1:
            raise ValueError(
                "Require exactly two pilot manifests or explicit --job2-run-id"
            )
        job2_run_id = candidates.pop()
    if job2_run_id not in manifests or job2_run_id == JOB1:
        raise ValueError("Job 2 immutable manifest must be present and distinct")
    planned = []
    for run_id, actions_id in ((JOB1, "44902364977"), (job2_run_id, "44908766904")):
        if not re.fullmatch("[0-9a-f]{32}", run_id):
            raise ValueError("Invalid immutable run identifier")
        observed = manifests[run_id].get("trigger_run_id")
        if observed and observed != actions_id:
            raise ValueError("Manifest Actions run ID conflicts with attestation")
        record = dict(
            annotation_version=1,
            annotation_type="trigger_provenance",
            immutable_manifest_modified=False,
            run_id=run_id,
            actions_run_id=actions_id,
            source="owner_attestation",
            **trigger_provenance(
                dict(
                    GITHUB_ACTIONS="true",
                    GITHUB_EVENT_NAME="workflow_dispatch",
                    GITHUB_RUN_ID=actions_id,
                )
            ),
        )
        path = root / "run_annotations" / f"{run_id}.trigger.json"
        if path.exists():
            existing = json.loads(path.read_text())
            if any(existing.get(k) != v for k, v in record.items()):
                raise ValueError("Conflicting annotation exists; refusing overwrite")
        else:
            planned.append((path, record))
    for path, record in planned:
        path.parent.mkdir(parents=True, exist_ok=True)
        record["annotated_at_utc"] = datetime.now(timezone.utc).isoformat()
        with path.open("x") as handle:
            json.dump(record, handle, indent=2, sort_keys=True)
    return [str(path) for path, _ in planned]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--job2-run-id")
    args = parser.parse_args()
    print(json.dumps(dict(created=annotate(args.data_dir, args.job2_run_id))))


if __name__ == "__main__":
    main()
