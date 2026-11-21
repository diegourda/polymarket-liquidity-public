"""Rate-limited public endpoint collection; immutable gzip CSV partitions."""

import csv
import gzip
import hashlib
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
DATA = "https://data-api.polymarket.com"


def now():
    return datetime.now(timezone.utc).isoformat()


class Client:
    def __init__(self, interval=0.15):
        self.session = requests.Session()
        self.interval = interval

    def get(self, url, **params):
        for attempt in range(3):
            time.sleep(self.interval)
            try:
                response = self.session.get(url, params=params, timeout=25)
                if response.status_code == 429 or response.status_code >= 500:
                    time.sleep(2**attempt)
                    response.raise_for_status()
                response.raise_for_status()
                return response.json()
            except (requests.RequestException, ValueError):
                if attempt == 2 or (
                    "response" in locals() and 400 <= response.status_code < 429
                ):
                    raise


def book_metrics(book):
    bids = [(float(x["price"]), float(x["size"])) for x in book.get("bids", [])]
    asks = [(float(x["price"]), float(x["size"])) for x in book.get("asks", [])]
    bid = max((p for p, s in bids), default=None)
    ask = min((p for p, s in asks), default=None)
    valid = bid is not None and ask is not None and ask >= bid
    mid = (ask + bid) / 2 if valid else None
    result = dict(
        best_bid=bid, best_ask=ask, mid=mid, spread=ask - bid if valid else None
    )
    for cents in (1, 2, 5):
        for side, levels in [("bid", bids), ("ask", asks)]:
            result[f"{side}_depth_{cents}c"] = (
                sum(s for p, s in levels if abs(p - mid) <= cents / 100 + 1e-10)
                if mid is not None
                else None
            )
    return result


def parse_trade(t):
    row = {
        k: t.get(k)
        for k in (
            "condition_id",
            "token_id",
            "side",
            "size",
            "price",
            "timestamp",
            "transaction_hash",
        )
    }
    # Public API has no execution id: this composite can collapse identical fills.
    identity = [row, t.get("proxy_wallet")]
    row["trade_key"] = hashlib.sha256(
        json.dumps(identity, sort_keys=True).encode()
    ).hexdigest()
    return row


def write_rows(root, table, rows, run_id):
    if not rows:
        return
    path = Path(root) / table / f"date={rows[0]['collected_at'][:10]}"
    path.mkdir(parents=True, exist_ok=True)
    with gzip.open(path / f"{run_id}.csv.gz", "xt", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def collect(root="data", top=50, trade_limit=100, interval=0.15):
    client = Client(interval)
    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        + "-"
        + uuid.uuid4().hex[:8]
    )
    tables = {k: [] for k in ("fees", "quotes", "fills")}
    markets = client.get(
        GAMMA + "/markets",
        active="true",
        closed="false",
        order="volume24hr",
        ascending="false",
        limit=top,
    )
    errors = 0
    for market in markets:
        condition = market.get("conditionId")
        try:
            tokens = market["clobTokenIds"]
            tokens = json.loads(tokens) if isinstance(tokens, str) else tokens
        except (KeyError, ValueError, TypeError):
            logging.exception("Invalid tokens: %s", condition)
            errors += 1
            continue
        try:
            config = client.get(CLOB + "/markets/" + condition)
        except Exception:
            logging.exception("CLOB config: %s", condition)
            config = {}
            errors += 1
        for token in tokens:
            fee = dict(
                run_id=run_id,
                collected_at=now(),
                condition_id=condition,
                token_id=token,
                question=market.get("question"),
                volume24hr=market.get("volume24hr"),
                fees_enabled=market.get("feesEnabled"),
                fee_type=market.get("feeType"),
                fee_schedule=json.dumps(market.get("feeSchedule")),
                gamma_maker_bps=market.get("makerBaseFee"),
                gamma_taker_bps=market.get("takerBaseFee"),
                maker_base_bps=config.get("maker_base_fee"),
                taker_base_bps=config.get("taker_base_fee"),
                token_base_bps=None,
            )
            try:
                fee["token_base_bps"] = client.get(
                    CLOB + "/fee-rate", token_id=token
                ).get("base_fee")
            except Exception:
                logging.exception("Fee rate: %s", token)
                errors += 1
            tables["fees"].append(fee)
            try:
                book = client.get(CLOB + "/book", token_id=token)
                tables["quotes"].append(
                    dict(
                        run_id=run_id,
                        collected_at=now(),
                        condition_id=condition,
                        token_id=token,
                        book_timestamp=book.get("timestamp"),
                        book_hash=book.get("hash"),
                        **book_metrics(book),
                    )
                )
            except Exception:
                logging.exception("Book: %s", token)
                errors += 1
        try:
            payload = client.get(
                DATA + "/v2/trades", condition=condition, limit=trade_limit
            )
            for trade in payload["data"]:
                row = parse_trade(trade)
                if row["condition_id"] != condition:
                    raise ValueError("Trade endpoint ignored condition filter")
                tables["fills"].append(dict(run_id=run_id, collected_at=now(), **row))
        except Exception:
            logging.exception("Trades: %s", condition)
            errors += 1
    for table, rows in tables.items():
        write_rows(root, table, rows, run_id)
    counts = {k: len(v) for k, v in tables.items()}
    print(json.dumps(dict(run_id=run_id, **counts, errors=errors)), flush=True)
    if not tables["quotes"]:
        raise RuntimeError("No quotes collected")
    return counts
