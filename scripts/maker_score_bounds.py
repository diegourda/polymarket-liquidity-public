"""Bound the announced price-weighted maker score of one complete eligible bucket."""

import argparse
from fractions import Fraction


def maker_score_bounds(shares, principal, lowest_price, highest_price):
    """Use gross unsigned fill notional and inclusive support, in the same price convention."""
    values = (shares, principal, lowest_price, highest_price)
    if any(type(v) not in (str, int, Fraction) for v in values):
        raise ValueError("use exact decimal strings, integers or fractions")
    quantity, cash, low, high = map(Fraction, values)
    if quantity < 0 or not 0 <= low <= high <= 1:
        raise ValueError("require nonnegative shares and prices between zero and one")
    if not quantity * low <= cash <= quantity * high:
        raise ValueError("gross principal is incompatible with shares and price support")
    if quantity == 0:
        return Fraction(0), Fraction(0)
    # The chord joining the endpoint scores lies below p(1-p). The score at VWAP lies above.
    return cash * (1 - low - high) + quantity * low * high, cash * (1 - cash / quantity)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("shares", "principal", "lowest_price", "highest_price"):
        parser.add_argument(field)
    try:
        lo, hi = maker_score_bounds(**vars(parser.parse_args()))
    except (ValueError, ZeroDivisionError) as exc:
        parser.exit(1, f"Invalid bucket: {exc}\n")
    print(f"lower={lo}\nupper={hi}")
