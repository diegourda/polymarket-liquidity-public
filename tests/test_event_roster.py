import gzip
import json


from pmliq.event_roster import (
    allocate_slots,
    binary_meta,
    build_event_roster,
    choose_comparators,
    freeze,
    rate_event,
    stable_reward_market,
    whitelist_gamma,
)


def change(cid, before_rate, after_rate, spread=("2", "2"), min_size=("10", "10")):
    return {
        "condition_id": cid,
        "before": {
            "rate_per_day": before_rate,
            "rewards_max_spread": spread[0],
            "rewards_min_size": min_size[0],
        },
        "after": {
            "rate_per_day": after_rate,
            "rewards_max_spread": spread[1],
            "rewards_min_size": min_size[1],
        },
    }


def market(cid, volume=10000, fee=False, category="Politics"):
    return {
        "conditionId": cid,
        "active": True,
        "closed": False,
        "feesEnabled": fee,
        "volume24hr": volume,
        "category": category,
        "outcomes": json.dumps(["Yes", "No"]),
        "clobTokenIds": json.dumps([cid + "-yes", cid + "-no"]),
    }


def terms(rate):
    return {
        "rate_per_day": rate,
        "rewards_max_spread": "2",
        "rewards_min_size": "10",
    }


def test_rate_event_requires_absolute_relative_and_rule_stability():
    assert rate_event(change("c", 100, 70))["direction"] == "cut"
    assert rate_event(change("c", 100, 140))["direction"] == "increase"
    assert rate_event(change("c", 100, 90)) is None
    assert rate_event(change("c", 40, 20)) is None
    assert rate_event(change("c", 100, 70, spread=("2", "3"))) is None


def test_stable_comparator_excludes_material_moves_and_rule_changes():
    assert stable_reward_market(terms(100), terms(101), None) is True
    assert stable_reward_market(terms(100), terms(101), change("c", 100, 101)) is True
    assert stable_reward_market(terms(100), terms(105), change("c", 100, 105)) is False
    assert (
        stable_reward_market(
            terms(100), terms(100), change("c", 100, 100, spread=("2", "3"))
        )
        is False
    )


def test_allocate_slots_is_proportional_and_complete():
    result = allocate_slots({("no-fee", "A"): 3, ("fee", "B"): 1}, 40)
    assert sum(result.values()) == 40
    assert result[("no-fee", "A")] == 30
    assert result[("fee", "B")] == 10


def test_choose_comparators_prefers_group_and_close_rate():
    treated_market = market("t")
    treated_market["event"] = {"rate_before": 100.0}
    treated_market["stratum"] = "no-fee"
    treated_market["condition_id"] = "t"
    treated = [treated_market]
    near = market("near")
    near["reward_terms"] = {"rate_per_day": 95.0}
    near["stratum"] = "no-fee"
    near["condition_id"] = "near"
    far = market("far")
    far["reward_terms"] = {"rate_per_day": 1.0}
    far["stratum"] = "no-fee"
    far["condition_id"] = "far"
    chosen = choose_comparators(treated, [far, near], total=1)
    assert [m["condition_id"] for m in chosen] == ["near"]


def test_choose_comparators_global_fill_keeps_rate_closeness_before_volume():
    treated_market = market("t", category="RareGroup")
    treated_market["event"] = {"rate_before": 100.0}
    treated_market["stratum"] = "no-fee"
    treated_market["condition_id"] = "t"
    near = market("near", volume=10000, category="Other")
    near["reward_terms"] = {"rate_per_day": 90.0}
    near["stratum"] = "no-fee"
    near["condition_id"] = "near"
    far_large = market("far", volume=999999, category="Other")
    far_large["reward_terms"] = {"rate_per_day": 1.0}
    far_large["stratum"] = "no-fee"
    far_large["condition_id"] = "far"
    chosen = choose_comparators([treated_market], [far_large, near], total=1)
    assert [m["condition_id"] for m in chosen] == ["near"]


