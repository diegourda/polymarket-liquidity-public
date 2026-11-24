import gzip
import csv
import io
import hashlib
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import threading
import time

import pytest
import requests

from pmliq.history import previous_rows
from pmliq.pilot_budget import allowed, budget_usage
from pmliq.pilot_collect import Pilot, frozen_roster, pilot, settings, top_book
from pmliq.pilot_config import load_config
from pmliq.pilot_io import (
    Deadline,
    JobStorageLimit,
    PublicClient,
    StopPilot,
    Store,
    utc_seconds,
)
from pmliq.pilot_ws import MarketSocket
from pmliq.roster import roster


class Clock:
    def __init__(self):
        self.elapsed = 0
        self.epoch = utc_seconds(load_config()["start_utc"]) + 5

    def mono(self):
        return self.elapsed

    def wall(self):
        return self.epoch + self.elapsed

    def sleep(self, seconds):
        self.elapsed += seconds


class Client:
    def __init__(self, count=1):
        self.markets = [
            dict(
                conditionId=f"c{i}",
                active=True,
                closed=False,
                feesEnabled=False,
                volume24hr=10000,
                outcomes=["Yes", "No"],
                clobTokenIds=[f"t{i}", f"n{i}"],
                question="Question",
                category="fixture",
            )
            for i in range(count)
        ]
        self.last_response_bytes = json.dumps(self.markets).encode()
        self.calls = []
        self.rate = 0

    def get(self, url, **params):
        self.calls.append((url, params))
        if "gamma-api" in url:
            return self.markets
        if "/fee-rate" in url:
            return {"base_fee": self.rate}
        if "/v2/trades" in url:
            return [
                dict(
                    condition_id=params["condition"],
                    token_id="t0",
                    side="BUY",
                    size=1,
                    price=0.5,
                    timestamp=1,
                    transaction_hash="tx",
                )
            ] * 2
        return {"maker_base_fee": 0, "taker_base_fee": 0}

    def books(self, tokens):
        self.calls.append(("books", tokens))
        return [
            dict(
                asset_id=t,
                bids=[{"price": ".49", "size": "1"}],
                asks=[{"price": ".51", "size": "2"}],
                timestamp="123",
                hash="hash",
            )
            for t in tokens
        ]


class Socket:
    connected_default = True

    def __init__(self, tokens):
        self.connected = self.connected_default
        self.events = []

    def start(self):
        self.events.append(
            ("ws_connect" if self.connected else "ws_drop", {}, "2026-11-21T12:00:00Z")
        )

    def drain(self):
        result, self.events = self.events, []
        return result

    def stop(self):
        self.connected = False

    def ping(self):
        pass


class FailedSocket(Socket):
    connected_default = False


@pytest.mark.parametrize("cap", [0, 4, 11])
def test_backfill_cap_config_bounds(tmp_path, cap):
    config = load_config()
    config["trade_backfill_page_cap"] = cap
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="backfill"):
        load_config(path)


@pytest.mark.parametrize("hit_backfill_cap", [False, True])
def test_only_first_poll_can_exceed_normal_five_page_cap(tmp_path, hit_backfill_cap):
    from pmliq.pilot_collect import stamp

    client, config = prepare(tmp_path)
    assert config["trade_page_size"] == 20
    assert config["trade_page_cap"] == 5
    assert config["trade_backfill_page_cap"] == 6
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.previous_capture_ends["c0"] = stamp(
        clock.wall() - (1000 if hit_backfill_cap else 105)
    )
    calls = []

    def get(url, **params):
        calls.append(params)
        page = int(params.get("cursor", "0"))
        return dict(
            data=[
                dict(
                    condition_id="c0",
                    token_id="t0",
                    timestamp=clock.wall() - (page * 20 + i + 1),
                    side="BUY",
                    price=0.5,
                    size=1,
                )
                for i in range(20)
            ],
            pagination=dict(has_more=True, next_cursor=str(page + 1)),
        )

    client.get = get
    runner.trades("c0")
    assert len(calls) == 6
    row = previous_rows(tmp_path, "trade_polls")[-1]
    assert row["page_cap"] == "6"
    assert row["pages_fetched"] == "6"
    assert row["possibly_truncated"] == str(hit_backfill_cap)
    assert row["window_start_reached"] == str(not hit_backfill_cap)
    clock.sleep(1000)
    calls.clear()
    runner.trades("c0")
    assert len(calls) == 5
    row = previous_rows(tmp_path, "trade_polls")[-1]
    assert row["page_cap"] == "5"
    assert row["possibly_truncated"] == "True"


def test_failed_first_poll_retry_retains_backfill_reason_without_false_gap(tmp_path):
    from pmliq.pilot_collect import stamp

    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    prior_end = stamp(clock.wall() - 2520)
    runner.previous_capture_ends["c0"] = prior_end
    original = client.get

    def fail(*args, **kwargs):
        raise requests.HTTPError("failure")

    client.get = fail
    runner.trades("c0")
    client.get = original
    clock.sleep(30)
    second_start = stamp(clock.wall())
    runner.trades("c0")
    row = previous_rows(tmp_path, "trade_polls")[-1]
    assert row["poll_window_start"] == prior_end
    assert row["poll_window_start_reason"] == "previous_capture_end"
    assert row["poll_window_start_unknown"] == "False"
    assert not any(
        g["gap_type"] == "missed_poll" for g in previous_rows(tmp_path, "gaps")
    )
    clock.sleep(30)
    third_start = stamp(clock.wall())
    runner.trades("c0")
    row = previous_rows(tmp_path, "trade_polls")[-1]
    assert row["poll_window_start"] == second_start
    assert row["poll_window_start_reason"] == "previous_poll"
    clock.sleep(60)
    runner.trades("c0")
    gap = next(
        g for g in previous_rows(tmp_path, "gaps") if g["gap_type"] == "missed_poll"
    )
    assert gap["gap_start"] == third_start


def test_roster_status_absence_only_after_success(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )

    def fail(*args, **kwargs):
        runner.raw("https://gamma-api.polymarket.com/markets", b'{"error":"failed"}')
        raise requests.HTTPError("failed")

    client.get = fail
    client.books = fail
    runner.safe(lambda: runner.refresh("start"), "metadata_start")
    runner.books()
    assert previous_rows(tmp_path, "roster_status") == []

    def empty(url, **params):
        assert params["condition_ids"] == ["c0"]
        runner.raw(url, b"[]")
        return []

    client.get = empty
    runner.refresh("start")
    row = previous_rows(tmp_path, "roster_status")[0]
    assert row["source"] == "gamma"
    assert row["raw_sha256"] == hashlib.sha256(b"[]").hexdigest()
    assert row["collected_at"] == row["first_unobserved_at"]
    assert row["reason"] == "unknown"


