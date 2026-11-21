import base64
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from pmliq.annotate_backfill import annotate, detect
from pmliq.pilot_io import Store, utc_seconds


def fixtures(root):
    cases = json.loads(
        (Path(__file__).parent / "fixtures/pilot_backfill_cases.json").read_text()
    )
    store = Store(root, "fixture")
    folder = root / "run_manifests"
    folder.mkdir()
    conditions = {r["condition_id"] for r in cases}
    run_ids = {3: "a" * 32, **{r["job"]: r["run_id"] for r in cases}}
    ends = {r["job"] - 1: r["previous_capture_end"] for r in cases}
    ends[8] = "2026-11-21T20:59:15.885630+00:00"
    for job in range(3, 9):
        run = run_ids[job]
        end = datetime.fromisoformat(ends[job])
        start = (end - timedelta(minutes=29)).isoformat()
        manifest = dict(
            run_id=run,
            pilot_id="fixture",
            started_at=start,
            capture_finished_at=ends[job],
        )
        (folder / f"{run}.json").write_text(json.dumps(manifest))
        for condition in sorted(conditions):
            case = next(
                (
                    r
                    for r in cases
                    if r["job"] == job and r["condition_id"] == condition
                ),
                None,
            )
            poll = dict(
                run_id=run,
                pilot_id="fixture",
                condition_id=condition,
                collected_at=(
                    datetime.fromisoformat(start) + timedelta(seconds=1)
                ).isoformat(),
                poll_window_start=start,
                poll_window_end=start,
                pages_fetched=1,
                possibly_truncated=False,
                oldest_fill_ts=utc_seconds(case["oldest"]) if case else 1,
            )
            if case:
                body = json.dumps(
                    dict(
                        data=[
                            dict(
                                condition_id=condition, timestamp=poll["oldest_fill_ts"]
                            )
                        ],
                        pagination=dict(has_more=True, next_cursor="next"),
                    )
                ).encode()
                store.write(
                    "raw_http",
                    [
                        dict(
                            run_id=run,
                            pilot_id="fixture",
                            collected_at=start,
                            source="https://data-api.polymarket.com/v2/trades",
                            sha256=hashlib.sha256(body).hexdigest(),
                            payload_base64=base64.b64encode(body).decode(),
                        )
                    ],
                    run,
                )
            store.write("trade_polls", [poll], run)
    return cases


def test_detector_seven_fixtures_dry_run_and_idempotence(tmp_path):
    cases = fixtures(tmp_path)
    before = {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    dry = annotate(tmp_path, dry_run=True)
    assert len(dry["findings"]) == 7
    assert {(r["run_id"], r["condition_id"]) for r in dry["findings"]} == {
        (r["run_id"], r["condition_id"]) for r in cases
    }
    assert before == {
        str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()
    }
    written = annotate(tmp_path)
    assert len(written["created"]) == 7
    after = {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    repeated = annotate(tmp_path)
    assert repeated["created"] == []
    assert len(repeated["existing"]) == 7
    assert after == {str(p): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    record = json.loads(Path(written["created"][0]).read_text())
    assert record["possibly_incomplete"] is True
    assert record["poll_row_reference"].endswith(":2")
    assert record["previous_capture_end"]
    assert record["oldest_fetched_ts"]


def test_empty_and_conflicting_annotation(tmp_path):
    assert detect(tmp_path) == []
    assert annotate(tmp_path)["created"] == []
    fixtures(tmp_path)
    first = annotate(tmp_path)["created"][0]
    Path(first).write_text("{}")
    with pytest.raises(ValueError, match="Conflicting"):
        annotate(tmp_path)
    assert Path(first).read_text() == "{}"


def test_no_annotation_without_raw_more_pages_evidence(tmp_path):
    fixtures(tmp_path)
    for path in tmp_path.glob("raw_http/date=*/*.gz"):
        path.unlink()
    assert detect(tmp_path) == []