def test_build_event_roster_selects_treated_then_comparators():
    treated_change = change("t", 100, 60)
    report = {
        "changed": [
            treated_change,
            change("small", 100, 90),
            change("stableish", 100, 101),
        ],
        "previous_fetched_at": "before",
        "fetched_at": "after",
    }
    before = {
        "t": terms(100),
        "small": terms(100),
        "stableish": terms(100),
        "stable": terms(98),
    }
    after = {
        "t": terms(60),
        "small": terms(90),
        "stableish": terms(101),
        "stable": terms(98),
    }
    gamma = [market(cid) for cid in before]
    selected, excluded, treated_candidates, comparator_candidates = build_event_roster(
        report, before, after, gamma
    )
    assert [m["condition_id"] for m in selected if m["event_role"] == "treated"] == [
        "t"
    ]
    assert len(treated_candidates) == 1
    assert {m["condition_id"] for m in comparator_candidates} == {"stableish", "stable"}
    assert excluded == []
    assert len(selected) == 3


class FakeGammaClient:
    def __init__(self, markets):
        self.markets = {m["conditionId"]: m for m in markets}
        self.last_response_bytes = b"[]"

    def get(self, url, **params):
        if url.endswith("/markets"):
            payload = [self.markets[c] for c in params["condition_ids"]]
        elif url.endswith("/events"):
            payload = [
                {
                    "id": event_id,
                    "tags": [{"label": "Politics"}],
                }
                for event_id in params["id"]
            ]
        else:
            raise AssertionError(url)
        self.last_response_bytes = json.dumps(payload).encode()
        return payload


def gzip_json(path, payload):
    with gzip.open(path, "wt") as handle:
        json.dump(payload, handle)


def reward_row(cid, rate):
    return {
        "condition_id": cid,
        "rewards_max_spread": "2",
        "rewards_min_size": "10",
        "total_daily_rate": rate,
        "rewards_config": [{"rate_per_day": rate}],
    }


def test_freeze_enriches_categories_and_archives_event_responses(tmp_path):
    ids = ["t"] + [f"c{i}" for i in range(8)]
    gamma = []
    for cid in ids:
        row = market(cid, category=None)
        row["events"] = [{"id": "e" + cid}]
        gamma.append(row)
    before = {"rows": [reward_row(cid, 100.0) for cid in ids]}
    after = {
        "rows": [reward_row("t", 60.0)] + [reward_row(cid, 100.0) for cid in ids[1:]]
    }
    report = {
        "changed": [change("t", 100, 60)],
        "previous_fetched_at": "before",
        "fetched_at": "after",
    }
    change_path, current_path, previous_path = (
        tmp_path / f"{name}.json.gz" for name in ("change", "current", "previous")
    )
    gzip_json(change_path, report)
    gzip_json(current_path, after)
    gzip_json(previous_path, before)

    result = freeze(
        tmp_path,
        "eventtest",
        change_path,
        current_path,
        previous_path,
        client=FakeGammaClient(gamma),
    )

    manifest = json.loads((tmp_path / "roster" / "eventtest.json").read_text())
    assert result["capture_ready"] is True
    assert result["counts"]["comparator"] == 8
    assert {m["category"] for m in manifest["selected"]} == {"Politics"}
    archive = json.load(
        gzip.open(tmp_path / "roster" / "eventtest.gamma.json.gz", "rt")
    )
    assert {r["endpoint"].rsplit("/", 1)[-1] for r in archive["responses"]} == {
        "markets",
        "events",
    }


def test_build_event_roster_with_no_treated_is_empty_not_an_error():
    report = {
        "changed": [change("small", 100, 90)],
        "previous_fetched_at": "before",
        "fetched_at": "after",
    }
    before = {"small": terms(100), "stable": terms(98)}
    after = {"small": terms(90), "stable": terms(98)}
    selected, excluded, treated_candidates, comparator_candidates = build_event_roster(
        report, before, after, [market("small"), market("stable")]
    )
    assert selected == []
    assert treated_candidates == []
    assert comparator_candidates == []


def test_comparator_excludes_family_of_uncaptured_rate_event(monkeypatch):
    import pmliq.event_roster as event_roster

    monkeypatch.setattr(event_roster, "TREATED_LIMIT", 1)
    report = {
        "changed": [change("t1", 100, 50), change("t2", 100, 60)],
        "previous_fetched_at": "before",
        "fetched_at": "after",
    }
    before = {"t1": terms(100), "t2": terms(100), "comp": terms(100)}
    after = {"t1": terms(50), "t2": terms(60), "comp": terms(100)}
    gamma = []
    for cid, family in (("t1", "f1"), ("t2", "f2"), ("comp", "f2")):
        row = market(cid)
        row["events"] = [{"id": family}]
        gamma.append(row)
    selected, _, _, comparator_candidates = event_roster.build_event_roster(
        report, before, after, gamma
    )
    assert [m["condition_id"] for m in selected if m["event_role"] == "treated"] == [
        "t1"
    ]
    assert comparator_candidates == []


