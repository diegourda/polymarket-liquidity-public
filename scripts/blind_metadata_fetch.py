"""Fetch private collection METADATA for outcome-blind accounting.

Every request is a GET. From the private data repository this script reads:

* release asset lists (names, sizes, digests);
* watcher reward tables, change logs and poll manifests, never ``books-*``;
* capture shard manifests;
* from each capture tar, by HTTP range requests, the 512-byte member headers
  and the data of at most three members:
    - the frozen roster, projected in memory to a field whitelist;
    - the derived window config, projected to a field whitelist;
    - with ``--gamma``, the Gamma archive, reduced in memory to the registered
      metadata-eligibility result per condition id.

It also reads ``capture.yml`` run and step metadata of both repositories and
the row counts of public ``reward-change`` issues.

No book, quote, trade, fill, raw frame, run manifest or STOP.json byte is
requested. Gamma market objects hold quote and spread fields. None of their
values is kept, printed or written: a roster keeps their key names only, and
an archive keeps one eligibility code per market. The cache must lie outside
every git work tree.

    python scripts/blind_metadata_fetch.py --cache DIR [--gamma]
"""

import argparse
import base64
import gzip
import hashlib
import http.client
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pmliq.event_roster import binary_meta  # noqa: E402

API = "https://api.github.com"
PRIVATE = "diegourda/polymarket-liquidity"
PUBLIC = "diegourda/polymarket-liquidity-public"
USER_AGENT = "pmliq-blind-metadata-fetch"
BASELINE_PREFIX = "reward-baselines-"
CAPTURE_PREFIX = "reward-change-captures"
BASELINE_KINDS = ("rewards-", "changes-", "manifest-")
BLOCK = 512
CHUNK = 8 << 20

ROSTER_TOP = (
    "pilot_id",
    "built_at",
    "rule_version",
    "change_previous_fetched_at",
    "change_fetched_at",
    "event_counts",
    "stratum_counts",
    "sha256",
    "snapshot_count",
    "treated_limit",
    "comparator_limit",
)
ROSTER_RECORD = ("condition_id", "event_role", "event_family", "stratum", "category")
ROSTER_EVENT = (
    "direction",
    "rate_before",
    "rate_after",
    "rate_change",
    "abs_rate_change",
)
ROSTER_TERMS = (
    "rate_per_day",
    "rewards_max_spread",
    "rewards_min_size",
    "total_daily_rate",
)
CONFIG_KEYS = ("pilot_id", "start_utc", "end_utc", "window_trigger", "window_semantics")
GAMMA_FIELDS = ("active", "closed", "outcomes", "feesEnabled", "volume24hr")


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def baseline_wanted(name):
    """True for the per-poll files this script may download. Never ``books-*``."""
    return name.startswith(BASELINE_KINDS)


def project_roster(roster):
    """Whitelisted roster fields. A Gamma market object contributes key names only."""
    out = {key: roster.get(key) for key in ROSTER_TOP}
    out["excluded_reasons"] = dict(
        Counter(str(row.get("reason")) for row in roster.get("excluded") or [])
    )
    selected, record_keys, gamma_keys = [], set(), set()
    for record in roster.get("selected") or []:
        record_keys.update(record)
        if isinstance(record.get("gamma"), dict):
            gamma_keys.update(record["gamma"])
        slim = {key: record.get(key) for key in ROSTER_RECORD}
        if isinstance(record.get("event"), dict):
            slim["event"] = {key: record["event"].get(key) for key in ROSTER_EVENT}
        if isinstance(record.get("reward_terms"), dict):
            slim["reward_terms"] = {
                key: record["reward_terms"].get(key) for key in ROSTER_TERMS
            }
        selected.append(slim)
    out["selected"] = selected
    out["record_key_names"] = sorted(record_keys)
    out["gamma_key_names"] = sorted(gamma_keys)
    return out


