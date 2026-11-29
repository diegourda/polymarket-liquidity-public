"""Outcome-blind rebuild of every reported dataset count from raw sources.

Reads the pinned pilot data commit and the three private raw releases, checks
every SHA-256 (release asset digests, shard manifests, tar members, baseline
manifests and pilot raw rows), recounts coverage only, and compares each count
with the manuscript and research/claim_evidence.csv. It computes no spreads,
impact, markouts or fill quality. Standard library only; Python 3.10+.

Run through scripts/reproduce_counts.sh, or directly:
    python -m scripts.reproduce_counts --repo . --assets DIR --out DIR
"""

import argparse
import base64
import binascii
import csv
import gzip
import hashlib
import io
import json
import subprocess
import sys
import tarfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

PILOT_COMMIT = "7f926bf41ba95c566b5c196053b8b6a116b32c07"
POSTCHANGE_TAG = "public-postchange-20261123-raw"
BASELINE_TAG = "reward-baselines-202611-raw"
CAPTURE_TAG = "reward-change-captures-raw"
TAGS = (POSTCHANGE_TAG, BASELINE_TAG, CAPTURE_TAG)
PILOT_A = "public-postchange-20261123"
PILOT_B = PILOT_A + "b"


def sha256_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def csv_rows(raw):
    return csv.DictReader(io.StringIO(gzip.decompress(raw).decode("utf-8")))


def seconds(a, b):
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()


class Problems(list):
    def add(self, where, what):
        self.append({"where": where, "problem": what})


def verify_release(directory, release, problems):
    """Local asset bytes against the size and digest GitHub reports per asset."""
    local = {p.name for p in directory.iterdir() if p.is_file()}
    listed = {a["name"]: a for a in release["assets"]}
    for name in sorted(local - listed.keys()):
        problems.add(f"{directory.name}/{name}", "local file is not a release asset")
    for name in sorted(listed.keys() - local):
        problems.add(f"{directory.name}/{name}", "release asset not downloaded")
    verified = 0
    for name in sorted(listed.keys() & local):
        asset, path = listed[name], directory / name
        digest = asset.get("digest") or ""
        if path.stat().st_size != asset["size"]:
            problems.add(f"{directory.name}/{name}", "size differs from release")
        elif not digest.startswith("sha256:"):
            problems.add(f"{directory.name}/{name}", "release reports no sha256 digest")
        elif sha256_file(path) != digest.removeprefix("sha256:"):
            problems.add(f"{directory.name}/{name}", "sha256 differs from release")
        else:
            verified += 1
    return {
        "assets": len(listed),
        "bytes": sum(a["size"] for a in listed.values()),
        "digests_verified": verified,
    }


def shard_members(directory, problems, manifests=None):
    """Yield (manifest, path, raw) for each manifested tar member that verifies.

    A member listed in several shards is yielded once; a differing digest for
    the same path is a problem, never a silent choice.
    """
    seen = {}
    covered = set()
    for manifest_path in manifests or sorted(directory.glob("*.json")):
        manifest = json.loads(manifest_path.read_text())
        if "shard" not in manifest:
            continue
        covered |= {manifest_path.name, manifest["shard"]}
        shard = directory / manifest["shard"]
        where = f"{directory.name}/{shard.name}"
        if not shard.exists():
            problems.add(where, "shard missing")
            continue
        if (
            shard.stat().st_size != manifest["shard_bytes"]
            or sha256_file(shard) != manifest["shard_sha256"]
        ):
            problems.add(where, "shard size or sha256 differs from manifest")
            continue
        with tarfile.open(shard) as tar:
            members = {m.name.removeprefix("./"): m for m in tar if m.isfile()}
            listed = set()
            for entry in manifest["files"]:
                path = entry["path"]
                # Shards of the first directory store data/x as ./x.
                found = path if path in members else path.removeprefix("data/")
                member = members.get(found)
                if member is None:
                    problems.add(f"{where}:{path}", "manifested member missing")
                    continue
                listed.add(found)
                raw = tar.extractfile(member).read()
                if len(raw) != entry["bytes"] or sha256_bytes(raw) != entry["sha256"]:
                    problems.add(f"{where}:{path}", "member size or sha256 differs")
                    continue
                if path in seen:
                    if seen[path] != entry["sha256"]:
                        problems.add(f"{where}:{path}", "same path, different sha256")
                    continue
                seen[path] = entry["sha256"]
                yield manifest, path, raw
            for path in sorted(members.keys() - listed):
                problems.add(f"{where}:{path}", "tar member not in manifest")
    if manifests is not None:
        return
    for name in sorted({p.name for p in directory.iterdir()} - covered):
        if not name.endswith(".release.json"):
            problems.add(f"{directory.name}/{name}", "asset not covered by a manifest")


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True
    ).stdout


