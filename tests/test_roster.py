import json
import gzip
import hashlib
import base64
from pathlib import Path

import pytest
import requests

from pmliq.collect import Client, market_category
from pmliq.roster import (
    acquire_snapshot,
    decode_snapshot,
    digest,
    roster,
    select_roster,
)


@pytest.fixture
def markets():
    return [
        dict(
            conditionId=f"{i:03d}",
            active=True,
            closed=False,
            feesEnabled=i >= 35,
            category="A" if i % 2 else "B",
            volume24hr=10000 - i,
            outcomes='["No", "Yes"]',
            clobTokenIds=json.dumps([f"no-{i}", f"yes-{i}"]),
        )
        for i in range(75)
    ]


def test_selection(markets):
    selected, excluded = select_roster(markets)
    assert not excluded
    zeros = [m for m in selected if m["stratum"] == "no-fee"]
    fees = [m for m in selected if m["stratum"] == "fee"]
    assert len(zeros) == len(fees) == 30
    assert [m["condition_id"] for m in zeros] == [f"{i:03d}" for i in range(30)]
    assert [m["condition_id"] for m in fees[:4]] == ["035", "036", "037", "038"]
    assert selected[0]["token_id"] == "yes-0"
    assert select_roster(list(reversed(markets)))[0] == selected


def test_ineligible_and_empty(markets):
    assert select_roster([]) == ([], [])
    bad = [
        dict(markets[0], volume24hr=4999),
        dict(markets[1], closed=True),
        dict(markets[2], feesEnabled=None),
        dict(markets[3], outcomes='["Up", "Down"]'),
    ]
    selected, excluded = select_roster(bad)
    assert selected == [] and len(excluded) == 4


def test_one_snapshot_frozen(tmp_path, markets):
    class Fixture:
        calls = 0

        def get(self, url, **params):
            self.calls += 1
            assert (
                url.endswith("/markets")
                and params["offset"] == 0
                and params["limit"] == 100
            )
            self.last_response_bytes = json.dumps(markets, indent=2).encode()
            return markets

    client = Fixture()
    manifest = roster(tmp_path, "fixture", client=client)
    assert manifest["sha256"] == digest(manifest["selected"])
    assert manifest["created_at_utc"]
    assert len(manifest["git_commit"]) == 40
    assert manifest["config_hash"] == digest(manifest["config"])
    assert len(manifest["dependency_lock_hash"]) == 64
    snapshot_path = tmp_path / manifest["raw_snapshot_path"]
    raw = gzip.decompress(snapshot_path.read_bytes())
    archive = json.loads(raw)
    assert (
        base64.b64decode(archive["responses"][0]["body_base64"])
        == client.last_response_bytes
    )
    assert hashlib.sha256(raw).hexdigest() == manifest["raw_snapshot_sha256"]
    assert decode_snapshot(raw) == [dict(m, events=[]) for m in markets]
    assert client.calls == 1
    with pytest.raises(FileExistsError):
        roster(tmp_path, "fixture", client=client)
    assert client.calls == 1


def test_pagination_exact_limit_and_raw_pages(markets):
    pages = [
        markets + [dict(markets[0], conditionId=f"extra-{i}") for i in range(25)],
        [dict(m, conditionId=f"next-{i}") for i, m in enumerate(markets[:50])],
    ]

    class Fixture:
        calls = []

        def get(self, url, **params):
            self.calls.append(params)
            payload = pages[len(self.calls) - 1]
            self.last_response_bytes = json.dumps(payload, indent=2).encode()
            return payload

    client = Fixture()
    result, raw, exhausted, records = acquire_snapshot(client, 150)
    assert len(result) == 150 and not exhausted
    assert [(p["offset"], p["limit"]) for p in client.calls] == [(0, 100), (100, 50)]
    assert len(records) == 2
    assert decode_snapshot(raw) == result
    for record, page in zip(records, pages):
        body = base64.b64decode(record["body_base64"])
        assert body == json.dumps(page, indent=2).encode()
        assert record["sha256"] == hashlib.sha256(body).hexdigest()
    archive = json.loads(raw)
    archive["responses"][0]["sha256"] = "bad"
    with pytest.raises(ValueError, match="checksum"):
        decode_snapshot(json.dumps(archive).encode())


def test_category_enrichment_real_response_shape(markets):
    fixture = json.loads(
        (Path(__file__).parent / "fixtures/gamma_event_tags.json").read_text()
    )
    market = dict(markets[0], category=None, events=fixture["market"]["events"])

    class Fixture:
        calls = []

        def get(self, url, **params):
            self.calls.append((url, params))
            payload = (
                [market, dict(market, conditionId="second")]
                if url.endswith("/markets")
                else [fixture["event"]]
            )
            self.last_response_bytes = json.dumps(payload).encode()
            return payload

    client = Fixture()
    assert market_category(market) is None
    enriched, raw, exhausted, records = acquire_snapshot(client, 500)
    assert exhausted and len(records) == 2
    assert client.calls[1][1] == dict(id="770450", limit=1)
    expected = "Economic Policy; Economy; Fed; Fed Rates; Global Rates; Kevin Warsh; Macro Indicators; Recurring; Trump; fomc"
    assert all(market_category(m) == expected for m in enriched)
    assert decode_snapshot(raw) == enriched
    selected, _ = select_roster(enriched)
    assert all(
        m["category"] == expected and m["category_unknown"] is False for m in selected
    )
    assert market_category({"events": [{"id": "unknown"}]}) is None


