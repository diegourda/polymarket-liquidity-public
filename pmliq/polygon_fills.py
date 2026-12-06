"""Decode and match Polymarket Polygon settlement fills.

The loader uses only transaction receipts.  It recognizes CTF Exchange V2,
Neg Risk CTF Exchange V2, and Protocol V2 ExchangeV3, which emit the same
OrderFilled/OrdersMatched/FeeCharged event signatures.  Amounts are kept in
raw six-decimal exchange units; no fee schedule is inferred.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

POLYGON_CHAIN_ID = 137
UNIT = Decimal(10**6)
PUBLIC_RPC_URL = "https://polygon-bor-rpc.publicnode.com"

ORDER_FILLED_TOPIC = (
    "0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee"
)
ORDERS_MATCHED_TOPIC = (
    "0x174b3811690657c217184f89418266767c87e4805d09680c39fc9c031c0cab7c"
)
FEE_CHARGED_TOPIC = "0x55bb3cade9d43b798a4fe5ffdd05024b2d7870df53920673bfc7e68047cd0ab1"

EXCHANGES = {
    "0xe111180000d2663c0091e4f400237545b87b996b": {
        "name": "ctf_exchange_v2",
        "deployment_block": 84902353,
    },
    "0xe2222d279d744050d28e00520010520000310f59": {
        "name": "negrisk_exchange_v2",
        "deployment_block": 85058176,
    },
    "0xe3333700ca9d93003f00f0f71f8515005f6c00aa": {
        "name": "exchange_v3",
        "deployment_block": 87479471,
    },
}


def hex_bytes(value: Any, size: int) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        f"0x[0-9a-fA-F]{{{2 * size}}}", value
    ):
        raise ValueError(f"expected {size} hex bytes")
    return value.lower()


def quantity(value: Any) -> int:
    if not isinstance(value, str) or not re.fullmatch(
        r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)", value
    ):
        raise ValueError("invalid JSON-RPC quantity")
    return int(value, 16)


def topic_address(word: str) -> str:
    word = hex_bytes(word, 32)
    if not word.startswith("0x" + "0" * 24):
        raise ValueError("nonzero padding in indexed address")
    return "0x" + word[-40:]


def data_words(data: str, count: int) -> list[int]:
    raw = hex_bytes(data, 32 * count)[2:]
    return [int(raw[i : i + 64], 16) for i in range(0, len(raw), 64)]


def bytes32_word(value: int) -> str:
    return "0x" + value.to_bytes(32, "big").hex()


def side_name(value: int) -> str:
    if value not in (0, 1):
        raise ValueError("invalid exchange order side")
    return ("BUY", "SELL")[value]


def parse_order_filled(log: dict) -> dict:
    topics = [hex_bytes(topic, 32) for topic in log["topics"]]
    if len(topics) != 4:
        raise ValueError("wrong OrderFilled topic count")
    words = data_words(log["data"], 7)
    return {
        "log_index": quantity(log["logIndex"]),
        "order_hash": topics[1],
        # In the contract ABI this field is named maker because it is the
        # wallet that signed the order. On passive legs it is the maker; on
        # the aggregate taker leg it is the taker wallet.
        "wallet": topic_address(topics[2]),
        "counterparty": topic_address(topics[3]),
        "side": side_name(words[0]),
        "token_id": str(words[1]),
        "maker_amount_raw": words[2],
        "taker_amount_raw": words[3],
        "fee_raw": words[4],
        "builder": bytes32_word(words[5]),
        "metadata": bytes32_word(words[6]),
    }


def parse_orders_matched(log: dict) -> dict:
    topics = [hex_bytes(topic, 32) for topic in log["topics"]]
    if len(topics) != 3:
        raise ValueError("wrong OrdersMatched topic count")
    words = data_words(log["data"], 4)
    return {
        "log_index": quantity(log["logIndex"]),
        "order_hash": topics[1],
        "taker_wallet": topic_address(topics[2]),
        "side": side_name(words[0]),
        "token_id": str(words[1]),
        "maker_amount_raw": words[2],
        "taker_amount_raw": words[3],
    }


def parse_fee_charged(log: dict) -> dict:
    topics = [hex_bytes(topic, 32) for topic in log["topics"]]
    if len(topics) != 2:
        raise ValueError("wrong FeeCharged topic count")
    return {
        "log_index": quantity(log["logIndex"]),
        "receiver": topic_address(topics[1]),
        "amount_raw": data_words(log["data"], 1)[0],
    }


def validate_receipt(receipt: dict, chain_id: int) -> tuple[str, str, int]:
    if chain_id != POLYGON_CHAIN_ID or quantity(receipt["status"]) != 1:
        raise ValueError("requires a successful Polygon mainnet receipt")
    tx_hash = hex_bytes(receipt["transactionHash"], 32)
    block_hash = hex_bytes(receipt["blockHash"], 32)
    block_number = quantity(receipt["blockNumber"])
    logs = receipt.get("logs")
    if not isinstance(logs, list):
        raise ValueError("expected receipt logs")
    previous = None
    for log in logs:
        index = quantity(log["logIndex"])
        if previous is not None and index != previous + 1:
            raise ValueError("receipt logs must be complete and ordered")
        previous = index
        if (
            log.get("removed", False) is not False
            or hex_bytes(log["transactionHash"], 32) != tx_hash
            or hex_bytes(log["blockHash"], 32) != block_hash
            or quantity(log["blockNumber"]) != block_number
        ):
            raise ValueError("removed log or inconsistent receipt identity")
    return tx_hash, block_hash, block_number


def receipt_exchange_events(receipt: dict) -> list[tuple[str, dict, str]]:
    events = []
    for log in receipt["logs"]:
        emitter = hex_bytes(log["address"], 20)
        if emitter not in EXCHANGES or not log.get("topics"):
            continue
        topic = hex_bytes(log["topics"][0], 32)
        if topic == ORDER_FILLED_TOPIC:
            events.append(("fill", parse_order_filled(log), emitter))
        elif topic == ORDERS_MATCHED_TOPIC:
            events.append(("match", parse_orders_matched(log), emitter))
        elif topic == FEE_CHARGED_TOPIC:
            events.append(("fee", parse_fee_charged(log), emitter))
    return events


def same_order(order: dict, summary: dict) -> bool:
    return (
        all(
            order[key] == summary[key]
            for key in (
                "order_hash",
                "side",
                "token_id",
                "maker_amount_raw",
                "taker_amount_raw",
            )
        )
        and order["wallet"] == summary["taker_wallet"]
    )


def decode_receipt(receipt: dict, chain_id: int = POLYGON_CHAIN_ID) -> dict:
    """Decode every complete match batch in one successful receipt.

    A batch ends at OrdersMatched. The immediately corresponding aggregate
    OrderFilled is the taker order; prior OrderFilled events whose indexed
    counterparty is that wallet are passive maker legs. FeeCharged names the
    receiver, not the payer; payer-level amounts come from each OrderFilled's
    fee field. Their sums must agree within the batch.
    """
    tx_hash, block_hash, block_number = validate_receipt(receipt, chain_id)
    events = receipt_exchange_events(receipt)
    groups = []
    current = []
    for event in events:
        current.append(event)
        if event[0] == "match":
            groups.append(current)
            current = []

    matches = []
    for group in groups:
        kind, summary, emitter = group[-1]
        if {event_emitter for _, _, event_emitter in group} != {emitter}:
            raise ValueError("multiple exchanges in one match batch")
        meta = EXCHANGES[emitter]
        if block_number < meta["deployment_block"]:
            raise ValueError("exchange event predates recognized deployment")
        fills = [
            event
            for kind, event, event_emitter in group
            if kind == "fill" and event_emitter == emitter
        ]
        fee_events = [
            event
            for kind, event, event_emitter in group
            if kind == "fee" and event_emitter == emitter
        ]
        taker = None
        for fill in reversed(fills):
            if fill["log_index"] < summary["log_index"] and same_order(fill, summary):
                taker = fill
                break
        if taker is None:
            raise ValueError("aggregate taker fill and OrdersMatched disagree")
        makers = [fill for fill in fills if fill["log_index"] < taker["log_index"]]
        if not makers:
            raise ValueError("match batch has no passive maker fill")
        for maker in makers:
            if (
                maker["counterparty"] != taker["wallet"]
                or maker["counterparty"] == emitter
            ):
                raise ValueError(
                    "passive fill counterparty is inconsistent with the taker"
                )
        if taker["counterparty"] != emitter:
            raise ValueError("aggregate taker fill is not closed by the exchange")
        order_fee_total = taker["fee_raw"] + sum(order["fee_raw"] for order in makers)
        fee_event_total = sum(event["amount_raw"] for event in fee_events)
        if order_fee_total != fee_event_total:
            raise ValueError("order fee fields and FeeCharged events disagree")
        if len({order["token_id"] for order in [taker, *makers]}) > 2:
            raise ValueError("more than two outcome tokens in one match batch")
        direct_count = 0
        matched_shares = 0
        matched_consideration = 0
        for maker in makers:
            same_token = maker["token_id"] == taker["token_id"]
            same_side = maker["side"] == taker["side"]
            if same_token == same_side:
                raise ValueError("inconsistent token and side across match legs")
            shares = (
                maker["taker_amount_raw"]
                if maker["side"] == "BUY"
                else maker["maker_amount_raw"]
            )
            consideration = (
                maker["maker_amount_raw"]
                if maker["side"] == "BUY"
                else maker["taker_amount_raw"]
            )
            direct_count += int(same_token)
            matched_shares += shares
            # Complementary legs mint or merge one collateral unit per share;
            # the remainder after the passive leg's consideration is the
            # taker's contributed or received principal for that leg.
            matched_consideration += (
                consideration if same_token else shares - consideration
            )
        gross_received = (
            matched_shares if taker["side"] == "BUY" else matched_consideration
        )
        matched_input = (
            matched_consideration if taker["side"] == "BUY" else matched_shares
        )
        if gross_received != taker["taker_amount_raw"]:
            raise ValueError("gross taker receipts do not balance with passive legs")
        residual_input = taker["maker_amount_raw"] - matched_input
        if residual_input < 0:
            raise ValueError("passive legs exceed the taker order input")
        if direct_count == len(makers):
            route = "direct"
            if residual_input:
                raise ValueError("ordinary match order amounts do not balance")
        else:
            route = "mint" if taker["side"] == "BUY" else "merge"
            if direct_count:
                route = "direct_and_" + route
        accounting = {
            "route": route,
            "matched_shares_raw": matched_shares,
            "matched_consideration_raw": matched_consideration,
            "offered_asset": "collateral"
            if taker["side"] == "BUY"
            else "taker_outcome",
            "emitted_input_minus_matched_input_raw": residual_input,
        }
        matches.append(
            {
                "exchange": emitter,
                "exchange_name": meta["name"],
                "summary_log_index": summary["log_index"],
                "taker_order": taker,
                "maker_orders": makers,
                "fee_events": fee_events,
                "maker_fee_total_raw": sum(order["fee_raw"] for order in makers),
                "order_accounting": accounting,
            }
        )
    return {
        "chain_id": chain_id,
        "transaction_hash": tx_hash,
        "block_hash": block_hash,
        "block_number": block_number,
        "matches": matches,
        "unmatched_exchange_events": len(current),
    }


def shares_raw(order: dict) -> int:
    return (
        order["taker_amount_raw"]
        if order["side"] == "BUY"
        else order["maker_amount_raw"]
    )


def gross_consideration_raw(order: dict) -> int:
    return (
        order["maker_amount_raw"]
        if order["side"] == "BUY"
        else order["taker_amount_raw"]
    )


def decimal_units(raw: int) -> Decimal:
    return Decimal(raw) / UNIT


def execution_shares_raw(match: dict) -> int:
    return match["order_accounting"]["matched_shares_raw"]


def execution_consideration_raw(match: dict) -> int:
    return match["order_accounting"]["matched_consideration_raw"]


def execution_gross_price(match: dict) -> Decimal:
    shares = execution_shares_raw(match)
    if shares == 0:
        raise ValueError("zero-share match")
    return Decimal(execution_consideration_raw(match)) / Decimal(shares)


def decimal_value(value: Any) -> Decimal:
    return Decimal(str(value))


def order_matches_public_trade(
    match: dict, row: dict, size_tolerance: Decimal, price_tolerance: Decimal
) -> bool:
    order = match["taker_order"]
    if order["token_id"] != str(row.get("token_id")) or order["side"] != str(
        row.get("side")
    ):
        return False
    size = decimal_units(execution_shares_raw(match))
    price = execution_gross_price(match)
    return (
        abs(size - decimal_value(row.get("size"))) <= size_tolerance
        and abs(price - decimal_value(row.get("price"))) <= price_tolerance
    )


def match_public_trade(
    row: dict,
    receipt: dict | None,
    chain_id: int = POLYGON_CHAIN_ID,
    size_tolerance: Decimal = Decimal("0.000001"),
    price_tolerance: Decimal = Decimal("0.00000001"),
) -> dict:
    """Match one public trade row to one decoded aggregate taker order.

    Public size and price are gross execution quantity and price. The chain
    fee is not included in that price: BUY fees are collateral paid in
    addition to gross cost, while SELL fees are deducted from gross proceeds.
    """
    result = {
        "transaction_hash": row.get("transaction_hash") or row.get("tx_hash"),
        "token_id": str(row.get("token_id")),
        "side": row.get("side"),
        "match_status": "no_receipt",
    }
    if receipt is None:
        return result
    row_tx_hash = hex_bytes(result["transaction_hash"], 32)
    if hex_bytes(receipt["transactionHash"], 32) != row_tx_hash:
        raise ValueError("receipt transaction hash does not match the public trade row")
    decoded = decode_receipt(receipt, chain_id)
    candidates = []
    for match in decoded["matches"]:
        order = match["taker_order"]
        if order_matches_public_trade(match, row, size_tolerance, price_tolerance):
            candidates.append((match, order))
    result["candidate_count"] = len(candidates)
    if len(candidates) != 1:
        result["match_status"] = (
            "ambiguous" if candidates else "no_matching_taker_order"
        )
        return result
    match, order = candidates[0]
    maker_orders = match["maker_orders"]
    result.update(
        {
            "match_status": "matched",
            "chain_id": chain_id,
            "block_number": decoded["block_number"],
            "block_hash": decoded["block_hash"],
            "exchange": match["exchange"],
            "exchange_name": match["exchange_name"],
            "taker_wallet": order["wallet"],
            "taker_order_hash": order["order_hash"],
            "taker_fee_raw": order["fee_raw"],
            "maker_wallets": [maker["wallet"] for maker in maker_orders],
            "maker_order_hashes": [maker["order_hash"] for maker in maker_orders],
            "maker_fees_raw": [maker["fee_raw"] for maker in maker_orders],
            "maker_fee_total_raw": match["maker_fee_total_raw"],
            "maker_order_count": len(maker_orders),
            "route": match["order_accounting"]["route"],
            "emitted_input_minus_matched_input_raw": match["order_accounting"][
                "emitted_input_minus_matched_input_raw"
            ],
            "chain_size": str(decimal_units(execution_shares_raw(match))),
            "chain_gross_price": str(execution_gross_price(match)),
            "chain_gross_consideration": str(
                decimal_units(execution_consideration_raw(match))
            ),
        }
    )
    return result


def rpc_batch(
    url: str,
    method: str,
    params_batch: list[list[Any]],
    timeout: int = 40,
    retries: int = 4,
) -> list[dict]:
    request_body = [
        {"jsonrpc": "2.0", "id": index, "method": method, "params": params}
        for index, params in enumerate(params_batch)
    ]
    payload = json.dumps(request_body).encode()
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(
                url, data=payload, headers={"content-type": "application/json"}
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = json.load(response)
            if not isinstance(body, list) or len(body) != len(request_body):
                raise ValueError("invalid JSON-RPC batch response")
            return sorted(body, key=lambda item: item["id"])
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            if attempt == retries:
                raise
            time.sleep(2**attempt)
    raise AssertionError("unreachable")


def fetch_transaction_receipts(
    transaction_hashes: list[str],
    rpc_url: str = PUBLIC_RPC_URL,
    batch_size: int = 40,
    post_batch: Callable[[str, str, list[list[Any]]], list[dict]] | None = None,
) -> dict[str, dict]:
    """Fetch receipts by hash with JSON-RPC batching, preserving unique input order."""
    post = post_batch or rpc_batch
    hashes = list(
        dict.fromkeys(hex_bytes(tx_hash, 32) for tx_hash in transaction_hashes)
    )
    receipts = {}
    for start in range(0, len(hashes), batch_size):
        chunk = hashes[start : start + batch_size]
        responses = post(
            rpc_url, "eth_getTransactionReceipt", [[tx_hash] for tx_hash in chunk]
        )
        for tx_hash, response in zip(chunk, responses):
            if response.get("error") or response.get("result") is None:
                continue
            receipts[tx_hash] = response["result"]
    return receipts


def load_trade_matches(
    rows: list[dict],
    rpc_url: str = PUBLIC_RPC_URL,
    batch_size: int = 40,
    post_batch: Callable[[str, str, list[list[Any]]], list[dict]] | None = None,
) -> list[dict]:
    """Fetch receipts and return one chain-match result per public trade row."""
    tx_hashes = [row.get("transaction_hash") or row.get("tx_hash") for row in rows]
    receipts = fetch_transaction_receipts(tx_hashes, rpc_url, batch_size, post_batch)
    output = []
    for row, tx_hash in zip(rows, tx_hashes):
        output.append(match_public_trade(row, receipts.get(hex_bytes(tx_hash, 32))))
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "fills_csv",
        type=Path,
        help="CSV with transaction_hash, token_id, side, size and price",
    )
    parser.add_argument("out_jsonl", type=Path)
    parser.add_argument("--rpc-url", default=PUBLIC_RPC_URL)
    parser.add_argument("--batch-size", type=int, default=40)
    args = parser.parse_args()
    if args.fills_csv.resolve() == args.out_jsonl.resolve():
        parser.error("output path must differ from input CSV")
    with args.fills_csv.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    results = load_trade_matches(rows, args.rpc_url, args.batch_size)
    with args.out_jsonl.open("x") as handle:
        for result in results:
            handle.write(json.dumps(result, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
