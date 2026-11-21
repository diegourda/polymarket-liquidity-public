"""Bounds for one payout episode after wallet, role, clock and scope validation.

All times are integer milliseconds relative to the confirmed credit, on one
comparable clock. A certified interval (a, b] covers every qualifying match
path in the selected market universe and the caller supplies every qualifying
match found there. An ambiguous match breaks certification. Proven fills may
also come from partial coverage. Never round an ambiguous clock tie to zero.
"""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Wait:
    status: str
    lower_ms: int
    upper_ms: int | None


def first_passive_fill(
    horizon_ms: int,
    match_offsets_ms: Iterable[int],
    certified_intervals_ms: Iterable[tuple[int, int]],
) -> Wait:
    """An exact time, conservative outer bound (lower, upper], or follow-up through lower."""
    if type(horizon_ms) is not int or horizon_ms <= 0:
        raise ValueError("horizon_ms must be a positive integer")

    spans = []
    for start, end in certified_intervals_ms:
        if type(start) is not int or type(end) is not int or start >= end:
            raise ValueError("coverage needs integer boundaries with start < end")
        spans.append((start, end))

    covered_through = 0
    for start, end in sorted(spans):
        if start > covered_through:
            break
        covered_through = max(covered_through, min(end, horizon_ms))

    earliest = None
    for offset in match_offsets_ms:
        if type(offset) is not int:
            raise ValueError("match offset must be an integer on the validated clock")
        if 0 < offset <= horizon_ms and (earliest is None or offset < earliest):
            earliest = offset

    if earliest is not None:
        if earliest <= covered_through:
            return Wait("exact", earliest, earliest)
        return Wait("interval", covered_through, earliest)
    if covered_through == horizon_ms:
        return Wait("no_fill_in_window", horizon_ms, None)
    if covered_through == 0:
        return Wait("unobserved", 0, None)
    return Wait("censored", covered_through, None)
