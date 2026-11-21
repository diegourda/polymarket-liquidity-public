import json
import gzip
import hashlib

import pytest

from pmliq.roster import digest, roster, select_roster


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
            assert url.endswith("/markets") and "offset" not in params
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
    assert gzip.decompress(snapshot_path.read_bytes()) == client.last_response_bytes
    assert (
        hashlib.sha256(client.last_response_bytes).hexdigest()
        == manifest["raw_snapshot_sha256"]
    )
    assert json.loads(gzip.decompress(snapshot_path.read_bytes())) == markets
    assert client.calls == 1
    with pytest.raises(FileExistsError):
        roster(tmp_path, "fixture", client=client)
    assert client.calls == 1
