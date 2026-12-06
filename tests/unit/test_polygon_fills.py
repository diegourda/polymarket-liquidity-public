"""Offline fixtures for Polygon settlement receipt decoding and matching."""

import sys
from decimal import Decimal

import pytest

import pmliq.polygon_fills as polygon_fills
from pmliq.polygon_fills import (
    EXCHANGES,
    FEE_CHARGED_TOPIC,
    ORDER_FILLED_TOPIC,
    ORDERS_MATCHED_TOPIC,
    decode_receipt,
    execution_gross_price,
    fetch_transaction_receipts,
    load_trade_matches,
    match_public_trade,
)

V3 = "0xe3333700ca9d93003f00f0f71f8515005f6c00aa"
V3_INT = int(V3, 16)


def word(value):
    return "0x" + format(value, "064x")


def receipt_for(side=1, exchange=V3):
    exchange_int = int(exchange, 16)
    result = {
        "status": "0x1",
        "transactionHash": word(888),
        "blockHash": word(999),
        "blockNumber": hex(98500000),
        "logs": [],
    }

    def event(signature, topics, words):
        result["logs"].append(
            {
                "transactionHash": result["transactionHash"],
                "blockNumber": result["blockNumber"],
                "blockHash": result["blockHash"],
                "address": exchange,
                "logIndex": hex(20 + len(result["logs"])),
                "topics": [signature, *map(word, topics)],
                "data": "0x" + "".join(word(w)[2:] for w in words),
            }
        )

    if side == 1:
        maker_values = [0, 20, 58_000_000, 100_000_000, 7, 0, 0]
        taker_values = [1, 20, 100_000_000, 58_000_000, 9, 0, 0]
    else:
        maker_values = [1, 20, 100_000_000, 58_000_000, 7, 0, 0]
        taker_values = [0, 20, 58_000_000, 100_000_000, 9, 0, 0]
    event(FEE_CHARGED_TOPIC, [200], [7])
    event(ORDER_FILLED_TOPIC, [11, 101, 103], maker_values)
    event(FEE_CHARGED_TOPIC, [200], [9])
    event(ORDER_FILLED_TOPIC, [13, 103, exchange_int], taker_values)
    event(ORDERS_MATCHED_TOPIC, [13, 103], taker_values[:4])
    return result


def test_decode_sell_roles_and_fees_on_exchange_v3():
    decoded = decode_receipt(receipt_for())
    assert decoded["chain_id"] == 137
    assert len(decoded["matches"]) == 1
    match = decoded["matches"][0]
    assert match["exchange_name"] == "exchange_v3"
    taker = match["taker_order"]
    maker = match["maker_orders"][0]
    assert taker["side"] == "SELL"
    assert taker["wallet"].endswith("0067")
    assert maker["side"] == "BUY"
    assert maker["wallet"].endswith("0065")
    assert maker["counterparty"] == taker["wallet"]
    assert taker["fee_raw"] == 9
    assert maker["fee_raw"] == 7
    assert sum(event["amount_raw"] for event in match["fee_events"]) == 16
    assert execution_gross_price(match) == Decimal("0.58")


def test_match_public_trade_uses_gross_size_price_and_roles():
    row = {
        "transaction_hash": word(888),
        "token_id": "20",
        "side": "SELL",
        "size": "100.0",
        "price": "0.58",
    }
    result = match_public_trade(row, receipt_for())
    assert result["match_status"] == "matched"
    assert result["exchange_name"] == "exchange_v3"
    assert result["chain_size"] == "100"
    assert result["chain_gross_price"] == "0.58"
    assert result["taker_fee_raw"] == 9
    assert result["maker_fee_total_raw"] == 7
    assert result["maker_order_count"] == 1


def test_match_public_trade_buy():
    row = {
        "transaction_hash": word(888),
        "token_id": "20",
        "side": "BUY",
        "size": "100.0",
        "price": "0.58",
    }
    result = match_public_trade(row, receipt_for(side=0))
    assert result["match_status"] == "matched"
    assert result["chain_size"] == "100"
    assert result["chain_gross_consideration"] == "58"


def test_fee_total_mismatch_is_rejected():
    broken = receipt_for()
    broken["logs"][0]["data"] = word(8)
    with pytest.raises(ValueError, match="fee"):
        decode_receipt(broken)


def test_missing_or_wrong_amounts_do_not_match():
    row = {
        "transaction_hash": word(888),
        "token_id": "20",
        "side": "SELL",
        "size": "99.0",
        "price": "0.58",
    }
    result = match_public_trade(row, receipt_for())
    assert result["match_status"] == "no_matching_taker_order"
    assert result["candidate_count"] == 0


def test_fetch_transaction_receipts_batches_and_deduplicates():
    hashes = [word(1), word(2), word(1)]
    calls = []

    def post(url, method, params_batch):
        calls.append((url, method, params_batch))
        return [
            {
                "id": index,
                "result": {"transactionHash": params[0], "status": "0x1"},
            }
            for index, params in enumerate(params_batch)
        ]

    receipts = fetch_transaction_receipts(
        hashes,
        rpc_url="https://example.invalid",
        batch_size=2,
        post_batch=post,
    )
    assert list(receipts) == [word(1), word(2)]
    assert len(calls) == 1
    assert calls[0][2] == [[word(1)], [word(2)]]


