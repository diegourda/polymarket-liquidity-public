"""Reconcile one already identified same-asset payout against a normalized batch statement."""

import argparse
import json
from bisect import bisect_left, bisect_right
from datetime import date
from pathlib import Path


def identifier(value):
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("expected a nonempty identifier without surrounding whitespace")
    return value


def earning_day(value):
    value = identifier(value)
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("expected an ISO calendar date")
    return value


def whole_line_bounds(known, total, amounts):
    """Target vs remainder only. Other issuer constraints may narrow these extrema."""
    if len(amounts) > 25:
        raise ValueError("whole-line check exceeds the pilot limit of 25 unresolved lines")

    def subset_sums(values):
        sums = {0}
        for value in values:
            sums |= {subtotal + value for subtotal in sums}
        return sums

    # Two halves keep integer arithmetic exact for large token amounts at the pilot cap.
    midpoint = len(amounts) // 2
    right = sorted(subset_sums(amounts[midpoint:]))
    lower, upper = total + 1, -1
    for subtotal in subset_sums(amounts[:midpoint]):
        base = known + subtotal
        first = bisect_left(right, -base)
        stop = bisect_right(right, total - base)
        if first < stop:
            lower = min(lower, base + right[first])
            upper = max(upper, base + right[stop - 1])
    if lower > upper:
        raise ValueError("no nonnegative split of whole components; review settlement netting")
    return lower, upper


def reconcile(packet):
    """Require an independent component inventory. All monetary inputs are integer token units."""
    payment = packet["payment"]
    target = packet["target"]
    keys = ("program", "condition", "earning_day")
    wanted = (identifier(target["program"]), identifier(target["condition"]), earning_day(target["earning_day"]))
    for key in ("batch_id", "asset", "account", "recipient", "transfer_locator"):
        identifier(payment[key])
    total = payment["amount_raw"]
    if type(total) is not int or total <= 0:
        raise ValueError("settled amount must be a positive integer")
    inventory = payment["component_ids"]
    if not isinstance(inventory, list) or not inventory:
        raise ValueError("missing complete batch inventory")
    expected = {identifier(item) for item in inventory}
    if len(expected) != len(inventory):
        raise ValueError("duplicate item in batch inventory")
    if not isinstance(packet["components"], list):
        raise ValueError("expected a list of components")
    seen = set()
    accounted = attributed = 0
    target_listed = False
    possible_debits = possible_credits = 0
    unresolved = {}
    for row in packet["components"]:
        item = identifier(row["component_id"])
        if item in seen or item not in expected:
            raise ValueError("duplicate or unlisted batch component")
        seen.add(item)
        if any(row[k] != payment[k] for k in ("batch_id", "account", "asset")):
            raise ValueError("inconsistent batch, entitled account or settlement asset")
        amount = row["amount_raw"]
        if type(amount) is not int:
            raise ValueError("component amount must be an integer in the settlement asset")
        accounted += amount
        fields = tuple(row[k] for k in keys)
        for key, value in zip(keys, fields):
            if value is not None:
                if key == "earning_day":
                    earning_day(value)
                else:
                    identifier(value)
        if fields == wanted:
            target_listed = True
            attributed += amount
        elif all(v is None or v == w for v, w in zip(fields, wanted)):
            if target_listed is False:
                target_listed = None
            if amount:
                unresolved[item] = amount
                possible_debits += min(amount, 0)
                possible_credits += max(amount, 0)
    if seen != expected:
        raise ValueError("missing batch components")
    if accounted != total:
        raise ValueError(f"component sum {accounted} differs from settled amount {total}")
    # Outer bounds for a nonnegative share of this settled payment. Linked adjustments
    # may rule out assignments inside the interval, including its endpoints.
    lower = max(0, attributed + possible_debits)
    upper = min(total, attributed + possible_credits)
    if lower > upper:
        raise ValueError("net target amount outside settled batch; allocation requires review")
    result = dict(batch_id=payment["batch_id"], asset=payment["asset"], settled_raw=total,
                target_listed=target_listed, attributed_net_raw=attributed,
                target_paid_raw=None if unresolved else attributed,
                target_outer_lower_raw=lower, target_outer_upper_raw=upper,
                unresolved_component_ids=sorted(unresolved))
    if "whole_line_evidence" in packet:
        result["whole_line_evidence"] = identifier(packet["whole_line_evidence"])
        low, high = whole_line_bounds(attributed, total, list(unresolved.values()))
        result.update(target_whole_line_lower_raw=low, target_whole_line_upper_raw=high)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path, help="local normalized JSON; amounts in integer token units")
    args = parser.parse_args()
    try:
        result = reconcile(json.loads(args.packet.read_text(encoding="utf-8")))
    except (OSError, KeyError, ValueError, TypeError) as error:
        parser.exit(1, f"Unresolved batch: {error}\n")
    print(json.dumps(result, indent=2))
