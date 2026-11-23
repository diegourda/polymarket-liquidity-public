"""Forward-only observation evidence, never reconstructed exchange history."""

import hashlib
import json
import threading
import time
import uuid
from datetime import datetime, timezone


CLOCK_ID = uuid.uuid4().hex


def uid():
    return uuid.uuid4().hex


def utc(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


def receipt(wall=time.time, mono_ns=time.monotonic_ns):
    return dict(received_at=utc(wall()), received_mono_ns=mono_ns(), clock_id=CLOCK_ID)


def token_hash(tokens):
    return hashlib.sha256(
        json.dumps(sorted(set(tokens)), separators=(",", ":")).encode()
    ).hexdigest()


class Evidence:
    def __init__(self, runner):
        self.runner = runner
        self.session_id = uid()
        self.connection_id = None
        self.scope = []
        self.scopes = {}
        self.incidents = {}
        self.reserved_incidents = {}
        self.lifecycle = {}
        self.lock = threading.RLock()

    def write(self, table, **row):
        self.runner.write(table, [{**self.runner.base(), **row}])

    def context(self, meta=None):
        meta = meta or {}
        return dict(
            ws_session_id=meta.get("ws_session_id", self.session_id),
            ws_connection_id=meta.get("ws_connection_id", self.connection_id),
            ws_connection_id_unknown=meta.get("ws_connection_id", self.connection_id)
            is None,
            received_at=meta.get("received_at"),
            received_at_unknown=meta.get("received_at") is None,
            received_mono_ns=meta.get("received_mono_ns"),
            received_mono_ns_unknown=meta.get("received_mono_ns") is None,
            clock_id=meta.get("clock_id", CLOCK_ID),
        )

    def ids(self, token=None):
        with self.lock:
            return sorted(
                i
                for i, v in self.incidents.items()
                if token is None or token in v["pending"]
            )

    def incident(self, kind, meta, tokens=None):
        with self.lock:
            row = self.prepare_incident(kind, meta, tokens)
            self.activate_incident(row, meta)
            self.write("ws_incident_events", **row)
            return row["incident_id"]

    def prepare_incident(self, kind, meta, tokens=None):
        with self.lock:
            connection = meta.get("ws_connection_id", self.connection_id)
            scope = set(
                self.scopes.get(connection, self.scope or self.runner.active_tokens())
                if tokens is None
                else tokens
            )
            # A still-open episode absorbs notices on its original connection.
            incident = next(
                (i for i, v in self.incidents.items() if v["connection"] == connection),
                None,
            )
            if incident is None:
                state = "updated" if connection in self.reserved_incidents else "opened"
                incident = self.reserved_incidents.setdefault(connection, uid())
            else:
                state = "updated"
            onset = meta.get("loss_onset_at")
            return dict(
                incident_id=incident,
                event_id=uid(),
                state=state,
                kind=kind,
                affected_token_ids=json.dumps(sorted(scope)),
                origin_connection_id=connection,
                replacement_connection_id=self.connection_id
                if connection != self.connection_id
                else None,
                loss_onset_at=onset,
                loss_onset_mono_ns=meta.get("loss_onset_mono_ns"),
                loss_onset_unknown=onset is None,
                onset_basis=meta.get("onset_basis", "unknown_remote_onset"),
                **self.context(meta),
            )

    def activate_incident(self, row, meta):
        with self.lock:
            incident = row["incident_id"]
            connection = row["origin_connection_id"]
            current = self.incidents.setdefault(
                incident, dict(connection=connection, pending=set(), observed=set())
            )
            current["pending"].update(json.loads(row["affected_token_ids"]))
            self.reserved_incidents.pop(connection, None)
            boundary = meta.get(
                "last_loss_received_mono_ns", meta.get("received_mono_ns")
            )
            previous = current.get("loss_received_mono_ns")
            if boundary is not None and (previous is None or boundary > previous):
                current["loss_received_mono_ns"] = boundary
                current["loss_clock_id"] = meta.get("clock_id", CLOCK_ID)
                current["observed"] = {
                    key for key in current["observed"] if key[1] != "ws_frame_observed"
                }

    def recovery(self, token, kind, meta, request_id=None, sha=None, clear=False):
        with self.lock:
            for incident in self.ids(token):
                if kind == "ws_frame_observed":
                    current = self.incidents[incident]
                    boundary = current.get("loss_received_mono_ns")
                    received = meta.get("received_mono_ns")
                    if (
                        boundary is None
                        or received is None
                        or received <= boundary
                        or meta.get("clock_id", CLOCK_ID)
                        != current.get("loss_clock_id")
                    ):
                        continue
                key = (token, kind, meta.get("ws_connection_id", self.connection_id))
                if key in self.incidents[incident]["observed"] and not clear:
                    continue
                self.write(
                    "ws_token_recovery",
                    incident_id=incident,
                    token_id=token,
                    evidence_kind=kind,
                    request_id=request_id,
                    request_id_unknown=request_id is None,
                    raw_sha256=sha,
                    raw_sha256_unknown=sha is None,
                    recovery_unknown=not clear,
                    **self.context(meta),
                )
                self.incidents[incident]["observed"].add(key)
                if clear:
                    self.incidents[incident]["pending"].discard(token)
                    if not self.incidents[incident]["pending"]:
                        self.write(
                            "ws_incident_events",
                            incident_id=incident,
                            event_id=uid(),
                            state="recovered",
                            kind="collector_resync_cleared",
                            **self.context(meta),
                        )
                        del self.incidents[incident]

    def finish(self):
        for incident in self.ids():
            self.write(
                "ws_incident_events",
                incident_id=incident,
                event_id=uid(),
                state="capture_ended_unrecovered",
                kind="capture_end",
                affected_token_ids=json.dumps(
                    sorted(self.incidents[incident]["pending"])
                ),
                **self.context(),
            )

    def observe_lifecycle(self, condition, gamma, obs):
        values = {
            key: gamma.get(source) if isinstance(gamma.get(source), bool) else None
            for key, source in (
                ("active", "active"),
                ("closed", "closed"),
                ("accepting_orders", "acceptingOrders"),
            )
        }
        status = gamma.get("umaResolutionStatus")
        values["uma_resolution_status"] = status if isinstance(status, str) else None
        values["end_date"] = gamma.get("endDate")
        for name, source in (
            ("closed_time", "closedTime"),
            ("uma_resolution_time", "umaResolutionTime"),
        ):
            raw = gamma.get(source)
            parsed, error = None, None
            if raw is not None:
                try:
                    if not isinstance(raw, str):
                        raise ValueError("expected_timezone_qualified_ISO_string")
                    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        raise ValueError("timezone_unknown")
                    parsed = dt.astimezone(timezone.utc).isoformat()
                except ValueError as exc:
                    error = str(exc)
            values.update(
                {
                    name: parsed,
                    name + "_raw": json.dumps(raw) if raw is not None else None,
                    name + "_source_field": source if source in gamma else None,
                    name + "_parse_error": error,
                }
            )
        previous = self.lifecycle.get(condition)
        if previous and previous[1] == values:
            return
        changes = {
            k: dict(before=previous[1][k], after=v)
            for k, v in values.items()
            if previous and previous[1][k] != v
        }
        observation_id = uid()
        self.write(
            "market_lifecycle",
            observation_id=observation_id,
            condition_id=condition,
            previous_observation_id=previous[0] if previous else None,
            previous_observation_id_unknown=previous is None,
            record_kind="change" if previous else "initial",
            observed_at=obs["at"],
            request_id=obs.get("request_id"),
            request_id_unknown=obs.get("request_id") is None,
            raw_sha256=obs.get("sha"),
            raw_sha256_unknown=obs.get("sha") is None,
            transition_fields=json.dumps(changes, sort_keys=True),
            **values,
            **{
                k + "_unknown": v is None
                for k, v in values.items()
                if not k.endswith(("_raw", "_source_field", "_parse_error"))
            },
        )
        self.lifecycle[condition] = (observation_id, values)
