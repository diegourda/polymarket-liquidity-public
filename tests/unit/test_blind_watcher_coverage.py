"""Unit tests for strictly blind watcher-snapshot coverage auditing."""

import gzip
import json

from pmliq.watcher_snapshot_study import FORBIDDEN_BLIND_KEYS
from scripts import blind_watcher_coverage as bwc


def _raw_books_gz(fetched_at, rew_done, bk_start, bk_done, books):
    payload = dict(
        fetched_at=fetched_at,
        rewards_fetch_started_at=fetched_at,
        rewards_fetch_finished_at=fetched_at,
        rewards_fetch_finished_epoch=rew_done,
        books_fetch_started_at=fetched_at,
        books_fetch_started_epoch=bk_start,
        books_fetch_finished_at=fetched_at,
        books_fetch_finished_epoch=bk_done,
        conditions_requested=2,
        conditions_with_tokens=2,
        conditions_without_tokens=[],
        tokens_requested=4,
        tokens_without_book=[],
        books=books,
    )
    return gzip.compress(json.dumps(payload).encode("utf-8"))


def test_project_book_presence_drops_all_prices_sizes_and_level_counts():
    raw = _raw_books_gz(
        "2026-12-12T08:15:00Z",
        1000.0,
        1001.5,
        1020.0,
        [
            dict(
                asset_id="t1_yes",
                market="c1",
                bids=[{"price": "0.49", "size": "500"}],
                asks=[{"price": "0.51", "size": "600"}],
                bids_levels_total=12,
                asks_levels_total=14,
                spread="0.02",
                mid="0.50",
                requested_at=1001.6,
                received_at=1002.0,
            ),
            dict(
                asset_id="t1_no",
                market="c1",
                bids=[{"price": "0.49", "size": "600"}],
                asks=[{"price": "0.51", "size": "500"}],
                requested_at=1001.6,
                received_at=1002.1,
            ),
        ],
    )
    proj = bwc.project_book_presence(raw)
    serialized = json.dumps(proj)
    for bad in ("0.49", "0.51", "500", "600", "bids", "asks", "bids_levels_total"):
        assert bad not in serialized
    for key in proj:
        assert key not in FORBIDDEN_BLIND_KEYS
    assert proj["tokens_present"] == 2
    assert proj["conditions_with_both_tokens"] == 1
    assert proj["conditions_with_one_token_only"] == 0
    assert proj["token_received_epochs"] == {"t1_yes": 1002.0, "t1_no": 1002.1}


def test_summarize_blind_coverage_classifies_clean_events_and_presence():
    # Build 55 hourly polls so the middle bracket (idx=27 -> 28) has full +-24h coverage
    # and 3 pre / 3 post polls.
    base_epoch = 1797033600  # 2026-12-12T00:00:00Z
    polls = []
    presence = {}
    for i in range(55):
        ep = base_epoch + i * 3600
        from datetime import datetime, timezone

        stamp = (
            datetime.fromtimestamp(ep, timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        # c_rep: clean allocation replacement cut at idx 27->28 ($100 -> $40, new start_date)
        # c_sp: clean sponsor increase at idx 27->28 (native $50 unchanged, total $50 -> $90)
        # c_stab: 10 stable markets at $1000 each so bracket is not venue-wide
        after = i >= 28
        rows = [
            dict(
                condition_id="c_rep",
                native_daily_rate=40.0 if after else 100.0,
                total_daily_rate=40.0 if after else 100.0,
                rewards_max_spread=3.5,
                rewards_min_size=50,
                rewards_config=[
                    dict(
                        id=0,
                        rate_per_day=40.0 if after else 100.0,
                        start_date="2026-12-13" if after else "2026-12-12",
                    )
                ],
            ),
            dict(
                condition_id="c_sp",
                native_daily_rate=50.0,
                sponsored_daily_rate=40.0 if after else 0.0,
                total_daily_rate=90.0 if after else 50.0,
                rewards_max_spread=3.5,
                rewards_min_size=50,
                rewards_config=[
                    dict(id=0, rate_per_day=50.0, start_date="2026-12-12")
                ],
            ),
        ]
        for k in range(10):
            rows.append(
                dict(
                    condition_id=f"c_stab_{k}",
                    native_daily_rate=1000.0,
                    total_daily_rate=1000.0,
                    rewards_max_spread=3.5,
                    rewards_min_size=50,
                    rewards_config=[
                        dict(id=0, rate_per_day=1000.0, start_date="2026-12-12")
                    ],
                )
            )
        polls.append(dict(fetched_at=stamp, fetch_finished_epoch=ep + 10.0, rows=rows))
        presence[stamp] = dict(
            fetched_at=stamp,
            rewards_fetch_finished_epoch=ep + 10.0,
            books_fetch_started_epoch=ep + 11.0,
            books_fetch_finished_epoch=ep + 25.0,
            conditions_requested=12,
            conditions_with_tokens=12,
            conditions_without_tokens_count=0,
            tokens_requested=24,
            tokens_present=24,
            tokens_without_book_count=0,
            conditions_with_both_tokens=12,
            conditions_with_one_token_only=0,
            token_received_epochs={"t": ep + 15.0},
            condition_token_counts={r["condition_id"]: 2 for r in rows},
        )

    out = bwc.summarize_blind_coverage(polls, presence)
    assert out["mode"] == "blind_coverage_only"
    assert out["outcomes_read"] is False
    assert out["polls_total"] == 55
    assert out["hourly_brackets"] == 54
    assert out["timing_ok_polls"] == 55
    assert out["venue_wide_brackets_count"] == 0
    cuts = out["clean_events_summary"]["hourly"]["cut"]
    assert cuts["clean_events"] == 1
    assert cuts["clean_with_timing_and_window_presence"] == 1
    assert cuts["by_exposure_type"] == {"allocation_replacement": 1}
    incs = out["clean_events_summary"]["hourly"]["increase"]
    assert incs["clean_events"] == 1
    assert incs["clean_with_timing_and_window_presence"] == 1
    assert incs["by_exposure_type"] == {"sponsor_change": 1}
