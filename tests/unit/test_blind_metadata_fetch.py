import base64
import gzip
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO))

import blind_metadata_fetch as fetch  # noqa: E402

from pmliq.event_roster import binary_meta  # noqa: E402

PILOT = "rwc-20261212T0016Z-r1-1"
QUOTE = "0.4242"
VOLUME = "9000.5"
BOOK_ROWS = b"BOOKROW,0.4242,100\n" * 4000
TRADE_ROWS = b"TRADEROW,0.4242,7\n" * 3000


def gamma_market(condition="0xaaa", **overrides):
    market = dict(
        conditionId=condition,
        active=True,
        closed=False,
        outcomes='["Yes", "No"]',
        feesEnabled=True,
        volume24hr=VOLUME,
        clobTokenIds='["1", "2"]',
        bestBid=QUOTE,
        bestAsk=QUOTE,
        spread=QUOTE,
        lastTradePrice=QUOTE,
        liquidityNum=QUOTE,
        events=[dict(id="77", tags=[dict(label="Politics")])],
    )
    market.update(overrides)
    return market


def roster_payload():
    terms = dict(
        rate_per_day=100.0,
        rewards_max_spread=4.5,
        rewards_min_size=50,
        total_daily_rate=100.0,
    )
    return dict(
        pilot_id=PILOT,
        rule_version="reward-change-targeted-v1",
        change_previous_fetched_at="2026-12-11T23:15:16Z",
        change_fetched_at="2026-12-12T00:15:17Z",
        event_counts=dict(treated=1, comparator=1),
        excluded=[dict(condition_id="0xccc", reason="volume_floor_or_invalid")],
        selected=[
            dict(
                condition_id="0xaaa",
                event_role="treated",
                event_family="77",
                stratum="fee",
                category="Politics",
                token_id="1",
                volume24hr=float(VOLUME),
                gamma=gamma_market(),
                event=dict(
                    direction="cut",
                    rate_before=100.0,
                    rate_after=40.0,
                    rate_change=-60.0,
                    abs_rate_change=60.0,
                ),
                reward_terms=terms,
            ),
            dict(
                condition_id="0xbbb",
                event_role="comparator",
                event_family="78",
                stratum="fee",
                category="Sports",
                token_id="3",
                volume24hr=float(VOLUME),
                gamma=gamma_market("0xbbb"),
                reward_terms=terms,
            ),
        ],
    )


def gamma_archive(markets):
    body = base64.b64encode(json.dumps(markets).encode()).decode()
    responses = [
        dict(
            endpoint="https://gamma/markets",
            received_at="2026-12-12T00:16:10Z",
            body_base64=body,
        ),
        dict(
            endpoint="https://gamma/events",
            received_at="2026-12-12T00:16:20Z",
            body_base64="%%",
        ),
    ]
    payload = dict(
        format="pmliq-gamma-snapshot-v2",
        acquisition_status="complete",
        responses=responses,
    )
    return gzip.compress(json.dumps(payload).encode(), mtime=0)


MEMBERS = {
    "data/books/a.csv.gz": BOOK_ROWS,
    f"data/roster/{PILOT}.json": json.dumps(roster_payload()).encode(),
    f"data/roster/{PILOT}.gamma.json.gz": gamma_archive([gamma_market()]),
    "data/trades/t.csv.gz": TRADE_ROWS,
    f"data/configs/{PILOT}.json": json.dumps(
        dict(pilot_id=PILOT, start_utc="2026-12-12T00:16:00Z", raw_cap_bytes=1)
    ).encode(),
    "data/STOP.json": b'{"reason": "x"}',
}
WANTED = {
    "roster": f"data/roster/{PILOT}.json",
    "gamma": f"data/roster/{PILOT}.gamma.json.gz",
    "config": f"data/configs/{PILOT}.json",
}


def build_tar(members=MEMBERS, tar_format=tarfile.GNU_FORMAT):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tar_format) as archive:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    raw = buffer.getvalue()
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        layout = {
            m.name: (m.offset, m.offset_data, m.size) for m in archive.getmembers()
        }
    return raw, layout


