import base64
import hashlib
import json

import pytest

from pmliq.history import previous_rows
from pmliq.pilot_io import Store
from pmliq.pilot_roster_status import BOOKS, FIELDS, GAMMA, RosterStatus, reason


PILOT = "public-20261121"
TOKENS = {"yes": {"condition_id": "c"}, "no": {"condition_id": "c"}}


def observation(at, sha=None):
    return dict(at=f"2026-11-21T12:{at}+00:00", sha=sha)


def test_large_raw_only_pages_preserve_last_gamma_before_absence(tmp_path):
    store = Store(tmp_path, PILOT)
    run = "a" * 32
    tokens = {f"t{i}": {"condition_id": f"c{i}"} for i in range(101)}
    shas = {}
    for at, indices in [("00:00", range(100)), ("00:01", range(100, 101))]:
        body = json.dumps(
            [
                dict(
                    conditionId=f"c{i}",
                    active=True,
                    closed=False,
                    umaResolutionStatus="proposed",
                    acceptingOrders=True,
                )
                for i in indices
            ]
        ).encode()
        sha = hashlib.sha256(body).hexdigest()
        shas[at] = sha
        store.write(
            "raw_http",
            [
                dict(
                    run_id=run,
                    pilot_id=PILOT,
                    collected_at=observation(at)["at"],
                    source=GAMMA,
                    sha256=sha,
                    payload_base64=base64.b64encode(body).decode(),
                )
            ],
            run,
        )
    assert previous_rows(tmp_path, "markets") == []
    assert previous_rows(tmp_path, "roster_status_state") == []
    emitted = []
    status = RosterStatus(tmp_path, PILOT, tokens, emitted.append)
    status.load()
    assert emitted == []
    for condition, at in [("c0", "00:00"), ("c100", "00:01")]:
        status.gamma(condition, None, observation("01:00", "absent"))
        row = emitted[-1]
        assert json.loads(row["last_gamma_fields"])["active"] is True
        assert json.loads(row["last_gamma_fields"])["acceptingOrders"] is True
        assert row["last_gamma_observed_at"] == observation(at)["at"]
        assert row["last_gamma_raw_sha256"] == shas[at]
        assert row["first_unobserved_at"] == observation("01:00")["at"]
        assert row["reason"] == "resolution_proposed"
    assert status.markets["c99"]["gamma"] == {}


def test_seed_earliest_successful_observations_and_carry_state(tmp_path):
    store = Store(tmp_path, PILOT)
    old = "a" * 32

    def save(table, rows, run=old):
        store.write(table, [dict(run_id=run, pilot_id=PILOT, **r) for r in rows], run)

    save(
        "raw_http",
        [
            dict(collected_at=f"2026-11-21T12:{at}+00:00", source=source, sha256=sha)
            for at, source, sha in [
                ("00:00", GAMMA, "present"),
                ("01:00", GAMMA, "absent"),
                ("01:01", BOOKS, "books"),
            ]
        ],
    )
    save(
        "markets",
        [
            dict(
                collected_at="2026-11-21T12:00:20+00:00",
                condition_id="c",
                gamma=json.dumps(
                    dict(umaResolutionStatus="proposed", active=True, closed=False)
                ),
            )
        ],
    )
    save(
        "gaps",
        [
            dict(
                collected_at="2026-11-21T12:01:30+00:00",
                gap_type="metadata_missing",
                reason="c",
                token_id="",
            ),
            *[
                dict(
                    collected_at="2026-11-21T12:01:02+00:00",
                    gap_type="missed_poll",
                    reason="book_absent_from_batch",
                    token_id=t,
                )
                for t in TOKENS
            ],
        ],
    )
    emitted = []

    def emit(row):
        emitted.append(row)
        save("roster_status", [row], "b" * 32)

    status = RosterStatus(tmp_path, PILOT, TOKENS, emit)
    status.load()
    assert not emitted
    status.gamma("c", None, observation("02:00", "now-gamma"))
    status.books(list(TOKENS), set(), observation("02:01", "now-books"))
    assert [r["source"] for r in emitted] == ["gamma", "books"]
    assert emitted[0]["first_unobserved_at"] == observation("01:00")["at"]
    assert emitted[1]["first_unobserved_at"] == observation("01:01")["at"]
    assert emitted[0]["first_unobserved_raw_sha256"] == "absent"
    assert emitted[0]["last_gamma_raw_sha256"] == "present"
    assert emitted[0]["reason"] == "resolution_proposed"
    assert emitted[0]["reason_basis"] == "last_observed_gamma"
    save(
        "roster_status_state",
        [
            dict(
                collected_at=observation("02:10")["at"],
                state=status.checkpoint("b" * 32),
            )
        ],
    )
    following = []
    next_job = RosterStatus(tmp_path, PILOT, TOKENS, following.append)
    next_job.load()
    next_job.gamma("c", None, observation("03:00"))
    next_job.books(list(TOKENS), set(), observation("03:00"))
    assert following == []
    next_job.books(["yes"], {"yes"}, observation("03:10"))
    assert following[-1]["transition"] == "reappearance"
    assert following[-1]["present"] is False
    assert json.loads(following[-1]["missing_token_ids"]) == ["no"]
    next_job.books(["no"], {"no"}, observation("03:20"))
    assert following[-1]["present"] is True
    assert following[-1]["first_unobserved_at"] is None
    next_job.gamma("c", {"active": True}, observation("03:30"))
    assert following[-1]["source"] == "gamma"
    assert following[-1]["transition"] == "reappearance"
    assert len(previous_rows(tmp_path, "roster_status")) == 2


