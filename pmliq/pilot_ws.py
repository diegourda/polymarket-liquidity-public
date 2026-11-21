"""Public market channel reader; bounded queue, explicit drops, no credentials."""

import json
import queue
import threading

import websocket

from .collect import now

URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"


class MarketSocket:
    def __init__(self, tokens, max_queue=2000):
        self.events = queue.Queue(maxsize=max_queue)
        self.tokens = tokens
        self.connected = False
        self.drops = 0
        self.app = None
        self.thread = None

    def emit(self, kind, payload):
        try:
            self.events.put_nowait((kind, payload, now()))
        except queue.Full:
            self.drops += 1

    def open(self, app):
        app.send(json.dumps({"assets_ids": self.tokens, "type": "market"}))
        self.connected = True
        self.emit("ws_connect", {})

    def message(self, app, message):
        if message.strip().upper() == "PONG":
            return
        self.emit("frame", message)

    def close(self, app, code, reason):
        self.connected = False
        self.emit("ws_drop", {"code": code})

    def error(self, app, error):
        self.connected = False
        status = getattr(error, "status_code", None)
        self.emit("ws_error", {"type": type(error).__name__, "status": status})

    def start(self):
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
        while len(result) < limit:
            try:
                result.append(self.events.get_nowait())
            except queue.Empty:
                break
        if self.drops:
            result.append(("ws_message_drop", {"count": self.drops}, now()))
            self.drops = 0
        return result

    def stop(self):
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
