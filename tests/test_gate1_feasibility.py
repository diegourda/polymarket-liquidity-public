import csv
import gzip
import json

from pmliq.gate1_feasibility import (
    QuoteState,
    book_state,
    cadence_report,
    combine_both,
    combine_either,
    depth_status,
    evaluate,
    horizon_match,
    prevailing_match,
)


def test_depth_status_reference_size_and_censoring():
    assert depth_status(100, False) == "yes"
    assert depth_status(99.99, False) == "no"
    assert depth_status(99.99, True) == "unknown"
    assert depth_status(99.99, False, True) == "unknown"
    assert depth_status(100, False, True) == "yes"


def test_band_trimmed_empty_side_remains_valid_but_depth_unknown():
    row = {
        "bids": "[]",
        "asks": "[]",
        "best_bid": "0.10",
        "best_ask": "0.50",
        "levels_unknown": "False",
        "band_eligibility_unknown": "False",
    }
    book = book_state(row)
    assert book["valid"] is True
    assert (
        depth_status(book["bid_size"], book["unknown"], book["bid_censored"])
        == "unknown"
    )


def test_boundary_side_with_complete_retained_depth_can_be_insufficient():
    row = {
        "bids": json.dumps([{"price": "0.09", "size": "50"}]),
        "asks": json.dumps([{"price": "0.11", "size": "50"}]),
        "best_bid": "0.09",
        "best_ask": "0.11",
        "levels_unknown": "False",
        "band_eligibility_unknown": "False",
    }
    book = book_state(row)
    assert book["valid"] is True
    assert book["bid_censored"] is False
    assert book["ask_censored"] is True
    assert depth_status(book["bid_size"], book["unknown"], book["bid_censored"]) == "no"


def test_side_combinations():
    assert combine_either("no", "yes") == "yes"
    assert combine_either("no", "unknown") == "unknown"
    assert combine_either("no", "no") == "no"
    assert combine_both("yes", "yes") == "yes"
    assert combine_both("yes", "unknown") == "unknown"
    assert combine_both("yes", "no") == "no"


def test_prevailing_match_requires_both_clocks():
    states = [
        QuoteState(990, 999.5, True, "rest_checkpoint"),
        QuoteState(995, None, True, "ws_book"),
        QuoteState(980, 999.7, False, "rest_checkpoint"),
    ]
    result = prevailing_match(states, 1000)
    assert result["matched"] is True
    assert result["one_clock_states"] == 1
    assert result["missing_book_time"] == 1


def test_prevailing_match_reports_clock_ambiguity_without_primary():
    states = [QuoteState(990, None, True, "ws_book")]
    result = prevailing_match(states, 1000)
    assert result["matched"] is False
    assert result["one_clock_states"] == 1
    assert result["receipt_candidates"] == 1
    assert result["book_candidates"] == 0


def test_horizon_match_uses_first_valid_state_inside_tolerance():
    states = [
        QuoteState(1119.9, None, True, "rest_checkpoint"),
        QuoteState(1125, None, False, "ws_book"),
        QuoteState(1130, None, True, "rest_checkpoint"),
    ]
    assert horizon_match(states, 1000) is True
    assert horizon_match(states[:1], 1000) is False
    assert horizon_match(states, 1000, observation_end=1124) is False
    assert horizon_match(states, 1000, observation_end=1130) is True


def test_cadence_requires_every_token_job_median():
    rest = {
        "token": {
            "run-a": [0, 15, 30],
            "run-b": [0, 31, 62],
        }
    }
    report = cadence_report(rest)
    assert report["every_collected_token_job_median_at_most_30s"] is False
    assert report["max_within_job_median_seconds"] == 31


def write_gzip_rows(path, fieldnames, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def test_evaluate_counts_one_market_fixture(tmp_path):
    data = tmp_path / "data"
    run_id = "run-1"
    condition = "0xabc"
    yes = "yes-token"
    no = "no-token"
    roster = {
        "pilot_id": "fixture",
        "sha256": "x",
        "selected": [
            {
                "condition_id": condition,
                "token_id": yes,
                "gamma": {"clobTokenIds": json.dumps([yes, no])},
            }
        ],
    }
    roster_path = tmp_path / "roster.json"
    roster_path.write_text(json.dumps(roster))
    manifests = data / "run_manifests"
    manifests.mkdir(parents=True)
    (manifests / "run-1.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "pilot_id": "fixture",
                "status": "completed",
                "capture_started_at": "2026-01-01T00:00:00+00:00",
                "capture_finished_at": "2026-01-01T00:30:00+00:00",
            }
        )
    )
    quote_fields = [
        "run_id",
        "pilot_id",
        "collected_at",
        "condition_id",
        "token_id",
        "token_role",
        "source",
        "sequence",
        "sequence_unknown",
        "bids",
        "asks",
        "best_bid",
        "best_ask",
        "mid",
        "spread",
        "book_incomplete",
        "levels_unknown",
        "book_crossed",
        "book_locked",
        "book_timestamp",
        "book_hash",
    ]

    def quote(t, source="rest_checkpoint"):
        bids = json.dumps([{"price": "0.49", "size": "150"}])
        asks = json.dumps([{"price": "0.51", "size": "150"}])
        epoch = 1767225600 + t
        return {
            "run_id": run_id,
            "pilot_id": "fixture",
            "collected_at": f"2026-01-01T00:{t // 60:02d}:{t % 60:02d}+00:00",
            "condition_id": condition,
            "token_id": yes,
            "token_role": "yes",
            "source": source,
            "sequence": "",
            "sequence_unknown": "True",
            "bids": bids,
            "asks": asks,
            "best_bid": "0.49",
            "best_ask": "0.51",
            "mid": "0.5",
            "spread": "0.02",
            "book_incomplete": "False",
            "levels_unknown": "False",
            "book_crossed": "False",
            "book_locked": "False",
            "book_timestamp": str(int(epoch * 1000)),
            "book_hash": "hash",
        }

    write_gzip_rows(
        data / "quotes" / "date=2026-01-01" / "part.csv.gz",
        quote_fields,
        [quote(0), quote(15), quote(135)],
    )
    fill_fields = [
        "run_id",
        "collected_at",
        "condition_id",
        "token_id",
        "side",
        "size",
        "price",
        "timestamp",
        "transaction_hash",
        "trade_key",
    ]
    write_gzip_rows(
        data / "fills" / "date=2026-01-01" / "part.csv.gz",
        fill_fields,
        [
            {
                "run_id": run_id,
                "collected_at": "2026-01-01T00:00:20+00:00",
                "condition_id": condition,
                "token_id": yes,
                "side": "BUY",
                "size": "10",
                "price": "0.5",
                "timestamp": str(1767225615),
                "transaction_hash": "0x1",
                "trade_key": "key",
            }
        ],
    )
    result = evaluate(data, roster_path)
    market = result["markets"][0]
    assert market["fills"] == 1
    assert market["prevailing_matched"] == 1
    assert market["horizon_matched"] == 1
    assert market["both_matched"] == 1
    assert market["valid_states"] == 3
    assert market["executable_either_yes"] == 3
    assert result["gates"]["matching"]["passed"] is False