def test_nulls_requested_tokens_and_no_initial_presence_record(tmp_path):
    emitted = []
    tokens = {**TOKENS, "other": {"condition_id": "other-condition"}}
    status = RosterStatus(tmp_path, PILOT, tokens, emitted.append)
    status.load()
    status.gamma("c", {}, observation("00:00"))
    assert emitted == []
    status.gamma("c", None, observation("00:10"))
    row = emitted.pop()
    assert json.loads(row["last_gamma_fields"]) == dict.fromkeys(FIELDS)
    assert set(json.loads(row["last_gamma_unknown_fields"])) == set(FIELDS)
    assert row["last_gamma_raw_sha256"] is None
    assert row["last_gamma_raw_sha256_unknown"] is True
    assert row["reason"] == "unknown"
    status.books(["yes"], {"yes"}, observation("00:20"))
    assert emitted == []
    status.books(["no"], set(), observation("00:30"))
    assert len(emitted) == 1
    assert emitted[0]["condition_id"] == "c"
    assert json.loads(emitted[0]["missing_token_ids"]) == ["no"]
    assert status.markets["other-condition"]["token_presence"]["other"] is None


def test_reason_uses_explicit_fields_not_expiry():
    assert reason({"endDate": "2000-01-01T00:00:00Z"}) == "unknown"
    assert reason({"closed": None, "active": None}) == "unknown"
    assert reason({"closed": True}) == "gamma_reported_closed"
    assert reason({"active": False}) == "gamma_reported_inactive"
    assert reason({"acceptingOrders": False}) == "gamma_reported_not_accepting_orders"


def test_endpoint_failures_are_not_historical_absence_evidence(tmp_path):
    store = Store(tmp_path, PILOT)
    store.write(
        "raw_http",
        [
            dict(
                run_id="a" * 32,
                pilot_id=PILOT,
                collected_at=observation("00:00")["at"],
                source=GAMMA,
                sha256="failed",
            )
        ],
        "a" * 32,
    )
    store.write(
        "gaps",
        [
            dict(
                run_id="a" * 32,
                pilot_id=PILOT,
                collected_at=observation("00:01")["at"],
                gap_type="endpoint_error",
                reason="metadata_start:HTTPError",
                token_id="",
            )
        ],
        "a" * 32,
    )
    status = RosterStatus(tmp_path, PILOT, TOKENS, lambda r: None)
    status.load()
    assert status.markets["c"]["gamma"] == {}


def test_full_successful_gamma_replay_and_duplicate_payload_times(tmp_path):
    store = Store(tmp_path, PILOT)
    run = "a" * 32

    def save(table, row):
        store.write(table, [dict(run_id=run, pilot_id=PILOT, **row)], run)

    other = dict(conditionId="other", active=True)
    present = dict(conditionId="c", umaResolutionStatus="proposed", closed=False)
    for at, body, proof in [
        ("00:00", [present, other], "other"),
        ("01:00", [other], "other"),
        ("02:00", [other], "c"),
    ]:
        content = json.dumps(body).encode()
        save(
            "raw_http",
            dict(
                collected_at=observation(at)["at"],
                source=GAMMA,
                sha256=hashlib.sha256(content).hexdigest(),
                payload_base64=base64.b64encode(content).decode()
                if at != "02:00"
                else None,
            ),
        )
        if proof == "other":
            save(
                "markets",
                dict(
                    collected_at=observation(at)["at"],
                    condition_id="other",
                    gamma=json.dumps(other),
                ),
            )
        else:
            save(
                "gaps",
                dict(
                    collected_at=observation(at)["at"],
                    gap_type="metadata_missing",
                    reason="c",
                ),
            )
    status = RosterStatus(
        tmp_path, PILOT, {**TOKENS, "other": {"condition_id": "other"}}, lambda r: None
    )
    status.load()
    state = status.markets["c"]
    assert state["last_gamma_observed_at"] == observation("00:00")["at"]
    assert state["last_gamma_fields"]["umaResolutionStatus"] == "proposed"
    assert state["gamma"]["first_unobserved_at"] == observation("01:00")["at"]


