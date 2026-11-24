"""Public market channel reader; bounded queue, explicit drops, no credentials."""

import json
import queue
import threading
import time

import websocket

from .pilot_evidence import receipt, token_hash, uid

URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"


class MarketSocket:
    def __init__(
        self, tokens, max_queue=2000, wall=time.time, mono_ns=time.monotonic_ns
    ):
        self.events = queue.Queue(maxsize=max_queue)
        self.tokens = tokens
        self.connected = False
        self.drops = 0
        self.app = None
        self.thread = None
        self.wall, self.mono_ns = wall, mono_ns
        self.ws_session_id, self.ws_connection_id = uid(), uid()
        self.subscription_id = None
        self.lock = threading.RLock()
        self.overflow_meta = None
        self.loss_generation = 0
        self.close_request = None

    def emit(self, kind, payload, meta=None):
        meta = dict(
            meta or receipt(self.wall, self.mono_ns),
            ws_session_id=self.ws_session_id,
            ws_connection_id=self.ws_connection_id,
            event_id=uid(),
        )
        with self.lock:
            if kind in ("ws_error", "ws_drop"):
                self.loss_generation += 1
            try:
                self.events.put_nowait((kind, payload, meta["received_at"], meta))
            except queue.Full:
                self.drops += 1
                self.loss_generation += 1
                if self.overflow_meta is None:
                    self.overflow_meta = dict(
                        meta,
                        loss_onset_at=meta["received_at"],
                        loss_onset_mono_ns=meta["received_mono_ns"],
                        onset_basis="first_queue_rejection",
                    )
                self.overflow_meta["last_loss_received_mono_ns"] = meta[
                    "received_mono_ns"
                ]

    def subscribe(self, app, tokens, action="initial"):
        if action not in ("initial", "subscribe", "unsubscribe"):
            raise ValueError("unknown_subscription_action")
        tokens = list(tokens)
        self.subscription_id = uid()
        payload = json.dumps(
            {
                "assets_ids": tokens,
                **(
                    {"type": "market"} if action == "initial" else {"operation": action}
                ),
            }
        )
        meta = receipt(self.wall, self.mono_ns)
        details = dict(
            subscription_id=self.subscription_id,
            action=action,
            requested_token_ids=json.dumps(tokens),
            token_list_sha256=token_hash(tokens),
            request_payload=payload,
            sent_at=meta["received_at"],
            sent_mono_ns=meta["received_mono_ns"],
            ack_received_at=None,
            ack_unknown=True,
            ack_raw_event_id=None,
        )
        try:
            app.send(payload)
        except Exception:
            self.emit("ws_subscription", dict(details, send_status="failed"), meta)
            raise
        self.emit("ws_subscription", dict(details, send_status="sent"), meta)
        self.tokens = (
            tokens
            if action == "initial"
            else sorted(
                set(self.tokens).union(tokens)
                if action == "subscribe"
                else set(self.tokens).difference(tokens)
            )
        )

    def open(self, app):
        self.subscribe(app, self.tokens)
        self.connected = True
        self.emit("ws_connect", {})

    def message(self, app, message):
        if message.strip().upper() == "PONG":
            return
        self.emit("frame", message)

    def close(self, app, code, reason):
        meta = receipt(self.wall, self.mono_ns)
        self.connected = False
        request = self.close_request
        self.emit(
            "ws_drop",
            dict(
                code=code,
                close_reason=reason,
                close_code_unknown=code is None,
                close_reason_unknown=reason is None,
                close_initiator="local" if request else "unknown",
                close_intent=request["close_intent"] if request else "unknown",
                shutdown_reason_unknown=request is None,
                shutdown_reason=request["shutdown_reason"] if request else None,
            ),
            meta,
        )

    def error(self, app, error):
        self.connected = False
        status = getattr(error, "status_code", None)
        self.emit(
            "ws_error",
            {
                "type": type(error).__name__,
                "status": status,
                "message": str(error)[:200],
            },
        )

    def start(self):
        self.emit("ws_attempt", {})
        self.app = websocket.WebSocketApp(
            URL,
            on_open=self.open,
            on_message=self.message,
            on_close=self.close,
            on_error=self.error,
        )
        self.thread = threading.Thread(
            target=self.app.run_forever,
            kwargs={"ping_interval": 10, "ping_timeout": 5},
            daemon=True,
        )
        self.thread.start()

    def drain(self, limit=1000):
        result = []
        with self.lock:
            if self.drops:
                meta = self.overflow_meta
                result.append(
                    (
                        "ws_message_drop",
                        {"count": self.drops},
                        meta["received_at"],
                        meta,
                    )
                )
                self.drops, self.overflow_meta = 0, None
            for _ in range(limit):
                try:
                    result.append(self.events.get_nowait())
                except queue.Empty:
                    break
        return result

    def stop(self, reason="unspecified", intent="unknown"):
        if self.close_request is None:
            self.close_request = dict(
                close_initiator="local", close_intent=intent, shutdown_reason=reason
            )
            self.emit("ws_close_requested", self.close_request)
        if self.app:
            self.app.close()
        if self.thread:
            self.thread.join(timeout=2)

    def ping(self):
        if self.connected:
            try:
                self.app.send("PING")
            except (websocket.WebSocketException, OSError):
                self.connected = False
                self.emit("ws_drop", {"reason": "heartbeat_send_failed"})