def git_blobs(repo, entries):
    """Yield (path, bytes) for (object id, path) entries via one cat-file process.

    Object ids, not commit:path names: resolving a path in a tree with tens of
    thousands of entries per directory costs a linear scan per lookup.
    """
    proc = subprocess.Popen(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    try:
        for oid, path in entries:
            proc.stdin.write(f"{oid}\n".encode())
            proc.stdin.flush()
            header = proc.stdout.readline().split()
            if len(header) != 3:
                raise ValueError(f"Missing blob {oid} for {path}")
            raw = proc.stdout.read(int(header[2]))
            proc.stdout.read(1)
            yield path, raw
    finally:
        proc.stdin.close()
        proc.wait()


def pilot(repo, problems, commit=PILOT_COMMIT):
    """Pilot counts from the pinned data commit (as scripts/pilot_*.py)."""

    def tree(prefix, suffix=""):
        listing = git(repo, "ls-tree", "-r", commit, prefix).decode().splitlines()
        entries = [line.split("\t", 1) for line in listing]
        return [
            (meta.split()[2], path) for meta, path in entries if path.endswith(suffix)
        ]

    manifests = [
        json.loads(raw) for _, raw in git_blobs(repo, tree("data/run_manifests/"))
    ]
    bound = [
        m
        for m in manifests
        if m.get("capture_started_at") and m.get("capture_finished_at")
    ]
    pilot_runs = {m["run_id"] for m in manifests}
    manifest_rows = Counter()
    for m in manifests:
        for key, value in (m.get("row_counts") or {}).items():
            manifest_rows[key] += value or 0

    fill_rows, other_rows, missing_key, keys, per_run = 0, 0, 0, set(), defaultdict(set)
    fill_parts = tree("data/fills/", ".csv.gz")
    for _, raw in git_blobs(repo, fill_parts):
        for row in csv_rows(raw):
            if row.get("run_id") not in pilot_runs:
                other_rows += 1
                continue
            fill_rows += 1
            if not row.get("trade_key"):
                missing_key += 1
                continue
            keys.add(row["trade_key"])
            per_run[row["run_id"]].add(row["trade_key"])

    # Raw row hashes: raw_http hashes the decoded body, raw_ws the payload text.
    raw_checked = Counter()
    for table, column in (("raw_http", "payload_base64"), ("raw_ws", "payload")):
        parts = tree(f"data/{table}/", ".csv.gz")
        for path, raw in git_blobs(repo, parts):
            for row in csv_rows(raw):
                payload = row.get(column)
                if not payload:
                    raw_checked[f"{table}_without_payload"] += 1
                    continue
                try:
                    body = (
                        base64.b64decode(payload, validate=True)
                        if table == "raw_http"
                        else payload.encode()
                    )
                except binascii.Error:
                    problems.add(f"{commit[:8]}:{path}", f"{table} payload not base64")
                    continue
                if sha256_bytes(body) == row["sha256"]:
                    raw_checked[f"{table}_rows_verified"] += 1
                else:
                    raw_checked[f"{table}_rows_mismatched"] += 1
                    problems.add(f"{commit[:8]}:{path}", f"{table} row sha256 differs")
        raw_checked[f"{table}_parts"] = len(parts)

    return {
        "data_commit": commit,
        "run_manifests": len(manifests),
        "capture_bound_manifests": len(bound),
        "summed_capture_seconds": round(
            sum(
                seconds(m["capture_started_at"], m["capture_finished_at"])
                for m in bound
            ),
            6,
        ),
        "manifest_fill_rows": manifest_rows["fills"],
        "fill_parts": len(fill_parts),
        "fill_rows": fill_rows,
        "fill_rows_without_trade_key": missing_key,
        "cross_run_distinct_trade_keys": len(keys),
        "sum_within_run_distinct_trade_keys": sum(len(v) for v in per_run.values()),
        "fill_rows_from_runs_without_pilot_manifest": other_rows,
        "raw_row_hashes": dict(sorted(raw_checked.items())),
    }


def postchange(directory, problems):
    fills = Counter()
    keys, pairs = defaultdict(set), defaultdict(set)
    fills_by_dir = Counter()
    run_ids = defaultdict(set)
    bounds = defaultdict(dict)
    late = Counter()
    files, shards = 0, set()
    for manifest, path, raw in shard_members(directory, problems):
        files += 1
        shards.add(manifest["shard"])
        if manifest.get("late_fetch"):
            if path.endswith("fills.csv.gz"):
                late["fill_rows"] += sum(1 for _ in csv_rows(raw))
            late["files"] += 1
            continue
        top, table = path.split("/")[:2]
        if table == "fills":
            for row in csv_rows(raw):
                pilot_id = row["pilot_id"]
                fills[pilot_id] += 1
                fills_by_dir[top] += 1
                if row["trade_key"]:
                    keys[pilot_id].add(row["trade_key"])
                    pairs[pilot_id].add((row["condition_id"], row["trade_key"]))
        elif table == "runs":
            for row in csv_rows(raw):
                run_ids[row["pilot_id"]].add(row["run_id"])
                a, b = row.get("capture_started_at"), row.get("capture_finished_at")
                if a and b:
                    bounds[row["pilot_id"]][row["run_id"]] = seconds(a, b)
    return {
        "tar_shards": len(shards),
        "unique_manifested_files": files,
        "run_ids": {p: len(v) for p, v in sorted(run_ids.items())},
        "capture_bound_runs": {p: len(v) for p, v in sorted(bounds.items())},
        "summed_capture_seconds": {
            p: round(sum(v.values()), 6) for p, v in sorted(bounds.items())
        },
        "fill_rows": dict(sorted(fills.items())),
        "fill_rows_by_directory": dict(sorted(fills_by_dir.items())),
        "fill_rows_summed": sum(fills.values()),
        "distinct_trade_keys": {p: len(v) for p, v in sorted(keys.items())},
        "trade_keys_in_both": len(keys[PILOT_A] & keys[PILOT_B]),
        "condition_trade_key_pairs_in_both": len(pairs[PILOT_A] & pairs[PILOT_B]),
        "distinct_trade_keys_union": len(keys[PILOT_A] | keys[PILOT_B]),
        "late_fetch": dict(late),
    }


def baselines(directory, problems):
    covered, polls = set(), {}
    for manifest_path in sorted(directory.glob("manifest-*.json")):
        stamp = manifest_path.stem.removeprefix("manifest-")
        manifest = json.loads(manifest_path.read_text())
        covered.add(manifest_path.name)
        poll = polls.setdefault(stamp, {"manifested_files": 0})
        for entry in manifest["files"]:
            path = directory / entry["name"]
            covered.add(entry["name"])
            if not path.exists():
                problems.add(
                    f"{directory.name}/{entry['name']}", "manifested file missing"
                )
                continue
            raw = path.read_bytes()
            if len(raw) != entry["bytes"] or sha256_bytes(raw) != entry["sha256"]:
                problems.add(
                    f"{directory.name}/{entry['name']}", "size or sha256 differs"
                )
                continue
            poll["manifested_files"] += 1
            data = json.loads(gzip.decompress(raw))
            kind = entry["name"].split("-")[0]
            if kind == "rewards":
                poll["reward_rows"] = len(data["rows"])
                poll["reward_conditions"] = len(
                    {r["condition_id"] for r in data["rows"]}
                )
            elif kind == "books":
                poll["conditions_requested"] = data["conditions_requested"]
                poll["conditions_with_tokens"] = data["conditions_with_tokens"]
                poll["conditions_without_tokens"] = len(
                    data["conditions_without_tokens"]
                )
                poll["tokens_requested"] = data["tokens_requested"]
                poll["books"] = len(data["books"])
                poll["tokens_without_book"] = len(data["tokens_without_book"])
            elif kind == "changes":
                poll["changes"] = len(data["changed"])
                poll["material_changes"] = data["material_changed"]
                poll["markets_before"] = data["markets_before"]
                poll["markets_after"] = data["markets_after"]
    unmanifested = sorted({p.name for p in directory.iterdir()} - covered)
    for name in unmanifested:
        problems.add(f"{directory.name}/{name}", "asset not covered by a manifest")
    without = [p["conditions_without_tokens"] for p in polls.values() if "books" in p]
    return {
        "polls": len(polls),
        "unmanifested_assets": unmanifested,
        "conditions_without_tokens_min": min(without, default=None),
        "conditions_without_tokens_max": max(without, default=None),
        "by_poll": polls,
    }


def captures(directory, problems):
    windows = {}
    for manifest_path in sorted(directory.glob("*.json")):
        window = windows.setdefault(manifest_path.stem, Counter())
        keys, runs, bound = set(), set(), {}
        for _, path, raw in shard_members(directory, problems, [manifest_path]):
            window["manifested_files"] += 1
            table = path.split("/")[1] if path.count("/") > 1 else "-"
            if table == "fills":
                for row in csv_rows(raw):
                    window["fill_rows"] += 1
                    if row["trade_key"]:
                        keys.add(row["trade_key"])
            elif table == "runs":
                for row in csv_rows(raw):
                    runs.add(row["run_id"])
            elif table == "run_manifests":
                m = json.loads(raw)
                if m.get("capture_started_at") and m.get("capture_finished_at"):
                    bound[m["run_id"]] = seconds(
                        m["capture_started_at"], m["capture_finished_at"]
                    )
                window["run_manifests"] += 1
        window["distinct_trade_keys"] = len(keys)
        window["run_ids"] = len(runs)
        window["capture_bound_manifests"] = len(bound)
        window["summed_capture_seconds"] = round(sum(bound.values()), 6)
    # Every asset must be a window manifest or the shard one names.
    covered = set()
    for manifest_path in directory.glob("*.json"):
        covered |= {
            manifest_path.name,
            json.loads(manifest_path.read_text()).get("shard"),
        }
    for name in sorted({p.name for p in directory.iterdir()} - covered):
        problems.add(f"{directory.name}/{name}", "asset not covered by a manifest")
    return {
        "windows": len(windows),
        "by_window": {k: dict(v) for k, v in windows.items()},
    }


def get(results, dotted):
    value = results
    for part in dotted.split("."):
        value = value[part]
    return value


# (claim, where it is stated, statement, rebuilt value path, reported value).
CLAIMS = [
    (
        "DATA-03",
        "data.tex; claim_evidence.csv",
        "pilot run manifests",
        "pilot.run_manifests",
        33,
    ),
    (
        "DATA-03",
        "data.tex; claim_evidence.csv",
        "pilot manifests with capture starts",
        "pilot.capture_bound_manifests",
        32,
    ),
    (
        "DATA-04",
        "data.tex; claim_evidence.csv",
        "pilot manifest fill rows",
        "pilot.manifest_fill_rows",
        11684,
    ),
    (
        "DATA-04",
        "data.tex; claim_evidence.csv",
        "pilot summed capture seconds",
        "pilot.summed_capture_seconds",
        54770.79,
    ),
    (
        "DATA-12",
        "data.tex; claim_evidence.csv",
        "pilot fill rows in fill parts",
        "pilot.fill_rows",
        11684,
    ),
    (
        "DATA-12",
        "data.tex; claim_evidence.csv",
        "pilot cross-run distinct trade keys",
        "pilot.cross_run_distinct_trade_keys",
        11684,
    ),
    (
        "DATA-12",
        "data.tex; claim_evidence.csv",
        "excluded pre-pilot fill rows",
        "pilot.fill_rows_from_runs_without_pilot_manifest",
        19023,
    ),
    (
        "DATA-08",
        "data.tex; claim_evidence.csv",
        "post-change capture-bound runs, first directory",
        f"postchange.capture_bound_runs.{PILOT_A}",
        47,
    ),
    (
        "DATA-08",
        "data.tex; claim_evidence.csv",
        "post-change capture-bound runs, second directory",
        f"postchange.capture_bound_runs.{PILOT_B}",
        57,
    ),
    (
        "DATA-08",
        "claim_evidence.csv",
        "post-change summed capture seconds, first directory",
        f"postchange.summed_capture_seconds.{PILOT_A}",
        83656.913613,
    ),
    (
        "DATA-08",
        "claim_evidence.csv",
        "post-change summed capture seconds, second directory",
        f"postchange.summed_capture_seconds.{PILOT_B}",
        82726.887065,
    ),
    (
        "DATA-08",
        "data.tex; claim_evidence.csv",
        "post-change fill rows, first directory",
        f"postchange.fill_rows.{PILOT_A}",
        8207,
    ),
    (
        "DATA-08",
        "data.tex; claim_evidence.csv",
        "post-change fill rows, second directory",
        f"postchange.fill_rows.{PILOT_B}",
        4547,
    ),
    (
        "DATA-08",
        "data.tex; claim_evidence.csv",
        "post-change distinct keys, first directory",
        f"postchange.distinct_trade_keys.{PILOT_A}",
        8207,
    ),
    (
        "DATA-08",
        "data.tex; claim_evidence.csv",
        "post-change distinct keys, second directory",
        f"postchange.distinct_trade_keys.{PILOT_B}",
        4547,
    ),
    (
        "DATA-08",
        "data.tex; claim_evidence.csv",
        "post-change fill rows summed",
        "postchange.fill_rows_summed",
        12754,
    ),
    (
        "DATA-13",
        "data.tex; claim_evidence.csv",
        "trade keys in both directories",
        "postchange.trade_keys_in_both",
        469,
    ),
    (
        "DATA-13",
        "claim_evidence.csv",
        "condition-trade key pairs in both",
        "postchange.condition_trade_key_pairs_in_both",
        469,
    ),
    (
        "DATA-13",
        "data.tex; claim_evidence.csv",
        "post-change distinct fills",
        "postchange.distinct_trade_keys_union",
        12285,
    ),
    (
        "DATA-11",
        "data.tex; claim_evidence.csv",
        "post-change release assets",
        f"releases.{POSTCHANGE_TAG}.assets",
        100,
    ),
    (
        "DATA-11",
        "data.tex; claim_evidence.csv",
        "post-change release bytes",
        f"releases.{POSTCHANGE_TAG}.bytes",
        1543586489,
    ),
    (
        "DATA-11",
        "data.tex; claim_evidence.csv",
        "post-change digests verified",
        f"releases.{POSTCHANGE_TAG}.digests_verified",
        100,
    ),
    (
        "WATCH-04",
        "data.tex; claim_evidence.csv; docs/ACTIONS.md",
        "rewarded markets in the first stored poll (25 Nov)",
        "baselines.by_poll.20261125T230048Z.conditions_requested",
        8562,
    ),
    (
        "WATCH-04",
        "data.tex; claim_evidence.csv; docs/ACTIONS.md",
        "markets without tokens in the first stored poll (25 Nov)",
        "baselines.by_poll.20261125T230048Z.conditions_without_tokens",
        14,
    ),
    (
        "WATCH-04",
        "data.tex; claim_evidence.csv; docs/ACTIONS.md",
        "fewest markets without tokens across stored polls",
        "baselines.conditions_without_tokens_min",
        2,
    ),
    (
        "WATCH-04",
        "data.tex; claim_evidence.csv; docs/ACTIONS.md",
        "most markets without tokens across stored polls",
        "baselines.conditions_without_tokens_max",
        88,
    ),
]

# Rounded claims ("about"): reproduced when every poll lies within the tolerance.
APPROXIMATE = [
    (
        "WATCH-01",
        "claim_evidence.csv",
        "about 8,500 rewarded markets per poll",
        "reward_rows",
        8500,
        0.10,
    ),
    (
        "WATCH-01",
        "claim_evidence.csv",
        "about 17,000 rewarded-token books per poll",
        "books",
        17000,
        0.10,
    ),
]


def audit(results):
    rows = []
    for claim, where, what, path, reported in CLAIMS:
        try:
            rebuilt = get(results, path)
        except KeyError:
            rebuilt = None
        # A reported decimal is reproduced at the precision it was reported to.
        if isinstance(reported, float) and isinstance(rebuilt, float):
            same = round(rebuilt, len(repr(reported).split(".")[1])) == reported
        else:
            same = rebuilt == reported
        rows.append(
            dict(
                claim=claim,
                where=where,
                count=what,
                reported=reported,
                rebuilt=rebuilt,
                status="reproduced" if same else "MISMATCH",
            )
        )
    polls = results["baselines"]["by_poll"]
    for claim, where, what, key, reported, tolerance in APPROXIMATE:
        values = [p[key] for p in polls.values() if key in p]
        ok = bool(values) and all(
            abs(v - reported) <= tolerance * reported for v in values
        )
        rows.append(
            dict(
                claim=claim,
                where=where,
                count=what,
                reported=reported,
                rebuilt=f"{min(values)}-{max(values)}" if values else None,
                status="reproduced" if ok else "MISMATCH",
            )
        )
    return rows


def markdown(results, rows):
    def cell(v):
        return f"{v:,}" if isinstance(v, int) else str(v)

    out = [
        "| Claim | Count | Reported | Rebuilt | Status |",
        "|---|---|---|---|---|",
    ]
    out += [
        f"| {r['claim']} | {r['count']} | {cell(r['reported'])} | {cell(r['rebuilt'])} | {r['status']} |"
        for r in rows
    ]
    out += ["", f"Integrity problems: {len(results['problems'])}"]
    out += [f"- `{p['where']}`: {p['problem']}" for p in results["problems"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    csv.field_size_limit(1 << 30)
    problems = Problems()
    results = {"releases": {}}
    for tag in TAGS:
        release = json.loads((args.assets / f"{tag}.release.json").read_text())
        results["releases"][tag] = verify_release(args.assets / tag, release, problems)
    results["pilot"] = pilot(args.repo, problems)
    results["postchange"] = postchange(args.assets / POSTCHANGE_TAG, problems)
    results["baselines"] = baselines(args.assets / BASELINE_TAG, problems)
    results["captures"] = captures(args.assets / CAPTURE_TAG, problems)
    results["problems"] = problems
    rows = audit(results)
    results["claims"] = rows
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "counts.json").write_text(
        json.dumps(results, indent=1, sort_keys=True) + "\n"
    )
    (args.out / "audit.md").write_text(markdown(results, rows))
    print(markdown(results, rows))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