def test_whitelist_gamma_strips_outcome_fields_and_preserves_metadata(tmp_path):
    from pmliq.pilot_collect import (
        contract_settings,
        frozen_roster,
        outcome_tokens,
        settings,
    )

    outcome_fields = {
        "bestBid": 0.49,
        "bestAsk": 0.51,
        "spread": 0.02,
        "lastTradePrice": 0.50,
        "outcomePrices": '["0.50","0.50"]',
        "oneHourPriceChange": 0.03,
        "oneDayPriceChange": -0.05,
        "liquidity": "50000",
        "liquidityNum": 50000.0,
        "liquidityClob": 48000.0,
        "competitive": 0.99,
        "openInterest": 12000.0,
    }
    raw = dict(
        market("c-blind", fee=True, category="Politics"),
        question="Will X happen?",
        description="Resolution criteria",
        resolutionSource="Official",
        negRisk=False,
        feeType="crypto",
        feeSchedule={"rate": 0.25},
        makerBaseFee=0,
        takerBaseFee=100,
        clobRewards=[{"id": "1"}],
        rebateRate=0.2,
        umaResolutionStatus="open",
        endDate="2027-01-01T00:00:00Z",
        acceptingOrders=True,
        events=[
            {
                "id": "e1",
                "tags": [{"label": "Politics"}],
                "liquidity": 99999.0,
                "liquidityClob": 88888.0,
                "competitive": 0.95,
                "volume24hr": 12345.0,
            }
        ],
        **outcome_fields,
    )
    cleaned = whitelist_gamma(raw)
    # Must not mutate caller dict.
    assert "bestBid" in raw and "liquidityClob" in raw["events"][0]
    # All quote/liquidity outcome fields are removed at top level and inside events.
    for forbidden in outcome_fields:
        assert forbidden not in cleaned
    assert set(cleaned["events"][0]) == {"id", "tags"}
    # Required metadata survives for binary_meta and pilot_collect helpers.
    meta, reason = binary_meta(raw)
    assert reason is None
    assert meta["gamma"] == cleaned
    tokens = outcome_tokens([meta])
    assert set(tokens) == {"c-blind-yes", "c-blind-no"}
    s = settings(meta["gamma"], {}, {})
    assert s["fees_enabled"] is True and s["fee_type"] == "crypto"
    assert s["gamma_taker_bps"] == 100 and s["rebate_rate"] == 0.2
    cs = contract_settings(meta["gamma"], {})
    assert cs["question"] == "Will X happen?" and cs["neg_risk"] is False

    # End-to-end freeze: manifest selected gamma is stripped while raw archive
    # stays intact and passes frozen_roster checksum validation.
    ids = ["t"] + [f"c{i}" for i in range(8)]
    gamma_rows = []
    for cid in ids:
        row = dict(market(cid, category="Politics"), **outcome_fields)
        row["events"] = [{"id": "e" + cid, "liquidity": 5000.0}]
        gamma_rows.append(row)
    before = {"rows": [reward_row(cid, 100.0) for cid in ids]}
    after = {
        "rows": [reward_row("t", 60.0)] + [reward_row(cid, 100.0) for cid in ids[1:]]
    }
    report = {
        "changed": [change("t", 100, 60)],
        "previous_fetched_at": "before",
        "fetched_at": "after",
    }
    change_path, current_path, previous_path = (
        tmp_path / f"{name}.json.gz" for name in ("change", "current", "previous")
    )
    gzip_json(change_path, report)
    gzip_json(current_path, after)
    gzip_json(previous_path, before)
    freeze(
        tmp_path,
        "blindtest",
        change_path,
        current_path,
        previous_path,
        client=FakeGammaClient(gamma_rows),
    )
    manifest, _ = frozen_roster(tmp_path, "blindtest")
    for entry in manifest["selected"]:
        for forbidden in outcome_fields:
            assert forbidden not in entry["gamma"]
        assert "liquidity" not in entry["gamma"]["events"][0]
