import gzip
import hashlib
import io
import json
import tarfile

from scripts.reproduce_counts import (
    Problems,
    audit,
    captures,
    shard_members,
    verify_release,
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_shard(directory, members, listed=None, tamper=None):
    """Tar `members` ({tar name: bytes}), manifest them under `listed` paths,
    and store `tamper` bytes in place of the manifested ones."""
    directory.mkdir(exist_ok=True)
    shard = directory / "s.tar"
    with tarfile.open(shard, "w") as tar:
        for name, raw in members.items():
            body = (tamper or {}).get(name, raw)
            info = tarfile.TarInfo(name)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    listed = listed or {name: name for name in members}
    manifest = {
        "shard": shard.name,
        "shard_sha256": sha(shard.read_bytes()),
        "shard_bytes": shard.stat().st_size,
        "files": [
            {"path": path, "sha256": sha(members[name]), "bytes": len(members[name])}
            for name, path in listed.items()
        ],
    }
    (directory / "s.json").write_text(json.dumps(manifest))
    return manifest


def test_verified_members_map_first_directory_prefix(tmp_path):
    raw = gzip.compress(b"trade_key\nk1\n")
    write_shard(
        tmp_path / "rel",
        {"./fills/a.csv.gz": raw, "data-b/fills/b.csv.gz": raw},
        {
            "./fills/a.csv.gz": "data/fills/a.csv.gz",
            "data-b/fills/b.csv.gz": "data-b/fills/b.csv.gz",
        },
    )
    problems = Problems()
    got = [path for _, path, _ in shard_members(tmp_path / "rel", problems)]
    assert got == ["data/fills/a.csv.gz", "data-b/fills/b.csv.gz"]
    assert problems == []


def test_tampered_member_is_reported_and_not_counted(tmp_path):
    write_shard(tmp_path / "rel", {"x": b"good"}, tamper={"x": b"evil"})
    problems = Problems()
    assert list(shard_members(tmp_path / "rel", problems)) == []
    assert [p["problem"] for p in problems] == ["member size or sha256 differs"]


def test_unmanifested_member_and_asset_are_reported(tmp_path):
    directory = tmp_path / "rel"
    write_shard(directory, {"x": b"a", "y": b"b"}, {"x": "x"})
    (directory / "stray.tar").write_bytes(b"")
    problems = Problems()
    assert [p for _, p, _ in shard_members(directory, problems)] == ["x"]
    assert sorted(p["problem"] for p in problems) == [
        "asset not covered by a manifest",
        "tar member not in manifest",
    ]


def test_release_digest_mismatch_is_reported(tmp_path):
    (tmp_path / "a.bin").write_bytes(b"abc")
    release = {
        "assets": [{"name": "a.bin", "size": 3, "digest": "sha256:" + sha(b"abd")}]
    }
    problems = Problems()
    assert verify_release(tmp_path, release, problems)["digests_verified"] == 0
    assert problems[0]["problem"] == "sha256 differs from release"


def test_audit_compares_decimals_at_reported_precision():
    results = {
        "pilot": {"summed_capture_seconds": 54770.789949, "run_manifests": 32},
        "postchange": {},
        "releases": {},
        "baselines": {"by_poll": {"p": {"reward_rows": 8500, "books": 17000}}},
    }
    status = {(r["count"]): r["status"] for r in audit(results)}
    assert status["pilot summed capture seconds"] == "reproduced"
    assert status["pilot run manifests"] == "MISMATCH"
    assert status["post-change distinct fills"] == "MISMATCH"


def test_capture_tar_without_manifest_is_reported(tmp_path):
    directory = tmp_path / "rel"
    write_shard(directory, {"x": b"a"})
    (directory / "rwc-orphan.tar").write_bytes(b"")
    problems = Problems()
    assert captures(directory, problems)["windows"] == 1
    assert [(p["where"], p["problem"]) for p in problems] == [
        ("rel/rwc-orphan.tar", "asset not covered by a manifest")
    ]