def project_config(config):
    return {key: config.get(key) for key in CONFIG_KEYS}


def eligibility_code(market):
    """Registered metadata eligibility of one Gamma market, from five fields.

    Returns ``fee`` or ``no-fee`` for an eligible market, else the reason given
    by ``pmliq.event_roster.binary_meta``. ``clobTokenIds`` is not read, so the
    two-token check always passes here.
    """
    slim = {key: market.get(key) for key in GAMMA_FIELDS}
    slim["conditionId"] = market.get("conditionId")
    slim["clobTokenIds"] = ["0", "1"]
    meta, reason = binary_meta(slim)
    return reason if meta is None else meta["stratum"]


def project_gamma(raw):
    """Reduce one Gamma archive to one eligibility code per condition id."""
    archive = json.loads(gzip.decompress(raw))
    codes, received = {}, []
    for response in archive.get("responses") or []:
        if not str(response.get("endpoint", "")).endswith("/markets"):
            continue
        received.append(str(response.get("received_at")))
        for market in json.loads(base64.b64decode(response["body_base64"])):
            condition = market.get("conditionId")
            if condition:
                codes[condition] = eligibility_code(market)
    return dict(
        format=archive.get("format"),
        acquisition_status=archive.get("acquisition_status"),
        received_first=min(received) if received else None,
        received_last=max(received) if received else None,
        markets=len(codes),
        codes=codes,
    )


PROJECTORS = dict(
    roster=lambda raw: project_roster(json.loads(raw)),
    config=lambda raw: project_config(json.loads(raw)),
    gamma=project_gamma,
)


def member_name(header):
    name = header[0:100].split(b"\0", 1)[0]
    if header[257:263] == b"ustar\0":
        prefix = header[345:500].split(b"\0", 1)[0]
        if prefix:
            name = prefix + b"/" + name
    return name.decode("utf-8", "replace")


def member_size(header):
    field = header[124:136]
    if field[0] & 0x80:
        return int.from_bytes(field[1:], "big")
    text = field.replace(b"\0", b" ").strip()
    return int(text, 8) if text else 0


