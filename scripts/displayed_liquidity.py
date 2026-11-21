"""Fixed-share opportunity on one validated asset book at one observation time.

The caller verifies asset, clock, lifecycle, order eligibility and absence of gaps.
A partial side must be a verified best-first prefix. All sizes are shares.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import ceil


def exact(value):
    if type(value) not in (str, int, Fraction):
        raise ValueError("use an exact price or quantity")
    return Fraction(value)


@dataclass(frozen=True)
class Opportunity:
    status: str
    visible_fill_shares: Fraction
    visible_principal: Fraction
    marginal_price: Fraction | None
    full_gross_cash: Fraction | None
    full_modeled_fee: Fraction | None
    full_cash_after_fee: Fraction | None
    visible_depth_at_reference: Fraction | None
    reference_depth_complete: bool | None


def measure(levels, *, side, shares, tick, complete_side, fee_rate=None, reference_price=None):
    """Walk one eligible side. Cash is outlay for a BUY and proceeds for a SELL.

    A fee rate models the unrounded gross taker fee, before any personal refund.
    A zero-depth complete book is an observed empty side. Unknown states stay
    outside this function and count as missing in the fixed-time denominator.
    """
    if side not in ("BUY", "SELL") or type(complete_side) is not bool:
        raise ValueError("require BUY or SELL and an explicit coverage flag")
    requested, tick = exact(shares), exact(tick)
    if requested <= 0 or not 0 < tick < 1:
        raise ValueError("require positive shares and a tick inside (0, 1)")
    rate = None if fee_rate is None else exact(fee_rate)
    if rate is not None and not 0 <= rate <= 1:
        raise ValueError("unsupported fee coefficient")
    reference = None if reference_price is None else exact(reference_price)
    if reference is not None and not 0 < reference < 1:
        raise ValueError("invalid original best price")

    ladder = {}
    for price, size in levels:
        price, size = exact(price), exact(size)
        if not 0 < price < 1 or (price / tick).denominator != 1 or size <= 0:
            raise ValueError("invalid level in normalized snapshot")
        if price in ladder:
            raise ValueError("duplicate price in aggregated snapshot")
        ladder[price] = size

    filled = principal = fee_weight = depth = Fraction(0)
    marginal = None
    prices = sorted(ladder, reverse=side == "SELL")
    for price in prices:
        size = ladder[price]
        if reference is not None and (price <= reference if side == "BUY" else price >= reference):
            depth += size
        take = min(requested - filled, size)
        if take:
            marginal = price
            filled += take
            principal += take * price
            fee_weight += take * price * (1 - price)

    # Under the verified price grid, no unseen level can beat the end of a complete prefix.
    if side == "BUY":
        next_price = prices[-1] + tick if prices else tick
    else:
        next_price = prices[-1] - tick if prices else (ceil(1 / tick) - 1) * tick
    side_exhausted = complete_side or not 0 < next_price < 1
    full = filled == requested
    status = "fillable" if full else ("insufficient_depth" if side_exhausted else "unknown_depth")
    fee = fee_weight * rate if full and rate is not None else None
    net = None if fee is None else (principal + fee if side == "BUY" else principal - fee)
    depth_complete = None
    if reference is not None:
        # A known best-first prefix can cover the whole reference band even on a truncated side.
        depth_complete = side_exhausted or (next_price > reference if side == "BUY" else next_price < reference)
    return Opportunity(status, filled, principal, marginal, principal if full else None, fee, net,
                       depth if reference is not None else None, depth_complete)