def refresh_runner(root, count):
    client = Client(count)
    config = load_config(Path(__file__).parents[1] / "configs/pilot/public.json")
    selected = [
        dict(condition_id=m["conditionId"], token_id=f"t{i}", gamma=m)
        for i, m in enumerate(client.markets)
    ]
    clock = Clock()
    runner = Pilot(
        Store(root, config["pilot_id"]),
        {"selected": selected},
        config,
        "refresh",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    return runner, client, clock


def legacy_refresh(runner, phase):
    ids = list(runner.markets)
    source = "https://gamma-api.polymarket.com/markets"
    previous = runner.raw_observations.get(source)
    snapshot = runner.client.get(source, condition_ids=ids, limit=100)
    gamma_by_id = {m["conditionId"]: m for m in snapshot}
    observation = runner.observation(source, previous)
    runner.roster_status.load()
    for condition in ids:
        runner.roster_status.gamma(condition, gamma_by_id.get(condition), observation)
    for condition, market in runner.markets.items():
        if condition in runner.store.state["excluded"]:
            continue
        gamma = gamma_by_id.get(condition)
        if gamma is None:
            runner.gap("metadata_missing", condition)
            continue
        runner.safe(
            lambda: runner.market_settings(market, gamma, phase), "market_settings"
        )


def test_pilot_config_refresh_requests_match_before_pagination(tmp_path):
    before, old_client, _ = refresh_runner(tmp_path / "before", 60)
    after, new_client, _ = refresh_runner(tmp_path / "after", 60)
    for phase in ("start", "end"):
        legacy_refresh(before, phase)
        after.refresh(phase)
    assert new_client.calls == old_client.calls
    assert len(new_client.calls) == 2 * (1 + 60 * 3)
    gamma_calls = [c for c in new_client.calls if "gamma-api" in c[0]]
    assert (
        gamma_calls
        == [
            (
                "https://gamma-api.polymarket.com/markets",
                {"condition_ids": [f"c{i}" for i in range(60)], "limit": 100},
            )
        ]
        * 2
    )


@pytest.mark.parametrize("mode", ["complete", "empty", "failed", "stalled"])
def test_large_refresh_is_atomic_and_deduplicated(tmp_path, mode):
    runner, client, clock = refresh_runner(tmp_path, 121)
    source = "https://gamma-api.polymarket.com/markets"
    original = client.get
    offsets = []
    page_shas = {}

    def get(url, **params):
        if url != source:
            return original(url, **params)
        offset = params.get("offset", 0)
        offsets.append(offset)
        if offset and mode == "failed":
            raise requests.HTTPError("second page failed")
        if mode == "empty":
            page = []
        elif offset == 0 or mode == "stalled":
            page = client.markets[:100]
        else:
            page = [client.markets[99], *client.markets[100:120]]
        clock.sleep(1)
        body = json.dumps(page).encode()
        runner.raw(url, body)
        page_shas[offset] = hashlib.sha256(body).hexdigest()
        return page

    client.get = get
    assert runner.safe(lambda: runner.refresh("start"), "metadata_start") is None
    rows = previous_rows(tmp_path, "roster_status")
    gaps = previous_rows(tmp_path, "gaps")
    if mode in ("failed", "stalled"):
        assert rows == []
        assert not any(g["gap_type"] == "metadata_missing" for g in gaps)
        assert all(
            s["last_gamma_observed_at"] is None
            for s in runner.roster_status.markets.values()
        )
        assert len(previous_rows(tmp_path, "markets")) == 0
    elif mode == "empty":
        assert len(rows) == 121
        assert all(r["transition"] == "absence" for r in rows)
        assert offsets == [0]
    else:
        assert offsets == [0, 100]
        assert [r["condition_id"] for r in rows] == ["c120"]
        assert rows[0]["raw_sha256"] == page_shas[100]
        assert len(previous_rows(tmp_path, "markets")) == 240
        state = runner.roster_status.markets
        assert state["c0"]["last_gamma_raw_sha256"] == page_shas[0]
        assert state["c119"]["last_gamma_raw_sha256"] == page_shas[100]
    recovered, _, _ = refresh_runner(tmp_path, 121)
    recovered.roster_status.load()
    if mode == "complete":
        assert (
            recovered.roster_status.markets["c0"]["last_gamma_raw_sha256"]
            == page_shas[0]
        )
        assert (
            recovered.roster_status.markets["c119"]["last_gamma_raw_sha256"]
            == page_shas[100]
        )
        assert recovered.roster_status.markets["c0"]["gamma"]["present"] is True
    elif mode in ("failed", "stalled"):
        assert all(not s["gamma"] for s in recovered.roster_status.markets.values())


def test_large_refresh_requires_terminal_empty_page_for_exact_multiple(tmp_path):
    runner, client, _ = refresh_runner(tmp_path, 200)
    offsets = []

    def get(url, **params):
        offset = params.get("offset", 0)
        offsets.append(offset)
        return client.markets[offset : offset + 100]

    client.get = get
    runner.market_settings = lambda *args: None
    runner.refresh("start")
    assert offsets == [0, 100, 200]
    assert previous_rows(tmp_path, "roster_status") == []
    assert all(s["gamma"]["present"] for s in runner.roster_status.markets.values())


@pytest.mark.parametrize("hit_cap", [False, True])
def test_first_poll_reaches_previous_capture_or_flags_cap(tmp_path, hit_cap):
    from pmliq.pilot_collect import stamp

    client, config = prepare(tmp_path)
    config.update(trade_page_size=2, trade_page_cap=2, trade_backfill_page_cap=2)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    prior_end = stamp(clock.wall() - 100)
    prior = "a" * 32
    folder = tmp_path / "run_manifests"
    folder.mkdir()
    (folder / f"{prior}.json").write_text(
        json.dumps(
            dict(
                run_id=prior,
                pilot_id=config["pilot_id"],
                started_at=stamp(clock.wall() - 200),
                capture_finished_at=prior_end,
            )
        )
    )
    store = Store(tmp_path, config["pilot_id"])
    store.write(
        "trade_polls",
        [
            dict(
                run_id=prior,
                pilot_id=config["pilot_id"],
                collected_at=stamp(clock.wall() - 101),
                condition_id="c0",
            )
        ],
        prior,
    )
    runner = Pilot(
        store,
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    calls = []

    def get(url, **params):
        calls.append(params)
        page = int(params.get("cursor", "0"))
        ages = [1, 2] if page == 0 else ([3, 4] if hit_cap else [50, 120])
        return dict(
            data=[
                dict(
                    condition_id="c0",
                    token_id="t0",
                    timestamp=clock.wall() - age,
                    side="BUY",
                    price=0.5,
                    size=1,
                )
                for age in ages
            ],
            pagination=dict(has_more=True, next_cursor=str(page + 1)),
        )

    client.get = get
    runner.trades("c0")
    row = previous_rows(tmp_path, "trade_polls")[-1]
    assert len(calls) == 2
    assert calls[1]["cursor"] == "1"
    assert row["poll_window_start"] == prior_end
    assert row["poll_window_start_unknown"] == "False"
    assert row["poll_window_start_reason"] == "previous_capture_end"
    assert row["possibly_truncated"] == str(hit_cap)
    assert row["window_start_reached"] == str(not hit_cap)


def test_first_poll_unknown_previous_end_is_explicit(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.trades("c0")
    row = previous_rows(tmp_path, "trade_polls")[0]
    assert row["poll_window_start"] == row["poll_window_end"]
    assert row["poll_window_start_unknown"] == "True"
    assert row["poll_window_start_reason"] == "unknown_previous_capture_end"
    clock.sleep(30)
    runner.trades("c0")
    assert (
        previous_rows(tmp_path, "trade_polls")[-1]["poll_window_start_unknown"]
        == "False"
    )


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr("pmliq.pilot_collect.sample_clock", lambda phase, **kwargs: [])

    def fail(*args, **kwargs):
        raise AssertionError("Network prohibited in offline tests")

    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(requests.sessions.Session, "request", fail)


def prepare(tmp_path, count=1):
    client = Client(count)
    config = load_config()
    roster(tmp_path, config["pilot_id"], client=client)
    return client, config


def run(tmp_path, client, clock, socket=Socket, minutes=2.2):
    return pilot(
        tmp_path,
        minutes=minutes,
        client=client,
        socket_factory=socket,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
    )


def test_runner_cadence_provenance_dedup_and_boundaries(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    client, config = prepare(tmp_path)
    clock = Clock()
    result = run(tmp_path, client, clock)
    assert result["status"] == "completed"
    assert result["actual_duration_seconds"] <= 132
    assert result["started_at"] != result["finished_at"]
    assert result["capture_started_at"] and result["capture_finished_at"]
    assert len([x for x in client.calls if x[0] == "books"]) == 9
    polls = previous_rows(tmp_path, "trade_polls")
    assert len(polls) == 5
    assert len(previous_rows(tmp_path, "fills")) == 1
    assert all(p["poll_window_start"] and p["poll_window_end"] for p in polls)
    assert result["row_counts"]["quotes"] == 18
    assert (
        result["config_hash"]
        and result["dependency_lock_hash"]
        and result["git_commit"]
    )
    assert result["raw_snapshot_sha256"] and result["roster_sha256"]
    assert result["coverage_tokens_with_quotes"] == ["n0", "t0"]
    assert result["tokens_subscribed"] == 2
    assert result["trigger_manual"] is None and result["trigger_manual_unknown"]
    assert all(
        row["trigger_event_name_unknown"] == "True"
        for row in previous_rows(tmp_path, "runs")
    )
    assert result["coverage_tokens_without_quotes"] == []
    metadata = previous_rows(tmp_path, "markets")
    assert all(
        r["taker_rebate_program_covered"] == ""
        and r["taker_rebate_program_unknown"] == "True"
        for r in metadata
    )
    crosswalk = previous_rows(tmp_path, "crosswalk")
    assert len(crosswalk) == 4
    assert all(
        r["outcome"] in ("YES", "NO")
        and r["contract_version"] == ""
        and r["contract_version_unknown"] == "True"
        for r in crosswalk
    )
    assert all(
        r["active"] == "True"
        and r["closed"] == "False"
        and r["expired_unknown"] == "True"
        for r in crosswalk
    )
    assert crosswalk[0]["first_seen_utc"] == crosswalk[1]["first_seen_utc"]
    clock.sleep(1800)
    run(tmp_path, client, clock, minutes=0.5)
    assert len(previous_rows(tmp_path, "fills")) == 1
    gaps = previous_rows(tmp_path, "gaps")
    assert any(
        g["gap_type"] == "planned_job_boundary" and g["gap_start"] and g["gap_end"]
        for g in gaps
    )
    assert len(list((tmp_path / "run_manifests").glob("*.json"))) == 2


def test_clock_diagnostics_failures_are_nonfatal_and_persisted(tmp_path):
    from pmliq.pilot_clock import sample_clock

    client, _ = prepare(tmp_path)
    clock, phases = Clock(), []

    def fail(*args, **kwargs):
        raise OSError("mock NTP denied")

    def sampler(phase, **kwargs):
        phases.append(phase)
        return sample_clock(phase, query=fail, **kwargs)

    manifest = pilot(
        tmp_path,
        minutes=0.1,
        client=client,
        socket_factory=Socket,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
        clock_sampler=sampler,
    )
    assert manifest["status"] in ("completed", "deadline") and phases == [
        "start",
        "end",
    ]
    diagnostics = manifest["clock_diagnostics"]
    assert len(diagnostics["ntp"]) == 4 and not diagnostics["timestamps_corrected"]
    assert all(
        row["offset_unknown"] and "mock NTP denied" in row["error"]
        for row in diagnostics["ntp"]
    )
    saved = json.loads(
        (tmp_path / "run_manifests" / f"{manifest['run_id']}.json").read_text()
    )
    assert saved["clock_diagnostics"] == diagnostics
    runs = previous_rows(tmp_path, "runs")
    assert len(json.loads(runs[0]["clock_diagnostics"])["ntp"]) == 2
    assert json.loads(runs[-1]["clock_diagnostics"]) == diagnostics


@pytest.mark.parametrize("event", ["workflow_dispatch", "schedule"])
def test_actions_trigger_is_in_runs_and_immutable_manifest(
    tmp_path, monkeypatch, event
):
    client, _ = prepare(tmp_path)
    for key, value in dict(
        GITHUB_ACTIONS="true",
        GITHUB_EVENT_NAME=event,
        GITHUB_RUN_ID="12345",
        GITHUB_RUN_ATTEMPT="2",
        PILOT_TRIGGER_SCHEDULE="*/15 * * * *",
    ).items():
        monkeypatch.setenv(key, value)
    result = run(tmp_path, client, Clock(), minutes=0.1)
    assert result["trigger_manual"] is (event == "workflow_dispatch")
    saved = json.loads(
        (tmp_path / "run_manifests" / f"{result['run_id']}.json").read_text()
    )
    assert saved["trigger_event_name"] == event
    assert saved["trigger_run_attempt"] == 2
    assert saved["trigger_schedule"] == (
        "*/15 * * * *" if event == "schedule" else None
    )
    rows = previous_rows(tmp_path, "runs")
    assert len(rows) == 2
    assert all(
        r["trigger_run_id"] == "12345" and r["trigger_run_id_unknown"] == "False"
        for r in rows
    )


def test_depth_band_keeps_all_levels_and_inclusive_decimal_boundaries():
    book = dict(
        bids=[dict(price=str(0.499 - i / 1000), size="1") for i in range(110)],
        asks=[dict(price=str(0.501 + i / 1000), size="2") for i in range(110)],
    )
    result = top_book(book, 20, "0.10")
    bids, asks = json.loads(result["bids"]), json.loads(result["asks"])
    assert len(bids) == len(asks) == 100
    assert float(bids[-1]["price"]) == 0.4
    assert float(asks[-1]["price"]) == 0.6
    assert not result["band_eligibility_unknown"] and result["mid"] == 0.5


@pytest.mark.parametrize(
    "book",
    [
        {},
        dict(bids=[], asks=[]),
        dict(bids=[dict(price="0.4", size="1")] * 30, asks=[]),
        dict(
            bids=[dict(price="0.6", size="1")] * 30,
            asks=[dict(price="0.4", size="1")] * 30,
        ),
    ],
)
def test_unknown_band_retains_up_to_twenty_and_preserves_missing(book):
    result = top_book(book, 20, "0.10")
    assert result["band_eligibility_unknown"] and result["mid"] is None
    for side in ("bids", "asks"):
        levels = json.loads(result[side])
        assert (
            levels is None
            if side not in book
            else len(levels) == min(20, len(book[side]))
        )


@pytest.mark.parametrize("band", ["NaN", "-1", "bad", "Infinity"])
def test_invalid_depth_band_rejected_even_for_empty_book(band):
    with pytest.raises(ValueError):
        top_book({}, 20, band)


def test_missing_books_only_block_their_own_ws_resync(tmp_path):
    client, config = prepare(tmp_path, count=2)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    evidence = json.loads(
        (Path(__file__).parent / "fixtures/pilot_missing_books.json").read_text()
    )
    missing = evidence["token_ids"]
    manifest["selected"][1]["token_id"] = missing[0]
    manifest["selected"][1]["gamma"]["clobTokenIds"] = missing
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.socket = Socket(list(runner.tokens))
    runner.process_events([("ws_message_drop", dict(count=1), "2026-11-21T12:00:05Z")])
    original = client.books
    client.books = lambda tokens: original([t for t in tokens if t not in missing])
    healthy = next(t for t in runner.tokens if t not in missing)
    runner.book(
        dict(
            asset_id=healthy,
            bids=[dict(price="0.49", size="1")],
            asks=[dict(price="0.51", size="1")],
        ),
        "ws_book",
    )
    runner.books()
    assert runner.ws_resync_tokens == set(missing)
    runner.books()
    quotes = previous_rows(tmp_path, "quotes")
    assert {r["source"] for r in quotes[-2:]} == {"rest_checkpoint"}
    assert all(
        r["ws_resync_required"] == "False" for r in quotes if r["source"] != "ws_book"
    )
    assert quotes[0]["source"] == "ws_book"
    assert quotes[0]["ws_resync_required"] == "True"
    for gap in previous_rows(tmp_path, "gaps"):
        scope = json.loads(gap["invalidates_sources"])
        if gap["gap_type"] in ("ws_message_drop", "fallback"):
            assert scope == ["ws"]
        else:
            assert scope == ["rest"] and gap["token_id"] in missing
    client.books = original
    runner.books()
    assert not runner.needs_resync
    assert not runner.store.state["excluded"]


def test_job_storage_limit_is_local_and_preserves_control_evidence(
    tmp_path, monkeypatch
):
    from pmliq import pilot_collect

    client, config = prepare(tmp_path)
    config.update(job_total_storage_bytes=73728, job_capture_storage_bytes=65536)
    monkeypatch.setattr(pilot_collect, "load_config", lambda _: config)
    result = run(tmp_path, client, Clock(), minutes=1)
    assert result["status"] == "storage_limited"
    assert result["stop_reason"] == "job_size_cap_bytes=73728"
    assert not (tmp_path / "STOP.json").exists()
    assert result["discarded_row_counts"]
    assert Store(tmp_path, config["pilot_id"]).cap_exceeded is False
    assert any(
        g["gap_type"] == "planned_storage_budget"
        for g in previous_rows(tmp_path, "gaps")
    )


@pytest.mark.parametrize("cleanup", ["fills", "trade_polls", "raw_ws", "final_flush"])
def test_global_stop_survives_job_cap_in_cleanup(tmp_path, monkeypatch, cleanup):
    client, config = prepare(tmp_path)
    config.update(trade_page_size=1, trade_page_cap=3)
    from pmliq import pilot_collect

    monkeypatch.setattr(pilot_collect, "load_config", lambda _: config)
    reason = "repeated_rate_limit_or_terms_notice:data-api.polymarket.com"
    stopping = False
    original_get = client.get

    def get(url, **params):
        nonlocal stopping
        if "/v2/trades" in url and cleanup in ("fills", "trade_polls"):
            if params.get("cursor"):
                stopping = True
                raise StopPilot(reason)
            return dict(
                data=[
                    dict(
                        condition_id="c0",
                        token_id="t0",
                        timestamp=Clock().wall() + 1,
                        price=0.5,
                        side="BUY",
                        size=1,
                    )
                ],
                pagination=dict(has_more=True, next_cursor="page2"),
            )
        return original_get(url, **params)

    def books(tokens):
        nonlocal stopping
        stopping = True
        raise StopPilot(reason)

    client.get = get
    if cleanup in ("raw_ws", "final_flush"):
        client.books = books

    class DrainingSocket(Socket):
        def stop(self):
            super().stop()
            self.events.append(
                (
                    "frame",
                    json.dumps(
                        dict(event_type="book", asset_id="t0", bids=[], asks=[])
                    ),
                    "2026-11-21T12:00:06Z",
                )
            )

    original_write, original_flush = Store.write, Store.flush

    def write(self, table, *args, **kwargs):
        if stopping and table == cleanup:
            raise JobStorageLimit("job_size_cap_bytes=28000000")
        return original_write(self, table, *args, **kwargs)

    def flush(self, control_only=False):
        if stopping and cleanup == "final_flush" and not control_only:
            raise JobStorageLimit("job_size_cap_bytes=28000000")
        return original_flush(self, control_only=control_only)

    monkeypatch.setattr(Store, "write", write)
    monkeypatch.setattr(Store, "flush", flush)
    result = run(tmp_path, client, Clock(), DrainingSocket, minutes=1)
    assert result["status"] == "stopped"
    assert result["stop_reason"] == reason
    assert json.loads((tmp_path / "STOP.json").read_text())["reason"] == reason
    manifest = json.loads(
        (tmp_path / "run_manifests" / f"{result['run_id']}.json").read_text()
    )
    assert manifest["status"] == "stopped" and manifest["stop_reason"] == reason
    final = previous_rows(tmp_path, "runs")[-1]
    assert final["status"] == "stopped" and final["stop_reason"] == reason
    assert run(tmp_path, client, Clock())["reason"] == "existing_STOP_marker"


def test_shared_cancellation_preserves_local_type_and_upgrades_to_global():
    clock = Clock()
    transport = PublicClient(
        100,
        load_config()["end_utc"],
        lambda *a: None,
        clock.mono,
        clock.wall,
        clock.sleep,
    )
    local = JobStorageLimit("job_size_cap_bytes=28000000")
    transport.stop(local)
    with pytest.raises(JobStorageLimit, match=str(local)):
        transport.check_stop()
    transport.stop(StopPilot("forbidden"))
    transport.stop(local)
    transport.stop(StopPilot("later_global"))
    with pytest.raises(StopPilot, match="^forbidden$") as exc:
        transport.check_stop()
    assert not isinstance(exc.value, JobStorageLimit)
    assert transport.stop_reason == "forbidden"


def test_fallback_and_top_twenty(tmp_path):
    client, _ = prepare(tmp_path)
    result = run(tmp_path, client, Clock(), FailedSocket, minutes=1)
    assert result["status"] == "completed"
    assert len([x for x in client.calls if x[0] == "books"]) == 4
    assert all(
        r["source"] == "rest_fallback" for r in previous_rows(tmp_path, "quotes")
    )
    assert {"ws_drop", "fallback", "ws_reconnect"} <= {
        g["gap_type"] for g in previous_rows(tmp_path, "gaps")
    }
    levels = [dict(price=str(i / 100), size="1") for i in range(30)]
    row = top_book(dict(bids=levels, asks=levels))
    assert len(json.loads(row["bids"])) == len(json.loads(row["asks"])) == 20
    assert json.loads(row["bids"])[0]["price"] == "0.29"
    assert top_book({})["levels_unknown"] is True
    assert top_book({"bids": [], "asks": []})["mid"] is None
    with pytest.raises(ValueError):
        top_book({"bids": [dict(price="nan", size=1)]})


@pytest.mark.parametrize("offset", [-1, 48 * 3600])
def test_outside_window_no_roster_or_transport(tmp_path, offset):
    clock = Clock()
    clock.epoch = utc_seconds(load_config()["start_utc"]) + offset
    assert run(tmp_path, None, clock)["status"] == "outside_approved_window"
    assert list(tmp_path.iterdir()) == []


def test_stop_and_budget_preflight(tmp_path):
    client, _ = prepare(tmp_path)
    clock = Clock()
    store = Store(tmp_path, load_config()["pilot_id"])
    store.write(
        "runs",
        [
            dict(
                collected_at="2026-11-21T11:00:00Z",
                started_at="2026-11-21T11:00:00Z",
                run_id=f"r{i}",
                logger_version="pilot-0.4.0",
                budget_reserved_minutes=35,
            )
            for i in range(51)
        ],
        "prior",
    )
    client.calls.clear()
    result = run(tmp_path, client, clock)
    assert result["status"] == "stopped"
    assert "1800" in result["stop_reason"]
    assert (tmp_path / "STOP.json").exists()
    assert client.calls == []
    assert run(tmp_path, client, clock)["reason"] == "existing_STOP_marker"


def test_budget_api_and_fallback(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "offline-fake")
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "fixture")

    def request(*args, **kwargs):
        return SimpleNamespace(
            status_code=200, json=lambda: {"total_minutes_used": 1780}
        )

    assert budget_usage([], "2026-11-21", request) == (1780, "github_billing_api")
    assert not allowed(1780)
    rows = [
        dict(
            run_id="r",
            logger_version="pilot-0.4.0",
            started_at="2026-11-01",
            budget_reserved_minutes=35,
        )
    ] * 2
    assert (
        budget_usage(
            rows, "2026-11-21", lambda *a, **k: SimpleNamespace(status_code=403)
        )[0]
        == 35
    )
    assert allowed(1765) and not allowed(1766)


def test_raw_cap_and_frozen_hash(tmp_path):
    client, config = prepare(tmp_path)
    frozen_roster(tmp_path, config["pilot_id"])
    raw = tmp_path / "roster" / f"{config['pilot_id']}.gamma.json.gz"
    raw.write_bytes(gzip.compress(b"[]"))
    with pytest.raises(ValueError, match="checksum"):
        frozen_roster(tmp_path, config["pilot_id"])
    store = Store(tmp_path, config["pilot_id"], cap=1)
    with pytest.raises(StopPilot, match="size_cap"):
        store.write("raw", [dict(collected_at="2026-11-21", raw="body")], "r")
    assert (tmp_path / "STOP.json").exists()


def test_market_exclusion_and_contract_stop(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.refresh("start")
    assert runner.active_tokens() == ["t0", "n0"]
    client.rate = 5
    with pytest.raises(StopPilot, match="over_20_percent"):
        runner.refresh("end")
    assert runner.active_tokens() == []
    assert previous_rows(tmp_path, "pilot_fee_regimes")[-1]["excluded_from"]
    runner.store.state["excluded"] = {}
    client.rate = 0
    client.markets[0]["description"] = "changed rules"
    with pytest.raises(StopPilot, match="over_20_percent"):
        runner.refresh("end")
    assert settings({}, {}, {})["token_base_bps"] is None


@pytest.mark.parametrize("history", ["excluded", "contract", "observed"])
def test_opt_out_stops_legacy_when_no_eligible_markets(tmp_path, history):
    client, config = prepare(tmp_path)
    config["global_change_stop_enabled"] = False
    path = tmp_path / "optout.json"
    path.write_text(json.dumps(config))
    clock = Clock()
    state = Store(tmp_path, config["pilot_id"])
    if history == "observed":
        frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
        runner = Pilot(
            state,
            frozen,
            config,
            "seed",
            client,
            clock.mono,
            clock.wall,
            clock.sleep,
            Socket,
        )
        runner.refresh("start")
        state.flush()
        client.rate = 5
    elif history == "excluded":
        state.state["excluded"]["c0"] = "2026-11-21T00:00:00Z"
    else:
        state.state["rule_changes"] = ["c0"]
    state.save()
    opened = []

    def socket(tokens):
        opened.append(tokens)
        return Socket(tokens)

    result = pilot(
        tmp_path,
        config_path=path,
        minutes=2.2,
        client=client,
        socket_factory=socket,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
    )
    assert result["status"] == "stopped"
    assert result["stop_reason"] == "no_eligible_markets"
    assert result["capture_started_at"] is result["capture_finished_at"] is None
    assert (
        json.loads((tmp_path / "STOP.json").read_text())["reason"]
        == "no_eligible_markets"
    )
    assert not opened


@pytest.mark.parametrize("value", [None, 0, 1, "false", [], {}])
def test_global_change_stop_config_requires_boolean(tmp_path, value):
    config = dict(load_config(), global_change_stop_enabled=value)
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    with pytest.raises(
        ValueError, match="global_change_stop_enabled must be a boolean"
    ):
        load_config(path)


@pytest.mark.parametrize("enabled", [None, True, False])
def test_global_change_stop_config_preserves_absent_default(tmp_path, enabled):
    config = load_config()
    if enabled is not None:
        config["global_change_stop_enabled"] = enabled
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    assert load_config(path) == config
    assert ("global_change_stop_enabled" in load_config(path)) == (enabled is not None)


@pytest.mark.parametrize("enabled", [None, True, False])
@pytest.mark.parametrize("change", ["fee", "reward", "contract"])
def test_global_change_stop_opt_out_preserves_market_terms(tmp_path, enabled, change):
    client, config = prepare(tmp_path, count=2)
    original = client.get

    def get(url, **params):
        if "/fee-rate" in url and params["token_id"] in {"t1", "n1"}:
            return {"base_fee": 0}
        return original(url, **params)

    client.get = get
    if enabled is not None:
        config["global_change_stop_enabled"] = enabled
    frozen, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        frozen,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.refresh("start")
    assert not previous_rows(tmp_path, "gaps")
    if change == "fee":
        client.rate = 5
    elif change == "reward":
        client.markets[0]["clobRewards"] = [{"rewardsDailyRate": 5}]
    else:
        client.markets[0]["description"] = "changed contract"
    if enabled is False:
        runner.refresh("end")
    else:
        with pytest.raises(StopPilot, match="rule_fee_reward_change_over_20_percent"):
            runner.refresh("end")
    runner.store.flush()
    fees = [row for row in previous_rows(tmp_path, "fees") if row["phase"] == "end"]
    assert len(fees) == 4
    if change != "contract":
        assert set(runner.store.state["excluded"]) == {"c0"}
        assert all(
            row["excluded"] == "True" for row in fees if row["condition_id"] == "c0"
        )
        assert all(
            row["excluded"] == "False" for row in fees if row["condition_id"] == "c1"
        )
        changes = [
            row
            for row in previous_rows(tmp_path, "pilot_fee_regimes")
            if row["reason"] == "fee_or_reward_change"
        ]
        assert len(changes) == 2
        assert all(
            row["excluded_from"] == runner.store.state["excluded"]["c0"]
            for row in changes
        )
    else:
        assert runner.store.state["rule_changes"] == ["c0"]
    suppressed = [
        row
        for row in previous_rows(tmp_path, "gaps")
        if row["gap_type"] == "stop_suppressed"
    ]
    assert bool(suppressed) == (enabled is False)
    if suppressed:
        assert "changed_conditions=1; roster_conditions=2" in suppressed[0]["reason"]
        assert json.loads(suppressed[0]["invalidates_sources"]) == []


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("existing_stop", [False, True])
def test_global_change_stop_on_restart_preserves_durable_stop(
    tmp_path, enabled, existing_stop
):
    client, config = prepare(tmp_path, count=6)
    config["global_change_stop_enabled"] = enabled
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    clock = Clock()
    store = Store(tmp_path, config["pilot_id"])
    store.state["excluded"] = {
        condition: "2026-11-21T00:00:00Z" for condition in ("c0", "c1")
    }
    store.save()
    if existing_stop:
        (tmp_path / "STOP.json").write_text(json.dumps(dict(reason="operator_stop")))
    calls_before = list(client.calls)
    result = pilot(
        tmp_path,
        config_path=path,
        minutes=2.2,
        client=client,
        socket_factory=Socket,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
    )
    if existing_stop or enabled:
        assert result["status"] == "stopped"
        assert (tmp_path / "STOP.json").exists()
        if existing_stop:
            assert result["reason"] == "existing_STOP_marker"
            assert client.calls == calls_before
        else:
            assert result["stop_reason"] == "rule_fee_reward_change_over_20_percent"
    else:
        assert result["status"] == "completed" and result["capture_started_at"]
        assert result["config"]["global_change_stop_enabled"] is False
        assert set(result["excluded_markets"]) == {"c0", "c1"}
        assert previous_rows(tmp_path, "quotes")
        assert not (tmp_path / "STOP.json").exists()
        assert any(
            row["gap_type"] == "stop_suppressed"
            for row in previous_rows(tmp_path, "gaps")
        )


@pytest.mark.parametrize(
    "statuses,expected",
    [([401], "auth"), ([429, 429], "repeated"), ([451, 451], "repeated")],
)
def test_transport_stops_and_backoff(statuses, expected):
    clock = Clock()
    gaps = []
    client = PublicClient(
        100,
        load_config()["end_utc"],
        lambda *x: gaps.append(x),
        clock.mono,
        clock.wall,
        clock.sleep,
    )
    calls = []

    def request(*args, **kwargs):
        status = statuses[len(calls)]
        calls.append(1)
        return SimpleNamespace(
            status_code=status, text="terms" if status == 451 else "", headers={}
        )

    client.session.request = request
    with pytest.raises(StopPilot, match=expected):
        client.get("https://clob.polymarket.com/fee-rate")
    assert clock.elapsed == (2 if len(statuses) == 2 else 0)
    assert len(calls) == len(statuses)
    with pytest.raises(StopPilot, match="unapproved"):
        client.get("https://unapproved.invalid")


def test_transport_exact_raw_and_deadline():
    clock = Clock()
    raw = []
    client = PublicClient(
        1,
        load_config()["end_utc"],
        lambda *x: None,
        clock.mono,
        clock.wall,
        clock.sleep,
        lambda *x: raw.append(x),
    )
    client.session.request = lambda *a, **k: SimpleNamespace(
        status_code=200,
        content=b'{ "x": null }',
        raise_for_status=lambda: None,
        json=lambda: {"x": None},
    )
    assert client.get("https://clob.polymarket.com/fee-rate") == {"x": None}
    assert raw[0][1] == b'{ "x": null }'
    with pytest.raises(Deadline):
        client.pause(2)


def test_socket_queue_and_frame_preservation():
    socket = MarketSocket(["t"], max_queue=1)
    frame = ' {"event_type": "book"} '
    socket.message(None, frame)
    socket.message(None, frame)
    events = socket.drain()
    assert events[0][0] == "ws_message_drop"
    assert events[-1][0:2] == ("frame", frame)
    assert hashlib.sha256(events[-1][1].encode()).hexdigest()


def test_config_does_not_allow_extending_window(monkeypatch):
    monkeypatch.setenv("PILOT_END_UTC", "2099-01-01T00:00:00Z")
    with pytest.raises(ValueError, match="never extend"):
        load_config()


def test_ws_events_missed_poll_and_endpoint_error(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.socket = Socket(["t0"])
    event = dict(event_type="book", asset_id="t0", bids=[], asks=[], hash="ws")
    runner.socket.events = [
        (
            "frame",
            json.dumps(
                [
                    event,
                    dict(event_type="price_change", price_changes=[]),
                    dict(event_type="last_trade_price", asset_id="t0", price=".5"),
                ]
            ),
            "2026-11-21T12:00:05Z",
        ),
        ("ws_message_drop", {"count": 1}, "2026-11-21T12:00:06Z"),
        ("frame", "broken JSON", "2026-11-21T12:00:07Z"),
    ]
    runner.events()
    assert len(previous_rows(tmp_path, "raw_ws")) == 2
    assert len(previous_rows(tmp_path, "book_events")) == 2
    assert previous_rows(tmp_path, "quotes")[0]["book_hash"] == "ws"
    runner.books()
    clock.sleep(config["checkpoint_seconds"] * 2)
    runner.books()
    assert "missed_poll" in {g["gap_type"] for g in previous_rows(tmp_path, "gaps")}

    def fail():
        raise requests.Timeout("fixture")

    assert runner.safe(fail, "fixture") is None
    assert runner.errors == 1


def test_end_boundary_and_thirty_minute_cap(tmp_path):
    client, config = prepare(tmp_path)
    clock = Clock()
    clock.epoch = utc_seconds(config["end_utc"]) - 20
    result = run(tmp_path, client, clock, minutes=30)
    assert result["actual_duration_seconds"] <= 20
    with pytest.raises(ValueError, match="30"):
        run(tmp_path, client, Clock(), minutes=31)


def test_empty_and_wrong_condition_trade_responses(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    client.get = lambda *a, **k: {"data": []}
    runner.trades("c0")
    assert previous_rows(tmp_path, "trade_polls")[0]["returned"] == "0"
    client.get = lambda *a, **k: {"data": [{"condition_id": "wrong"}]}
    with pytest.raises(ValueError, match="condition filter"):
        runner.trades("c0")
    assert previous_rows(tmp_path, "fills") == []


def test_pilot_regimes_do_not_contaminate_legacy_history(tmp_path):
    from pmliq.collect import write_rows
    from pmliq.history import changes

    legacy = dict(
        run_id="legacy",
        collected_at="2026-11-21T11:00:00Z",
        condition_id="c0",
        token_id="t0",
        fees_enabled=False,
    )
    write_rows(tmp_path, "fee_regimes", changes([legacy], []), "legacy")
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.refresh("start")
    client.rate = 5
    with pytest.raises(StopPilot, match="over_20_percent"):
        runner.refresh("end")
    assert [row["reason"] for row in previous_rows(tmp_path, "pilot_fee_regimes")] == [
        "initial",
        "initial",
        "fee_or_reward_change",
        "fee_or_reward_change",
    ]
    assert changes([legacy], previous_rows(tmp_path, "fee_regimes")) == []


def test_trades_keep_both_frozen_outcomes(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    common = dict(condition_id="c0", side="BUY", size=1, price=0.5, timestamp=1)
    original_get = client.get
    client.get = lambda *a, **k: {
        "data": [
            dict(common, token_id="t0"),
            dict(common, token_id="n0"),
            dict(common, token_id=None),
        ]
    }
    runner.trades("c0")
    assert [r["token_id"] for r in previous_rows(tmp_path, "fills")] == ["t0", "n0"]
    assert [r["token_role"] for r in previous_rows(tmp_path, "fills")] == ["yes", "no"]
    poll = previous_rows(tmp_path, "trade_polls")[0]
    assert poll["filtered_non_roster_token"] == "1"
    assert poll["returned"] == "3" and poll["new_rows"] == "2"
    client.get = original_get
    runner.refresh("start")
    fee_calls = [
        params["token_id"] for url, params in client.calls if url.endswith("/fee-rate")
    ]
    assert fee_calls == ["t0", "n0"]
    assert {r["token_role"] for r in previous_rows(tmp_path, "fees")} == {"yes", "no"}


def test_connected_message_drop_uses_fallback_until_full_checkpoint(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()

    class DroppingSocket(Socket):
        dropped = False

        def drain(self):
            events = super().drain()
            if clock.elapsed >= 20 and not self.dropped:
                self.dropped = True
                events.append(("ws_message_drop", {"count": 1}, "2026-11-21T12:00:25Z"))
            return events

    original_books, times = client.books, []

    def books(tokens):
        times.append(clock.elapsed)
        if len(times) == 3:
            raise requests.Timeout("resync fails once")
        return original_books(tokens)

    client.books = books
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        DroppingSocket,
    )
    runner.capture(160)
    assert times == [0, 15, 20, 35, 50, 65, 80, 95, 110, 125, 140, 155]
    assert not runner.needs_resync
    quotes = previous_rows(tmp_path, "quotes")
    assert all(
        q["source"] == "rest_fallback"
        for q in quotes
        if utc_seconds(q["collected_at"]) - clock.epoch == 35
    )
    assert quotes[-1]["source"] == "rest_checkpoint"


@pytest.mark.parametrize("reconnect", [False, True])
def test_ws_final_drain_exceeds_batch_on_shutdown_and_reconnect(tmp_path, reconnect):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock, sockets = Clock(), []

    class BufferedSocket(Socket):
        queued = False

        def __init__(self, tokens):
            super().__init__(tokens)
            self.first = not sockets
            self.connected = not (self.first and reconnect)
            sockets.append(self)

        def stop(self):
            super().stop()
            if self.first and not self.queued:
                self.events.extend([("frame", "[]", "2026-11-21T12:00:05Z")] * 1205)
                self.queued = True

        def drain(self):
            result, self.events = self.events[:1000], self.events[1000:]
            return result

    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        BufferedSocket,
    )
    counts = Counter()

    def write(table, rows, control=False):
        counts[table] += len(rows)

    runner.write = write
    runner.capture(16 if reconnect else 0.25)
    assert counts["raw_ws"] == 1205
    assert len(sockets) == (2 if reconnect else 1)
    assert all(not socket.events for socket in sockets)


def test_locked_book_flag():
    book = dict(bids=[dict(price=".5", size="1")], asks=[dict(price=".5", size="2")])
    assert top_book(book)["book_locked"] is True
    assert top_book(book)["spread"] == 0
    assert top_book(book)["book_crossed"] is False
    book["asks"][0]["price"] = ".6"
    assert top_book(book)["book_locked"] is False
    assert top_book({})["book_locked"] is False


@pytest.mark.parametrize("hit_cap", [False, True])
def test_trade_pagination_to_window_or_cap(tmp_path, hit_cap):
    from pmliq.pilot_collect import stamp

    client, config = prepare(tmp_path)
    config.update(trade_page_size=2, trade_page_cap=3)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.last_poll["c0"] = stamp(clock.wall() - 20)
    calls = []

    def get(url, **params):
        calls.append(params)
        assert "offset" not in params
        page = int(params.get("cursor", "0"))
        ages = (
            [page * 2 + 1, page * 2 + 2]
            if hit_cap
            else ([1, 2] if page == 0 else [10, 30])
        )
        return {
            "pagination": {"has_more": True, "next_cursor": str(page + 1)},
            "data": [
                dict(
                    condition_id="c0",
                    token_id="t0",
                    timestamp=clock.wall() - age,
                    side="BUY",
                    size=1,
                    price=0.5,
                )
                for age in ages
            ],
        }

    client.get = get
    runner.trades("c0")
    assert [p.get("cursor") for p in calls] == (
        [None, "1", "2"] if hit_cap else [None, "1"]
    )
    poll = previous_rows(tmp_path, "trade_polls")[0]
    assert poll["possibly_truncated"] == str(hit_cap)
    assert poll["window_start_reached"] == str(not hit_cap)
    assert poll["oldest_fill_ts_unknown"] == "False"
    assert (
        "trade_page_cap" in {g["gap_type"] for g in previous_rows(tmp_path, "gaps")}
    ) == hit_cap


def test_self_healing_cron_and_gate_match_pilot_documentation():
    root = Path(__file__).resolve().parent.parent
    workflow = (root / ".github/workflows/collect.yml").read_text()
    docs = (root / "docs/PILOT.md").read_text()
    assert "    - cron: '*/15 * * * *'" in workflow
    assert "`*/15 * * * *`" in docs
    assert workflow.index("id: gate") < workflow.index("actions/setup-python")
    assert "steps.window.outputs" not in workflow
    assert "group: liquidity-data" in workflow
    assert "PILOT_TRIGGER_SCHEDULE: ${{ github.event.schedule }}" in workflow
    assert "PILOT_GATE_FUTURE_TICK_MINUTES:" in workflow
    assert "  schedule:" in workflow and "  # schedule:" not in workflow
    assert "timeout-minutes: 35" in workflow


def test_taker_rebate_not_inferred_from_advertised_fee_or_rebate(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    client.markets[0].update(
        feesEnabled=True, rebateRate=0.5, feeSchedule={"rate": 0.02, "rebateRate": 0.5}
    )
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.refresh("start")
    rows = previous_rows(tmp_path, "markets")
    assert len(rows) == 2
    assert all(row["taker_rebate_program_covered"] == "" for row in rows)
    assert all(row["taker_rebate_program_unknown"] == "True" for row in rows)
    assert all("OTH-004" in row["taker_rebate_program_source"] for row in rows)


def test_later_book_batch_failure_preserves_quotes_and_forces_resync(tmp_path):
    client, config, clock = Client(32), load_config(), Clock()
    for market in client.markets[:16]:
        market["feesEnabled"] = True
    client.last_response_bytes = json.dumps(client.markets).encode()
    roster(tmp_path, config["pilot_id"], client=client)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.socket = Socket(list(runner.tokens))
    original_books, calls = client.books, []

    def books(tokens):
        calls.append(tokens)
        if len(calls) == 2:
            raise requests.Timeout("second batch failed")
        return original_books(tokens)

    client.books = books
    runner.books()
    assert len(previous_rows(tmp_path, "quotes")) == 60
    assert runner.needs_resync and runner.errors == 1
    gaps = previous_rows(tmp_path, "gaps")
    assert {g["token_id"] for g in gaps} == set(calls[1])
    assert all(g["reason"] == "book_batch_error:Timeout" for g in gaps)
    runner.books()
    assert not runner.needs_resync
    quotes = previous_rows(tmp_path, "quotes")
    assert len(quotes) == 124
    assert all(q["source"] == "rest_checkpoint" for q in quotes[60:120])
    assert all(q["source"] == "rest_fallback" for q in quotes[120:])


@pytest.mark.parametrize("error", [requests.Timeout, Deadline, StopPilot])
def test_later_trade_page_failure_preserves_fills_and_poll(tmp_path, error):
    from pmliq.pilot_collect import stamp

    client, config = prepare(tmp_path)
    config.update(trade_page_size=1, trade_page_cap=3)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    lower = stamp(clock.wall() - 20)
    runner.last_poll["c0"] = lower

    def get(url, **params):
        if params.get("cursor"):
            raise error("page two failed")
        return {
            "pagination": {"has_more": True, "next_cursor": "page2"},
            "data": [
                dict(
                    condition_id="c0",
                    token_id="t0",
                    timestamp=clock.wall() - 1,
                    side="BUY",
                    size=1,
                    price=0.5,
                )
            ],
        }

    client.get = get
    if error is requests.Timeout:
        runner.trades("c0")
    else:
        with pytest.raises(error):
            runner.trades("c0")
    assert len(previous_rows(tmp_path, "fills")) == 1
    poll = previous_rows(tmp_path, "trade_polls")[0]
    assert poll["possibly_truncated"] == "True" and poll["error_type"] == error.__name__
    assert poll["failed_page"] == "2" and poll["pages_fetched"] == "1"
    assert runner.last_poll["c0"] == lower
    assert "trade_page_error" in {
        g["gap_type"] for g in previous_rows(tmp_path, "gaps")
    }
    assert len(runner.seen) == 1


@pytest.mark.parametrize("change", ["fee", "reward", "contract"])
def test_combined_market_change_threshold_uses_frozen_markets(tmp_path, change):
    client, config = prepare(tmp_path, count=5)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.refresh("start")
    original_get = client.get

    def get(url, **params):
        if (
            change == "fee"
            and url.endswith("/fee-rate")
            and params["token_id"] in ("t0", "n0")
        ):
            return {"base_fee": 5}
        if change == "reward" and url.endswith("/markets/c0"):
            return {
                "maker_base_fee": 0,
                "taker_base_fee": 0,
                "rewards": {"daily_rate": 10},
            }
        return original_get(url, **params)

    client.get = get
    if change == "contract":
        client.markets[0]["description"] = "changed rules"
    runner.refresh("end")
    runner.check_market_changes()  # Exactly one of five markets is not over 20%.
    assert len(runner.markets) == 5
    # Re-observation and both token sides cannot double-count the same market.
    runner.refresh("end")
    runner.store.state["excluded"]["outside-frozen-roster"] = "2026-11-21T12:00:05Z"
    runner.check_market_changes()
    client.markets[1]["description"] = "second changed market"
    with pytest.raises(StopPilot, match="rule_fee_reward_change_over_20_percent"):
        runner.refresh("end")
    reloaded = Store(tmp_path, config["pilot_id"])
    assert "c1" in reloaded.state["rule_changes"]


@pytest.mark.parametrize("phase", ["start", "end"])
@pytest.mark.parametrize("missing", [None, "gamma", "clob"])
@pytest.mark.parametrize("already_excluded", [False, True])
def test_settings_pass_finishes_roster_before_change_stop(
    tmp_path, monkeypatch, phase, missing, already_excluded
):
    runner, client, _ = refresh_runner(tmp_path, 5)
    runner.refresh("baseline")
    runner.run_id = phase
    if already_excluded:
        runner.store.state["excluded"]["c0"] = "2026-11-21T12:00:05Z"
    if missing == "gamma":
        client.markets = client.markets[:-1]
    original_get = client.get

    def get(url, **params):
        if missing == "clob" and url.endswith("/markets/c4"):
            raise requests.HTTPError("unavailable")
        if url.endswith("/fee-rate") and params["token_id"] in ("t1", "t2"):
            return {"base_fee": 5}
        return original_get(url, **params)

    client.get = get
    expected = {f"{side}{i}" for i in range(4 if missing else 5) for side in ("t", "n")}
    original_check = runner.check_market_changes
    checks = []

    def check():
        for table in ("fees", "markets", "crosswalk"):
            rows = previous_rows(tmp_path, table)
            assert {r["token_id"] for r in rows if r["run_id"] == phase} == expected
        checks.append(True)
        original_check()

    monkeypatch.setattr(runner, "check_market_changes", check)
    reason = "rule_fee_reward_change_over_20_percent"
    with pytest.raises(StopPilot, match=reason):
        runner.safe(lambda: runner.refresh(phase), "metadata_" + phase)
    assert checks == [True]
    assert json.loads((tmp_path / "STOP.json").read_text())["reason"] == reason
    missing_gaps = [
        r
        for r in previous_rows(tmp_path, "gaps")
        if r["gap_type"] == "metadata_missing"
    ]
    assert [r["reason"] for r in missing_gaps] == (["c4"] if missing == "gamma" else [])


@pytest.mark.parametrize("change", ["fee", "reward"])
def test_settings_reobservation_preserves_first_exclusion(tmp_path, change):
    runner, client, clock = refresh_runner(tmp_path, 5)
    runner.refresh("baseline")
    original_get = client.get

    def get(url, **params):
        if url.endswith("/fee-rate") and params["token_id"] in ("t0", "n0"):
            clock.sleep(1)
            if change == "fee":
                return {"base_fee": 5}
        if change == "reward" and url.endswith("/markets/c0"):
            return {"rewards": {"daily_rate": 10}}
        return original_get(url, **params)

    client.get = get
    runner.refresh("start")
    changes = [
        r
        for r in previous_rows(tmp_path, "pilot_fee_regimes")
        if r["reason"] == "fee_or_reward_change"
    ]
    first = changes[0]["excluded_from"]
    assert len(changes) == 2
    assert runner.store.state["excluded"]["c0"] == first
    clock.sleep(30)
    runner.refresh("end")
    assert runner.store.state["excluded"]["c0"] == first
    assert [
        r
        for r in previous_rows(tmp_path, "pilot_fee_regimes")
        if r["reason"] == "fee_or_reward_change"
    ] == changes
    rows = [r for r in previous_rows(tmp_path, "fees") if r["phase"] == "end"]
    assert len(rows) == 10
    assert all(r["excluded"] == "True" for r in rows if r["condition_id"] == "c0")


@pytest.mark.parametrize("changed_count", [1, 2])
@pytest.mark.parametrize("deadline_at", ["market", "token"])
def test_settings_deadline_honors_already_observed_change_stop(
    tmp_path, changed_count, deadline_at
):
    client, config = prepare(tmp_path, count=5)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "baseline",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.refresh("baseline")
    original_get = client.get
    changed_tokens = {f"{side}{i}" for i in range(changed_count) for side in ("t", "n")}

    def get(url, **params):
        if deadline_at == "market" and url.endswith("/markets/c3"):
            raise Deadline()
        if url.endswith("/fee-rate"):
            if deadline_at == "token" and params["token_id"] == "t3":
                raise Deadline()
            if params["token_id"] in changed_tokens:
                return {"base_fee": 5}
        return original_get(url, **params)

    client.get = get
    result = run(tmp_path, client, clock)
    assert result["status"] == ("stopped" if changed_count == 2 else "deadline")
    assert result["capture_started_at"] is None
    assert (tmp_path / "STOP.json").exists() == (changed_count == 2)
    if changed_count == 2:
        reason = "rule_fee_reward_change_over_20_percent"
        assert result["stop_reason"] == reason
        assert json.loads((tmp_path / "STOP.json").read_text())["reason"] == reason
    rows = [
        r for r in previous_rows(tmp_path, "fees") if r["run_id"] == result["run_id"]
    ]
    assert {r["condition_id"] for r in rows} == {"c0", "c1", "c2"}
    assert previous_rows(tmp_path, "quotes") == []


@pytest.mark.parametrize("restart", [False, True])
def test_fee_regime_changes_are_deduplicated_per_token(tmp_path, restart):
    runner, client, clock = refresh_runner(tmp_path, 5)
    runner.refresh("baseline")
    rates = {"t0": 5, "n0": 7}
    original_get = client.get

    def get(url, **params):
        if url.endswith("/fee-rate") and params["token_id"] in rates:
            return {"base_fee": rates[params["token_id"]]}
        return original_get(url, **params)

    def changes():
        return sorted(
            [
                r
                for r in previous_rows(tmp_path, "pilot_fee_regimes")
                if r["reason"] == "fee_or_reward_change"
            ],
            key=lambda r: r["collected_at"],
        )

    client.get = get
    runner.refresh("start")
    first_changes = changes()
    assert {r["token_id"] for r in first_changes} == {"t0", "n0"}
    assert len(first_changes) == 2
    first = runner.store.state["excluded"]["c0"]
    if restart:
        runner, client, clock = refresh_runner(tmp_path, 5)
        original_get = client.get
        client.get = get
    clock.sleep(30)
    runner.refresh("repeat")
    assert changes() == first_changes
    rates["n0"] = 9
    clock.sleep(30)
    runner.refresh("later")
    rows = changes()
    assert len(rows) == 3
    assert rows[-1]["token_id"] == "n0"
    assert json.loads(rows[-1]["previous"])["token_base_bps"] == 7
    assert json.loads(rows[-1]["new"])["token_base_bps"] == 9
    rates["n0"] = 7
    clock.sleep(30)
    runner.refresh("return")
    assert len(changes()) == 4
    assert runner.store.state["excluded"]["c0"] == first
    assert all(r["excluded_from"] == first for r in changes())


@pytest.mark.parametrize("damage", ["truncated", "invalid"])
def test_fee_history_restore_keeps_readable_rows_and_reports_corrupt_shard(
    tmp_path, damage
):
    runner, client, clock = refresh_runner(tmp_path, 5)
    runner.refresh("baseline")
    original_get = client.get
    rate = 5

    def get(url, **params):
        if url.endswith("/fee-rate") and params["token_id"] == "t0":
            return {"base_fee": rate}
        return original_get(url, **params)

    client.get = get
    runner.refresh("start")
    row = next(
        r
        for r in previous_rows(tmp_path, "pilot_fee_regimes")
        if r["reason"] == "fee_or_reward_change"
    )
    clock.sleep(10)
    row["collected_at"] = datetime.fromtimestamp(clock.wall(), timezone.utc).isoformat()
    new = json.loads(row["new"])
    new["token_base_bps"] = 7
    row["new"] = json.dumps(new)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    path = (
        next((tmp_path / "pilot_fee_regimes").glob("date=*")) / "corrupt-fixture.csv.gz"
    )
    raw = (
        gzip.compress(buffer.getvalue().encode())[:-8]
        if damage == "truncated"
        else b"not-gzip"
    )
    path.write_bytes(raw)
    restored = Pilot(
        Store(tmp_path, runner.config["pilot_id"]),
        runner.roster,
        runner.config,
        "restored",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    assert not restored.last_fee_settings
    assert restored.unknown_fee_settings == set(restored.tokens)
    gaps = [r for r in previous_rows(tmp_path, "gaps") if r["run_id"] == "restored"]
    assert len(gaps) == 1
    assert gaps[0]["gap_type"] == "metadata_missing"
    assert str(path.relative_to(tmp_path)) in gaps[0]["reason"]
    assert "prior_settings_unknown" in gaps[0]["reason"]
    rate = 7
    restored.refresh("end")
    assert restored.counts["fees"] == 10
    assert path.read_bytes() == raw


def damaged_fee_history_runner(tmp_path, previous, current, damaged, damage):
    runner, client, clock = refresh_runner(tmp_path, 5)
    runner.refresh("baseline")
    original_get = client.get
    rate = previous

    def get(url, **params):
        if url.endswith("/fee-rate") and params["token_id"] == "t0":
            return {"base_fee": rate}
        return original_get(url, **params)

    client.get = get
    runner.refresh("trusted")
    new = dict(runner.store.state["baseline"]["t0"]["fees"], token_base_bps=damaged)
    clock.sleep(1)
    row = dict(**runner.base(), token_id="t0", new=json.dumps(new))
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    raw = gzip.compress(buffer.getvalue().encode())
    if damage == "checksum":
        raw = raw[:-8] + bytes([raw[-8] ^ 1]) + raw[-7:]
    elif damage == "truncated":
        raw = raw[:-8]
    else:
        raw = b"not-gzip"
    path = next((tmp_path / "pilot_fee_regimes").glob("date=*")) / "damaged.csv.gz"
    path.write_bytes(raw)
    rate = current
    clock.sleep(1)
    restored = Pilot(
        Store(tmp_path, runner.config["pilot_id"]),
        runner.roster,
        runner.config,
        "restored",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    return restored, path, raw


def test_checksum_failed_fee_rows_cannot_exclude_unchanged_market(tmp_path):
    runner, path, raw = damaged_fee_history_runner(tmp_path, 0, 0, 7, "checksum")
    runner.refresh("end")
    assert not runner.store.state["excluded"]
    assert not runner.store.state["rule_changes"]
    rows = [r for r in previous_rows(tmp_path, "fees") if r["run_id"] == "restored"]
    assert len(rows) == 10
    assert all(r["prior_settings_unknown"] == "True" for r in rows)
    runner.refresh("repeat")
    rows = [r for r in previous_rows(tmp_path, "fees") if r["phase"] == "repeat"]
    assert all(r["prior_settings_unknown"] == "False" for r in rows)
    assert not runner.unknown_fee_settings
    assert path.read_bytes() == raw


def test_missing_latest_fee_history_does_not_record_false_change(tmp_path):
    runner, path, raw = damaged_fee_history_runner(tmp_path, 5, 7, 7, "invalid")
    excluded = dict(runner.store.state["excluded"])
    runner.refresh("end")
    rows = [
        r
        for p in (tmp_path / "pilot_fee_regimes").glob("date=*/restored-*.csv.gz")
        for r in csv.DictReader(gzip.open(p, "rt"))
    ]
    assert not [r for r in rows if r["reason"] == "fee_or_reward_change"]
    assert len(rows) == 10
    assert all(
        r["prior_settings_unknown"] == "True" and not r["previous"] for r in rows
    )
    assert runner.store.state["excluded"] == excluded
    assert path.read_bytes() == raw


@pytest.mark.parametrize("changed_count", [1, 2])
def test_unknown_fee_history_preserves_baseline_stop_rule(tmp_path, changed_count):
    runner, _, _ = damaged_fee_history_runner(tmp_path, 0, 0, 7, "checksum")
    original_get = runner.client.get
    changed = {f"c{i}" for i in range(changed_count)}

    def get(url, **params):
        if (
            url.endswith("/fee-rate")
            and runner.tokens[params["token_id"]]["condition_id"] in changed
        ):
            return {"base_fee": 5}
        return original_get(url, **params)

    runner.client.get = get
    if changed_count == 2:
        with pytest.raises(StopPilot, match="rule_fee_reward_change_over_20_percent"):
            runner.safe(lambda: runner.refresh("end"), "metadata_end")
        assert (
            json.loads((tmp_path / "STOP.json").read_text())["reason"]
            == "rule_fee_reward_change_over_20_percent"
        )
    else:
        runner.refresh("end")
        assert not (tmp_path / "STOP.json").exists()
    assert set(runner.store.state["excluded"]) == changed
    rows = [r for r in previous_rows(tmp_path, "fees") if r["run_id"] == "restored"]
    assert len(rows) == 10
    assert all(r["prior_settings_unknown"] == "True" for r in rows)


def test_next_job_stops_from_persisted_combined_changes_before_requests(tmp_path):
    client, config = prepare(tmp_path, count=5)
    store = Store(tmp_path, config["pilot_id"])
    store.state["excluded"]["c0"] = "2026-11-21T12:00:05Z"
    store.state["rule_changes"] = ["c1", "c1"]
    store.save()
    client.calls.clear()
    result = run(tmp_path, client, Clock())
    assert result["status"] == "stopped"
    assert result["stop_reason"] == "rule_fee_reward_change_over_20_percent"
    assert client.calls == []
    assert (
        json.loads((tmp_path / "STOP.json").read_text())["reason"]
        == result["stop_reason"]
    )


@pytest.mark.parametrize("change", ["fee", "reward"])
def test_triggering_observations_are_persisted_before_global_stop(tmp_path, change):
    client, config = prepare(tmp_path, count=5)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "baseline",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.refresh("start")
    if change == "fee":
        client.rate = 5
    else:
        original_get = client.get

        def get(url, **params):
            if "/markets/c" in url:
                return {
                    "maker_base_fee": 0,
                    "taker_base_fee": 0,
                    "rewards": {"daily_rate": 10},
                }
            return original_get(url, **params)

        client.get = get
    result = run(tmp_path, client, clock)
    assert result["status"] == "stopped"
    assert result["stop_reason"] == "rule_fee_reward_change_over_20_percent"
    triggering = {}
    for table in ("fees", "markets", "crosswalk"):
        rows = previous_rows(tmp_path, table)
        assert len(rows) == 20
        current = [r for r in rows if r["run_id"] == result["run_id"]]
        assert len(current) == 10
        assert {r["condition_id"] for r in current} == {f"c{i}" for i in range(5)}
        if table != "crosswalk":
            assert all(r["phase"] == "start" for r in current)
        triggering[table] = current[0]
        if table != "markets":
            assert current[0]["excluded"] == "True"
    fee = json.loads(triggering["fees"]["settings"])
    if change == "fee":
        assert fee["token_base_bps"] == 5
    else:
        assert fee["rewards"] == {"daily_rate": 10}
        assert json.loads(triggering["markets"]["clob"])["rewards"] == fee["rewards"]
    assert (tmp_path / "STOP.json").exists()
    assert run(tmp_path, client, clock)["reason"] == "existing_STOP_marker"
    assert result["capture_started_at"] is None
    assert previous_rows(tmp_path, "quotes") == []
    assert len(previous_rows(tmp_path, "fees")) == 20


def test_buffered_store_compresses_and_counts_existing_disk_bytes(tmp_path):
    (tmp_path / "existing-committed-data").write_bytes(b"x" * 32768)
    store = Store(tmp_path, "p", cap=65536, flush_seconds=120)
    assert store.state["raw_bytes"] >= 32768
    rows = [
        dict(collected_at="2026-11-21T12:00:00Z", payload="same" * 250)
        for _ in range(1000)
    ]
    store.write("raw_ws", rows, "r")
    assert not list((tmp_path / "raw_ws").rglob("*.gz"))
    store.flush()
    assert len(list((tmp_path / "raw_ws").rglob("*.gz"))) == 1
    assert len(previous_rows(tmp_path, "raw_ws")) == 1000
    assert 32768 < store.state["raw_bytes"] < 65536
    store.state["raw_bytes"] = 999999999
    store.save()
    restored = Store(tmp_path, "p")
    assert restored.state["raw_bytes"] == sum(
        max(p.stat().st_size, p.stat().st_blocks * 512)
        for p in tmp_path.rglob("*")
        if p.is_file()
    )


def test_http_error_details_and_no_retry_of_bad_request(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    response = requests.Response()
    response.status_code = 400
    response._content = b'{"error":"offset is forbidden; use cursor"}'
    transport = PublicClient(
        100, config["end_utc"], lambda *a: None, clock.mono, clock.wall, clock.sleep
    )
    calls = []

    def request(*a, **k):
        calls.append(k)
        return response

    transport.session.request = request
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        transport,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.trades("c0")
    assert len(calls) == 1
    assert "offset" not in calls[0]["params"]
    gaps = previous_rows(tmp_path, "gaps")
    assert any(
        "http_status=400" in g["reason"] and "use cursor" in g["reason"] for g in gaps
    )
    assert previous_rows(tmp_path, "trade_polls")[0]["possibly_truncated"] == "True"


@pytest.mark.parametrize("array_wrapped", [False, True])
def test_price_change_sampling_and_raw_reference_do_not_force_resync(
    tmp_path, array_wrapped
):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    payload = json.dumps(dict(event_type="price_change", market="c0", price_changes=[]))
    if array_wrapped:
        payload = "[" + payload + "]"
    runner.process_events([("ws_connect", {}, "2026-11-21T12:00:04Z")])
    assert not runner.needs_resync
    runner.process_events(
        [
            ("frame", payload, "2026-11-21T12:00:05Z"),
            ("frame", payload, "2026-11-21T12:00:06Z"),
            ("frame", " PONG ", "2026-11-21T12:00:07Z"),
        ]
    )
    runner.sampling_gap()
    raw = previous_rows(tmp_path, "raw_ws")
    events = previous_rows(tmp_path, "book_events")
    assert len(raw) == len(events) == 1
    assert events[0]["raw_ws_sha256"] == raw[0]["sha256"]
    assert "payload" not in events[0] and events[0]["event_index"] == "0"
    assert not runner.needs_resync
    assert any(
        g["gap_type"] == "planned_ws_sampling" for g in previous_rows(tmp_path, "gaps")
    )
    runner.process_events([("ws_message_drop", {"count": 1}, "2026-11-21T12:00:08Z")])
    assert runner.needs_resync
    runner.process_events([("ws_connect", {}, "2026-11-21T12:00:09Z")])
    assert runner.needs_resync
    runner.raw("https://clob.polymarket.com/books", b"[]")
    runner.raw("https://clob.polymarket.com/books", b"[]")
    http = previous_rows(tmp_path, "raw_http")
    assert http[0]["payload_base64"] and http[1]["payload_base64"] == ""
    assert http[1]["payload_omitted_duplicate"] == "True"


def test_public_trade_pool_is_bounded_and_never_overlaps_a_condition(tmp_path):
    fixture, config = prepare(tmp_path, count=5)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    start = time.monotonic()
    clock = Clock()
    transport = PublicClient(
        start + 1,
        config["end_utc"],
        lambda *a: None,
        time.monotonic,
        lambda: clock.epoch + time.monotonic() - start,
    )
    active, peak, lock = set(), [0], threading.Lock()

    def get(url, **params):
        condition = params["condition"]
        with lock:
            assert condition not in active
            active.add(condition)
            peak[0] = max(peak[0], len(active))
        time.sleep(0.03)
        with lock:
            active.remove(condition)
        return {"data": [], "pagination": {"has_more": False}}

    transport.get, transport.books = get, fixture.books
    store = Store(tmp_path, config["pilot_id"], flush_seconds=120)
    runner = Pilot(
        store,
        manifest,
        config,
        "r",
        transport,
        time.monotonic,
        lambda: clock.epoch + time.monotonic() - start,
        lambda n: time.sleep(min(n, 0.005)),
        Socket,
    )
    runner.capture(start + 0.2)
    store.flush()
    assert 2 <= peak[0] <= 4
    assert not active
    assert len(previous_rows(tmp_path, "trade_polls")) == 5


def test_capture_storage_target_ends_early_without_global_stop(tmp_path):
    client, config = prepare(tmp_path)
    config["job_capture_storage_bytes"] = 1
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    store = Store(tmp_path, config["pilot_id"], flush_seconds=120)
    runner = Pilot(
        store,
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.capture(100)
    store.flush()
    assert clock.elapsed < 100
    assert not (tmp_path / "STOP.json").exists()
    assert any(
        g["gap_type"] == "planned_storage_budget"
        for g in previous_rows(tmp_path, "gaps")
    )


def test_budget_counts_old_and_repaired_logger_versions(monkeypatch):
    monkeypatch.delenv("GITHUB_REPOSITORY_OWNER", raising=False)
    rows = [
        dict(
            run_id=version,
            logger_version=version,
            started_at="2026-11-21T12:00:00+00:00",
            budget_reserved_minutes="35",
        )
        for version in ("pilot-0.4.0", "pilot-0.4.1")
    ]
    used, source = budget_usage(
        rows, "2026-11-21T13:00:00Z", request=lambda *a, **k: None
    )
    assert used == 70
    assert source == "runs_log_reserved_minutes_other_workflows_UNKNOWN"


def test_cap_failure_does_not_publish_buffered_references_or_counts(tmp_path):
    client, config = prepare(tmp_path)
    config["raw_cap_bytes"] = (
        sum(
            max(p.stat().st_size, p.stat().st_blocks * 512)
            for p in tmp_path.rglob("*")
            if p.is_file()
        )
        + 16384
    )
    config_path = tmp_path / "cap-config.json"
    config_path.write_text(json.dumps(config))
    clock = Clock()

    class LargeFrame(Socket):
        def start(self):
            super().start()
            self.events.append(
                (
                    "frame",
                    json.dumps(
                        dict(
                            event_type="price_change",
                            market="c0",
                            extra=hashlib.shake_256(b"raw").hexdigest(30000),
                        )
                    ),
                    "2026-11-21T12:00:05Z",
                )
            )

    result = pilot(
        tmp_path,
        config_path=config_path,
        minutes=0.1,
        client=client,
        socket_factory=LargeFrame,
        clock=clock.mono,
        wall=clock.wall,
        sleep=clock.sleep,
    )
    assert result["status"] == "stopped"
    assert not previous_rows(tmp_path, "raw_ws")
    assert not previous_rows(tmp_path, "book_events")
    assert result["discarded_row_counts"]["raw_ws"] == 1
    assert result["discarded_row_counts"]["book_events"] == 1
    assert result["coverage_tokens_with_quotes"] == []
    for table in set(result["row_counts"]) | set(result["discarded_row_counts"]):
        persisted = [
            row
            for row in previous_rows(tmp_path, table)
            if row["run_id"] == result["run_id"]
        ]
        assert result["row_counts"].get(table, 0) == len(persisted)

    store = Store(tmp_path / "terminal", "p", cap=16384, flush_seconds=120)
    row = dict(
        collected_at="2026-11-21T12:00:05Z",
        payload=hashlib.shake_256(b"raw").hexdigest(30000),
    )
    store.write("raw_ws", [row], "r")
    store.write(
        "book_events",
        [dict(collected_at=row["collected_at"], raw_ws_sha256="a" * 64)],
        "r",
    )
    with pytest.raises(StopPilot):
        store.flush()
    with pytest.raises(StopPilot):
        store.write("book_events", [row], "r")
    store.flush()
    assert previous_rows(tmp_path / "terminal", "book_events") == []
    store.write(
        "gaps",
        [dict(collected_at=row["collected_at"], reason="cap")],
        "r",
        control=True,
    )
    assert store.counts == {"gaps": 1}


@pytest.mark.parametrize("status", [403, 429])
def test_global_http_stop_prevents_other_workers_from_fetching_more_pages(
    tmp_path, monkeypatch, status
):
    _, config = prepare(tmp_path, count=2)
    config["trade_page_size"] = 1
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    transport = PublicClient(
        100, config["end_utc"], lambda *a: None, clock.mono, clock.wall, clock.sleep
    )
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        transport,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    runner.last_poll["c1"] = "2026-11-21T11:59:00Z"
    first_dispatched, stopped = threading.Event(), threading.Event()
    calls = []

    def request(method, url, **kwargs):
        params = kwargs["params"]
        calls.append(dict(params))
        response = requests.Response()
        if params["condition"] == "c0":
            assert first_dispatched.wait(2)
            response.status_code = status
            response._content = b"{}"
        else:
            first_dispatched.set()
            assert stopped.wait(2)
            response.status_code = 200
            data = (
                []
                if params.get("cursor")
                else [
                    dict(
                        condition_id="c1",
                        token_id="t1",
                        timestamp=clock.wall() - 1,
                        side="BUY",
                        size=1,
                        price=0.5,
                    )
                ]
            )
            response._content = json.dumps(
                dict(
                    data=data, pagination=dict(has_more=bool(data), next_cursor="next")
                )
            ).encode()
        return response

    monkeypatch.setattr(requests, "Session", lambda: SimpleNamespace(request=request))

    def stopping_poll():
        try:
            runner.trades("c0")
        finally:
            stopped.set()

    with ThreadPoolExecutor(max_workers=2) as pool:
        other = pool.submit(runner.trades, "c1")
        stopper = pool.submit(stopping_poll)
        with pytest.raises(StopPilot):
            stopper.result(timeout=3)
        with pytest.raises(StopPilot):
            other.result(timeout=3)
    assert len([c for c in calls if c["condition"] == "c0"]) == (
        1 if status == 403 else 2
    )
    assert len([c for c in calls if c["condition"] == "c1"]) == 1
    assert len(previous_rows(tmp_path, "fills")) == 1
    poll = next(
        p for p in previous_rows(tmp_path, "trade_polls") if p["condition_id"] == "c1"
    )
    assert poll["pages_fetched"] == "1"
    assert poll["possibly_truncated"] == "True"
    assert poll["failed_page"] == "2"
    with pytest.raises(StopPilot):
        transport.get("https://data-api.polymarket.com/v2/trades", condition="c1")


def test_global_stop_interrupts_retry_backoff():
    clock = Clock()
    transport = PublicClient(
        100,
        load_config()["end_utc"],
        lambda *a: None,
        clock.mono,
        clock.wall,
        clock.sleep,
    )
    calls = []

    def request(*a, **k):
        calls.append(k)
        raise requests.Timeout()

    def pause(seconds):
        if seconds:
            transport.stop("other_worker_stopped")

    transport.session.request, transport.sleep = request, pause
    with pytest.raises(StopPilot, match="other_worker_stopped"):
        transport.get("https://data-api.polymarket.com/v2/trades", condition="c0")
    assert len(calls) == 1


def test_array_sampling_preserves_raw_mixed_frames_and_original_event_indices(tmp_path):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    change = dict(event_type="price_change", market="c0", price_changes=[])
    book = dict(event_type="book", asset_id="t0", bids=[], asks=[])
    trade = dict(event_type="last_trade_price", asset_id="t0", price=".5")
    first, second = (
        json.dumps([change, book, change], indent=2),
        json.dumps([change, trade], indent=2),
    )
    runner.process_events(
        [
            ("frame", first, "2026-11-21T12:00:05Z"),
            ("frame", second, "2026-11-21T12:00:06Z"),
            ("frame", json.dumps([change]), "2026-11-21T12:00:07Z"),
        ]
    )
    runner.sampling_gap()
    raw = previous_rows(tmp_path, "raw_ws")
    assert [r["payload"] for r in raw] == [first, second]
    events = previous_rows(tmp_path, "book_events")
    assert [(e["event_type"], e["event_index"]) for e in events] == [
        ("price_change", "0"),
        ("last_trade_price", "1"),
    ]
    by_sha = {r["sha256"]: json.loads(r["payload"]) for r in raw}
    assert all(
        by_sha[e["raw_ws_sha256"]][int(e["event_index"])]["event_type"]
        == e["event_type"]
        for e in events
    )
    assert len(previous_rows(tmp_path, "quotes")) == 1
    reason = json.loads(previous_rows(tmp_path, "gaps")[0]["reason"])
    assert reason["frames_not_retained"] == 1
    assert reason["price_change_events_not_selected"] == 3
    assert not runner.needs_resync
    runner.process_events([("frame", json.dumps([change]), "2026-11-21T12:00:15Z")])
    assert len(previous_rows(tmp_path, "book_events")) == 3


@pytest.mark.parametrize("events, malformed", [([], False), ([42], True)])
def test_array_sampling_preserves_empty_and_malformed_frames(
    tmp_path, events, malformed
):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    payload = json.dumps(events)
    runner.process_events([("frame", payload, "2026-11-21T12:00:05Z")])
    assert previous_rows(tmp_path, "raw_ws")[0]["payload"] == payload
    assert runner.needs_resync is malformed


@pytest.mark.parametrize("malformed_first", [True, False])
def test_sampler_reserves_slots_only_after_normalization(tmp_path, malformed_first):
    client, config = prepare(tmp_path)
    manifest, _ = frozen_roster(tmp_path, config["pilot_id"])
    clock = Clock()
    runner = Pilot(
        Store(tmp_path, config["pilot_id"]),
        manifest,
        config,
        "r",
        client,
        clock.mono,
        clock.wall,
        clock.sleep,
        Socket,
    )
    change = dict(event_type="price_change", market="c0", price_changes=[])
    events = [42, change] if malformed_first else [change, 42]
    runner.process_events([("frame", json.dumps(events), "2026-11-21T12:00:05Z")])
    assert ("c0" in runner.ws_sample_at) is not malformed_first
    runner.process_events([("frame", json.dumps([change]), "2026-11-21T12:00:06Z")])
    kept = previous_rows(tmp_path, "book_events")
    assert len(kept) == 1
    assert kept[0]["collected_at"] == (
        "2026-11-21T12:00:06Z" if malformed_first else "2026-11-21T12:00:05Z"
    )
    assert runner.needs_resync
