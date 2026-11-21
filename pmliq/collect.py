"""Rate-limited public endpoint collection; immutable gzip CSV partitions."""

import csv
import gzip
import hashlib
import json
import logging
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests

from .auth import own_trades
from .history import EXPECTED_SECONDS, changes, gaps, previous_rows

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
DATA = "https://data-api.polymarket.com"


def now():
    return datetime.now(timezone.utc).isoformat()


def market_category(market):
    if market.get("category"):
        return market["category"]
    labels = set()
    for event in market.get("events") or []:
        for tag in event.get("tags") or []:
            label = tag.get("label") if isinstance(tag, dict) else tag
            if isinstance(label, str) and label.strip():
                labels.add(label.strip())
    return "; ".join(sorted(labels)) or None


class Client:
    def __init__(self, interval=0.15):
        self.session = requests.Session()
        self.interval = interval
        self.response_observer = None

    def get(self, url, **params):
        for attempt in range(3):
            time.sleep(self.interval)
            try:
                response = self.session.get(url, params=params, timeout=25)
                if response.status_code == 429 or response.status_code >= 500:
                    time.sleep(2**attempt)
                    response.raise_for_status()
                response.raise_for_status()
                self.last_response_bytes = response.content
                if self.response_observer is not None:
                    self.response_observer(response.content)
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
    row.update(
        fill_ts=t.get("timestamp"),
        recv_ts=now(),
        trade_id=t.get("id"),
        tx_hash=t.get("transaction_hash"),
        order_id=t.get("taker_order_id"),
        maker_order_ids=json.dumps(t.get("maker_orders")),
        status=t.get("status"),
        is_own=False,
        liquidity_role=None,
        fee_rate_bps=t.get("fee_rate_bps", t.get("feeRateBps")),
        fee_paid=t.get("fee_paid"),
        rebate=t.get("rebate"),
        fee_source="reported"
        if t.get("fee_rate_bps", t.get("feeRateBps")) is not None
        else "unavailable",
    )
    return row


def write_rows(root, table, rows, run_id):
    partitions = defaultdict(list)
    for row in rows:
        partitions[row["collected_at"][:10]].append(row)
    for date, partition in partitions.items():
        path = Path(root) / table / f"date={date}"
        path.mkdir(parents=True, exist_ok=True)
        with gzip.open(path / f"{run_id}.csv.gz", "xt", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(partition[0]))
            writer.writeheader()
            writer.writerows(partition)


def collect(
    root="data",
    top=50,
    trade_limit=100,
    interval=0.15,
    expected_seconds=EXPECTED_SECONDS,
):
    started = now()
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
    old_metadata = previous_rows(root, "markets")
    latest = {m["condition_id"]: m for m in old_metadata}
    selected = {m["conditionId"] for m in markets}
    for condition, prior in latest.items():
        if condition not in selected and prior.get("resolution_status") != "resolved":
            try:
                tracked = client.get(GAMMA + "/markets", condition_ids=condition)
                markets.extend(m for m in tracked if m.get("conditionId") == condition)
            except Exception:
                logging.exception("Tracked market refresh: %s", condition)
                errors += 1
    metadata = []
    for market in markets:
        condition = market.get("conditionId")
        try:
            tokens = market["clobTokenIds"]
            tokens = json.loads(tokens) if isinstance(tokens, str) else tokens
            if not isinstance(tokens, list):
                raise ValueError("Token IDs must be a list")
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
        rewards = config.get("rewards") or {}
        metadata.append(
            dict(
                run_id=run_id,
                collected_at=now(),
                condition_id=condition,
                tick_size=config.get(
                    "minimum_tick_size", market.get("orderPriceMinTickSize")
                ),
                min_order_size=config.get(
                    "minimum_order_size", market.get("orderMinSize")
                ),
                neg_risk=market.get("negRisk"),
                category=market_category(market),
                end_date=market.get("endDate"),
                closed=market.get("closed"),
                resolution_status=market.get("umaResolutionStatus"),
                outcome_prices=market.get("outcomePrices"),
                outcomes=market.get("outcomes"),
                closed_time=market.get("closedTime"),
                rewards_min_size=rewards.get("min_size"),
                rewards_max_spread=rewards.get("max_spread"),
                reward_rates=json.dumps(rewards.get("rates")),
                clob_rewards=json.dumps(market.get("clobRewards")),
            )
        )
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
                        bids=json.dumps(book.get("bids", [])),
                        asks=json.dumps(book.get("asks", [])),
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
                if row["fee_rate_bps"] is None:
                    row["fee_rate_bps"] = config.get("taker_base_fee")
                    row["fee_source"] = (
                        "derived" if row["fee_rate_bps"] is not None else "unavailable"
                    )
                tables["fills"].append(dict(run_id=run_id, collected_at=now(), **row))
        except Exception:
            logging.exception("Trades: %s", condition)
            errors += 1
    try:
        private = own_trades(client)
        for trade in private or []:
            trade = dict(
                trade,
                condition_id=trade.get("market"),
                token_id=trade.get("asset_id"),
                timestamp=trade.get("match_time"),
            )
            row = parse_trade(trade)
            row.update(is_own=True, liquidity_role=trade.get("trader_side"))
            tables["fills"].append(dict(run_id=run_id, collected_at=now(), **row))
    except Exception as exc:
        # Never log private response bodies or credential headers.
        logging.error("Optional L2 trade fetch failed: %s", type(exc).__name__)
        errors += 1
    tables["fee_regimes"] = changes(tables["fees"], previous_rows(root, "fee_regimes"))
    tables["gaps"] = gaps(
        tables["quotes"], previous_rows(root, "quotes"), expected_seconds
    )
    tables["markets"] = metadata
    tables["runs"] = [
        dict(
            run_id=run_id,
            collected_at=now(),
            logger_version="0.2.0",
            started_at=started,
            finished_at=now(),
            markets=json.dumps([m["conditionId"] for m in markets]),
            expected_seconds=expected_seconds,
            errors=errors,
        )
    ]
    for table, rows in tables.items():
        write_rows(root, table, rows, run_id)
    counts = {k: len(v) for k, v in tables.items()}
    print(json.dumps(dict(run_id=run_id, **counts, errors=errors)), flush=True)
    if not tables["quotes"]:
        raise RuntimeError("No quotes collected")
    return counts
