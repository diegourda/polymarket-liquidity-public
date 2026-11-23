"""Observed source-presence transitions, never inferred lifecycle decisions."""

from bisect import bisect_right
import base64
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from .pilot_archive import records
from .pilot_io import utc_seconds


FIELDS = ("closed", "active", "umaResolutionStatus", "endDate", "acceptingOrders")
GAMMA = "https://gamma-api.polymarket.com/markets"
BOOKS = "https://clob.polymarket.com/books"


def reason(fields):
    if fields.get("closed") is True:
        return "gamma_reported_closed"
    if fields.get("active") is False:
        return "gamma_reported_inactive"
    if fields.get("acceptingOrders") is False:
        return "gamma_reported_not_accepting_orders"
    if fields.get("umaResolutionStatus") == "proposed":
        return "resolution_proposed"
    return "unknown"


class RosterStatus:
    def __init__(self, root, pilot_id, tokens, emit):
        self.root, self.pilot_id, self.tokens, self.emit = root, pilot_id, tokens, emit
        self.markets = {}
        for token, market in tokens.items():
            state = self.markets.setdefault(
                market["condition_id"],
                dict(
                    gamma={},
                    books={},
                    token_presence={},
                    reported={},
                    last_gamma_fields={k: None for k in FIELDS},
                    last_gamma_observed_at=None,
                    last_gamma_raw_sha256=None,
                ),
            )
            state["token_presence"][token] = None
        self.covered_runs = set()
        self.checkpoint_at = None
        self.loaded = False

    def load(self):
        if self.loaded:
            return
        self.loaded = True
        snapshots = [
            r
            for r, _ in records(self.root, "roster_status_state")
            if r["pilot_id"] == self.pilot_id
        ]
        if snapshots:
            latest = max(snapshots, key=lambda r: utc_seconds(r["collected_at"]))
            saved = json.loads(latest["state"])
            if saved["version"] != 1:
                raise ValueError("Unknown roster status state version")
            for condition in self.markets.keys() & saved["markets"].keys():
                self.markets[condition] = saved["markets"][condition]
            self.covered_runs = set(saved["covered_runs"])
            self.checkpoint_at = latest["collected_at"]
        self.seed()

    def restore_transition(self, row):
        state = self.markets[row["condition_id"]]
        present = row["present"] == "True"
        missing = json.loads(row["missing_token_ids"])
        state[row["source"]] = dict(
            present=present,
            missing=missing,
            first_unobserved_at=row["first_unobserved_at"] or None,
            first_unobserved_raw_sha256=row["first_unobserved_raw_sha256"] or None,
        )
        state["reported"][row["source"]] = dict(
            present=present, missing=missing, at=row["collected_at"]
        )
        if row["source"] == "books":
            for token, prior in state["token_presence"].items():
                if token in missing:
                    state["token_presence"][token] = False
                elif present or prior is False:
                    state["token_presence"][token] = True
        last_gamma_at = row["last_gamma_observed_at"] or None
        if last_gamma_at and (
            state["last_gamma_observed_at"] is None
            or utc_seconds(last_gamma_at) > utc_seconds(state["last_gamma_observed_at"])
        ):
            state.update(
                last_gamma_fields=json.loads(row["last_gamma_fields"]),
                last_gamma_observed_at=last_gamma_at,
                last_gamma_raw_sha256=row["last_gamma_raw_sha256"] or None,
            )

    def seed(self):
        refs = defaultdict(list)
        gamma_payloads = {}
        available = {
            p.name.split("-", 1)[0]
            for table in ("raw_http", "markets", "quotes", "gaps")
            for p in Path(self.root).glob(f"{table}/date=*/*.csv.gz")
        }
        runs = available - self.covered_runs
        for row, ref in records(self.root, "raw_http", available - self.covered_runs):
            if row["run_id"] in self.covered_runs or row["pilot_id"] != self.pilot_id:
                continue
            runs.add(row["run_id"])
            if row["source"] in (GAMMA, BOOKS):
                refs[(row["run_id"], row["source"])].append(
                    dict(at=row["collected_at"], sha=row["sha256"], ref=ref)
                )
            if row["source"] == GAMMA and row.get("payload_base64"):
                content = base64.b64decode(row["payload_base64"])
                if hashlib.sha256(content).hexdigest() != row["sha256"]:
                    raise ValueError("Archived Gamma payload checksum mismatch")
                try:
                    body = json.loads(content)
                except ValueError:
                    continue
                if isinstance(body, list) and all(
                    isinstance(m, dict) and m.get("conditionId") for m in body
                ):
                    gamma_payloads[row["sha256"]] = {
                        m["conditionId"]: {k: m.get(k) for k in FIELDS} for m in body
                    }
        for values in refs.values():
            values.sort(key=lambda r: utc_seconds(r["at"]))

        def observation(row, source, fallback):
            values = refs[(row["run_id"], source)]
            i = bisect_right(
                [utc_seconds(r["at"]) for r in values], utc_seconds(row["collected_at"])
            )
            return (
                values[i - 1]
                if i
                else dict(at=row["collected_at"], sha=None, ref=fallback)
            )

        events = {}
        if len(self.markets) > 100:
            for (run_id, source), observations in refs.items():
                if source != GAMMA:
                    continue
                for obs in observations:
                    for condition, fields in gamma_payloads.get(obs["sha"], {}).items():
                        if condition in self.markets:
                            events[(obs["at"], "gamma_fields", condition)] = (
                                condition,
                                fields,
                                obs,
                            )
        for row, ref in records(self.root, "markets", runs):
            if row.get("pilot_id") != self.pilot_id:
                continue
            condition = row.get("condition_id")
            if condition in self.markets and row.get("gamma"):
                obs = observation(row, GAMMA, ref)
                gamma = json.loads(row["gamma"])
                if len(self.markets) > 100:
                    matches = [
                        r
                        for r in refs[(row["run_id"], GAMMA)]
                        if utc_seconds(r["at"]) <= utc_seconds(row["collected_at"])
                        and condition in gamma_payloads.get(r["sha"], {})
                    ]
                    if matches:
                        obs = matches[-1]
                events[(obs["at"], "gamma", condition)] = (condition, gamma, obs)
        for row, ref in records(self.root, "quotes", runs):
            if row.get("pilot_id") != self.pilot_id:
                continue
            if (
                row.get("source") in ("rest_checkpoint", "rest_fallback")
                and row.get("token_id") in self.tokens
            ):
                obs = observation(row, BOOKS, ref)
                events[(obs["at"], "books", row["token_id"])] = (
                    row["token_id"],
                    True,
                    obs,
                )
        for row, ref in records(self.root, "gaps", runs):
            if row.get("pilot_id") != self.pilot_id:
                continue
            if (
                row.get("gap_type") == "metadata_missing"
                and row["reason"] in self.markets
            ):
                obs = observation(row, GAMMA, ref)
                events[(obs["at"], "gamma", row["reason"])] = (row["reason"], None, obs)
            elif (
                row.get("reason") == "book_absent_from_batch"
                and row.get("token_id") in self.tokens
            ):
                obs = observation(row, BOOKS, ref)
                events[(obs["at"], "books", row["token_id"])] = (
                    row["token_id"],
                    False,
                    obs,
                )
        successful_gamma = {
            (value[2]["at"], value[2]["sha"]): value[2]
            for key, value in events.items()
            if key[1] == "gamma"
        }
        for (_, sha), obs in successful_gamma.items():
            if sha in gamma_payloads and len(self.markets) <= 100:
                for condition in self.markets:
                    events[(obs["at"], "gamma", condition)] = (
                        condition,
                        gamma_payloads[sha].get(condition),
                        obs,
                    )
        for row, ref in records(self.root, "roster_status"):
            if (
                row["pilot_id"] == self.pilot_id
                and row["condition_id"] in self.markets
                and (
                    self.checkpoint_at is None
                    or utc_seconds(row["collected_at"])
                    > utc_seconds(self.checkpoint_at)
                )
            ):
                events[(row["collected_at"], "transition", ref)] = (row, None, None)
        batches = {}
        for key, (identity, present, obs) in list(events.items()):
            if key[1] == "books":
                batch_key = (obs["at"], "books", obs["ref"])
                requested, returned, _ = batches.setdefault(batch_key, ([], set(), obs))
                requested.append(identity)
                if present:
                    returned.add(identity)
                del events[key]
        events.update(batches)
        for (_, source, _), (identity, value, obs) in sorted(
            events.items(), key=lambda item: (utc_seconds(item[0][0]), *item[0][1:])
        ):
            if source == "gamma":
                self.gamma(identity, value, obs, report=False)
            elif source == "gamma_fields":
                self.markets[identity].update(
                    last_gamma_fields=value,
                    last_gamma_observed_at=obs["at"],
                    last_gamma_raw_sha256=obs["sha"],
                )
            elif source == "transition":
                self.restore_transition(identity)
            else:
                self.books(identity, value, obs, report=False)
        self.covered_runs.update(runs)

    def gamma(self, condition, value, obs, report=True):
        state = self.markets[condition]
        if value is not None:
            state.update(
                last_gamma_fields={k: value.get(k) for k in FIELDS},
                last_gamma_observed_at=obs["at"],
                last_gamma_raw_sha256=obs["sha"],
            )
        self.observe(condition, "gamma", value is not None, [], obs, report)

    def books(self, requested, returned, obs, report=True):
        conditions = set()
        for token in requested:
            condition = self.tokens[token]["condition_id"]
            self.markets[condition]["token_presence"][token] = token in returned
            conditions.add(condition)
        for condition in sorted(conditions):
            presence = self.markets[condition]["token_presence"]
            missing = sorted(t for t, value in presence.items() if value is False)
            present = (
                False
                if missing
                else (True if all(v is True for v in presence.values()) else None)
            )
            if present is not None:
                self.observe(condition, "books", present, missing, obs, report)

    def observe(self, condition, source, present, missing, obs, report):
        state = self.markets[condition]
        old = state[source]
        if present:
            first_at, first_sha = None, None
        elif old.get("present") is False:
            first_at, first_sha = (
                old["first_unobserved_at"],
                old["first_unobserved_raw_sha256"],
            )
        else:
            first_at, first_sha = obs["at"], obs["sha"]
        state[source] = dict(
            present=present,
            missing=missing,
            first_unobserved_at=first_at,
            first_unobserved_raw_sha256=first_sha,
        )
        if not report:
            return
        prior = state["reported"].get(source)
        signature = dict(present=present, missing=missing, at=obs["at"])
        if prior is None and present:
            state["reported"][source] = signature
            return
        if prior and (prior["present"], prior["missing"]) == (present, missing):
            return
        transition = (
            "reappearance"
            if present or (prior and set(missing) < set(prior["missing"]))
            else "absence"
        )
        fields = state["last_gamma_fields"]
        self.emit(
            dict(
                collected_at=obs["at"],
                condition_id=condition,
                source=source,
                transition=transition,
                present=present,
                missing_token_ids=json.dumps(missing),
                first_unobserved_at=first_at,
                first_unobserved_at_unknown=first_at is None,
                first_unobserved_raw_sha256=first_sha,
                first_unobserved_raw_sha256_unknown=first_sha is None,
                raw_sha256=obs["sha"],
                raw_sha256_unknown=obs["sha"] is None,
                last_gamma_fields=json.dumps(fields, sort_keys=True),
                last_gamma_unknown_fields=json.dumps(
                    [k for k in FIELDS if fields[k] is None]
                ),
                last_gamma_observed_at=state["last_gamma_observed_at"],
                last_gamma_observed_at_unknown=state["last_gamma_observed_at"] is None,
                last_gamma_raw_sha256=state["last_gamma_raw_sha256"],
                last_gamma_raw_sha256_unknown=state["last_gamma_raw_sha256"] is None,
                reason=reason(fields),
                reason_basis="last_observed_gamma",
            )
        )
        state["reported"][source] = signature

    def checkpoint(self, run_id):
        return json.dumps(
            dict(
                version=1,
                markets=self.markets,
                covered_runs=sorted(self.covered_runs | {run_id}),
            ),
            sort_keys=True,
        )