def test_load_trade_matches_uses_injected_rpc_batch(monkeypatch):
    rows = [
        {
            "transaction_hash": word(888),
            "token_id": "20",
            "side": "SELL",
            "size": "100.0",
            "price": "0.58",
        }
    ]
    chain_receipt = receipt_for()

    def post(url, method, params_batch):
        return [
            {"id": index, "result": chain_receipt}
            for index, _ in enumerate(params_batch)
        ]

    results = load_trade_matches(rows, post_batch=post)
    assert results[0]["match_status"] == "matched"
    assert results[0]["exchange"] in EXCHANGES


def mint_refund_receipt():
    result = receipt_for()
    values = [
        [100_000],
        [0, 20, 50_000_000, 100_000_000, 100_000, 0, 0],
        [2_500_000],
        [0, 21, 60_000_000, 100_000_000, 2_500_000, 0, 0],
        [0, 21, 60_000_000, 100_000_000],
    ]
    for log, fields in zip(result["logs"], values):
        log["data"] = "0x" + "".join(word(value)[2:] for value in fields)
    return result


def test_mint_refund_matches_execution_principal_not_emitted_input():
    row = {
        "transaction_hash": word(888),
        "token_id": "21",
        "side": "BUY",
        "size": "100",
        "price": "0.5",
    }
    result = match_public_trade(row, mint_refund_receipt())
    assert result["match_status"] == "matched"
    assert result["route"] == "mint"
    assert result["chain_gross_consideration"] == "50"
    assert result["chain_gross_price"] == "0.5"
    assert result["emitted_input_minus_matched_input_raw"] == 10_000_000


def test_lost_zero_fee_maker_fails_balance_check():
    result = receipt_for()
    result["logs"] = [
        log for log in result["logs"] if log["topics"][0] != FEE_CHARGED_TOPIC
    ]
    maker = result["logs"][0]
    maker["data"] = "0x" + "".join(
        word(value)[2:] for value in [0, 20, 29_000_000, 50_000_000, 0, 0, 0]
    )
    second = {
        key: (list(value) if key == "topics" else value) for key, value in maker.items()
    }
    second["topics"][1] = word(12)
    result["logs"].insert(1, second)
    result["logs"][2]["data"] = "0x" + "".join(
        word(value)[2:] for value in [1, 20, 100_000_000, 58_000_000, 0, 0, 0]
    )
    for index, log in enumerate(result["logs"]):
        log["logIndex"] = hex(20 + index)
    decoded = decode_receipt(result)
    assert len(decoded["matches"][0]["maker_orders"]) == 2

    result["logs"].pop(0)
    with pytest.raises(ValueError, match="balance"):
        decode_receipt(result)


def test_receipt_transaction_hash_must_match_row():
    row = {
        "transaction_hash": word(887),
        "token_id": "20",
        "side": "SELL",
        "size": "100.0",
        "price": "0.58",
    }
    with pytest.raises(ValueError, match="transaction hash"):
        match_public_trade(row, receipt_for())


def test_cli_refuses_to_overwrite_existing_output(tmp_path, monkeypatch):
    source = tmp_path / "fills.csv"
    output = tmp_path / "matches.jsonl"
    source.write_text("transaction_hash,token_id,side,size,price\n", encoding="utf-8")
    output.write_text("prior result\n", encoding="utf-8")
    monkeypatch.setattr(polygon_fills, "load_trade_matches", lambda *args: [])
    monkeypatch.setattr(sys, "argv", ["polygon_fills", str(source), str(output)])
    with pytest.raises(FileExistsError):
        polygon_fills.main()
    assert output.read_text(encoding="utf-8") == "prior result\n"


def test_merge_refund_matches_execution_size_not_emitted_input():
    result = {
        "status": "0x1",
        "transactionHash": word(888),
        "blockHash": word(999),
        "blockNumber": hex(98500000),
        "logs": [],
    }

    def event(signature, topics, words):
        result["logs"].append(
            {
                "transactionHash": result["transactionHash"],
                "blockNumber": result["blockNumber"],
                "blockHash": result["blockHash"],
                "address": V3,
                "logIndex": hex(20 + len(result["logs"])),
                "topics": [signature, *map(word, topics)],
                "data": "0x" + "".join(word(w)[2:] for w in words),
            }
        )

    event(ORDER_FILLED_TOPIC, [11, 101, 103], [0, 21, 8, 30, 0, 0, 0])
    event(ORDER_FILLED_TOPIC, [12, 102, 103], [1, 20, 80, 60, 0, 0, 0])
    event(ORDER_FILLED_TOPIC, [13, 103, V3_INT], [1, 21, 120, 28, 0, 0, 0])
    event(ORDERS_MATCHED_TOPIC, [13, 103], [1, 21, 120, 28])
    row = {
        "transaction_hash": word(888),
        "token_id": "21",
        "side": "SELL",
        "size": "0.00011",
        "price": "0.25454545",
    }
    matched = match_public_trade(row, result)
    assert matched["match_status"] == "matched"
    assert matched["route"] == "direct_and_merge"
    assert matched["emitted_input_minus_matched_input_raw"] == 10
    assert matched["chain_gross_consideration"] == "0.000028"
