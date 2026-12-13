"""Replay PMData Polymarket L2 files into validated book states.

Rows are replayed in file order (PMData's documented replay order). A `book`
row replaces the whole book; a `price_change` row sets one level's aggregate
size (zero deletes it). Every price_change carries the exchange's own
best_bid/best_ask after the update, which is the independent checkpoint used
to validate the reconstruction. States after a mismatch are invalid until the
next `book` snapshot resynchronises the book. Crossed or locked books are
flagged, never repaired.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

SCALE = 10_000  # integer price ticks of 0.0001, exact for every Polymarket tick size


def to_tick(p: float) -> int:
    return int(round(p * SCALE))


@dataclass
class Book:
    bids: dict[int, float] = field(default_factory=dict)
    asks: dict[int, float] = field(default_factory=dict)
    best_bid: int | None = None
    best_ask: int | None = None
    synced: bool = False
    valid: bool = False

    def reset(self, bid_prices, bid_sizes, ask_prices, ask_sizes) -> None:
        self.bids = {
            to_tick(p): float(s) for p, s in zip(bid_prices, bid_sizes) if s > 0
        }
        self.asks = {
            to_tick(p): float(s) for p, s in zip(ask_prices, ask_sizes) if s > 0
        }
        self.best_bid = max(self.bids) if self.bids else None
        self.best_ask = min(self.asks) if self.asks else None
        self.synced = True
        self.valid = True

    def apply(self, side: str, price: float, size: float) -> None:
        if size < 0 or not math.isfinite(size):
            raise ValueError(f"invalid level size {size}")
        t = to_tick(price)
        if side == "BUY":
            levels, is_bid = self.bids, True
        elif side == "SELL":
            levels, is_bid = self.asks, False
        else:
            raise ValueError(f"unknown side {side!r}")
        if size == 0:
            levels.pop(t, None)
        else:
            levels[t] = size
        if is_bid:
            if size > 0 and (self.best_bid is None or t > self.best_bid):
                self.best_bid = t
            elif size == 0 and t == self.best_bid:
                self.best_bid = max(self.bids) if self.bids else None
        else:
            if size > 0 and (self.best_ask is None or t < self.best_ask):
                self.best_ask = t
            elif size == 0 and t == self.best_ask:
                self.best_ask = min(self.asks) if self.asks else None

    def matches(self, best_bid: float | None, best_ask: float | None) -> bool:
        """Compare reconstructed top of book with the exchange-reported one.

        The feed reports an empty side as 0 (bid) or 1 (ask); treat those as empty.
        """
        eb = (
            None
            if best_bid is None or not math.isfinite(best_bid) or best_bid <= 0
            else to_tick(best_bid)
        )
        ea = (
            None
            if best_ask is None or not math.isfinite(best_ask) or best_ask >= 1
            else to_tick(best_ask)
        )
        return eb == self.best_bid and ea == self.best_ask

    def crossed(self) -> bool:
        return (
            self.best_bid is not None
            and self.best_ask is not None
            and self.best_bid >= self.best_ask
        )


def walk_cost(levels: list[tuple[int, float]], q: float) -> float | None:
    """Average execution price for q shares walking sorted levels; None if depth < q."""
    need, cost = q, 0.0
    for t, s in levels:
        take = min(need, s)
        cost += take * t / SCALE
        need -= take
        if need <= 1e-12:
            return cost / q
    return None


def snapshot_measures(book: Book, q: float = 100.0, band: float = 0.05) -> dict:
    """Top of book, spread, depth within +-band of mid and side-specific Q-share costs.

    Costs are in price units before fees: C_buy = avg buy price - mid,
    C_sell = mid - avg sell price. Missing depth gives None, never zero.
    """
    bb, ba = book.best_bid, book.best_ask
    out = {
        "best_bid": None,
        "best_ask": None,
        "spread": None,
        "mid": None,
        "depth_bid_band": None,
        "depth_ask_band": None,
        "c_buy_q": None,
        "c_sell_q": None,
        "crossed": book.crossed(),
    }
    if bb is not None:
        out["best_bid"] = bb / SCALE
    if ba is not None:
        out["best_ask"] = ba / SCALE
    if bb is None or ba is None or out["crossed"]:
        return out
    mid2 = bb + ba
    mid = mid2 / 2 / SCALE
    out["mid"] = mid
    out["spread"] = (ba - bb) / SCALE
    # Compare exactly in doubled ticks to avoid banker's rounding asymmetry on
    # half-tick midpoints (matches pmliq/stacked_event_study.py).
    delta2 = 2 * to_tick(band)
    out["depth_bid_band"] = sum(
        s for t, s in book.bids.items() if 2 * t >= mid2 - delta2
    )
    out["depth_ask_band"] = sum(
        s for t, s in book.asks.items() if 2 * t <= mid2 + delta2
    )
    buy = walk_cost(sorted(book.asks.items()), q)
    sell = walk_cost(sorted(book.bids.items(), reverse=True), q)
    out["c_buy_q"] = None if buy is None else buy - mid
    out["c_sell_q"] = None if sell is None else mid - sell
    return out


STALE_AFTER_S = 600


def replay(rows, grid_ns: int, q: float = 100.0, band: float = 0.05):
    """Replay L2 rows (dicts in file order) and sample the state on a time grid.

    `timestamp` must be integer ns of exchange event time. A grid point g takes
    the state after every row with timestamp <= g. Returns (samples, stats).
    `stale` marks states more than STALE_AFTER_S after the last row: a quiet
    book and a feed outage look the same, so such states are unverified.
    Samples before the first snapshot or while invalid carry valid=False and no
    measures.
    """
    book = Book()
    stats = {
        "rows": 0,
        "book": 0,
        "price_change": 0,
        "checked": 0,
        "mismatch": 0,
        "resync": 0,
        "crossed_states": 0,
        "other": 0,
        "time_regressions": 0,
        "max_row_gap_s": 0.0,
        "row_gaps_over_600s": 0,
    }
    samples = []
    next_g = None
    last_ts = None
    seen_ts = None  # timestamp of the last row already applied

    def emit_until(ts_limit):
        nonlocal next_g
        while next_g is not None and next_g < ts_limit:
            stale = seen_ts is not None and (next_g - seen_ts) / 1e9 > STALE_AFTER_S
            rec = {"t_ns": next_g, "valid": book.valid, "stale": stale}
            if book.valid:
                rec |= snapshot_measures(book, q, band)
                stats["crossed_states"] += rec["crossed"]
            samples.append(rec)
            next_g += grid_ns

    for r in rows:
        ts = r["timestamp"]
        if next_g is None:
            next_g = (ts // grid_ns + 1) * grid_ns
        if last_ts is not None:
            if ts < last_ts:
                stats["time_regressions"] += 1
            gap = (ts - last_ts) / 1e9
            stats["max_row_gap_s"] = max(stats["max_row_gap_s"], gap)
            # Quiet book or feed outage: the files carry no sequence number to tell them apart.
            stats["row_gaps_over_600s"] += gap > 600
        last_ts = ts
        emit_until(
            ts
        )  # grid points strictly before this row's time see the prior state
        stats["rows"] += 1
        seen_ts = ts
        et = r["event_type"]
        if et == "book":
            stats["book"] += 1
            if book.synced and not book.valid:
                stats["resync"] += 1
            book.reset(
                r["bid_prices"] or [],
                r["bid_sizes"] or [],
                r["ask_prices"] or [],
                r["ask_sizes"] or [],
            )
        elif et == "price_change":
            stats["price_change"] += 1
            if not book.synced:
                continue
            book.apply(r["pc_side"], r["pc_price"], r["pc_size"])
            stats["checked"] += 1
            if not book.matches(r["best_bid"], r["best_ask"]):
                stats["mismatch"] += 1
                book.valid = False
        else:
            stats["other"] += 1
    if last_ts is not None:
        emit_until(last_ts + 1)
    return samples, stats
