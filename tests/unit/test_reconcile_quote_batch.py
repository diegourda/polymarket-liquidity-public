"""Synthetic amounts in one token's smallest unit. No provider data."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from reconcile_quote_batch import reconcile  # noqa: E402


def packet():
    common = dict(batch_id="batch-1", asset="chain:token", account="entitled-maker")
    target = dict(program="native-quote", condition="A", earning_day="2026-02-05")
    rows = [
        dict(common, **target, component_id="q1", amount_raw=85),
        dict(common, **target, component_id="adj", amount_raw=-5),
        dict(common, **target, component_id="prior", amount_raw=70),
    ]
    rows[-1]["earning_day"] = "2026-02-04"
    payment = dict(common, recipient="separate-beneficiary", transfer_locator="chain:tx:log",
                   component_ids=["q1", "adj", "prior"], amount_raw=150)
    return dict(payment=payment, target=target, components=rows)


class BatchTest(unittest.TestCase):
    def test_target_membership_survives_net_zero_and_unknown_fields(self):
        p = packet()
        credit, debit, prior = p["components"]
        credit["amount_raw"] = 5
        p["payment"]["amount_raw"] = prior["amount_raw"]
        self.assertEqual(reconcile(p)["target_paid_raw"], 0)
        self.assertIs(reconcile(p)["target_listed"], True)
        p["target"]["condition"] = "B"
        self.assertIs(reconcile(p)["target_listed"], False)
        credit.update(condition=None, amount_raw=0)
        debit["amount_raw"] = 0
        self.assertEqual(reconcile(p)["target_paid_raw"], 0)
        self.assertIsNone(reconcile(p)["target_listed"])
        debit["condition"] = "B"
        for rows in [p["components"], list(reversed(p["components"]))]:
            p["components"] = rows
            self.assertIs(reconcile(p)["target_listed"], True)

    def test_credit_adjustment_and_carryover_in_one_payment(self):
        p = packet()
        result = reconcile(p)
        self.assertEqual(result["settled_raw"], 150)
        self.assertEqual(result["target_paid_raw"], 80)
        p["components"].reverse()
        self.assertEqual(reconcile(p), result)
        p["target"]["condition"] = "B"
        self.assertEqual(reconcile(p)["target_paid_raw"], 0)

    def test_unassigned_debit_blocks_exact_target_but_known_other_program_does_not(self):
        p = packet()
        p["components"][1]["condition"] = None
        result = reconcile(p)
        self.assertEqual(result["attributed_net_raw"], 85)
        self.assertIsNone(result["target_paid_raw"])
        self.assertEqual((result["target_outer_lower_raw"], result["target_outer_upper_raw"]), (80, 85))
        self.assertEqual(result["unresolved_component_ids"], ["adj"])
        p["components"][1]["program"] = "sponsored-quote"
        self.assertEqual(reconcile(p)["target_paid_raw"], 85)

    def test_bounds_contain_every_assignment_of_indivisible_lines(self):
        from itertools import product

        for amounts in product((-5, 0, 4, 8), repeat=3):
            if sum(amounts) <= 0:
                continue
            p = packet()
            p["payment"]["amount_raw"] = sum(amounts)
            for row, amount in zip(p["components"], amounts):
                row.update(earning_day=p["target"]["earning_day"], amount_raw=amount)
            for row in p["components"][1:]:
                row["condition"] = None
            result = reconcile(p)
            candidates = [amounts[0] + sum(a for a, use in zip(amounts[1:], chosen) if use)
                          for chosen in product((False, True), repeat=2)]
            self.assertEqual(result["target_outer_lower_raw"], max(0, min(candidates)))
            self.assertEqual(result["target_outer_upper_raw"], min(sum(amounts), max(candidates)))
            p["whole_line_evidence"] = "synthetic issuer statement, section 2"
            feasible = [v for v in candidates if 0 <= v <= sum(amounts)]
            if feasible:
                checked = reconcile(p)
                self.assertEqual((checked["target_whole_line_lower_raw"], checked["target_whole_line_upper_raw"]),
                                 (min(feasible), max(feasible)))
            else:
                with self.assertRaisesRegex(ValueError, "review settlement netting"):
                    reconcile(p)

    def test_balanced_batch_with_an_indivisible_debit(self):
        p = packet()
        for row, amount in zip(p["components"], [12, -20, 13]):
            row["amount_raw"] = amount
        p["components"][1]["condition"] = None
        p["payment"]["amount_raw"] = 5
        relaxed = reconcile(p)
        self.assertEqual((relaxed["target_outer_lower_raw"], relaxed["target_outer_upper_raw"]), (0, 5))
        p["whole_line_evidence"] = "synthetic indivisible debit"
        with self.assertRaisesRegex(ValueError, "no nonnegative split"):
            reconcile(p)
        p["components"][1]["amount_raw"] = -10
        p["components"][2]["amount_raw"] = 3
        checked = reconcile(p)
        self.assertEqual((checked["target_whole_line_lower_raw"], checked["target_whole_line_upper_raw"]), (2, 2))
        self.assertIsNone(checked["target_paid_raw"])

    def test_whole_line_check_rejects_missing_source_and_limits_work(self):
        from reconcile_quote_batch import whole_line_bounds

        p = packet()
        p["whole_line_evidence"] = ""
        with self.assertRaisesRegex(ValueError, "identifier"):
            reconcile(p)
        self.assertEqual(whole_line_bounds(0, 2**60, [2**i for i in range(35, 60)]),
                         (0, 2**60 - 2**35))
        with self.assertRaisesRegex(ValueError, "25 unresolved"):
            whole_line_bounds(0, 10, [1] * 26)

    def test_unresolved_credit_cannot_repair_excess_attribution(self):
        p = packet()
        p["components"][1].update(amount_raw=5, condition=None)
        p["components"][2]["amount_raw"] = -30
        p["payment"]["amount_raw"] = 60
        with self.assertRaisesRegex(ValueError, "outside settled batch"):
            reconcile(p)

    def test_missing_offsetting_items_fail_even_when_money_balances(self):
        p = packet()
        p["payment"]["component_ids"].extend(["extra-credit", "extra-debit"])
        with self.assertRaisesRegex(ValueError, "missing batch components"):
            reconcile(p)

    def test_rejects_cross_asset_links_wrong_totals_and_ambiguous_ids(self):
        for update in [dict(asset="another-token"), dict(account="separate-beneficiary"),
                       dict(batch_id="batch-2"), dict(amount_raw=84), dict(amount_raw=85.0),
                       dict(component_id="adj"), dict(component_id="unlisted"),
                       dict(earning_day="not-a-date"), dict(program="")]:
            p = packet()
            p["components"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                reconcile(p)
        p = packet()
        p["payment"]["component_ids"].append("q1")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            reconcile(p)

    def test_cli_reads_normalized_packet(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic.json"
            path.write_text(json.dumps(packet()), encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "reconcile_quote_batch.py"), str(path)],
                                    check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(result.stdout)["target_paid_raw"], 80)
