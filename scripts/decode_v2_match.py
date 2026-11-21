"""Decode one CTF V2 match from a complete, locally supplied Polygon RPC receipt."""

import argparse
import json
import re
from pathlib import Path


# Polygon chain 137. Verified ABI, deployment blocks and topic hashes are
# sourced in research/audits/2026-11-19-v2-settlement.md.
EXCHANGES = {
    "0xe111180000d2663c0091e4f400237545b87b996b": 84902353,
    "0xe2222d279d744050d28e00520010520000310f59": 85058176,
}
FILL = "0xd543adfd945773f1a62f74f0ee55a5e3b9b1a28262980ba90b1a89f2ea84d8ee"
MATCH = "0x174b3811690657c217184f89418266767c87e4805d09680c39fc9c031c0cab7c"
FEE = "0x55bb3cade9d43b798a4fe5ffdd05024b2d7870df53920673bfc7e68047cd0ab1"
LAYOUT = {FILL: (4, 7), MATCH: (3, 4), FEE: (2, 1)}


def hex_bytes(value, size):
    if not isinstance(value, str) or not re.fullmatch(f"0x[0-9a-fA-F]{{{2 * size}}}", value):
        raise ValueError(f"expected {size} hex bytes")
    return value.lower()


def quantity(value):
    if not isinstance(value, str) or not re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)", value):
        raise ValueError("invalid JSON-RPC quantity")
    return int(value, 16)


def topic_address(word):
    if not word.startswith("0x" + "0" * 24):
        raise ValueError("nonzero padding in indexed address")
    return "0x" + word[-40:]


def decode(receipt, chain_id):
    """Amounts stay in raw contract units. The caller verifies source and finality."""
    if chain_id != 137 or quantity(receipt["status"]) != 1:
        raise ValueError("requires a successful Polygon mainnet receipt")
    tx = hex_bytes(receipt["transactionHash"], 32)
    block_hash = hex_bytes(receipt["blockHash"], 32)
    block = quantity(receipt["blockNumber"])
    exchange = None
    fills, summaries, fees = [], [], []
    pending_fee = None
    previous = None
    if not isinstance(receipt["logs"], list):
        raise ValueError("expected receipt logs")
    for log in receipt["logs"]:
        index = quantity(log["logIndex"])
        if previous is not None and index != previous + 1:
            raise ValueError("receipt logs must be complete and ordered")
        previous = index
        if (log.get("removed", False) is not False or hex_bytes(log["transactionHash"], 32) != tx
                or hex_bytes(log["blockHash"], 32) != block_hash or quantity(log["blockNumber"]) != block):
            raise ValueError("removed log or inconsistent receipt identity")
        emitter = hex_bytes(log["address"], 20)
        if emitter not in EXCHANGES:
            continue
        topics = [hex_bytes(topic, 32) for topic in log["topics"]]
        if not topics or topics[0] not in LAYOUT:
            continue
        if (exchange and emitter != exchange) or block < EXCHANGES[emitter]:
            raise ValueError("unsupported deployment or multiple exchanges")
        exchange = emitter
        kind = topics[0]
        topic_count, word_count = LAYOUT[kind]
        if len(topics) != topic_count:
            raise ValueError("wrong event topic count")
        raw = hex_bytes(log["data"], 32 * word_count)[2:]
        words = [int(raw[i:i + 64], 16) for i in range(0, len(raw), 64)]
        if kind == FEE:
            if pending_fee is not None or words[0] == 0:
                raise ValueError("fee event lacks a unique charged order")
            pending_fee = dict(log_index=index, receiver=topic_address(topics[1]), amount_raw=words[0])
            fees.append(pending_fee)
            continue
        if words[0] not in (0, 1):
            raise ValueError("invalid V2 order side")
        order = dict(order_hash=topics[1], wallet=topic_address(topics[2]),
                     side=("BUY", "SELL")[words[0]], token_id=str(words[1]),
                     maker_amount_raw=words[2], taker_amount_raw=words[3])
        if kind == MATCH:
            summaries.append((index, order))
        else:
            if words[4] != (pending_fee["amount_raw"] if pending_fee else 0):
                raise ValueError("order fee and fee event disagree")
            if order["side"] == "SELL" and words[4] > order["taker_amount_raw"]:
                raise ValueError("sell order fee exceeds gross proceeds")
            fills.append(dict(**order, log_index=index, taker_field=topic_address(topics[3]),
                              fee_raw=words[4], fee_event_log_index=pending_fee["log_index"] if pending_fee else None))
            pending_fee = None

    if len(summaries) != 1 or len(fills) < 2:
        raise ValueError("requires one match summary and at least two order legs")
    summary_index, summary = summaries[0]
    taker = fills[-1]
    if (taker["log_index"] + 1 != summary_index or taker["taker_field"] != exchange
            or any(taker[key] != value for key, value in summary.items())):
        raise ValueError("aggregate taker leg and match summary disagree")
    for leg in fills[:-1]:
        if leg["taker_field"] != taker["wallet"] or leg["taker_field"] == exchange:
            raise ValueError("passive leg is inconsistent with the taker order")
        if (leg["side"] == taker["side"]) == (leg["token_id"] == taker["token_id"]):
            raise ValueError("inconsistent token and side across match legs")
    if pending_fee is not None or len({leg["token_id"] for leg in fills}) > 2:
        raise ValueError("unmatched fee event or more than two outcome tokens")
    passive = fills[:-1]
    matched_shares = matched_principal = 0
    direct_count = 0
    for leg in passive:
        shares, cash = leg["maker_amount_raw"], leg["taker_amount_raw"]
        if leg["side"] == "BUY":
            cash, shares = shares, cash
        direct = leg["token_id"] == taker["token_id"]
        direct_count += int(direct)
        matched_shares += shares
        # Each complementary pair mints or merges one collateral unit per share.
        matched_principal += cash if direct else shares - cash
    gross_received, matched_input = matched_shares, matched_principal
    if taker["side"] == "SELL":
        gross_received, matched_input = matched_principal, matched_shares
    if gross_received != taker["taker_amount_raw"]:
        raise ValueError("gross taker receipts do not balance with passive legs")
    residual = taker["maker_amount_raw"] - matched_input
    if direct_count == len(passive):
        route = "direct"
        if residual:
            raise ValueError("ordinary match order amounts do not balance")
    else:
        route = "mint" if taker["side"] == "BUY" else "merge"
        if direct_count:
            route = "direct_and_" + route
    # A routed return is a transfer of the final offered-asset balance. Logs of orders alone
    # cannot identify that transfer or any contribution from a pre-existing balance.
    accounting = dict(route=route, matched_shares_raw=matched_shares,
                      matched_principal_raw=matched_principal, offered_asset="collateral" if taker["side"] == "BUY" else "taker_outcome",
                      emitted_input_minus_matched_input_raw=residual)
    return dict(chain_id=chain_id, block_number=block, block_hash=block_hash, transaction_hash=tx,
                exchange=exchange, summary_log_index=summary_index, taker_order=taker,
                maker_orders=passive, fee_events=fees, order_accounting=accounting)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--chain-id", required=True, type=int, help="chain ID verified by the source")
    args = parser.parse_args()
    try:
        body = json.loads(args.receipt.read_text(encoding="utf-8"))
        if not isinstance(body, dict):
            raise ValueError("expected JSON object")
        result = decode(body.get("result", body), args.chain_id)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Unresolved receipt: {error}\n")
    print(json.dumps(result, indent=2))