def walk_tar(read, total_size, wanted):
    """Data of the regular members named in ``wanted``, and the members walked.

    ``read(start, length)`` returns exactly ``length`` bytes. Only member
    headers and the data of wanted members are requested, so the bytes of
    every other member stay on the server.
    """
    found, members, offset = {}, 0, 0
    while offset + BLOCK <= total_size and len(found) < len(wanted):
        header = read(offset, BLOCK)
        if header == b"\0" * BLOCK:
            break
        if header[257:262] != b"ustar":
            raise ValueError(f"tar header misaligned at offset {offset}")
        size = member_size(header)
        members += 1
        name = member_name(header)
        if header[156:157] in (b"0", b"\0") and name in wanted:
            found[name] = read(offset + BLOCK, size) if size else b""
        offset += BLOCK + -(-size // BLOCK) * BLOCK
    return found, members


def verified_members(read, total_size, entries):
    """Walk one tar and return {kind: bytes}, each checked against its manifest entry.

    ``entries`` maps a kind to the shard manifest row ``{path, bytes, sha256}``.
    """
    wanted = {row["path"]: kind for kind, row in entries.items()}
    found, members = walk_tar(read, total_size, set(wanted))
    out = {}
    for path, kind in wanted.items():
        if path not in found:
            raise ValueError(f"{kind} member not found in tar: {path}")
        raw, row = found[path], entries[kind]
        if len(raw) != row["bytes"] or sha256(raw) != row["sha256"]:
            raise ValueError(f"{kind} member differs from the shard manifest: {path}")
        out[kind] = raw
    return out, members


def credential():
    for name in ("DATA_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            return os.environ[name]
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    result = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True,
        text=True,
        env=env,
        timeout=90,
    )
    for line in result.stdout.splitlines():
        if line.startswith("password="):
            return line[len("password=") :]
    raise RuntimeError(
        "No GitHub credential: set DATA_REPO_TOKEN or a git credential helper"
    )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class GitHub:
    """GET-only client. The credential goes to api.github.com and nowhere else."""

    def __init__(self, secret):
        self._secret = secret
        self.calls = 0

    def _request(self, path, accept):
        self.calls += 1
        return urllib.request.Request(
            API + path,
            headers={
                "Authorization": "Bearer " + self._secret,
                "Accept": accept,
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": USER_AGENT,
            },
        )

    def json(self, path):
        request = self._request(path, "application/vnd.github+json")
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"GitHub API {path.split('?')[0]} -> HTTP {exc.code}"
            ) from None

    def paged(self, path, key=None, per_page=100, max_pages=50):
        rows = []
        for page in range(1, max_pages + 1):
            joiner = "&" if "?" in path else "?"
            body = self.json(f"{path}{joiner}per_page={per_page}&page={page}")
            items = body[key] if key else body
            rows.extend(items)
            if len(items) < per_page:
                break
        return rows

    def asset_url(self, repo, asset_id):
        """Short-lived signed storage URL of one release asset."""
        path = f"/repos/{repo}/releases/assets/{asset_id}"
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            opener.open(self._request(path, "application/octet-stream"), timeout=120)
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308):
                return exc.headers["Location"]
            raise RuntimeError(f"asset {asset_id} -> HTTP {exc.code}") from None
        raise RuntimeError(f"asset {asset_id} did not redirect")

    def asset_bytes(self, repo, asset_id):
        request = urllib.request.Request(
            self.asset_url(repo, asset_id), headers={"User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(request, timeout=300) as response:
            return response.read()


class RangeReader:
    """Byte ranges of one release asset. Records every range it asks for."""

    def __init__(self, url_factory):
        self._url_factory = url_factory
        self.ranges = []
        self._connect()

    def _connect(self):
        self._url = urllib.parse.urlsplit(self._url_factory())
        self._connection = http.client.HTTPSConnection(self._url.netloc, timeout=120)

    def _get(self, start, length):
        target = self._url.path + "?" + self._url.query
        headers = {
            "Range": f"bytes={start}-{start + length - 1}",
            "User-Agent": USER_AGENT,
        }
        for _ in range(5):
            try:
                self._connection.request("GET", target, headers=headers)
                response = self._connection.getresponse()
                body = response.read()
                if response.status == 206 and len(body) == length:
                    return body
                if response.status == 200:
                    raise RuntimeError(
                        "server ignored the Range header; full download refused"
                    )
            except (http.client.HTTPException, OSError):
                pass
            self._connect()
            target = self._url.path + "?" + self._url.query
        raise RuntimeError(f"range request failed at offset {start}")

    def read(self, start, length):
        self.ranges.append((start, length))
        parts = [
            self._get(at, min(CHUNK, start + length - at))
            for at in range(start, start + length, CHUNK)
        ]
        return b"".join(parts)


def release_index(gh):
    """Asset names, sizes, ids and digests of the baseline and capture releases."""
    index = {}
    for release in gh.paged(f"/repos/{PRIVATE}/releases"):
        tag = release["tag_name"]
        if not tag.startswith((BASELINE_PREFIX, CAPTURE_PREFIX)):
            continue
        assets = gh.paged(f"/repos/{PRIVATE}/releases/{release['id']}/assets")
        index[tag] = [
            dict(name=a["name"], size=a["size"], id=a["id"], digest=a.get("digest"))
            for a in assets
        ]
    return index


def fetch_baselines(gh, index, cache, workers=6):
    target = cache / "baselines"
    target.mkdir(parents=True, exist_ok=True)
    jobs = [
        asset
        for tag, assets in index.items()
        if tag.startswith(BASELINE_PREFIX)
        for asset in assets
        if baseline_wanted(asset["name"])
    ]

    def one(asset):
        path = target / asset["name"]
        if not path.exists() or path.stat().st_size != asset["size"]:
            path.write_bytes(gh.asset_bytes(PRIVATE, asset["id"]))

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, jobs))
    return verify_baselines(target)


