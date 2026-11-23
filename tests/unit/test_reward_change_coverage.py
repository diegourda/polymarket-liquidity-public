from collections import defaultdict

from scripts.reward_change_coverage import (
    END,
    START,
    SWITCH,
    assess,
    market_rows,
    row_receipt,
    scheduled,
    summarize_clocks,
    thresholds,
    utc,
)


def test_unanimous_coverage_gates_survive_different_clock_counts():
    def report(fills):
        counts = {
            "supported_book_slots": 139,
            "scheduled_book_slots": 484,
            "deduplicated_fills_by_event_time": fills,
        }
        return counts | thresholds(counts)

    first, second = report(39), report(38)
    by_clock = {"first": first, "second": second}
    aggregate = summarize_clocks(by_clock)
    assert aggregate["post_count_gates"] == "met"
    assert aggregate["post_book_minimum_met"]
    assert aggregate["post_deduplicated_fill_floor_met"]
    assert aggregate["by_event_clock"] == by_clock
    assert (
        summarize_clocks({"first": first, "second": report(4)})["post_count_gates"]
        == "see_event_clocks"
    )


def test_utc_grid_keeps_prescheduled_time():
    event = utc("2026-11-23T11:28:50.955412+00:00")
    grid = scheduled(event, END)
    assert len(grid) == 484
    assert min(grid) == utc("2026-11-23T11:29:00Z")
    assert max(grid) == utc("2026-11-23T13:29:45Z")
    assert not thresholds(
        {
            "supported_book_slots": 120,
            "scheduled_book_slots": 484,
            "deduplicated_fills_by_event_time": 5,
        }
    )["post_book_minimum_met"]
    assert (
        thresholds(
            {
                "supported_book_slots": 121,
                "scheduled_book_slots": 484,
                "deduplicated_fills_by_event_time": 5,
            }
        )["post_count_gates"]
        == "met"
    )


def test_counts_deduplicate_and_require_both_valid_tokens_without_bridging_gaps():
    rows = defaultdict(list)
    rest = {
        "source": "rest_checkpoint",
        "book_incomplete": "False",
        "book_crossed": "False",
        "levels_unknown": "False",
    }
    for time, token, overrides in (
        ("12:54:02", "Y", {}),
        ("12:54:03", "Y", {}),
        ("12:54:04", "N", {}),
        ("12:54:17", "Y", {}),
        ("12:54:18", "N", {"book_incomplete": "True"}),
        ("12:54:19", "N", {"source": "ws_book"}),
        ("12:54:34", "Y", {}),
        ("12:54:35", "N", {}),
    ):
        rows["quotes"].append(
            (utc(f"2026-11-23T{time}Z"), rest | {"token_id": token} | overrides)
        )
    trade = {"trade_key": "same", "fill_ts": "2026-11-23T12:54:02Z"}
    rows["fills"] = [(START, trade), (START, trade)]
    gap_start = utc("2026-11-23T12:54:30Z")
    gap_end = utc("2026-11-23T12:54:45Z")
    gaps = [
        (gap_start, gap_end, gap_start, None, "", {"invalidates_sources": '["rest"]'})
    ]
    grid = scheduled(utc("2026-11-23T12:54:00Z"), END)
    counts = market_rows(rows, gaps, {"Y", "N"}, "condition", START, END, grid)
    assert counts["rest_checkpoint_rows"] == 7
    assert counts["ws_quote_rows"] == 1
    assert counts["supported_book_slots"] == 1
    assert counts["valid_rest_token_slots"] == 3
    assert counts["fill_rows_by_event_time"] == 2
    assert counts["deduplicated_fills_by_event_time"] == 1
    assert counts["gap_rows"] == 1


def test_post_switch_catch_up_is_not_attributed_to_the_old_logger():
    rows = defaultdict(list)
    old_event = {"trade_key": "catch-up", "fill_ts": "2026-11-23T13:21:19Z"}
    new_event = {"trade_key": "new", "fill_ts": "2026-11-23T13:25:13Z"}
    receipt = utc("2026-11-23T13:25:30Z")
    rows["fills"] = [(receipt, old_event), (receipt, old_event), (receipt, new_event)]

    def counts(start, end, **kwargs):
        return market_rows(
            rows, [], {"Y", "N"}, "condition", start, end, set(), **kwargs
        )

    old_logger = counts(START, SWITCH, version_segment=True)
    assert old_logger["deduplicated_fills_by_event_time"] == 0
    new_logger = counts(SWITCH, END, version_segment=True)
    assert new_logger["deduplicated_fills_by_event_time"] == 1
    assert new_logger["deduplicated_pre_segment_fills_by_receipt"] == 1
    assert counts(START, END)["deduplicated_fills_by_event_time"] == 2


def test_http_receipts_determine_rest_slots_and_cutoff_inclusion():
    rows = defaultdict(list)
    rows["runs"] = [
        {
            "run_id": "new",
            "logger_version": "pilot-0.5.0",
            "git_commit": "commit",
            "capture_started_at": "2026-11-23T13:24:28Z",
            "capture_finished_at": "2026-11-23T13:53:17Z",
        }
    ]
    base = {
        "run_id": "new",
        "condition_id": "market",
        "received_at_unknown": "False",
        "source": "rest_checkpoint",
        "book_incomplete": "False",
        "levels_unknown": "False",
        "book_crossed": "False",
    }
    for receipt, processed, token in (
        ("13:29:44.900", "13:29:45.100", "Y"),
        ("13:29:44.900", "13:29:44.950", "N"),
        ("13:29:59.900", "13:30:00.100", "Y"),
        ("13:29:59.900", "13:30:00.100", "N"),
    ):
        rows["quotes"].append(
            base
            | {
                "token_id": token,
                "collected_at": f"2026-11-23T{processed}Z",
                "received_at": f"2026-11-23T{receipt}Z",
            }
        )
    rows["fills"] = [
        base
        | {
            "trade_key": "on-time",
            "fill_ts": "2026-11-23T13:29:55Z",
            "received_at": "2026-11-23T13:29:59.900Z",
            "collected_at": "2026-11-23T13:30:00.100Z",
        }
    ]
    roster = {"market": {"stratum": "fee", "gamma": {"clobTokenIds": '["Y", "N"]'}}}
    origins = {"market": utc("2026-11-23T11:28:50.955412Z")}
    result = assess(rows, roster, origins, {"market": "changed"})
    counts = result["markets"][0]["bins"]["primary"]
    assert counts["supported_book_slots"] == 2
    assert counts["deduplicated_fills_by_event_time"] == 1

    legacy = {"collected_at": "2026-11-23T13:00:00Z"}
    assert row_receipt("fills", legacy) == utc(legacy["collected_at"])
    assert row_receipt("fills", legacy | {"received_at_unknown": "True"}) is None