class Recorder:
    def __init__(self, raw):
        self.raw, self.ranges = raw, []

    def read(self, start, length):
        self.ranges.append((start, length))
        return self.raw[start : start + length]


def entries(kinds=("roster", "gamma", "config")):
    return {
        kind: dict(
            path=WANTED[kind],
            bytes=len(MEMBERS[WANTED[kind]]),
            sha256=hashlib.sha256(MEMBERS[WANTED[kind]]).hexdigest(),
        )
        for kind in kinds
    }


def test_walk_requests_only_headers_and_wanted_members():
    raw, layout = build_tar()
    source = Recorder(raw)
    found, members = fetch.verified_members(source.read, len(raw), entries())

    assert {kind: found[kind] for kind in WANTED} == {
        k: MEMBERS[p] for k, p in WANTED.items()
    }
    assert members == 5
    headers = {offset for offset, _, _ in layout.values()}
    wanted_data = {layout[path][1:] for path in WANTED.values()}
    for start, length in source.ranges:
        assert (length == fetch.BLOCK and start in headers) or (
            start,
            length,
        ) in wanted_data
    for name in ("data/books/a.csv.gz", "data/trades/t.csv.gz", "data/STOP.json"):
        _, data_start, size = layout[name]
        for start, length in source.ranges:
            assert start + length <= data_start or start >= data_start + size
    assert b"BOOKROW" not in b"".join(found.values())
    assert b"TRADEROW" not in b"".join(found.values())


def test_walk_stops_at_the_last_wanted_member():
    raw, layout = build_tar()
    source = Recorder(raw)
    fetch.verified_members(source.read, len(raw), entries(("roster",)))
    assert max(start for start, _ in source.ranges) < layout["data/trades/t.csv.gz"][0]


def test_walk_reads_posix_prefix_names():
    long_name = "data/" + "d" * 90 + "/" + "f" * 60 + ".json"
    raw, _ = build_tar({long_name: b"{}"}, tarfile.USTAR_FORMAT)
    found, _ = fetch.walk_tar(Recorder(raw).read, len(raw), {long_name})
    assert found == {long_name: b"{}"}


def test_changed_or_missing_member_is_an_error():
    raw, _ = build_tar()
    wrong = entries(("roster",))
    wrong["roster"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="differs from the shard manifest"):
        fetch.verified_members(Recorder(raw).read, len(raw), wrong)
    absent = dict(roster=dict(path="data/roster/other.json", bytes=1, sha256="0" * 64))
    with pytest.raises(ValueError, match="member not found"):
        fetch.verified_members(Recorder(raw).read, len(raw), absent)


def test_misaligned_tar_is_an_error():
    with pytest.raises(ValueError, match="misaligned"):
        fetch.walk_tar(Recorder(b"x" * 2048).read, 2048, {"a"})


def test_roster_projection_keeps_whitelisted_fields_only():
    out = fetch.project_roster(roster_payload())
    text = json.dumps(out)

    assert QUOTE not in text and VOLUME not in text
    treated, comparator = out["selected"]
    assert set(treated) == set(fetch.ROSTER_RECORD) | {"event", "reward_terms"}
    assert set(comparator) == set(fetch.ROSTER_RECORD) | {"reward_terms"}
    assert treated["event"]["rate_after"] == 40.0
    assert treated["reward_terms"]["rewards_min_size"] == 50
    assert out["excluded_reasons"] == {"volume_floor_or_invalid": 1}
    assert {"bestBid", "bestAsk", "spread", "lastTradePrice"} <= set(
        out["gamma_key_names"]
    )
    assert {"gamma", "token_id", "volume24hr"} <= set(out["record_key_names"])


def test_config_projection_is_a_whitelist():
    out = fetch.PROJECTORS["config"](MEMBERS[WANTED["config"]])
    assert out["pilot_id"] == PILOT
    assert set(out) == set(fetch.CONFIG_KEYS)


