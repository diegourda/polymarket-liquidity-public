"""Offline replay of the July 17 published mint against token transfers in its receipt."""
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from decode_v2_match import decode

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data/manifests/v2-one-receipt-20261119T000721Z-a458e88b.json"
PUSD = "0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb"
CTF = "0x4d97dcd97ec945f40cf65f87097ace5ea0476045"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def replay():
    manifest = json.loads(MANIFEST.read_bytes())
    results = []
    for request in manifest["requests"]:
        body = (ROOT / request["local_file"]).read_bytes()
        if len(body) != request["body_bytes"] or hashlib.sha256(body).hexdigest() != request["sha256"]:
            raise ValueError("local input differs from acquisition manifest")
        results.append(json.loads(body)["result"])
    chain, receipt = results
    decoded = decode(receipt, int(chain, 16))
    assert decoded["transaction_hash"] == manifest["requests"][1]["request"]["params"][0]
    assert decoded["block_number"] == 90398405
    exchange = decoded["exchange"]
    taker = decoded["taker_order"]
    makers = decoded["maker_orders"]
    assert taker["side"] == "BUY" and taker["taker_amount_raw"] == 115070000
    assert all(m["side"] == "BUY" for m in makers)
    assert sorted(m["taker_amount_raw"] for m in makers) == [15070000, 100000000]
    assert len({m["token_id"] for m in makers}) == 1 and makers[0]["token_id"] != taker["token_id"]

    # Second evidence path: reconcile participant cash and share transfers, not just fill events.
    roles = [taker, *makers]
    wallets = {order["wallet"] for order in roles}
    cash = []
    shares = []
    for log in receipt["logs"]:
        topics = log["topics"]
        if log["address"].lower() == PUSD and topics[0] == TRANSFER:
            cash.append(("0x" + topics[1][-40:], "0x" + topics[2][-40:], int(log["data"], 16)))
        if log["address"].lower() == CTF and topics[0] == "0xc3d58168c5ae7397731d063d5bbf3d657854427343f4c083240f7aacaa2d0f62":
            data = bytes.fromhex(log["data"][2:])
            assert len(data) == 64
            shares.append(("0x" + topics[2][-40:], "0x" + topics[3][-40:],
                           int.from_bytes(data[:32], "big"), int.from_bytes(data[32:], "big")))
    assert len(wallets) == 3
    expected_cash = [(o["wallet"], exchange, o["maker_amount_raw"] + o["fee_raw"]) for o in roles]
    assert sorted(c for c in cash if c[0] in wallets or c[1] in wallets) == sorted(expected_cash)
    assert sorted(shares) == sorted((exchange, o["wallet"], int(o["token_id"]), o["taker_amount_raw"]) for o in roles)
    fee, = decoded["fee_events"]
    assert taker["fee_raw"] == fee["amount_raw"] and all(o["fee_raw"] == 0 for o in makers)
    assert [amount for src, dst, amount in cash if src == exchange and dst == fee["receiver"]] == [fee["amount_raw"]]
    micro = Decimal(1000000)
    quantity = Decimal(taker["taker_amount_raw"]) / micro
    principal = Decimal(taker["maker_amount_raw"]) / micro
    charge = Decimal(fee["amount_raw"]) / micro
    unit_cost = (principal + charge) / quantity
    # The benchmark quote belongs to the paper; the receipt contains only settlement data.
    midpoint = (Decimal("0.22") + Decimal("0.24")) / 2
    execution_price = principal / quantity
    return {
        "shares": str(quantity),
        "principal_pusd": str(principal),
        "fee_pusd": str(charge),
        "taker_debit_pusd": str(principal + charge),
        "execution_price": str(execution_price),
        "price_including_fee": str(unit_cost),
        "published_midpoint": str(midpoint),
        "twice_distance_before_fee_cents": str(200 * (execution_price - midpoint)),
        "twice_distance_from_published_midpoint_cents": str(200 * (unit_cost - midpoint)),
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Replay requires assertions enabled.")
    print(json.dumps(replay(), indent=2))
