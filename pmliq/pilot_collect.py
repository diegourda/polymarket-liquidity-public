"""Bounded public acquisition. No book reconstruction or outcome comparisons."""

import base64
import csv
import gzip
import hashlib
import json
import math
import re
import time
import uuid
import threading
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests

from .collect import CLOB, GAMMA, market_category, parse_trade
from .history import previous_rows
from .pilot_budget import allowed, budget_usage
from .pilot_archive import advance_trade_watermark, trade_history
from .pilot_config import DEFAULT_CONFIG, load_config
from .pilot_clock import HTTPDates, sample_clock
from .pilot_io import (
    Deadline,
    JobStorageLimit,
    PublicClient,
    StopPilot,
    Store,
    active_window,
    utc_seconds,
)
from .provenance import provenance
from .pilot_trigger import trigger_provenance
from .pilot_roster_status import RosterStatus
from .pilot_evidence import CLOCK_ID, Evidence, uid
from .roster import decode_snapshot, digest

VERSION = "pilot-0.5.0"


def stamp(wall):
    return datetime.fromtimestamp(wall, timezone.utc).isoformat()


def outcome_tokens(selected):
    result = {}
    for market in selected:
        outcomes, tokens = market["gamma"]["outcomes"], market["gamma"]["clobTokenIds"]
        outcomes = json.loads(outcomes) if isinstance(outcomes, str) else outcomes
        tokens = json.loads(tokens) if isinstance(tokens, str) else tokens
        if (
            len(tokens) != 2
            or len(outcomes) != 2
            or {o.lower() for o in outcomes} != {"yes", "no"}
        ):
            raise ValueError("Frozen market must have both binary outcome tokens")
        for outcome, token in zip(outcomes, tokens):
            token, role = str(token), outcome.lower()
            if token in result or (role == "yes" and token != market["token_id"]):
                raise ValueError("Duplicate token or frozen YES token mismatch")
            result[token] = dict(market, token_id=token, token_role=role)
    return result