def verify_baselines(directory):
    """Check every reward table and change log against its poll manifest."""
    problems, verified, listed = [], 0, set()
    manifests = sorted(directory.glob("manifest-*.json"))
    for manifest in manifests:
        for row in json.loads(manifest.read_text())["files"]:
            if not baseline_wanted(row["name"]):
                continue
            listed.add(row["name"])
            path = directory / row["name"]
            if not path.exists():
                problems.append(
                    f"{row['name']}: listed in {manifest.name}, not fetched"
                )
            elif (
                path.stat().st_size != row["bytes"]
                or sha256(path.read_bytes()) != row["sha256"]
            ):
                problems.append(f"{row['name']}: differs from {manifest.name}")
            else:
                verified += 1
    for path in sorted(directory.glob("*.json.gz")):
        if path.name not in listed:
            problems.append(f"{path.name}: in no poll manifest")
    return dict(
        polls=len(list(directory.glob("rewards-*.json.gz"))),
        change_logs=len(list(directory.glob("changes-*.json.gz"))),
        manifests=len(manifests),
        files_verified=verified,
        problems=problems,
    )


def shard_index(gh, index):
    """Slim shard manifests of every capture release: names, sizes and hashes."""
    shards = {}
    for tag, assets in index.items():
        if not tag.startswith(CAPTURE_PREFIX):
            continue
        by_name = {asset["name"]: asset for asset in assets}
        for name, asset in sorted(by_name.items()):
            if not name.endswith(".json"):
                continue
            pilot = name[: -len(".json")]
            tar = by_name.get(pilot + ".tar")
            manifest = json.loads(gh.asset_bytes(PRIVATE, asset["id"]))
            files = {row["path"]: row for row in manifest.get("files") or []}
            shards[pilot] = dict(
                release_tag=tag,
                created_at=manifest.get("created_at"),
                actions_run=manifest.get("actions_run"),
                tar_asset_id=tar["id"] if tar else None,
                tar_size=tar["size"] if tar else None,
                digest_ok=bool(tar)
                and tar.get("digest") == f"sha256:{manifest.get('shard_sha256')}",
                n_files=len(files),
                directories=dict(
                    Counter(path.split("/")[1] for path in files if "/" in path)
                ),
                stop_json=any(path.endswith("STOP.json") for path in files),
                roster=files.get(f"data/roster/{pilot}.json"),
                config=files.get(f"data/configs/{pilot}.json"),
                gamma=files.get(f"data/roster/{pilot}.gamma.json.gz"),
            )
    return shards


def read_shard(gh, shard, kinds):
    """Projected roster, config and (if asked) Gamma codes of one shard."""
    entries = {kind: shard[kind] for kind in kinds if shard.get(kind)}
    reader = RangeReader(lambda: gh.asset_url(PRIVATE, shard["tar_asset_id"]))
    raw, members = verified_members(reader.read, shard["tar_size"], entries)
    out = {kind: PROJECTORS[kind](data) for kind, data in raw.items()}
    out["members_walked"] = members
    out["range_requests"] = len(reader.ranges)
    out["bytes_requested"] = sum(length for _, length in reader.ranges)
    return out