def test_missing_raw_evidence_keeps_earliest_time_and_unknown_sha(tmp_path):
    store = Store(tmp_path, PILOT)
    store.write(
        "gaps",
        [
            dict(
                run_id="a" * 32,
                pilot_id=PILOT,
                collected_at=observation("00:00")["at"],
                gap_type="metadata_missing",
                reason="c",
            )
        ],
        "a" * 32,
    )
    emitted = []
    status = RosterStatus(tmp_path, PILOT, TOKENS, emitted.append)
    status.load()
    status.gamma("c", None, observation("01:00"))
    assert emitted[0]["first_unobserved_at"] == observation("00:00")["at"]
    assert emitted[0]["first_unobserved_raw_sha256_unknown"] is True


@pytest.mark.parametrize("source", ["gamma", "books"])
@pytest.mark.parametrize("later_evidence", [False, True])
def test_transition_alone_recovers_episode_and_gamma_provenance(
    tmp_path, source, later_evidence
):
    emitted = []
    initial = RosterStatus(tmp_path, PILOT, TOKENS, emitted.append)
    initial.gamma(
        "c", {"umaResolutionStatus": "proposed"}, observation("00:00", "gamma-sha")
    )
    if source == "gamma":
        initial.gamma("c", None, observation("00:10", "absence-sha"))
    else:
        initial.books(list(TOKENS), set(), observation("00:10", "absence-sha"))
    store = Store(tmp_path, PILOT)
    store.write(
        "roster_status", [dict(run_id="a" * 32, pilot_id=PILOT, **emitted[0])], "a" * 32
    )
    if later_evidence:
        row = dict(
            run_id="b" * 32,
            pilot_id=PILOT,
            collected_at=observation("00:30")["at"],
            gap_type="metadata_missing" if source == "gamma" else "missed_poll",
            reason="c" if source == "gamma" else "book_absent_from_batch",
            token_id="yes",
        )
        store.write("gaps", [row], "b" * 32)
    recovered_rows = []
    recovered = RosterStatus(tmp_path, PILOT, TOKENS, recovered_rows.append)
    recovered.load()
    if source == "gamma":
        recovered.gamma("c", None, observation("00:40", "new-sha"))
    else:
        recovered.books(list(TOKENS), set(), observation("00:40", "new-sha"))
    state = json.loads(recovered.checkpoint("c" * 32))["markets"]["c"]
    assert state[source]["first_unobserved_at"] == observation("00:10")["at"]
    assert state[source]["first_unobserved_raw_sha256"] == "absence-sha"
    assert state["last_gamma_observed_at"] == observation("00:00")["at"]
    assert state["last_gamma_raw_sha256"] == "gamma-sha"
    assert state["last_gamma_fields"]["umaResolutionStatus"] == "proposed"
    assert recovered_rows == []


def test_historical_missing_token_swap_is_one_atomic_batch(tmp_path):
    store = Store(tmp_path, PILOT)
    run = "a" * 32
    live = RosterStatus(tmp_path, PILOT, TOKENS, lambda row: None)
    for at, returned, sha in [("00:00", {"yes"}, "first"), ("01:00", {"no"}, "second")]:
        obs = observation(at, sha)
        live.books(list(TOKENS), returned, obs)
        base = dict(run_id=run, pilot_id=PILOT, collected_at=obs["at"])
        store.write("raw_http", [dict(**base, source=BOOKS, sha256=sha)], run)
        store.write(
            "quotes",
            [dict(**base, source="rest_checkpoint", token_id=t) for t in returned],
            run,
        )
        store.write(
            "gaps",
            [
                dict(
                    **base,
                    gap_type="missed_poll",
                    reason="book_absent_from_batch",
                    token_id=t,
                )
                for t in TOKENS
                if t not in returned
            ],
            run,
        )
    replayed = RosterStatus(tmp_path, PILOT, TOKENS, lambda row: None)
    replayed.load()
    assert replayed.markets["c"]["books"] == live.markets["c"]["books"]
    assert (
        replayed.markets["c"]["books"]["first_unobserved_at"]
        == observation("00:00")["at"]
    )
    assert replayed.markets["c"]["books"]["first_unobserved_raw_sha256"] == "first"
