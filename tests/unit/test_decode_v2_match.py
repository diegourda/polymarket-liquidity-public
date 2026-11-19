"""Offline RPC-shaped fixtures. Addresses, fees and identifiers are synthetic."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from decode_v2_match import EXCHANGES, FEE, FILL, MATCH, decode  # noqa: E402


def word(value):
    return "0x" + format(value, "064x")


def receipt():
    exchange = next(iter(EXCHANGES))
    result = dict(status="0x1", transactionHash=word(888), blockHash=word(999),
                  blockNumber=hex(90398405), logs=[])

    def event(signature, topics, words):
        result["logs"].append(dict(
            transactionHash=result["transactionHash"], blockNumber=result["blockNumber"],
            blockHash=result["blockHash"], address=exchange, logIndex=hex(20 + len(result["logs"])),
            topics=[signature, *map(word, topics)], data="0x" + "".join(word(w)[2:] for w in words)))

    # A mint with two passive BUY orders on the opposite token. Quantities
    # resemble the published example. The test fees are deliberately invented.
    event(FILL, [11, 101, 103], [0, 20, 11754600, 15070000, 0, 0, 0])
    event(FEE, [200], [7])
    event(FILL, [12, 102, 103], [0, 20, 78000000, 100000000, 7, 0, 0])
    event(FEE, [200], [9])
    event(FILL, [13, 103, int(exchange, 16)], [0, 21, 25315400, 115070000, 9, 0, 0])
    event(MATCH, [13, 103], [0, 21, 25315400, 115070000])
    return result


class ReceiptTest(unittest.TestCase):
    def test_lost_first_mint_leg_leaves_contiguous_logs(self):
        r = receipt()
        r["logs"].pop(0)
        with self.assertRaisesRegex(ValueError, "balance"):
            decode(r, 137)

    def test_mixed_sell_checks_cash_after_merge(self):
        # Taker sells 120 units. One buyer pays 8 for 30 shares.
        # The opposite seller merges 80 pairs and receives 60, leaving 20 cash.
        # Ten unused taker shares may be refunded. Gross cash received is 28.
        r = receipt()
        for i, fields in [(0, [0, 21, 8, 30, 0, 0, 0]), (2, [1, 20, 80, 60, 7, 0, 0]),
                          (4, [1, 21, 120, 28, 9, 0, 0]), (5, [1, 21, 120, 28])]:
            r["logs"][i]["data"] = "0x" + "".join(word(n)[2:] for n in fields)
        decoded = decode(r, 137)
        self.assertEqual(decoded["taker_order"]["taker_amount_raw"], 28)
        self.assertEqual(decoded["order_accounting"], dict(route="direct_and_merge",
                         matched_shares_raw=110, matched_principal_raw=28, offered_asset="taker_outcome",
                         emitted_input_minus_matched_input_raw=10))
        r["logs"].pop(0)
        with self.assertRaisesRegex(ValueError, "balance"):
            decode(r, 137)

    def test_ordinary_and_mixed_matches(self):
        r = receipt()
        for index, route in [(0, "direct_and_mint"), (2, "direct")]:
            log = r["logs"][index]
            size = int(log["data"][194:258], 16)
            cost = size * 22 // 100
            fields = [1, 21, size, cost]
            log["data"] = "0x" + "".join(word(x)[2:] for x in fields) + log["data"][258:]
            decoded = decode(r, 137)
            self.assertEqual(len(decoded["maker_orders"]), 2)
            self.assertEqual(decoded["order_accounting"]["route"], route)
            self.assertEqual(decoded["order_accounting"]["matched_principal_raw"], 25315400)
        r["logs"][0]["data"] = r["logs"][0]["data"][:194] + word(1)[2:] + r["logs"][0]["data"][258:]
        with self.assertRaisesRegex(ValueError, "balance"):
            decode(r, 137)

    def test_sell_merge(self):
        r = receipt()
        for log in r["logs"]:
            if log["topics"][0] in (FILL, MATCH):
                raw = log["data"]
                log["data"] = word(1) + raw[66:130] + raw[194:258] + raw[130:194] + raw[258:]
        decoded = decode(r, 137)
        self.assertEqual(decoded["taker_order"]["side"], "SELL")
        self.assertEqual(decoded["order_accounting"]["route"], "merge")
        self.assertEqual(decoded["order_accounting"]["matched_shares_raw"], 115070000)
        self.assertEqual(decoded["taker_order"]["maker_amount_raw"], 115070000)
        excessive_fee = decoded["taker_order"]["taker_amount_raw"] + 1
        r["logs"][3]["data"] = word(excessive_fee)
        raw = r["logs"][4]["data"]
        r["logs"][4]["data"] = raw[:258] + word(excessive_fee)[2:] + raw[322:]
        with self.assertRaisesRegex(ValueError, "proceeds"):
            decode(r, 137)

    def test_mint_and_fee_incidence(self):
        decoded = decode(receipt(), 137)
        self.assertEqual(decoded["taker_order"]["token_id"], "21")
        self.assertEqual([row["token_id"] for row in decoded["maker_orders"]], ["20", "20"])
        self.assertEqual([row["taker_amount_raw"] for row in decoded["maker_orders"]],
                         [15070000, 100000000])
        fee = decoded["fee_events"][0]
        order = decoded["maker_orders"][1]
        self.assertEqual(fee["log_index"], order["fee_event_log_index"])
        self.assertNotEqual(fee["receiver"], order["wallet"])
        self.assertEqual(sum(row["amount_raw"] for row in decoded["fee_events"]), 16)

    def test_venue_mint_refund_fixture_separates_tender_from_principal(self):
        # MatchOrders.t.sol, test_MatchOrders_Mint_Fees_TakerRefund_PooledFeesNotRefunded.
        r = receipt()
        del r["logs"][0]
        for index, fields in enumerate([[100000], [0, 20, 50000000, 100000000, 100000, 0, 0],
                                        [2500000], [0, 21, 60000000, 100000000, 2500000, 0, 0],
                                        [0, 21, 60000000, 100000000]]):
            r["logs"][index]["data"] = "0x" + "".join(word(n)[2:] for n in fields)
        d = decode(r, 137)
        self.assertEqual(d["order_accounting"], dict(route="mint", matched_shares_raw=100000000,
                         matched_principal_raw=50000000, offered_asset="collateral",
                         emitted_input_minus_matched_input_raw=10000000))
        self.assertEqual(d["taker_order"]["fee_raw"], 2500000)

    def test_incomplete_or_ambiguous_receipts_fail(self):
        def bad_summary(r):
            r["logs"][-1]["topics"][1] = word(111)

        def wrong_side_and_token(r):
            r["logs"][0]["data"] = "0x" + word(1)[2:] + r["logs"][0]["data"][66:]

        def bad_fee(r):
            r["logs"][1]["data"], r["logs"][3]["data"] = r["logs"][3]["data"], r["logs"][1]["data"]

        for mutate in [bad_summary, wrong_side_and_token, bad_fee, lambda r: r["logs"].pop(2),
                       lambda r: r["logs"].pop(), lambda r: r.update(status="0x0"),
                       lambda r: r["logs"][1].update(removed=True),
                       lambda r: r["logs"][1].update(transactionHash=word(12)),
                       lambda r: r["logs"][1].update(data="0x00")]:
            r = receipt()
            mutate(r)
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                decode(r, 137)
        with self.assertRaises(ValueError):
            decode(receipt(), 1)

    def test_cli_reads_rpc_envelope(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            path.write_text(json.dumps({"jsonrpc": "2.0", "result": receipt()}), encoding="utf-8")
            proc = subprocess.run([sys.executable, "-B", str(SCRIPTS / "decode_v2_match.py"),
                                   str(path), "--chain-id", "137"], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(proc.stdout)["summary_log_index"], 25)