def capture_runs(gh):
    out = {}
    for label, repo in (("private", PRIVATE), ("public", PUBLIC)):
        rows = []
        runs = gh.paged(
            f"/repos/{repo}/actions/workflows/capture.yml/runs", key="workflow_runs"
        )
        for run in runs:
            jobs = gh.paged(f"/repos/{repo}/actions/runs/{run['id']}/jobs", key="jobs")
            rows.append(
                dict(
                    id=run["id"],
                    created_at=run["created_at"],
                    event=run["event"],
                    conclusion=run["conclusion"],
                    run_attempt=run["run_attempt"],
                    steps=[
                        dict(
                            name=step["name"],
                            conclusion=step["conclusion"],
                            started_at=step.get("started_at"),
                            completed_at=step.get("completed_at"),
                        )
                        for job in jobs
                        for step in job.get("steps") or []
                    ],
                )
            )
        out[label] = sorted(rows, key=lambda row: row["created_at"])
    return out


def reward_change_issues(gh):
    """Public issues labelled reward-change: dates and table-row counts, no bodies."""
    issues = gh.paged(f"/repos/{PUBLIC}/issues?labels=reward-change&state=all")
    return [
        dict(
            number=issue["number"],
            state=issue["state"],
            created_at=issue["created_at"],
            table_rows=sum(
                line.startswith("| `0x")
                for line in (issue.get("body") or "").splitlines()
            ),
        )
        for issue in issues
        if "pull_request" not in issue
    ]


def inside_git_work_tree(path):
    probe = path
    while not probe.exists():
        probe = probe.parent
    result = subprocess.run(
        ["git", "-C", str(probe), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def write_json(path, payload):
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, indent=1, sort_keys=True) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument(
        "--gamma", action="store_true", help="also reduce Gamma archives"
    )
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args(argv)
    cache = args.cache.resolve()
    if inside_git_work_tree(cache):
        raise SystemExit("The cache must lie outside every git work tree")
    cache.mkdir(parents=True, exist_ok=True)
    gh = GitHub(credential())
    started = datetime.now(timezone.utc)

    index = release_index(gh)
    write_json(cache / "release_index.json", index)
    baselines = fetch_baselines(gh, index, cache)
    shards = shard_index(gh, index)
    write_json(cache / "shards.json", shards)

    kinds = ("roster", "config") + (("gamma",) if args.gamma else ())
    readable = {
        pilot: shard for pilot, shard in shards.items() if shard["tar_asset_id"]
    }
    with ThreadPoolExecutor(args.workers) as pool:
        results = dict(
            zip(
                readable,
                pool.map(lambda shard: read_shard(gh, shard, kinds), readable.values()),
            )
        )
    write_json(
        cache / "rosters.json",
        {
            pilot: {key: value for key, value in result.items() if key != "gamma"}
            for pilot, result in results.items()
        },
    )
    if args.gamma:
        write_json(
            cache / "gamma_eligibility.json",
            {
                pilot: result["gamma"]
                for pilot, result in results.items()
                if "gamma" in result
            },
        )
    write_json(cache / "capture_runs.json", capture_runs(gh))
    write_json(cache / "reward_change_issues.json", reward_change_issues(gh))

    report = dict(
        started_utc=started.isoformat(timespec="seconds"),
        finished_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        releases=sorted(index),
        baselines=baselines,
        shards=len(shards),
        tar_digests_equal_manifest=sum(shard["digest_ok"] for shard in shards.values()),
        rosters_verified=sum("roster" in result for result in results.values()),
        configs_verified=sum("config" in result for result in results.values()),
        gamma_archives_reduced=sum("gamma" in result for result in results.values()),
        range_requests=sum(result["range_requests"] for result in results.values()),
        bytes_requested_from_tars=sum(
            result["bytes_requested"] for result in results.values()
        ),
        tar_bytes_total=sum(shard["tar_size"] for shard in readable.values()),
        api_calls=gh.calls,
        never_requested="books-* assets; every tar member other than roster, config"
        + (" and Gamma archive" if args.gamma else ""),
    )
    write_json(cache / "fetch_report.json", report)
    print(json.dumps(report, indent=1, sort_keys=True))
    if baselines["problems"]:
        raise SystemExit("Baseline verification failed; see fetch_report.json")
    return report


if __name__ == "__main__":
    main()