def test_empty_pagination_and_nonadvancing_error(markets):
    class Empty:
        last_response_bytes = b"[]"

        def get(self, *args, **kwargs):
            return []

    selected, raw, exhausted, records = acquire_snapshot(Empty(), 500)
    assert selected == [] and exhausted and len(records) == 1

    class Repeated:
        def get(self, *args, **kwargs):
            payload = [dict(markets[0], conditionId=str(i)) for i in range(100)]
            self.last_response_bytes = json.dumps(payload).encode()
            return payload

    with pytest.raises(ValueError, match="did not advance"):
        acquire_snapshot(Repeated(), 500)


def test_superseded_freeze_is_preserved(tmp_path, markets):
    class Fixture:
        def get(self, url, **params):
            self.last_response_bytes = json.dumps(markets).encode()
            return markets

    first = roster(tmp_path, "fixture", client=Fixture())
    folder = tmp_path / "roster"
    manifest_bytes = (folder / "fixture.json").read_bytes()
    snapshot_bytes = (folder / "fixture.gamma.json.gz").read_bytes()
    preserved = folder / "superseded"
    preserved.mkdir()
    (folder / "fixture.json").rename(preserved / "fixture.json")
    (folder / "fixture.gamma.json.gz").rename(preserved / "fixture.gamma.json.gz")
    second = roster(
        tmp_path,
        "fixture",
        client=Fixture(),
        supersedes="roster/superseded/fixture.json",
    )
    assert second["supersedes"]["roster_sha256"] == first["sha256"]
    assert (
        second["supersedes"]["manifest_sha256"]
        == hashlib.sha256(manifest_bytes).hexdigest()
    )
    assert (preserved / "fixture.json").read_bytes() == manifest_bytes
    assert (preserved / "fixture.gamma.json.gz").read_bytes() == snapshot_bytes
    assert "pre-collection correction" in second["supersedes"]["reason"]


def test_event_failure_archives_received_pages_before_reraising(tmp_path, markets):
    market = dict(markets[0], category=None, events=[dict(id="770450")])
    body = json.dumps([market], indent=2).encode()

    class Fixture:
        last_response_bytes = body

        def get(self, url, **params):
            if url.endswith("/events"):
                raise requests.Timeout("event retries exhausted")
            return [market]

    with pytest.raises(requests.Timeout, match="retries exhausted"):
        roster(tmp_path, "failed", client=Fixture())
    assert not (tmp_path / "roster/failed.json").exists()
    folder = tmp_path / "roster/failures"
    manifest = json.loads(next(folder.glob("*.json")).read_text())
    archive = json.loads(gzip.decompress((folder / manifest["archive"]).read_bytes()))
    assert manifest["status"] == "failed" and manifest["error_type"] == "Timeout"
    assert manifest["response_count"] == 1
    assert manifest["request_that_failed"]["endpoint"].endswith("/events")
    assert base64.b64decode(archive["responses"][0]["body_base64"]) == body


@pytest.mark.parametrize(
    "body,mismatch,attempts",
    [
        (b'{"error":"invalid"}', False, 1),
        (b"{invalid-json", False, 3),
        (b"[]", True, 1),
    ],
)
def test_invalid_http_200_body_is_archived_before_rejection(
    tmp_path, monkeypatch, body, mismatch, attempts
):
    class Response:
        status_code = 200
        content = body

        def raise_for_status(self):
            pass

        def json(self):
            return ["mismatch"] if mismatch else json.loads(body)

    client = Client(0)
    monkeypatch.setattr(client.session, "get", lambda *args, **kwargs: Response())
    monkeypatch.setattr("pmliq.collect.time.sleep", lambda seconds: None)
    with pytest.raises(ValueError):
        roster(tmp_path, "invalid", client=client)
    folder = tmp_path / "roster/failures"
    manifest = json.loads(next(folder.glob("*.json")).read_text())
    raw = gzip.decompress((folder / manifest["archive"]).read_bytes())
    responses = json.loads(raw)["responses"]
    assert len(responses) == attempts
    assert all(r["body_valid"] is False for r in responses)
    assert all(base64.b64decode(r["body_base64"]) == body for r in responses)
    assert all(r["sha256"] == hashlib.sha256(body).hexdigest() for r in responses)
    assert not (tmp_path / "roster/invalid.json").exists()
    assert client.response_observer is None
    with pytest.raises(ValueError, match="Invalid Gamma response"):
        decode_snapshot(raw)


def test_successful_retry_replays_only_valid_body_but_keeps_raw_attempts(
    tmp_path, monkeypatch
):
    bodies = iter([b"invalid JSON", b"[]"])

    class Response:
        status_code = 200

        def __init__(self):
            self.content = next(bodies)

        def raise_for_status(self):
            pass

        def json(self):
            return json.loads(self.content)

    client = Client(0)
    monkeypatch.setattr(client.session, "get", lambda *args, **kwargs: Response())
    monkeypatch.setattr("pmliq.collect.time.sleep", lambda seconds: None)
    roster(tmp_path, "retry", client=client)
    raw = gzip.decompress((tmp_path / "roster/retry.gamma.json.gz").read_bytes())
    archive = json.loads(raw)
    assert archive["acquisition_status"] == "complete"
    assert [r["body_valid"] for r in archive["responses"]] == [False, True]
    assert decode_snapshot(raw) == []
    archive["responses"][0]["sha256"] = "bad"
    with pytest.raises(ValueError, match="checksum mismatch"):
        decode_snapshot(json.dumps(archive))