def frozen_roster(root, pilot_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", pilot_id):
        raise ValueError("Unsafe pilot ID")
    path = Path(root) / "roster" / f"{pilot_id}.json"
    roster = json.loads(path.read_text())
    if roster["sha256"] != digest(roster["selected"]):
        raise ValueError("Roster list checksum mismatch")
    raw_path = Path(root) / roster["raw_snapshot_path"]
    if raw_path.resolve().parent != path.resolve().parent:
        raise ValueError("Snapshot must be next to roster")
    compressed = raw_path.read_bytes()
    if hashlib.sha256(compressed).hexdigest() != roster["raw_snapshot_gzip_sha256"]:
        raise ValueError("Roster snapshot checksum mismatch")
    raw = gzip.decompress(compressed)
    if (
        hashlib.sha256(raw).hexdigest() != roster["raw_snapshot_sha256"]
        or digest(decode_snapshot(raw)) != roster["snapshot_sha256"]
    ):
        raise ValueError("Roster snapshot checksum mismatch")
    selected = roster["selected"]
    if (
        not selected
        or len(selected) > 60
        or len({m["token_id"] for m in selected}) != len(selected)
    ):
        raise ValueError("Roster must contain 1..60 unique YES tokens")
    return roster, hashlib.sha256(path.read_bytes()).hexdigest()


def top_book(book, limit=20, band=None):
    try:
        width = Decimal(str(band)) if band is not None else None
    except InvalidOperation as exc:
        raise ValueError("Invalid depth band") from exc
    if width is not None and (not width.is_finite() or width < 0):
        raise ValueError("Invalid depth band")
    result = {}
    for side in ("bids", "asks"):
        levels = book.get(side)
        for level in levels if levels is not None else []:
            price, size = float(level["price"]), float(level["size"])
            if not (
                math.isfinite(price)
                and 0 <= price <= 1
                and math.isfinite(size)
                and size >= 0
            ):
                raise ValueError("Invalid book level")
        result[side] = (
            None
            if levels is None
            else sorted(levels, key=lambda x: float(x["price"]), reverse=side == "bids")
        )
    bid = float(result["bids"][0]["price"]) if result["bids"] else None
    ask = float(result["asks"][0]["price"]) if result["asks"] else None
    valid = bid is not None and ask is not None and ask >= bid
    eligible = valid if band is not None else None
    if eligible:
        mid = (
            Decimal(str(result["bids"][0]["price"]))
            + Decimal(str(result["asks"][0]["price"]))
        ) / 2
        result = {
            side: [
                level
                for level in levels
                if abs(Decimal(str(level["price"])) - mid) <= width
            ]
            for side, levels in result.items()
        }
    else:
        result = {
            side: None if levels is None else levels[:limit]
            for side, levels in result.items()
        }
    return dict(
        bids=json.dumps(result["bids"]),
        asks=json.dumps(result["asks"]),
        best_bid=bid,
        best_ask=ask,
        mid=(bid + ask) / 2 if valid else None,
        spread=ask - bid if valid else None,
        book_incomplete=not valid,
        levels_unknown=result["bids"] is None or result["asks"] is None,
        book_crossed=bid is not None and ask is not None and bid > ask,
        book_locked=bid is not None and ask is not None and bid == ask,
        book_timestamp=book.get("timestamp"),
        book_hash=book.get("hash"),
        band_eligibility_unknown=not eligible if band is not None else True,
    )


def settings(gamma, clob, fee):
    # Do not infer fees, rebates or program coverage from category or missing data.
    return dict(
        fees_enabled=gamma.get("feesEnabled"),
        fee_type=gamma.get("feeType"),
        fee_schedule=gamma.get("feeSchedule"),
        token_base_bps=fee.get("base_fee"),
        maker_base_bps=clob.get("maker_base_fee"),
        taker_base_bps=clob.get("taker_base_fee"),
        gamma_maker_bps=gamma.get("makerBaseFee"),
        gamma_taker_bps=gamma.get("takerBaseFee"),
        rewards=clob.get("rewards"),
        clob_rewards=gamma.get("clobRewards"),
        rebate_rate=gamma.get("rebateRate"),
        fee_version=clob.get("fee_version"),
    )


def contract_settings(gamma, clob):
    return dict(
        condition=gamma.get("conditionId"),
        tokens=gamma.get("clobTokenIds"),
        outcomes=gamma.get("outcomes"),
        question=gamma.get("question"),
        description=gamma.get("description"),
        resolution_source=gamma.get("resolutionSource"),
        exchange=clob.get("exchange"),
        exchange_version=clob.get("exchange_version"),
        contract_address=clob.get("contract_address"),
        neg_risk=gamma.get("negRisk"),
    )


class Pilot:
    def __init__(
        self,
        store,
        roster,
        config,
        run_id,
        client,
        clock,
        wall,
        sleep,
        socket_factory,
        mono_ns=time.monotonic_ns,
    ):
        self.store, self.roster, self.config, self.run_id = (
            store,
            roster,
            config,
            run_id,
        )
        self.client, self.clock, self.wall, self.sleep = client, clock, wall, sleep
        self.markets = {m["condition_id"]: m for m in roster["selected"]}
        self.tokens = outcome_tokens(roster["selected"])
        self.counts, self.errors = store.counts, 0
        self.socket_factory, self.socket = socket_factory, None
        self.seen = {
            r["trade_key"]
            for r in previous_rows(store.root, "fills")
            if r.get("trade_key")
        }
        self.last_fee_settings = {}
        self.unknown_fee_settings = set()
        self.last_poll = {}
        (
            self.previous_capture_ends,
            self.previous_capture_end_reasons,
            self.watermark_initial,
        ) = trade_history(store.root, config["pilot_id"], self.markets)
        self.watermark_polls = []
        self.poll_window_unknown = {}
        self.poll_window_reason = {}
        self.last_poll_started = {}
        self.raw_observations = {}
        self.roster_status = RosterStatus(
            store.root,
            config["pilot_id"],
            self.tokens,
            lambda row: self.write(
                "roster_status", [{**self.base(row["collected_at"]), **row}]
            ),
        )
        self.ws_notices = 0
        self.covered_tokens = store.covered_tokens
        self.capture_started_at = None
        self.capture_finished_at = None
        self.ws_resync_tokens = set()
        self.write_lock = threading.RLock()
        self.seen_http = set()
        self.ws_sample_at, self.ws_sample_skips = {}, Counter()
        self.ws_sample_frames_skipped = 0
        self.ws_sample_gap_at = self.clock()
        self.initial_disk_bytes = store.state["raw_bytes"]
        self.global_stop_reason = None
        self.mono_ns = mono_ns
        self.evidence = Evidence(self)
        self.event_context = {}
        self.sampling_context = {}
        self.loss_generation = 0
        self.shutdown_reason = "capture_end"
        self.restore_fee_settings()

    def restore_fee_settings(self):
        latest = {}
        for path in sorted(self.store.root.glob("pilot_fee_regimes/date=*/*.csv.gz")):
            staged = {}
            try:
                with gzip.open(path, "rt", newline="") as handle:
                    for row in csv.DictReader(handle, strict=True):
                        if not row.get("pilot_id"):
                            raise ValueError("missing pilot_id")
                        if row["pilot_id"] != self.config["pilot_id"]:
                            continue
                        token = row["token_id"]
                        observed = utc_seconds(row["collected_at"])
                        current = json.loads(row["new"])
                        if not token or not isinstance(current, dict):
                            raise ValueError("invalid fee-regime settings")
                        if token not in staged or observed >= staged[token][0]:
                            staged[token] = (observed, current)
            except (
                OSError,
                EOFError,
                csv.Error,
                ValueError,
                TypeError,
                KeyError,
                zlib.error,
            ) as exc:
                self.errors += 1
                self.unknown_fee_settings.update(self.tokens)
                self.gap(
                    "metadata_missing",
                    f"fee_regime_history:{path.relative_to(self.store.root)}:{type(exc).__name__};prior_settings_unknown",
                )
            else:
                for token, (observed, current) in staged.items():
                    if token not in latest or observed >= latest[token]:
                        latest[token] = observed
                        self.last_fee_settings[token] = current
        for token in self.unknown_fee_settings:
            self.last_fee_settings.pop(token, None)

    def write(self, table, rows, control=False):
        with self.write_lock:
            self.store.write(table, rows, self.run_id, control=control)
            if table == "trade_polls":
                for row in rows:
                    self.record_trade_poll(row)

    def record_trade_poll(self, row):
        if row.get("condition_id"):
            self.watermark_polls.append(dict(row))

    def trade_watermark_state(self):
        result = dict(self.watermark_initial)
        reasons = {
            condition: self.previous_capture_end_reasons.get(
                condition, "previous_market_poll_end"
            )
            for condition in result
        }
        disk = getattr(self.store, "disk", self.store)
        cutoff = disk.first_discard_at
        for row in list(self.watermark_polls):
            condition = row["condition_id"]
            previous = result.get(condition)
            end = advance_trade_watermark(previous, row, cutoff)
            if end is not None:
                result[condition] = end
                if end != previous:
                    reasons[condition] = "previous_market_poll_end"
        return result, reasons

    @property
    def last_successful_poll(self):
        return self.trade_watermark_state()[0]

    def base(self, at=None):
        return dict(
            run_id=self.run_id,
            pilot_id=self.config["pilot_id"],
            collected_at=at or stamp(self.wall()),
        )

    @property
    def needs_resync(self):
        return bool(self.ws_resync_tokens.intersection(self.active_tokens()))

    @needs_resync.setter
    def needs_resync(self, value):
        self.ws_resync_tokens = set(self.active_tokens()) if value else set()

    def gap(self, kind, reason, token=None, start=None, end=None, evidence=None):
        if kind in (
            "ws_drop",
            "ws_error",
            "ws_message_drop",
            "ws_reconnect",
            "fallback",
        ):
            invalidates = ["ws"]
        elif kind == "missed_poll" and (
            reason.startswith("book") or reason.startswith("rest_")
        ):
            invalidates = ["rest"]
        elif kind in (
            "planned_job_boundary",
            "planned_storage_budget",
            "stop",
            "job_deadline",
        ):
            invalidates = ["ws", "rest"]
        elif kind == "planned_ws_sampling":
            invalidates = ["ws"]
        else:
            invalidates = []
        self.write(
            "gaps",
            [
                dict(
                    **self.base(),
                    gap_id=uid(),
                    gap_type=kind,
                    reason=reason,
                    token_id=token,
                    gap_start=start,
                    gap_end=end,
                    invalidates_sources=json.dumps(invalidates),
                    **(evidence or {}),
                )
            ],
            control=True,
        )

    def raw(self, source, content):
        sha = hashlib.sha256(content).hexdigest()
        with self.write_lock:
            at = stamp(self.wall())
            timing = (
                self.client.response_timing()
                if isinstance(self.client, PublicClient)
                else {}
            )
            duplicate = sha in self.seen_http
            self.write(
                "raw_http",
                [
                    dict(
                        **self.base(at),
                        source=source,
                        sha256=sha,
                        payload_base64=None
                        if duplicate
                        else base64.b64encode(content).decode(),
                        payload_omitted_duplicate=duplicate,
                        **self.http_context(timing),
                    )
                ],
            )
            self.seen_http.add(sha)
            self.raw_observations[source] = dict(
                at=timing.get("received_at") or at, sha=sha, **self.http_context(timing)
            )

    def http_context(self, timing):
        return dict(
            request_id=timing.get("request_id"),
            request_id_unknown=timing.get("request_id") is None,
            received_at=timing.get("received_at"),
            received_at_unknown=timing.get("received_at") is None,
            received_mono_ns=timing.get("received_mono_ns"),
            received_mono_ns_unknown=timing.get("received_mono_ns") is None,
            clock_id=timing.get("clock_id", CLOCK_ID),
        )

    def http_evidence(self, timing):
        self.evidence.write(
            "http_requests",
            **timing,
            incident_ids=json.dumps(self.evidence.ids())
            if timing["endpoint"] == CLOB + "/books"
            else "[]",
        )

    def start_socket(self):
        self.socket = self.socket_factory(self.active_tokens())
        self.evidence.connection_id = uid()
        self.evidence.scope = list(self.active_tokens())
        self.evidence.scopes[self.evidence.connection_id] = self.evidence.scope
        if hasattr(self.socket, "ws_connection_id"):
            self.socket.ws_connection_id = self.evidence.connection_id
            self.socket.ws_session_id = self.evidence.session_id
            self.socket.wall, self.socket.mono_ns = self.wall, self.mono_ns
        self.socket.start()

    def stop_socket(self, reason, intent):
        if hasattr(self.socket, "close_request"):
            self.socket.stop(reason=reason, intent=intent)
        else:
            self.socket.stop()

    def observation(self, source, previous):
        observation = self.raw_observations.get(source)
        if observation is previous:
            return dict(at=stamp(self.wall()), sha=None)
        return observation

    def safe(self, operation, kind):
        try:
            return operation()
        except StopPilot as exc:
            self.stop_acquisition(exc)
            raise
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            self.errors += 1
            self.gap("endpoint_error", f"{kind}:{type(exc).__name__}")
            return None

    def refresh(self, phase):
        ids = list(self.markets)
        source = GAMMA + "/markets"
        previous = self.raw_observations.get(source)
        snapshot = self.client.get(GAMMA + "/markets", condition_ids=ids, limit=100)
        gamma_by_id = {m["conditionId"]: m for m in snapshot}
        observation = self.observation(source, previous)
        observations = {condition: observation for condition in gamma_by_id}
        if len(ids) > 100:
            offset = 0
            while len(snapshot) == 100:
                offset += len(snapshot)
                previous = self.raw_observations.get(source)
                snapshot = self.client.get(
                    source, condition_ids=ids, limit=100, offset=offset
                )
                page = {m["conditionId"]: m for m in snapshot}
                if len(snapshot) == 100 and not (page.keys() - gamma_by_id.keys()):
                    raise ValueError("Gamma pagination made no progress")
                observation = self.observation(source, previous)
                gamma_by_id.update(page)
                observations.update({condition: observation for condition in page})
        self.roster_status.load()
        for condition in ids:
            self.roster_status.gamma(
                condition,
                gamma_by_id.get(condition),
                observations.get(condition, observation),
            )
            if condition in gamma_by_id:
                self.evidence.observe_lifecycle(
                    condition, gamma_by_id[condition], observations[condition]
                )
        try:
            for condition, market in self.markets.items():
                gamma = gamma_by_id.get(condition)
                if gamma is None:
                    self.gap("metadata_missing", condition)
                    continue
                self.safe(
                    lambda: self.market_settings(market, gamma, phase),
                    "market_settings",
                )
        except Deadline:
            self.check_market_changes()
            raise
        self.check_market_changes()

    def market_settings(self, market, gamma, phase):
        clob = self.client.get(CLOB + "/markets/" + market["condition_id"])
        for token in self.tokens.values():
            if token["condition_id"] == market["condition_id"]:
                self.safe(
                    lambda: self.token_settings(token, gamma, clob, phase),
                    "token_settings",
                )

    def check_market_changes(self):
        changed = (
            set(self.store.state["rule_changes"]) | set(self.store.state["excluded"])
        ) & self.markets.keys()
        if len(changed) * 5 > len(self.markets):
            if self.config.get("global_change_stop_enabled", True) is False:
                self.gap(
                    "stop_suppressed",
                    "rule_fee_reward_change_over_20_percent; "
                    "global_change_stop_enabled=false; "
                    f"changed_conditions={len(changed)}; roster_conditions={len(self.markets)}",
                )
                if len(changed) == len(self.markets):
                    raise StopPilot("no_eligible_markets")
                return
            raise StopPilot("rule_fee_reward_change_over_20_percent")

    def token_settings(self, market, gamma, clob, phase):
        condition, token = market["condition_id"], market["token_id"]
        fee = self.client.get(CLOB + "/fee-rate", token_id=token)
        current, contract = settings(gamma, clob, fee), contract_settings(gamma, clob)
        old = self.store.state["baseline"].get(token)
        prior_settings_unknown = token in self.unknown_fee_settings
        previous = (
            None
            if prior_settings_unknown
            else self.last_fee_settings.get(token, old["fees"] if old else None)
        )
        if old and current != old["fees"]:
            self.store.state["excluded"].setdefault(condition, stamp(self.wall()))
        if old and (prior_settings_unknown or current != previous):
            self.write(
                "pilot_fee_regimes",
                [
                    dict(
                        **self.base(),
                        condition_id=condition,
                        token_id=token,
                        token_role=market["token_role"],
                        previous=None
                        if prior_settings_unknown
                        else json.dumps(previous, sort_keys=True),
                        new=json.dumps(current, sort_keys=True),
                        excluded_from=self.store.state["excluded"].get(condition),
                        reason="prior_settings_unknown"
                        if prior_settings_unknown
                        else "fee_or_reward_change",
                        prior_settings_unknown=prior_settings_unknown,
                    )
                ],
            )
        if old and contract != old["contract"]:
            changed = self.store.state["rule_changes"]
            if condition not in changed:
                changed.append(condition)
            self.gap("rule_contract_change", condition)
        if old is None:
            self.store.state["baseline"][token] = dict(fees=current, contract=contract)
            self.write(
                "pilot_fee_regimes",
                [
                    dict(
                        **self.base(),
                        condition_id=condition,
                        token_id=token,
                        token_role=market["token_role"],
                        previous=None,
                        new=json.dumps(current, sort_keys=True),
                        excluded_from=None,
                        reason="initial",
                        prior_settings_unknown=prior_settings_unknown,
                    )
                ],
            )
        self.last_fee_settings[token] = current
        self.unknown_fee_settings.discard(token)
        self.store.save()
        self.write(
            "fees",
            [
                dict(
                    **self.base(),
                    condition_id=condition,
                    token_id=token,
                    token_role=market["token_role"],
                    phase=phase,
                    settings=json.dumps(current, sort_keys=True),
                    prior_settings_unknown=prior_settings_unknown,
                    unknown_fields=json.dumps(
                        [k for k, v in current.items() if v is None]
                    ),
                    excluded=condition in self.store.state["excluded"],
                )
            ],
        )
        self.write(
            "markets",
            [
                dict(
                    **self.base(),
                    condition_id=condition,
                    token_id=token,
                    token_role=market["token_role"],
                    phase=phase,
                    category=market_category(gamma),
                    tick_size=clob.get("minimum_tick_size"),
                    min_order_size=clob.get("minimum_order_size"),
                    neg_risk=gamma.get("negRisk"),
                    end_date=gamma.get("endDate"),
                    taker_rebate_program_covered=None,
                    taker_rebate_program_unknown=True,
                    taker_rebate_program_source="OTH-004; no explicit public coverage field validated",
                    gamma=json.dumps(gamma, sort_keys=True),
                    clob=json.dumps(clob, sort_keys=True),
                )
            ],
        )
        observed = stamp(self.wall())
        first_seen = self.store.state.setdefault("first_seen", {}).setdefault(
            token, observed
        )
        self.write(
            "crosswalk",
            [
                dict(
                    **self.base(observed),
                    condition_id=condition,
                    token_id=token,
                    token_role=market["token_role"],
                    outcome=market["token_role"].upper(),
                    contract_version=clob.get("exchange_version"),
                    contract_version_unknown=clob.get("exchange_version") is None,
                    first_seen_utc=first_seen,
                    last_seen_utc=observed,
                    observed_at=observed,
                    fee_settings=json.dumps(
                        {
                            k: v
                            for k, v in current.items()
                            if k not in ("rewards", "clob_rewards")
                        },
                        sort_keys=True,
                    ),
                    reward_settings=json.dumps(
                        {k: current[k] for k in ("rewards", "clob_rewards")},
                        sort_keys=True,
                    ),
                    settings_unknown_fields=json.dumps(
                        [k for k, v in current.items() if v is None]
                    ),
                    active=gamma.get("active"),
                    active_unknown=gamma.get("active") is None,
                    closed=gamma.get("closed"),
                    closed_unknown=gamma.get("closed") is None,
                    expired=gamma.get("expired"),
                    expired_unknown=gamma.get("expired") is None,
                    excluded=condition in self.store.state["excluded"],
                )
            ],
        )
        self.store.save()

    def active_tokens(self):
        return [
            t
            for t, m in self.tokens.items()
            if m["condition_id"] not in self.store.state["excluded"]
        ]

    def book(self, book, source, at=None, meta=None):
        token = str(book.get("asset_id", ""))
        if token not in self.active_tokens():
            return
        received = at or stamp(self.wall())
        previous = self.store.state["last_quotes"].get(token)
        expected = (
            self.config["checkpoint_seconds"]
            if source == "rest_checkpoint"
            else self.config["fallback_seconds"]
        )
        if (
            source != "ws_book"
            and previous
            and self.wall() - utc_seconds(previous) > expected * 1.5
        ):
            self.gap("missed_poll", source, token, previous, received)
        if source != "ws_book":
            self.store.state["last_quotes"][token] = received
        self.write(
            "quotes",
            [
                dict(
                    **self.base(received),
                    condition_id=self.tokens[token]["condition_id"],
                    token_id=token,
                    token_role=self.tokens[token]["token_role"],
                    source=source,
                    sequence=None,
                    sequence_unknown=True,
                    ws_resync_required=source == "ws_book"
                    and token in self.ws_resync_tokens,
                    **top_book(
                        book,
                        self.config["levels_per_side"],
                        self.config.get("depth_band_dollars"),
                    ),
                    **(
                        self.evidence.context(meta)
                        if source == "ws_book"
                        else self.http_context(meta or {})
                    ),
                    incident_ids=json.dumps(self.evidence.ids(token)),
                )
            ],
        )
        return True

    def books(self):
        tokens = self.active_tokens()
        if not tokens:
            return
        connected = bool(self.socket and self.socket.connected)
        socket = self.socket
        generation = (self.loss_generation, getattr(socket, "loss_generation", None))
        if not connected:
            self.ws_resync_tokens.update(tokens)
        for offset in range(0, len(tokens), 60):
            batch_tokens = tokens[offset : offset + 60]
            source = CLOB + "/books"
            previous = self.raw_observations.get(source)
            try:
                books = self.client.books(batch_tokens)
                returned = {str(book.get("asset_id")) for book in books}
            except (
                requests.RequestException,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
            ) as exc:
                self.errors += 1
                self.ws_resync_tokens.update(batch_tokens)
                for token in batch_tokens:
                    self.gap(
                        "missed_poll", f"book_batch_error:{type(exc).__name__}", token
                    )
                continue
            observation = self.observation(source, previous)
            if all(book.get("asset_id") is not None for book in books):
                self.roster_status.load()
                self.roster_status.books(batch_tokens, returned, observation)
            for token in set(batch_tokens) - returned:
                self.gap("missed_poll", "book_absent_from_batch", token)
                self.ws_resync_tokens.add(token)
            for book in books:
                token = str(book.get("asset_id", ""))
                source = (
                    "rest_fallback"
                    if not connected or token in self.ws_resync_tokens
                    else "rest_checkpoint"
                )
                timing = (
                    self.client.response_timing()
                    if isinstance(self.client, PublicClient)
                    else {}
                )
                if (
                    self.safe(
                        lambda: self.book(book, source, meta=timing), "parse_book"
                    )
                    is not True
                ):
                    if token in tokens:
                        self.ws_resync_tokens.add(token)
                else:
                    complete = (
                        book.get("bids") is not None and book.get("asks") is not None
                    )
                    uncrossed = not (book.get("bids") and book.get("asks")) or max(
                        float(v["price"]) for v in book["bids"]
                    ) <= min(float(v["price"]) for v in book["asks"])
                    valid_snapshot = complete and uncrossed
                    if valid_snapshot:
                        self.evidence.recovery(
                            token,
                            "rest_snapshot_observed",
                            timing,
                            timing.get("request_id"),
                            observation.get("sha"),
                        )
                    stable = (
                        connected
                        and self.socket is socket
                        and socket.connected
                        and generation
                        == (
                            self.loss_generation,
                            getattr(socket, "loss_generation", None),
                        )
                    )
                    if valid_snapshot and stable:
                        self.evidence.recovery(
                            token,
                            "collector_resync_cleared",
                            timing,
                            timing.get("request_id"),
                            observation.get("sha"),
                            clear=True,
                        )
                        self.ws_resync_tokens.discard(token)
                    elif not stable:
                        self.ws_resync_tokens.add(token)
        self.store.save()

    def stop_acquisition(self, error):
        with self.write_lock:
            if isinstance(self.client, PublicClient):
                self.client.stop(error)
                error = self.client.stop_error
            if (
                not isinstance(error, JobStorageLimit)
                and self.global_stop_reason is None
            ):
                self.global_stop_reason = str(error)
            if self.global_stop_reason is not None:
                self.store.stop(self.global_stop_reason)

    def trades(self, condition):
        try:
            return self._trades(condition)
        except StopPilot as exc:
            self.stop_acquisition(exc)
            raise

    def _trades(self, condition):
        if not self.config.get("trade_polling_enabled", True):
            return
        token = self.markets[condition]["token_id"]
        if condition in self.store.state["excluded"]:
            return
        started = stamp(self.wall())
        previous_end = self.previous_capture_ends.get(condition)
        lower = self.last_poll.get(condition, previous_end or started)
        window_unknown = self.poll_window_unknown.get(
            condition, condition not in self.last_poll and previous_end is None
        )
        window_reason = self.poll_window_reason.get(
            condition,
            (
                "unknown_previous_capture_end"
                if window_unknown
                else "previous_poll"
                if condition in self.last_poll
                else self.previous_capture_end_reasons.get(
                    condition, "previous_capture_end"
                )
            ),
        )
        previous_attempt = self.last_poll_started.get(
            condition, self.last_poll.get(condition)
        )
        if (
            previous_attempt is not None
            and self.wall() - utc_seconds(previous_attempt)
            > self.config["trade_seconds"] * 1.5
        ):
            self.gap("missed_poll", "trades", token, previous_attempt, started)
        self.last_poll_started[condition] = started
        trades, page_hashes, times = [], set(), []
        pages, reached, exhausted, order_unknown = 0, False, False, False
        trade_receipts, page_requests = {}, []
        previous_time = None
        page_error, failed_page = None, None
        cursor, cursors = None, set()
        first_poll = condition not in self.last_poll
        page_size, page_cap = (
            self.config["trade_page_size"],
            self.config.get("trade_backfill_page_cap", self.config["trade_page_cap"])
            if first_poll
            else self.config["trade_page_cap"],
        )
        for page in range(page_cap):
            try:
                if isinstance(self.client, PublicClient):
                    self.client.check_stop()
                params = dict(condition=condition, limit=page_size)
                if cursor is not None:
                    params["cursor"] = cursor
                data = self.client.get(
                    "https://data-api.polymarket.com/v2/trades",
                    **params,
                )
                timing = (
                    self.client.response_timing()
                    if isinstance(self.client, PublicClient)
                    else {}
                )
                batch = data if isinstance(data, list) else data["data"]
                if not isinstance(batch, list) or not all(
                    isinstance(t, dict) for t in batch
                ):
                    raise ValueError("Expected trade records")
            except (
                requests.RequestException,
                ValueError,
                KeyError,
                TypeError,
                StopPilot,
                Deadline,
            ) as exc:
                if isinstance(exc, StopPilot):
                    self.stop_acquisition(exc)
                page_error, failed_page = exc, page + 1
                with self.write_lock:
                    self.errors += 1
                detail = ""
                if isinstance(exc, requests.HTTPError) and exc.response is not None:
                    snippet = re.sub(
                        r"0x[0-9a-fA-F]{40,}",
                        "[redacted-id]",
                        " ".join(exc.response.text[:300].split()),
                    )
                    detail = f":http_status={exc.response.status_code}:body={snippet}"
                self.gap(
                    "trade_page_error",
                    f"{condition}:page={failed_page}:{type(exc).__name__}{detail}",
                    token,
                    lower,
                    started,
                )
                break
            pages += 1
            page_requests.append(timing.get("request_id"))
            for trade in batch:
                trade_receipts[id(trade)] = timing
            fingerprint = digest(batch)
            if batch and fingerprint in page_hashes:
                self.gap("trade_pagination_stalled", condition, token, lower, started)
                break
            page_hashes.add(fingerprint)
            trades.extend(batch)
            for trade in batch:
                try:
                    exchange_time = float(trade["timestamp"])
                    if not math.isfinite(exchange_time):
                        raise ValueError("Nonfinite trade time")
                    if previous_time is not None and exchange_time > previous_time:
                        order_unknown = True
                    previous_time = exchange_time
                    times.append(exchange_time)
                except (KeyError, TypeError, ValueError):
                    order_unknown = True
            reached = bool(
                batch and not order_unknown and previous_time <= utc_seconds(lower)
            )
            pagination = data.get("pagination", data) if isinstance(data, dict) else {}
            exhausted = pagination.get("has_more") is False or (
                len(batch) < page_size and pagination.get("has_more") is not True
            )
            if reached or exhausted:
                break
            cursor = pagination.get("next_cursor")
            if not cursor or cursor in cursors:
                self.gap(
                    "trade_pagination_stalled",
                    f"{condition}:missing_or_repeated_cursor",
                    token,
                    lower,
                    started,
                )
                break
            cursors.add(cursor)
        truncated = not (reached or exhausted)
        if truncated:
            self.gap(
                "trade_page_cap"
                if pages >= page_cap
                else "trade_pagination_incomplete",
                condition,
                token,
                lower,
                started,
            )
        if order_unknown:
            self.gap("trade_order_unknown", condition, token, lower, started)
        rows, duplicates, poll_keys = [], 0, set()
        filtered_non_roster_token = 0
        for trade in trades:
            row = parse_trade(trade)
            if row["condition_id"] != condition:
                raise ValueError(
                    "Trade endpoint ignored condition filter or omitted condition_id"
                )
            trade_token = str(row["token_id"])
            if (
                trade_token not in self.tokens
                or self.tokens[trade_token]["condition_id"] != condition
            ):
                filtered_non_roster_token += 1
                continue
            if row["trade_key"] in self.seen or row["trade_key"] in poll_keys:
                duplicates += 1
                continue
            row.update(
                **self.base(),
                condition_id=condition,
                token_id=trade_token,
                token_role=self.tokens[trade_token]["token_role"],
                poll_window_start=lower,
                poll_window_start_unknown=window_unknown,
                poll_window_start_reason=window_reason,
                poll_window_end=started,
                poll_finished_at=stamp(self.wall()),
                fee_unknown=row["fee_rate_bps"] is None,
                fee_paid_unknown=row["fee_paid"] is None,
                rebate_unknown=row["rebate"] is None,
                **self.http_context(trade_receipts.get(id(trade), {})),
            )
            rows.append(row)
            poll_keys.add(row["trade_key"])
        self.write("fills", rows)
        self.seen.update(r["trade_key"] for r in rows)
        self.write(
            "trade_polls",
            [
                dict(
                    **self.base(),
                    condition_id=condition,
                    poll_window_start=lower,
                    poll_window_start_unknown=window_unknown,
                    poll_window_start_reason=window_reason,
                    poll_window_end=started,
                    returned=len(trades),
                    duplicates=duplicates,
                    filtered_non_roster_token=filtered_non_roster_token,
                    new_rows=len(rows),
                    coverage_unknown=True,
                    possibly_truncated=truncated,
                    pages_fetched=pages,
                    page_cap=page_cap,
                    window_start_reached=reached,
                    endpoint_exhausted=exhausted,
                    oldest_fill_ts=min(times) if times else None,
                    oldest_fill_ts_unknown=not times,
                    trade_order_unknown=order_unknown,
                    error_type=type(page_error).__name__
                    if page_error is not None
                    else None,
                    failed_page=failed_page,
                    page_request_ids=json.dumps(page_requests),
                    page_request_ids_unknown=any(r is None for r in page_requests),
                )
            ],
        )
        if page_error is None:
            self.last_poll[condition] = started
            self.poll_window_unknown[condition] = False
            self.poll_window_reason[condition] = "previous_poll"
        else:
            self.last_poll.setdefault(condition, lower)
            self.poll_window_unknown.setdefault(condition, window_unknown)
            self.poll_window_reason.setdefault(condition, window_reason)
            if isinstance(page_error, (StopPilot, Deadline)):
                raise page_error

    def events(self, full=False):
        while True:
            batch = self.socket.drain()
            if not batch:
                if full:
                    self.sampling_gap()
                return
            self.process_events(batch)
            if not full:
                return

    def sampling_gap(self):
        if self.ws_sample_skips:
            self.gap(
                "planned_ws_sampling",
                json.dumps(
                    dict(
                        interval_seconds=self.config.get("ws_price_change_seconds", 10),
                        frames_not_retained=self.ws_sample_frames_skipped,
                        price_change_events_not_selected=sum(
                            self.ws_sample_skips.values()
                        ),
                        by_condition=dict(self.ws_sample_skips),
                    )
                ),
                evidence=self.evidence.context(self.sampling_context),
            )
            self.ws_sample_skips.clear()
            self.ws_sample_frames_skipped = 0
        self.ws_sample_gap_at = self.clock()

    def process_events(self, batch):
        batch = [
            entry if len(entry) > 3 else (*entry, dict(received_at=entry[2]))
            for entry in batch
        ]
        for entry in batch:
            entry[3].setdefault("event_id", uid())
        stop_error = None
        for entry in batch:
            kind, payload = entry[:2]
            if kind != "ws_error":
                continue
            reason = None
            if payload.get("status") in (401, 403):
                reason = "websocket_requires_auth_or_forbidden"
            elif payload.get("status") in (429, 451):
                self.ws_notices += 1
                if self.ws_notices >= 2:
                    reason = "repeated_websocket_rate_limit_or_terms_notice"
            if reason is not None:
                stop_error = StopPilot(reason)
                self.stop_acquisition(stop_error)
                break
        if stop_error is not None:
            prepared_incidents = {}
            try:
                try:
                    self.store.flush()
                finally:
                    for kind, payload, _, meta in batch:
                        if self.terminal_ws_notice(kind, payload):
                            prepared_incidents[meta["event_id"]] = (
                                self.evidence.prepare_incident(kind, meta)
                            )
                            self.gap(
                                kind,
                                json.dumps(payload),
                                evidence=self.ws_notice_context(
                                    meta,
                                    incident_ids=sorted(
                                        set(self.evidence.ids())
                                        | {
                                            prepared_incidents[meta["event_id"]][
                                                "incident_id"
                                            ]
                                        }
                                    ),
                                ),
                            )
                self._process_events(
                    batch,
                    terminal_gaps_written=True,
                    prepared_incidents=prepared_incidents,
                )
            finally:
                raise stop_error
        else:
            self._process_events(batch)

    @staticmethod
    def terminal_ws_notice(kind, payload):
        return kind == "ws_error" and payload.get("status") in (401, 403, 429, 451)

    def ws_notice_context(self, meta, incident_ids=None):
        return dict(
            self.evidence.context(meta),
            event_id=meta["event_id"],
            incident_ids=json.dumps(
                self.evidence.ids() if incident_ids is None else incident_ids
            ),
            callback_received_at=meta.get("received_at"),
            callback_received_at_unknown=meta.get("received_at") is None,
            callback_received_mono_ns=meta.get("received_mono_ns"),
            callback_received_mono_ns_unknown=meta.get("received_mono_ns") is None,
        )

    def _process_events(
        self, batch, terminal_gaps_written=False, prepared_incidents=None
    ):
        for entry in batch:
            kind, payload, at = entry[:3]
            meta = entry[3] if len(entry) > 3 else dict(received_at=at)
            context = self.evidence.context(meta)
            if kind != "frame":
                planned_close = (
                    kind == "ws_drop" and payload.get("close_intent") == "planned"
                )
                loss = (
                    kind in ("ws_drop", "ws_error", "ws_message_drop")
                    and not planned_close
                )
                if loss:
                    self.loss_generation += 1
                    self.needs_resync = True
                    prepared = (prepared_incidents or {}).get(meta["event_id"])
                    if prepared is None:
                        self.evidence.incident(kind, meta)
                    else:
                        self.evidence.activate_incident(prepared, meta)
                        self.evidence.write("ws_incident_events", **prepared)
                linked = self.ws_notice_context(meta)
                close = {
                    k: payload.get(k)
                    for k in (
                        "close_initiator",
                        "close_intent",
                        "shutdown_reason",
                        "close_reason",
                        "shutdown_reason_unknown",
                        "close_code_unknown",
                        "close_reason_unknown",
                    )
                }
                if kind in ("ws_drop", "ws_close_requested"):
                    close.update(
                        close_initiator=payload.get("close_initiator", "unknown"),
                        close_intent=payload.get("close_intent", "unknown"),
                        shutdown_reason_unknown=payload.get("shutdown_reason") is None,
                        close_code_unknown=payload.get("code") is None,
                        close_reason_unknown=payload.get("close_reason") is None,
                    )
                self.evidence.write(
                    "ws_events",
                    event_type=kind,
                    details=json.dumps(payload),
                    close_code=payload.get("code"),
                    **close,
                    **linked,
                )
                if kind == "ws_subscription":
                    self.evidence.write("ws_subscriptions", **payload, **context)
                    if payload["send_status"] == "sent":
                        connection = context["ws_connection_id"]
                        tokens = json.loads(payload["requested_token_ids"])
                        previous = set(self.evidence.scopes.get(connection, []))
                        self.evidence.scopes[connection] = (
                            tokens
                            if payload["action"] == "initial"
                            else sorted(previous.union(tokens))
                            if payload["action"] == "subscribe"
                            else sorted(previous.difference(tokens))
                        )
                    continue
                if kind in ("ws_attempt", "ws_close_requested"):
                    continue
                if not (
                    terminal_gaps_written and self.terminal_ws_notice(kind, payload)
                ):
                    self.gap(kind, json.dumps(payload), evidence=linked)
                if loss:
                    self.gap(
                        "fallback",
                        "15_second_rest; WS states invalid until checkpoint",
                        evidence=linked,
                    )
                continue
            if payload.strip().upper() == "PONG":
                continue
            if (
                self.sampling_context.get("ws_connection_id")
                != context["ws_connection_id"]
            ):
                self.sampling_gap()
            self.sampling_context = meta
            try:
                decoded = json.loads(payload)
            except ValueError:
                decoded = None
            events = decoded if isinstance(decoded, list) else [decoded]
            selected = []
            reserved_at = dict(self.ws_sample_at)
            for index, event in enumerate(events):
                if (
                    isinstance(event, dict)
                    and event.get("event_type") == "price_change"
                    and isinstance(event.get("market"), str)
                ):
                    market = event["market"]
                    at_seconds = utc_seconds(at)
                    previous = reserved_at.get(market)
                    if previous is not None and at_seconds - previous < self.config.get(
                        "ws_price_change_seconds", 10
                    ):
                        self.ws_sample_skips[market] += 1
                        continue
                    reserved_at[market] = at_seconds
                selected.append((index, event))
            if events and not selected:
                self.ws_sample_frames_skipped += 1
            if self.ws_sample_skips and self.clock() - self.ws_sample_gap_at >= 60:
                self.sampling_gap()
            if events and not selected:
                continue
            raw_sha = hashlib.sha256(payload.encode()).hexdigest()
            self.write(
                "raw_ws",
                [
                    dict(
                        **self.base(at),
                        source="clob_market_ws",
                        payload=payload,
                        sha256=raw_sha,
                        **context,
                    )
                ],
            )
            try:
                for index, event in selected:
                    if event.get("event_type") == "book":
                        self.book(event, "ws_book", at, meta=meta)
                    elif event.get("event_type") in (
                        "price_change",
                        "last_trade_price",
                    ):
                        self.write(
                            "book_events",
                            [
                                dict(
                                    **self.base(at),
                                    event_type=event["event_type"],
                                    raw_ws_sha256=raw_sha,
                                    event_index=index,
                                    reconstruction_validated=False,
                                    **context,
                                )
                            ],
                        )
                        if event["event_type"] == "price_change" and isinstance(
                            event.get("market"), str
                        ):
                            self.ws_sample_at[event["market"]] = utc_seconds(at)
                    tokens = [event.get("asset_id")] + [
                        v.get("asset_id")
                        for v in (event.get("price_changes") or [])
                        if isinstance(v, dict)
                    ]
                    for token in tokens:
                        if token in self.tokens:
                            self.evidence.recovery(
                                token, "ws_frame_observed", meta, sha=raw_sha
                            )
            except (ValueError, KeyError, TypeError, AttributeError):
                self.loss_generation += 1
                self.evidence.incident("malformed_event", meta)
                self.gap(
                    "ws_message_drop",
                    "malformed_event",
                    evidence=dict(
                        context, incident_ids=json.dumps(self.evidence.ids())
                    ),
                )
                self.needs_resync = True

    def capture(self, deadline):
        if self.clock() >= deadline or not self.active_tokens():
            return
        self.start_socket()
        self.capture_started_at = stamp(self.wall())
        next_book = self.clock()
        next_trade = {
            c: self.clock() + (0 if isinstance(self.client, PublicClient) else i * 0.5)
            for i, c in enumerate(self.markets)
            if self.config.get("trade_polling_enabled", True)
        }
        reconnect = self.clock() + 15
        heartbeat = self.clock() + 10
        was_connected = False
        pool = (
            ThreadPoolExecutor(max_workers=4)
            if isinstance(self.client, PublicClient)
            else None
        )
        pending = {}
        capture_budget = self.config.get("job_capture_storage_bytes", 16000000)
        try:
            while self.clock() < deadline:
                if (
                    self.store.state["raw_bytes"]
                    - self.initial_disk_bytes
                    + self.store.pending_bytes
                    >= capture_budget
                ):
                    self.store.flush()
                    if (
                        self.store.state["raw_bytes"] - self.initial_disk_bytes
                        >= capture_budget
                    ):
                        self.gap(
                            "planned_storage_budget",
                            f"capture_output_target_bytes={capture_budget}; capture ends early; end metadata reserve remains",
                        )
                        self.shutdown_reason = "planned_storage_budget"
                        break
                was_resync = self.needs_resync
                self.events()
                if self.clock() >= heartbeat:
                    self.socket.ping()
                    heartbeat = self.clock() + 10
                connected = self.socket.connected
                if (was_connected and not connected) or (
                    self.needs_resync and not was_resync
                ):
                    next_book = self.clock()
                was_connected = connected
                if not connected and self.clock() >= reconnect:
                    self.stop_socket("reconnect_replacement", "planned")
                    self.events(full=True)
                    self.start_socket()
                    self.gap(
                        "ws_reconnect",
                        "public market channel",
                        evidence=dict(
                            self.evidence.context(),
                            incident_ids=json.dumps(self.evidence.ids()),
                        ),
                    )
                    reconnect = self.clock() + 15
                if self.clock() >= next_book:
                    due = next_book
                    self.safe(self.books, "books")
                    cadence = (
                        self.config["checkpoint_seconds"]
                        if self.socket.connected and not self.needs_resync
                        else self.config["fallback_seconds"]
                    )
                    next_book = due + cadence
                    if next_book <= self.clock():
                        self.gap("missed_poll", "books_scheduler_overrun")
                        next_book = self.clock() + cadence
                if pool:
                    for condition, (future, due) in list(pending.items()):
                        if future.done():
                            self.safe(future.result, "trades")
                            del pending[condition]
                            next_trade[condition] = due + self.config["trade_seconds"]
                            if next_trade[condition] <= self.clock():
                                self.gap(
                                    "missed_poll",
                                    "trades_scheduler_overrun",
                                    self.markets[condition]["token_id"],
                                )
                                next_trade[condition] = (
                                    self.clock() + self.config["trade_seconds"]
                                )
                    for condition, due in sorted(
                        next_trade.items(), key=lambda item: item[1]
                    ):
                        if (
                            condition not in pending
                            and due <= self.clock() < deadline
                            and len(pending) < 4
                        ):
                            pending[condition] = (
                                pool.submit(self.trades, condition),
                                due,
                            )
                elif next_trade:
                    condition, due = min(next_trade.items(), key=lambda item: item[1])
                    if due <= self.clock() < deadline:
                        self.safe(lambda: self.trades(condition), "trades")
                        next_trade[condition] = due + self.config["trade_seconds"]
                        if next_trade[condition] <= self.clock():
                            self.gap(
                                "missed_poll",
                                "trades_scheduler_overrun",
                                self.markets[condition]["token_id"],
                            )
                            next_trade[condition] = (
                                self.clock() + self.config["trade_seconds"]
                            )
                self.sleep(max(0, min(0.25, deadline - self.clock())))
        except StopPilot as exc:
            self.shutdown_reason = str(exc)
            self.stop_acquisition(exc)
            raise
        except Deadline:
            self.shutdown_reason = "job_deadline"
            raise
        except Exception:
            self.shutdown_reason = "capture_failure"
            raise
        finally:
            try:
                if pool:
                    pool.shutdown(wait=True, cancel_futures=True)
                    for future, _ in pending.values():
                        if not future.cancelled():
                            self.safe(future.result, "trades")
            finally:
                try:
                    self.stop_socket(self.shutdown_reason, "planned")
                    self.events(full=True)
                    self.evidence.finish()
                finally:
                    self.capture_finished_at = stamp(self.wall())


def pilot(
    root="data",
    config_path=DEFAULT_CONFIG,
    minutes=30,
    client=None,
    socket_factory=None,
    clock=time.monotonic,
    wall=time.time,
    sleep=time.sleep,
    budget_request=None,
    clock_sampler=None,
    mono_ns=time.monotonic_ns,
):
    config = load_config(config_path)
    if not math.isfinite(minutes) or not 0 < minutes <= 30:
        raise ValueError("Capture minutes must be in (0, 30]")
    if not active_window(wall(), config["start_utc"], config["end_utc"]):
        return dict(status="outside_approved_window")
    if (Path(root) / "STOP.json").exists():
        return dict(status="stopped", reason="existing_STOP_marker")
    roster, roster_hash = frozen_roster(root, config["pilot_id"])
    store = Store(
        root,
        config["pilot_id"],
        config["raw_cap_bytes"],
        flush_seconds=120,
        job_cap=config.get("job_total_storage_bytes"),
    )
    started = stamp(wall())
    deadline = min(
        clock() + min(minutes, config["capture_minutes"]) * 60,
        clock() + utc_seconds(config["end_utc"]) - wall(),
    )
    run_id = uuid.uuid4().hex
    config = dict(config, requested_minutes=minutes)
    manifest = dict(
        **provenance(config),
        **trigger_provenance(),
        run_id=run_id,
        pilot_id=config["pilot_id"],
        logger_version=VERSION,
        started_at=started,
        finished_at=None,
        roster_sha256=roster_hash,
        upstream_hash=roster["sha256"],
        raw_snapshot_sha256=roster["raw_snapshot_sha256"],
        markets_subscribed=len(roster["selected"]),
        tokens_subscribed=len(outcome_tokens(roster["selected"])),
        budget_reserved_minutes=0,
        status="started",
        errors=0,
        coverage="Duty-cycled public snapshots/events; no sequence validation or reconstruction; trade completeness UNKNOWN",
    )
    runner = Pilot(
        store,
        roster,
        config,
        run_id,
        client,
        clock,
        wall,
        sleep,
        socket_factory,
        mono_ns,
    )
    clock_sampler = clock_sampler or sample_clock
    http_dates = client.http_dates if isinstance(client, PublicClient) else HTTPDates()
    manifest["clock_diagnostics"] = dict(
        version=1,
        timestamps_corrected=False,
        ntp=clock_sampler("start", wall=wall),
        http_date_resolution_seconds=1,
        http_offset_definition="server_date_minus_local_request_response_midpoint_seconds",
        http_dates=http_dates.summary(),
    )

    def finish_stop(error):
        runner.stop_acquisition(error)
        if runner.global_stop_reason is not None:
            manifest.update(status="stopped", stop_reason=runner.global_stop_reason)
            runner.gap("stop", runner.global_stop_reason)
        else:
            manifest.update(status="storage_limited", stop_reason=str(error))
            runner.gap("planned_storage_budget", str(error))

    try:
        runner.check_market_changes()
        runs = previous_rows(root, "runs")
        used, source = budget_usage(runs, started, budget_request)
        manifest.update(budget_used_minutes=used, budget_source=source)
        if not allowed(
            used, config["budget_reserve_minutes"], config["budget_ceiling_minutes"]
        ):
            raise StopPilot("projected_Actions_use_exceeds_1800_minutes")
        manifest["budget_reserved_minutes"] = config["budget_reserve_minutes"]
        runner.write(
            "runs",
            [
                {
                    **runner.base(),
                    **manifest,
                    "clock_diagnostics": json.dumps(
                        manifest["clock_diagnostics"], sort_keys=True
                    ),
                }
            ],
            control=True,
        )
        if store.state["raw_bytes"] >= store.cap:
            raise StopPilot("raw_size_cap_2GB")
        previous_end = store.state.get("last_job_end")
        runner.gap(
            "planned_job_boundary",
            "duty_cycle_or_initial_boundary",
            start=previous_end,
            end=started,
        )
        # Do not compare book cadence across the explicitly planned job boundary.
        store.state["last_quotes"] = {}
        if client is None:
            runner.client = PublicClient(
                deadline,
                config["end_utc"],
                runner.gap,
                clock,
                wall,
                sleep,
                runner.raw,
                http_dates=http_dates,
                evidence=runner.http_evidence,
                mono_ns=mono_ns,
            )
        elif isinstance(client, PublicClient):
            client.evidence = runner.http_evidence
            client.mono_ns = mono_ns
        if socket_factory is None:
            from .pilot_ws import MarketSocket

            runner.socket_factory = MarketSocket
        runner.safe(lambda: runner.refresh("start"), "metadata_start")
        # Reserve bounded time for the mandatory end fee/metadata observation.
        ending_reserve = min(90, len(roster["selected"]) * 0.7 + 2)
        runner.capture(max(clock(), deadline - ending_reserve))
        runner.safe(lambda: runner.refresh("end"), "metadata_end")
        store.flush()
        manifest["status"] = "completed"
    except Deadline:
        manifest["status"] = "deadline"
        runner.gap("job_deadline", "request stopped at capture/window boundary")
    except StopPilot as exc:
        finish_stop(exc)
    except Exception as exc:
        manifest.update(status="failed", error_type=type(exc).__name__)
        runner.errors += 1
        raise
    finally:
        try:
            if runner.roster_status.loaded and not store.cap_exceeded:
                runner.write(
                    "roster_status_state",
                    [
                        {
                            **runner.base(),
                            "state": runner.roster_status.checkpoint(run_id),
                        }
                    ],
                )
            store.flush()
        except StopPilot as exc:
            finish_stop(exc)
        manifest["clock_diagnostics"]["ntp"].extend(clock_sampler("end", wall=wall))
        manifest["clock_diagnostics"]["http_dates"] = http_dates.summary()
        finished = stamp(wall())
        store.state["last_job_end"] = finished
        store.save()
        manifest.update(
            finished_at=finished,
            errors=runner.errors,
            row_counts=dict(runner.counts),
            discarded_row_counts=dict(store.discarded_counts),
            storage_discard_started_at=store.first_discard_at,
            excluded_markets=store.state["excluded"],
            raw_bytes=store.state["raw_bytes"],
            actual_duration_seconds=wall() - utc_seconds(started),
            capture_started_at=runner.capture_started_at,
            capture_finished_at=runner.capture_finished_at,
        )
        runner.gap(
            "planned_job_boundary", "capture_ended; next_start_UNKNOWN", start=finished
        )
        manifest["row_counts"] = dict(runner.counts, runs=runner.counts["runs"] + 1)
        manifest["coverage_tokens_with_quotes"] = sorted(runner.covered_tokens)
        manifest["coverage_tokens_without_quotes"] = sorted(
            set(runner.tokens) - runner.covered_tokens
        )
        runner.write(
            "runs",
            [
                {
                    **runner.base(),
                    **manifest,
                    "clock_diagnostics": json.dumps(
                        manifest["clock_diagnostics"], sort_keys=True
                    ),
                }
            ],
            control=True,
        )
        folder = Path(root) / "run_manifests"
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / f"{run_id}.json").open("x") as f:
            json.dump(manifest, f, sort_keys=True, indent=2)
    return manifest