def test_gamma_archive_is_reduced_to_eligibility_codes():
    markets = [
        gamma_market("0x01"),
        gamma_market("0x02", feesEnabled=False),
        gamma_market("0x03", volume24hr="12"),
        gamma_market("0x04", closed=True),
        gamma_market("0x05", feesEnabled=None),
        gamma_market("0x06", outcomes='["Up", "Down"]'),
        gamma_market("0x07", volume24hr=None),
    ]
    out = fetch.project_gamma(gamma_archive(markets))

    assert out["codes"] == {
        "0x01": "fee",
        "0x02": "no-fee",
        "0x03": "volume_floor_or_invalid",
        "0x04": "inactive_or_closed",
        "0x05": "unknown_fee_flag",
        "0x06": "not_binary_yes_no",
        "0x07": "invalid_gamma_metadata",
    }
    assert out["markets"] == 7
    assert out["received_first"] == out["received_last"] == "2026-12-12T00:16:10Z"
    text = json.dumps(out)
    assert QUOTE not in text and VOLUME not in text and "bestBid" not in text


def test_eligibility_code_agrees_with_the_registered_function():
    cases = [
        gamma_market(),
        gamma_market(feesEnabled=False),
        gamma_market(volume24hr="4999.99"),
        gamma_market(active=False),
        gamma_market(feesEnabled="yes"),
        gamma_market(outcomes='["Yes", "No", "Maybe"]'),
    ]
    for market in cases:
        meta, reason = binary_meta(market)
        assert fetch.eligibility_code(market) == (
            reason if meta is None else meta["stratum"]
        )


def test_eligibility_code_cannot_see_the_token_count():
    market = gamma_market(clobTokenIds='["1", "2", "3"]')
    assert binary_meta(market)[1] == "not_binary_yes_no"
    assert fetch.eligibility_code(market) == "fee"


def test_book_snapshots_are_never_selected_for_download():
    assert fetch.baseline_wanted("rewards-20261212T001517Z.json.gz")
    assert fetch.baseline_wanted("changes-20261212T001517Z.json.gz")
    assert fetch.baseline_wanted("manifest-20261212T001517Z.json")
    assert not fetch.baseline_wanted("books-20261212T001517Z.json.gz")


def test_baselines_are_checked_against_their_poll_manifest(tmp_path):
    stamp = "20261212T001517Z"
    files = {}
    for kind in ("rewards", "changes"):
        raw = gzip.compress(json.dumps(dict(kind=kind)).encode(), mtime=0)
        (tmp_path / f"{kind}-{stamp}.json.gz").write_bytes(raw)
        files[kind] = raw
    rows = [
        dict(
            name=f"{kind}-{stamp}.json.gz",
            bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(),
        )
        for kind, raw in files.items()
    ]
    rows.append(dict(name=f"books-{stamp}.json.gz", bytes=5, sha256="0" * 64))
    (tmp_path / f"manifest-{stamp}.json").write_text(json.dumps(dict(files=rows)))

    result = fetch.verify_baselines(tmp_path)
    assert (result["polls"], result["files_verified"], result["problems"]) == (1, 2, [])

    (tmp_path / f"rewards-{stamp}.json.gz").write_bytes(b"tampered")
    (tmp_path / "changes-20261213T001517Z.json.gz").write_bytes(b"unlisted")
    problems = fetch.verify_baselines(tmp_path)["problems"]
    assert any("differs from" in p for p in problems)
    assert any("in no poll manifest" in p for p in problems)


def test_cache_inside_a_git_work_tree_is_refused():
    assert fetch.inside_git_work_tree(REPO / "not-yet" / "created")
    with pytest.raises(SystemExit, match="outside every git work tree"):
        fetch.main(["--cache", str(REPO / "cache-must-not-exist")])
    assert not (REPO / "cache-must-not-exist").exists()


def test_range_reader_splits_large_reads_and_records_them(monkeypatch):
    reader = fetch.RangeReader(lambda: "https://storage.invalid/asset?sig=1")
    asked = []

    def fake_get(start, length):
        asked.append((start, length))
        return b"\0" * length

    monkeypatch.setattr(reader, "_get", fake_get)
    size = 2 * fetch.CHUNK + 10
    assert len(reader.read(100, size)) == size
    assert asked == [
        (100, fetch.CHUNK),
        (100 + fetch.CHUNK, fetch.CHUNK),
        (100 + 2 * fetch.CHUNK, 10),
    ]
    assert reader.ranges == [(100, size)]
