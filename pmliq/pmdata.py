"""PMData historical Polymarket downloads with SHA-256 manifests.

Exploratory acquisition only. Raw files stay outside git; manifests record
URL (never the key), HTTP status, size, SHA-256 and retrieval time.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import time

import requests

API = "https://api.pmdata.dev/v1/polymarket"
CATALOG_URL = "https://public-data.pmdata.dev/v1/polymarket/markets.parquet"
FREE_TIER_LAG_DAYS = 21
DATA_TYPES = ("l2", "trades", "onchain_fills")
OUTCOMES = ("Yes", "No")


def file_url(data_type: str, day: dt.date, slug: str, outcome: str = "Yes") -> str:
    if data_type not in DATA_TYPES:
        raise ValueError(f"unknown data_type {data_type!r}")
    if outcome not in OUTCOMES:
        raise ValueError(f"unknown outcome {outcome!r}")
    url = f"{API}/{data_type}/{day:%Y/%m/%d}/{slug}.parquet"
    if data_type == "l2" and outcome == "No":
        url += "?outcome=No"
    return url


def raw_path(
    root: pathlib.Path, data_type: str, day: dt.date, slug: str, outcome: str
) -> pathlib.Path:
    suffix = f"_{outcome}" if data_type == "l2" else ""
    return root / data_type / f"date={day:%Y-%m-%d}" / f"{slug}{suffix}.parquet"


def free_tier_ok(day: dt.date, today: dt.date) -> bool:
    """PMData free accounts only serve Polymarket days older than 21 days."""
    return (today - day).days > FREE_TIER_LAG_DAYS


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def plan_requests(sample: dict) -> list[dict]:
    """Expand a frozen sample into (data_type, day, slug, outcome) requests."""
    out = []
    for day in sample["dates"]:
        for m in sample["markets"]:
            for outcome in OUTCOMES:
                out.append(
                    {
                        "data_type": "l2",
                        "date": day,
                        "slug": m["market_slug"],
                        "outcome": outcome,
                    }
                )
            out.append(
                {
                    "data_type": "trades",
                    "date": day,
                    "slug": m["market_slug"],
                    "outcome": "Yes",
                }
            )
    return out


def prior_records(manifest_dir: pathlib.Path) -> dict[str, dict]:
    """First acquisition record per raw path across earlier manifests in the directory."""
    out: dict[str, dict] = {}
    for f in sorted(manifest_dir.glob("*.json")):
        try:
            files = json.loads(f.read_text()).get("files", [])
        except (json.JSONDecodeError, AttributeError):
            continue
        for r in files:
            if r.get("status") != "ok":
                continue
            # Earliest retrieval wins; manifest file names do not sort by time.
            prev = out.get(r["path"])
            if prev is None or r.get("retrieved_at_utc", "") < prev.get(
                "retrieved_at_utc", ""
            ):
                out[r["path"]] = r | {"manifest": f.name}
    return out


def download(
    req: dict, root: pathlib.Path, session: requests.Session, key: str
) -> dict:
    day = dt.date.fromisoformat(req["date"])
    path = raw_path(root, req["data_type"], day, req["slug"], req["outcome"])
    url = file_url(req["data_type"], day, req["slug"], req["outcome"])
    rec = dict(req, url=url, path=str(path.relative_to(root)))
    if path.exists():
        return rec | {
            "status": "cached",
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
    started = dt.datetime.now(dt.timezone.utc)
    r = session.get(url, headers={"api_key": key}, timeout=300)
    rec |= {
        "http_status": r.status_code,
        "retrieved_at_utc": started.isoformat(),
        "etag": r.headers.get("etag"),
    }
    if r.status_code == 200:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(r.content)
        tmp.rename(path)
        return rec | {
            "status": "ok",
            "bytes": len(r.content),
            "sha256": hashlib.sha256(r.content).hexdigest(),
        }
    # 404: no file (no quota); 403/429 stop the batch.
    return rec | {
        "status": "missing" if r.status_code == 404 else "error",
        "body": r.text[:300],
    }


def run_downloads(
    sample_path: str,
    root: str,
    manifest_path: str,
    max_downloads: int,
    pace: float = 0.5,
) -> dict:
    sample = json.loads(pathlib.Path(sample_path).read_text())
    today = dt.datetime.now(dt.timezone.utc).date()
    for d in sample["dates"]:
        if not free_tier_ok(dt.date.fromisoformat(d), today):
            raise SystemExit(f"{d} is inside PMData's 21-day free-tier embargo")
    reqs = plan_requests(sample)
    if len(reqs) > max_downloads:
        raise SystemExit(f"plan needs {len(reqs)} downloads > cap {max_downloads}")
    key = os.environ["PMDATA_API_KEY"]
    rootp = pathlib.Path(root)
    s = requests.Session()
    s.headers["User-Agent"] = "pmliq-research/0.1"
    mpath = pathlib.Path(manifest_path)
    if mpath.exists():
        # Never overwrite an acquisition record; write a timestamped sibling.
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        mpath = mpath.with_name(f"{mpath.stem}-{stamp}{mpath.suffix}")
    prior = prior_records(mpath.parent) if mpath.parent.exists() else {}
    records = []
    for req in reqs:
        rec = download(req, rootp, s, key)
        if rec["status"] == "cached":
            first = prior.get(rec["path"])
            if first is not None:
                rec["first_acquisition"] = {
                    k: first.get(k)
                    for k in (
                        "http_status",
                        "retrieved_at_utc",
                        "etag",
                        "sha256",
                        "manifest",
                    )
                }
                rec["sha256_matches_first"] = first.get("sha256") == rec["sha256"]
        records.append(rec)
        if rec["status"] == "error":
            break
        if rec["status"] != "cached":
            time.sleep(pace)
    manifest = {
        "dataset": "pmdata-polymarket-exploratory",
        "mode": "exploratory",
        "sample": sample_path,
        "sample_sha256": sha256_file(pathlib.Path(sample_path)),
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "quota_units_used": sum(1 for r in records if r["status"] == "ok"),
        "counts": {
            k: sum(1 for r in records if r["status"] == k)
            for k in ("ok", "cached", "missing", "error")
        },
        "planned": len(reqs),
        "complete": len(records) == len(reqs)
        and all(r["status"] != "error" for r in records),
        "files": records,
    }
    mpath.write_text(json.dumps(manifest, indent=1) + "\n")
    manifest["manifest_path"] = str(mpath)
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("sample")
    ap.add_argument("--root", required=True, help="raw output dir (outside git)")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--max-downloads", type=int, default=150)
    a = ap.parse_args(argv)
    m = run_downloads(a.sample, a.root, a.manifest, a.max_downloads)
    print(
        json.dumps(
            m["counts"] | {"planned": m["planned"], "manifest": m["manifest_path"]}
        )
    )
    if not m["complete"]:
        raise SystemExit("download batch incomplete: see the manifest's error record")


if __name__ == "__main__":
    main()
