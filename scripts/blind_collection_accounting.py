"""Outcome-blind collection accounting for the stacked reward-change study.

Reads only the metadata cache built by ``scripts/blind_metadata_fetch.py``:
reward tables, change logs, projected rosters and window configs, shard
manifests, Actions step times and, when present, Gamma eligibility codes. It
reads no book, quote, trade or fill.

The settings screen is the registered code, called unchanged:
``pmliq.stacked_event_study.contamination_screen`` with
``pmliq.event_roster.rate_event``, ``stable_reward_market`` and
``pmliq.reward_watch.material``. No lifecycle, news, interference, baseline,
book-support or cost-support screen is applied, so every count of eligible
events or contributing windows is an upper bound.

    python scripts/blind_collection_accounting.py --cache DIR --out DIR

Aggregates go to ``--out``. Rows that name a market stay in the cache.
"""

import argparse
import csv
import gzip
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pmliq import reward_watch  # noqa: E402
from pmliq import stacked_event_study as ses  # noqa: E402
from pmliq.event_roster import (  # noqa: E402
    load_reward_rows,
    rate_event,
    stable_reward_market,
)

TARGETED = "reward-change-targeted-v1"
REGULAR_FROM = "2026-12-06T00:00:00Z"
POLL_HOURS_UNTIL_20261211 = (1, 5, 8, 9, 10, 11, 14, 19)
BAND_UNTIL_20261211 = ((8, 0), (12, 30))
RULE_FIELDS = ("rewards_max_spread", "rewards_min_size")
ELIGIBLE_CODES = ("fee", "no-fee")
DAY = ses.CONTAMINATION_SECONDS
MIN_COMPARATORS = ses.MIN_COMPARATORS_PER_WINDOW
VENUE_WIDE_SHARE = 0.25
EXCLUSIONS = ROOT / "configs" / "stacked" / "window_exclusions.json"
PMDATA_CONFIG = ROOT / "configs" / "pmdata" / "exploratory-20261105.json"
PMDATA_BOOKS = ROOT / "output" / "pmdata-exploratory-20261105" / "book_by_market.csv"


def epoch(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def stamp_of(fetched_at):
    return fetched_at.replace("-", "").replace(":", "")


def share(part, whole):
    return part / whole if whole else None


def spread_stats(values):
    values = sorted(values)
    if not values:
        return dict(n=0)
    return dict(
        n=len(values),
        min=values[0],
        q1=values[len(values) // 4],
        median=statistics.median(values),
        q3=values[(3 * len(values)) // 4],
        max=values[-1],
    )


def load_polls(cache, as_of=None):
    """Stored reward tables as {fetched_at: {condition id: terms}}, oldest first."""
    polls = {}
    for path in sorted((cache / "baselines").glob("rewards-*.json.gz")):
        with gzip.open(path, "rt") as handle:
            fetched_at = json.load(handle)["fetched_at"]
        if as_of is None or epoch(fetched_at) <= epoch(as_of):
            polls[fetched_at] = load_reward_rows(path)
    return dict(sorted(polls.items(), key=lambda item: epoch(item[0])))


def raw_row_list(cache, fetched_at):
    path = cache / "baselines" / f"rewards-{stamp_of(fetched_at)}.json.gz"
    with gzip.open(path, "rt") as handle:
        return json.load(handle)["rows"]


def raw_rows(cache, fetched_at):
    return {row["condition_id"]: row for row in raw_row_list(cache, fetched_at)}


def change_log(cache, fetched_at):
    path = cache / "baselines" / f"changes-{stamp_of(fetched_at)}.json.gz"
    with gzip.open(path, "rt") as handle:
        return json.load(handle)


def load_exclusions(path, root=ROOT):
    """Owner-excluded windows. Each entry must name an existing decision record."""
    out = {}
    for row in json.loads(Path(path).read_text(encoding="utf-8"))["windows"]:
        if not (root / row["decision"]).is_file():
            raise ValueError(
                f"Exclusion of {row['pilot_id']} names a missing decision record"
            )
        out[row["pilot_id"]] = row
    return out


class Screen:
    """The registered +/-24 h settings screen over one stored poll history."""

    def __init__(self, polls):
        self.polls = polls
        self.reward_polls = tuple(
            (epoch(stamp), terms) for stamp, terms in polls.items()
        )
        self.last = self.reward_polls[-1][0]

    def status(self, condition, poll_l, poll_t0):
        window = SimpleNamespace(
            reward_polls=self.reward_polls, poll_L=epoch(poll_l), poll_t0=epoch(poll_t0)
        )
        return ses.contamination_screen(condition, window)

    def final(self, poll_t0):
        """True when the stored polls cover the whole 24 hours after ``poll_t0``."""
        return epoch(poll_t0) + DAY <= self.last


def variant_screen(polls, condition, poll_l, poll_t0, pre, post):
    """The registered screen with other window lengths. For what-if counts only."""
    series = [(epoch(stamp), terms) for stamp, terms in polls.items()]
    pairs = list(zip(series, series[1:]))
    low, high = epoch(poll_l), epoch(poll_t0)
    start, end = low - pre, high + post

    def moved(subset):
        for (_, before), (_, after) in subset:
            a, b = before.get(condition), after.get(condition)
            if a is None or b is None or reward_watch.material(a, b):
                return True
        return False

    if moved([p for p in pairs if p[0][0] < low and p[1][0] > start]):
        return "contaminated_pre"
    if series[0][0] > start:
        return "screen_incomplete_pre"
    if moved([p for p in pairs if p[0][0] < end and p[1][0] > high]):
        return "contaminated_post"
    if series[-1][0] < end:
        return "screen_incomplete_post"
    return "clean"


def venue_change_share(before, after):
    """Relative change of the total displayed rate over all rewarded markets, L to t0."""
    low = sum(terms["rate_per_day"] for terms in before.values())
    high = sum(terms["rate_per_day"] for terms in after.values())
    return share(high - low, low)


def venue_wide(before, after):
    """Owner rule of 2026-12-11: the total displayed rate moves by 25% or more, up or down."""
    change = venue_change_share(before, after)
    return change is not None and abs(change) >= VENUE_WIDE_SHARE


def group_of(record):
    if record.get("event_role") == "treated":
        return record["event"]["direction"]
    return "comparator"


def window_rows(rosters, shards, screen, exclusions):
    """One row per capture shard: status, bracket and the screen of each rostered market."""
    polls, rows = screen.polls, {}
    for pilot in sorted(rosters):
        roster, config = rosters[pilot]["roster"], rosters[pilot]["config"]
        row = dict(
            start_utc=config["start_utc"],
            end_utc=config["end_utc"],
            manual="issues/" not in str(config.get("window_trigger")),
            excluded=(exclusions.get(pilot) or {}).get("reason"),
        )
        selected = roster["selected"]
        if roster["rule_version"] != TARGETED:
            rows[pilot] = dict(
                row, status="legacy", usable=False, n_selected=len(selected)
            )
            continue
        poll_l, poll_t0 = (
            roster["change_previous_fetched_at"],
            roster["change_fetched_at"],
        )
        if poll_l not in polls or poll_t0 not in polls:
            raise ValueError(
                f"{pilot}: a bracket poll is not among the stored reward tables"
            )
        groups = [group_of(record) for record in selected]
        if "cut" not in groups and "increase" not in groups:
            status = "skipped_at_freeze"
        elif groups.count("comparator") < MIN_COMPARATORS:
            status = "skipped_at_freeze"
        elif shards[pilot]["stop_json"]:
            status = "stopped_early"
        else:
            status = "completed"
        before, after = polls[poll_l], polls[poll_t0]
        if not row["excluded"] and venue_wide(before, after):
            row["excluded"] = "venue_wide_rate_change"
        markets, mismatch = [], 0
        for record, group in zip(selected, groups):
            condition = record["condition_id"]
            b, a = before.get(condition), after.get(condition)
            if group == "comparator":
                differs = b is None or a is None or b != a
                change = {"before": b, "after": a} if differs else None
                agrees = (
                    b is not None
                    and a is not None
                    and stable_reward_market(b, a, change)
                )
            else:
                event = rate_event({"before": b, "after": a}) if b and a else None
                agrees = event is not None and event["direction"] == group
            mismatch += not agrees
            markets.append(
                dict(
                    condition_id=condition,
                    group=group,
                    family=record["event_family"],
                    stratum=record["stratum"],
                    category=record["category"],
                    terms=record.get("reward_terms"),
                    event=record.get("event"),
                    screen=screen.status(condition, poll_l, poll_t0),
                )
            )
        rows[pilot] = dict(
            row,
            status=status,
            usable=status == "completed" and not row["excluded"],
            poll_L=poll_l,
            poll_t0=poll_t0,
            bracket_minutes=round((epoch(poll_t0) - epoch(poll_l)) / 60),
            venue_change_share=venue_change_share(before, after),
            venue_wide=venue_wide(before, after),
            treated_candidates=(roster.get("event_counts") or {}).get(
                "treated_candidates"
            ),
            excluded_at_freeze=sum((roster.get("excluded_reasons") or {}).values()),
            role_mismatch=mismatch,
            markets=markets,
        )
    return rows


def screen_counts(row):
    counts = defaultdict(Counter)
    for market in row.get("markets", []):
        counts[market["group"]]["rostered"] += 1
        counts[market["group"]][market["screen"]] += 1
    return {group: dict(values) for group, values in counts.items()}


def totals(rows, keep):
    """Screen counts by group over captured targeted windows that ``keep`` accepts."""
    out = defaultdict(Counter)
    windows = 0
    for row in rows.values():
        if row["status"] not in ("completed", "stopped_early") or not keep(row):
            continue
        windows += 1
        for group, counts in screen_counts(row).items():
            out[group].update(counts)
    return dict(
        windows=windows, **{group: dict(counts) for group, counts in out.items()}
    )


def upper_bound(rows, direction, polls, pre=DAY, post=DAY):
    """Usable windows with a clean ``direction`` event and at least 8 clean comparators."""
    registered = (pre, post) == (DAY, DAY)
    windows, events = [], []
    for pilot, row in rows.items():
        if not row["usable"]:
            continue
        if registered:
            status = {m["condition_id"]: m["screen"] for m in row["markets"]}
        else:
            status = {
                m["condition_id"]: variant_screen(
                    polls, m["condition_id"], row["poll_L"], row["poll_t0"], pre, post
                )
                for m in row["markets"]
            }
        clean = [
            m
            for m in row["markets"]
            if m["group"] == direction and status[m["condition_id"]] == "clean"
        ]
        comparators = sum(
            m["group"] == "comparator" and status[m["condition_id"]] == "clean"
            for m in row["markets"]
        )
        if clean and comparators >= MIN_COMPARATORS:
            windows.append(
                dict(
                    pilot_id=pilot,
                    day=row["poll_t0"][:10],
                    events=len(clean),
                    families=len({m["family"] for m in clean}),
                    clean_comparators=comparators,
                )
            )
            events.extend(clean)
    return dict(
        windows=len(windows),
        events=len(events),
        families=len({m["family"] for m in events}),
        days=len({w["day"] for w in windows}),
        clean_events_any_window=sum(
            m["group"] == direction
            and (
                m["screen"]
                if registered
                else variant_screen(
                    polls, m["condition_id"], r["poll_L"], r["poll_t0"], pre, post
                )
            )
            == "clean"
            for r in rows.values()
            if r["usable"]
            for m in r["markets"]
        ),
        detail=windows,
    )


def slot_label(fetched_at, hours=POLL_HOURS_UNTIL_20261211):
    """The scheduled poll (HH:15) that ``fetched_at`` belongs to: the latest one at or before it."""
    moment = datetime.fromisoformat(fetched_at.replace("Z", "+00:00")).astimezone(
        timezone.utc
    )
    passed = [hour for hour in hours if (hour, 15) <= (moment.hour, moment.minute)]
    return f"{(passed[-1] if passed else hours[-1]):02d}:15"


def in_band(fetched_at, band=BAND_UNTIL_20261211):
    moment = datetime.fromisoformat(fetched_at.replace("Z", "+00:00")).astimezone(
        timezone.utc
    )
    return band[0] <= (moment.hour, moment.minute) < band[1]


def settings_stats(screen):
    """Every stored poll pair, and every large-rate move with its screen status."""
    polls = screen.polls
    order = list(polls)
    pairs, events = [], []
    for poll_l, poll_t0 in zip(order, order[1:]):
        before, after = polls[poll_l], polls[poll_t0]
        pair = dict(
            L=poll_l,
            t0=poll_t0,
            width_minutes=round((epoch(poll_t0) - epoch(poll_l)) / 60),
            in_band=in_band(poll_t0),
            regular=epoch(poll_l) >= epoch(REGULAR_FROM),
            final=screen.final(poll_t0),
            markets_before=len(before),
            markets_after=len(after),
            changed=0,
            material=0,
            rule_change=0,
            large_cut=0,
            large_increase=0,
            gross_cut=0.0,
            gross_increase=0.0,
            total_rate_before=sum(t["rate_per_day"] for t in before.values()),
            total_rate_after=sum(t["rate_per_day"] for t in after.values()),
            venue_change_share=venue_change_share(before, after),
            venue_wide=venue_wide(before, after),
        )
        for condition in sorted(before.keys() & after.keys()):
            b, a = before[condition], after[condition]
            if any(b.get(key) != a.get(key) for key in reward_watch.TERMS):
                pair["changed"] += 1
            delta = a["rate_per_day"] - b["rate_per_day"]
            pair["gross_cut" if delta < 0 else "gross_increase"] += abs(delta)
            if reward_watch.material(b, a):
                pair["material"] += 1
                pair["rule_change"] += any(
                    b.get(key) != a.get(key) for key in RULE_FIELDS
                )
            event = rate_event({"before": b, "after": a})
            if event is not None:
                pair["large_" + event["direction"]] += 1
                events.append(
                    dict(
                        condition_id=condition,
                        L=poll_l,
                        t0=poll_t0,
                        direction=event["direction"],
                        rate_before=event["rate_before"],
                        rate_after=event["rate_after"],
                        screen=screen.status(condition, poll_l, poll_t0),
                    )
                )
        pairs.append(pair)
    return pairs, events


def bracket_table(pairs, events, hours=POLL_HOURS_UNTIL_20261211):
    """Large and clean moves by scheduled bracket, over regular pairs with final status."""
    keep = {(p["L"], p["t0"]): p for p in pairs if p["regular"] and p["final"]}
    rows = defaultdict(Counter)
    for pair in keep.values():
        key = (slot_label(pair["L"], hours), slot_label(pair["t0"], hours))
        rows[key]["pairs"] += 1
        rows[key]["in_band"] = int(pair["in_band"])
    for event in events:
        if (event["L"], event["t0"]) not in keep:
            continue
        key = (slot_label(event["L"], hours), slot_label(event["t0"], hours))
        rows[key]["large_" + event["direction"]] += 1
        rows[key]["clean_" + event["direction"]] += event["screen"] == "clean"
    names = ("pairs", "large_cut", "clean_cut", "large_increase", "clean_increase")
    table = [
        dict(bracket=f"{low} -> {high}", band="in" if row["in_band"] else "out")
        | {name: row[name] for name in names}
        for (low, high), row in sorted(rows.items(), key=lambda item: item[0][1])
    ]
    band = {
        label: {
            name: sum(r[name] for r in table if r["band"] == label) for name in names
        }
        for label in ("in", "out")
    }
    return dict(pairs=len(keep), rows=table, by_band=band)


def batches(pairs, events, minimum=10):
    """Poll pairs with final status and at least ``minimum`` clean large cuts."""
    clean = Counter(
        (e["L"], e["t0"])
        for e in events
        if e["direction"] == "cut" and e["screen"] == "clean"
    )
    return [
        dict(
            L=p["L"],
            t0=p["t0"],
            width_minutes=p["width_minutes"],
            band="in" if p["in_band"] else "out",
            clean_cuts=clean[(p["L"], p["t0"])],
            large_cuts=p["large_cut"],
            gross_cut=round(p["gross_cut"]),
        )
        for p in pairs
        if p["final"] and clean[(p["L"], p["t0"])] >= minimum
    ]


def hourly_turnover(pairs):
    """In-band regular pairs of exactly 60 minutes: how much of the total rate moves."""
    hourly = [
        p for p in pairs if p["regular"] and p["in_band"] and p["width_minutes"] == 60
    ]
    if not hourly:
        return dict(pairs=0)
    gross = [p["gross_cut"] + p["gross_increase"] for p in hourly]
    net = [
        abs(p["gross_increase"] - p["gross_cut"]) / g
        for g, p in zip(gross, hourly)
        if g
    ]
    return dict(
        pairs=len(hourly),
        material_share_median=statistics.median(
            p["material"] / p["markets_before"] for p in hourly
        ),
        gross_cut_mean=statistics.mean(p["gross_cut"] for p in hourly),
        gross_increase_mean=statistics.mean(p["gross_increase"] for p in hourly),
        total_rate_before_mean=statistics.mean(p["total_rate_before"] for p in hourly),
        total_rate_after_mean=statistics.mean(p["total_rate_after"] for p in hourly),
        turnover_share_median=statistics.median(
            g / p["total_rate_before"] for g, p in zip(gross, hourly)
        ),
        net_over_gross_median=statistics.median(net) if net else None,
    )


def venue_change(pairs):
    """Change of the total displayed rate across each poll pair."""
    return [
        dict(
            L=p["L"],
            t0=p["t0"],
            total_before=round(p["total_rate_before"]),
            total_after=round(p["total_rate_after"]),
            net_change_share=p["venue_change_share"],
            venue_wide=p["venue_wide"],
            gross_turnover_share=share(
                p["gross_cut"] + p["gross_increase"], p["total_rate_before"]
            ),
        )
        for p in pairs
    ]


def movement_frequency(polls, conditions, since=REGULAR_FROM):
    """Share of a market's poll pairs since ``since`` with a material move or a list entry or exit."""
    order = [stamp for stamp in polls if epoch(stamp) >= epoch(since)]
    out = []
    for condition in conditions:
        seen = moved = 0
        for low, high in zip(order, order[1:]):
            b, a = polls[low].get(condition), polls[high].get(condition)
            if b is None and a is None:
                continue
            seen += 1
            moved += b is None or a is None or reward_watch.material(b, a)
        if seen:
            out.append(moved / seen)
    return out


def always_listed(polls, since=REGULAR_FROM):
    """Markets on the rewarded list at every poll since ``since``, and how often they move."""
    order = [stamp for stamp in polls if epoch(stamp) >= epoch(since)]
    listed = set(polls[order[0]])
    for stamp in order[1:]:
        listed &= polls[stamp].keys()
    shares = []
    for condition in listed:
        moves = sum(
            reward_watch.material(polls[low][condition], polls[high][condition])
            for low, high in zip(order, order[1:])
        )
        shares.append(moves / (len(order) - 1))
    return dict(
        markets=len(listed),
        poll_pairs=len(order) - 1,
        never_moved_share=share(sum(s == 0 for s in shares), len(shares)),
        moved_in_quarter_of_pairs_share=share(
            sum(s >= 0.25 for s in shares), len(shares)
        ),
    )


def rate_components(cache, events, sample_poll):
    """How the registered rate relates to the native, sponsored and total rate fields."""

    def number(value):
        return float(value or 0)

    def close(a, b):
        return abs(a - b) < 1e-6

    rows = raw_rows(cache, sample_poll)
    config_sum = {
        c: sum(number(x.get("rate_per_day")) for x in row.get("rewards_config") or [])
        for c, row in rows.items()
    }
    one_poll = dict(
        poll=sample_poll,
        markets=len(rows),
        config_sum_equals_native=sum(
            close(config_sum[c], number(r.get("native_daily_rate")))
            for c, r in rows.items()
        ),
        native_plus_sponsored_equals_total=sum(
            close(
                number(r.get("native_daily_rate"))
                + number(r.get("sponsored_daily_rate")),
                number(r.get("total_daily_rate")),
            )
            for r in rows.values()
        ),
        sponsored_markets=sum(
            number(r.get("sponsored_daily_rate")) > 0 for r in rows.values()
        ),
        sponsored_total=sum(
            number(r.get("sponsored_daily_rate")) for r in rows.values()
        ),
        total_rate=sum(number(r.get("total_daily_rate")) for r in rows.values()),
        configs=sum(len(r.get("rewards_config") or []) for r in rows.values()),
        distinct_config_ids=len(
            {
                str(x.get("id"))
                for r in rows.values()
                for x in r.get("rewards_config") or []
            }
        ),
    )
    cached, identity = {}, Counter()
    for event in events:
        for stamp in (event["L"], event["t0"]):
            if stamp not in cached:
                cached[stamp] = raw_rows(cache, stamp)
        before = cached[event["L"]][event["condition_id"]].get("rewards_config") or []
        after = cached[event["t0"]][event["condition_id"]].get("rewards_config") or []
        if len(before) != len(after):
            identity["config_dropped_or_added"] += 1
        elif [x.get("start_date") for x in before] != [
            x.get("start_date") for x in after
        ]:
            identity["start_date_changed"] += 1
        else:
            identity["same_start_date"] += 1
    return dict(one_poll=one_poll, large_moves=len(events), allocation=dict(identity))


def future_dated_configs(cache, polls):
    """Reward configs whose start date lies after the UTC date of the poll that shows them."""
    total = future = 0
    for stamp in polls:
        for row in raw_row_list(cache, stamp):
            for config in row.get("rewards_config") or []:
                total += 1
                future += str(config.get("start_date"))[:10] > stamp[:10]
    return dict(configs=total, future_dated=future)


def duplicate_rows(cache, polls):
    """Condition ids listed more than once in a reward table. The loader keeps the last row."""
    per_table, differing = [], 0
    for stamp in polls:
        seen = defaultdict(list)
        for row in raw_row_list(cache, stamp):
            seen[row["condition_id"]].append(json.dumps(row, sort_keys=True))
        repeated = [versions for versions in seen.values() if len(versions) > 1]
        per_table.append(len(repeated))
        differing += sum(len(set(versions)) > 1 for versions in repeated)
    return dict(per_table=spread_stats(per_table), ids_with_differing_rows=differing)


def recurrence(rows, keep):
    """How often the same markets fill roster slots across the kept windows."""
    comparator, treated = Counter(), Counter()
    sets, strata = [], Counter()
    for row in rows.values():
        if not keep(row):
            continue
        ids = set()
        for market in row["markets"]:
            role = "comparator" if market["group"] == "comparator" else "treated"
            (comparator if role == "comparator" else treated)[
                market["condition_id"]
            ] += 1
            strata[f"{role}:{market['stratum']}"] += 1
            if role == "comparator":
                ids.add(market["condition_id"])
        sets.append((row["poll_t0"][:10], ids))
    overlaps = dict(same_day=[], other_day=[])
    for i, (day_i, ids_i) in enumerate(sets):
        for day_j, ids_j in sets[:i]:
            overlaps["same_day" if day_i == day_j else "other_day"].append(
                len(ids_i & ids_j)
            )
    slots = sum(comparator.values())
    return dict(
        windows=len(sets),
        comparator_slots=slots,
        comparator_markets=len(comparator),
        comparator_appearances=spread_stats(comparator.values()),
        comparator_mean_appearances=share(slots, len(comparator)),
        comparators_used_once=sum(n == 1 for n in comparator.values()),
        top40_slot_share=share(sum(n for _, n in comparator.most_common(40)), slots),
        treated_slots=sum(treated.values()),
        treated_markets=len(treated),
        treated_in_several_windows=sum(n > 1 for n in treated.values()),
        treated_max_windows=max(treated.values(), default=0),
        both_roles=len(comparator.keys() & treated.keys()),
        shared_comparators_median={
            key: statistics.median(values) if values else None
            for key, values in overlaps.items()
        },
        strata=dict(strata),
    )


def category_match(rows):
    """Comparators that share fee stratum and category label with a treated market of their window."""
    slots = matched = no_match_windows = windows = 0
    for row in rows.values():
        if row["status"] not in ("completed", "stopped_early"):
            continue
        windows += 1
        treated = {
            (m["stratum"], m["category"] or "UNKNOWN")
            for m in row["markets"]
            if m["group"] != "comparator"
        }
        hits = [
            (m["stratum"], m["category"] or "UNKNOWN") in treated
            for m in row["markets"]
            if m["group"] == "comparator"
        ]
        slots += len(hits)
        matched += sum(hits)
        no_match_windows += not any(hits)
    return dict(
        windows=windows,
        comparator_slots=slots,
        matched=matched,
        windows_without=no_match_windows,
    )


def nearest_archives(gamma, poll_l, poll_t0):
    """The last Gamma archive finished before ``poll_l`` and the first begun after ``poll_t0``."""
    low, high = epoch(poll_l), epoch(poll_t0)
    before = [
        g
        for g in gamma.values()
        if g["received_last"] and epoch(g["received_last"]) <= low
    ]
    after = [
        g
        for g in gamma.values()
        if g["received_first"] and epoch(g["received_first"]) >= high
    ]
    previous = max(before, key=lambda g: epoch(g["received_last"]), default=None)
    following = min(after, key=lambda g: epoch(g["received_first"]), default=None)
    return previous, following


def gamma_sizing(pairs, events, gamma, screen):
    """Metadata eligibility of clean large moves, read from the nearest Gamma archives.

    A bracket that was not captured has no archive of its own. Eligibility is
    read from the last archive before ``L`` (no post-change information) and,
    as a check, from the first archive after ``t0``. For a bracket with an
    eligible clean cut the pool of eligible, stable, clean markets is counted
    too: the roster would draw its comparators from that pool.
    """

    def eligible(archive, condition):
        return archive is not None and archive["codes"].get(condition) in ELIGIBLE_CODES

    by_pair = defaultdict(list)
    for event in events:
        if event["screen"] == "clean":
            by_pair[(event["L"], event["t0"])].append(event)
    rows = []
    for pair in pairs:
        clean = by_pair.get((pair["L"], pair["t0"]), [])
        if not pair["final"] or not clean:
            continue
        previous, following = nearest_archives(gamma, pair["L"], pair["t0"])
        row = dict(
            L=pair["L"],
            t0=pair["t0"],
            band="in" if pair["in_band"] else "out",
            regular=pair["regular"],
            venue_wide=pair["venue_wide"],
            hours_since_previous_archive=(
                round((epoch(pair["L"]) - epoch(previous["received_last"])) / 3600, 1)
                if previous
                else None
            ),
            hours_to_next_archive=(
                round(
                    (epoch(following["received_first"]) - epoch(pair["t0"])) / 3600, 1
                )
                if following
                else None
            ),
        )
        for direction in ("cut", "increase"):
            ids = [e["condition_id"] for e in clean if e["direction"] == direction]
            row[f"clean_{direction}"] = len(ids)
            row[f"eligible_{direction}_previous"] = (
                sum(eligible(previous, c) for c in ids) if previous else None
            )
            row[f"eligible_{direction}_next"] = (
                sum(eligible(following, c) for c in ids) if following else None
            )
            row[f"eligible_{direction}_both"] = (
                sum(eligible(previous, c) and eligible(following, c) for c in ids)
                if previous and following
                else None
            )
        if row["eligible_cut_previous"]:
            before, after = screen.polls[pair["L"]], screen.polls[pair["t0"]]
            row["eligible_stable_clean_markets"] = sum(
                eligible(previous, c)
                and stable_reward_market(
                    before[c],
                    after[c],
                    None
                    if before[c] == after[c]
                    else {"before": before[c], "after": after[c]},
                )
                and screen.status(c, pair["L"], pair["t0"]) == "clean"
                for c in before.keys() & after.keys()
            )
        rows.append(row)
    return rows


def gamma_totals(sizing, skip=()):
    """Clean large moves and their eligibility, summed by period and band.

    ``skip`` holds (L, t0) brackets to leave out, such as those of excluded windows.
    """
    sums, days = defaultdict(Counter), defaultdict(set)
    for row in sizing:
        if (row["L"], row["t0"]) in skip:
            continue
        key = f"{'regular' if row['regular'] else 'before_regular'}_{row['band']}_band"
        for name, value in row.items():
            if (
                name.startswith(("clean_", "eligible_cut_", "eligible_increase_"))
                and value
            ):
                sums[key][name] += value
        if row["eligible_cut_previous"]:
            sums[key]["brackets_with_eligible_clean_cut"] += 1
            days[key].add(row["t0"][:10])
            sums[key]["brackets_with_cut_and_8_comparators"] += (
                row["eligible_stable_clean_markets"] >= MIN_COMPARATORS
            )
    return {key: dict(values, days=len(days[key])) for key, values in sums.items()}


def gamma_acceptance(cache, rows, gamma):
    """Compare the Gamma reduction of each targeted shard with that shard's own roster.

    Treated candidates and freeze-time exclusion counts are recomputed from the
    eligibility codes and must equal what the roster recorded.
    """
    checked = agree = 0
    differences = []
    for pilot, row in rows.items():
        if row["status"] == "legacy" or pilot not in gamma:
            continue
        codes = gamma[pilot]["codes"]
        changed = change_log(cache, row["poll_t0"])["changed"]
        candidates = sum(
            codes.get(c["condition_id"]) in ELIGIBLE_CODES and rate_event(c) is not None
            for c in changed
        )
        excluded = sum(
            codes.get(c["condition_id"]) not in ELIGIBLE_CODES for c in changed
        )
        checked += 1
        same = (
            candidates == row["treated_candidates"]
            and excluded == row["excluded_at_freeze"]
        )
        agree += same
        if not same:
            differences.append(
                dict(
                    pilot_id=pilot,
                    candidates=(candidates, row["treated_candidates"]),
                    excluded=(excluded, row["excluded_at_freeze"]),
                )
            )
    return dict(shards_checked=checked, agree=agree, differences=differences)


def poisson_interval(count, exposure, alpha=0.05):
    """Exact two-sided interval for a Poisson rate from ``count`` events in ``exposure``."""

    def cdf(k, mean):
        return sum(math.exp(-mean) * mean**i / math.factorial(i) for i in range(k + 1))

    def solve(target, k):
        low, high = 0.0, 1000.0
        for _ in range(200):
            middle = (low + high) / 2
            low, high = (middle, high) if cdf(k, middle) > target else (low, middle)
        return (low + high) / 2

    lower = 0.0 if count == 0 else solve(1 - alpha / 2, count - 1)
    return lower / exposure, solve(alpha / 2, count) / exposure


def dispatch_account(rows, runs):
    """Counts of capture windows by status, and capture-step minutes from Actions metadata."""
    by_run, minutes = {}, []
    for run in runs.get("public", []) + runs.get("private", []):
        step = next((s for s in run["steps"] if s["name"] == "Capture window"), None)
        by_run[str(run["id"])] = (run, step)
    for pilot, row in rows.items():
        if row["status"] != "completed" or epoch(row["start_utc"]) < epoch(
            REGULAR_FROM
        ):
            continue
        run_id = pilot.split("-r")[-1].split("-")[0] if "-r" in pilot else None
        step = by_run.get(run_id, (None, None))[1]
        if step and step["conclusion"] == "success" and step["started_at"]:
            minutes.append(
                (epoch(step["completed_at"]) - epoch(step["started_at"])) / 60
            )
    targeted = [row for row in rows.values() if row["status"] != "legacy"]
    regular = [
        row for row in targeted if epoch(row["start_utc"]) >= epoch(REGULAR_FROM)
    ]
    per_day = Counter(
        row["start_utc"][:10] for row in regular if row["status"] == "completed"
    )
    return dict(
        shards=len(rows),
        legacy=sum(row["status"] == "legacy" for row in rows.values()),
        targeted=len(targeted),
        by_status=dict(Counter(row["status"] for row in targeted)),
        excluded=dict(Counter(row["excluded"] for row in targeted if row["excluded"])),
        usable=sum(row["usable"] for row in targeted),
        regular_dispatches=len(regular),
        regular_by_status=dict(Counter(row["status"] for row in regular)),
        regular_completed_per_day=dict(sorted(per_day.items())),
        regular_capture_step_minutes=spread_stats(minutes),
        runs=dict(
            public=len(runs.get("public", [])), private=len(runs.get("private", []))
        ),
    )


def pmdata_facts(polls, rosters):
    """Overlap of the PMData exploratory sample with rewarded markets and study rosters."""
    sample = {
        m["condition_id"] for m in json.loads(PMDATA_CONFIG.read_text())["markets"]
    }
    with PMDATA_BOOKS.open(encoding="utf-8") as handle:
        books = [row for row in csv.DictReader(handle) if row["outcome"] == "Yes"]
    defined = [row for row in books if row["c_buy_q_median"] not in ("", "nan")]
    rostered = {
        m["condition_id"] for r in rosters.values() for m in r["roster"]["selected"]
    }
    order = list(polls)
    return dict(
        sample_markets=len(sample),
        rewarded_at_first_poll=len(sample & polls[order[0]].keys()),
        rewarded_at_last_poll=len(sample & polls[order[-1]].keys()),
        in_any_roster=len(sample & rostered),
        yes_books_with_cost=len(defined),
        cost_equals_half_spread=sum(
            abs(float(row["c_buy_q_median"]) - float(row["spread_median"]) / 2) < 1e-9
            for row in defined
        ),
    )


def summarise(cache, as_of=None, exclusions=None):
    """Every aggregate of the accounting. Returns (summary, per-market detail)."""
    polls = load_polls(cache, as_of)
    screen = Screen(polls)
    last = list(polls)[-1]
    rosters = json.loads((cache / "rosters.json").read_text(encoding="utf-8"))
    rosters = {
        pilot: entry
        for pilot, entry in rosters.items()
        if epoch(entry["config"]["start_utc"]) <= epoch(last)
    }
    shards = json.loads((cache / "shards.json").read_text(encoding="utf-8"))
    runs = json.loads((cache / "capture_runs.json").read_text(encoding="utf-8"))
    rows = window_rows(rosters, shards, screen, exclusions or {})
    pairs, events = settings_stats(screen)

    def usable(row):
        return row["usable"]

    def regular(row):
        return row["usable"] and epoch(row["start_utc"]) >= epoch(REGULAR_FROM)

    regular_events = [e for e in events if epoch(e["L"]) >= epoch(REGULAR_FROM)]
    final_regular = {(p["L"], p["t0"]) for p in pairs if p["regular"] and p["final"]}
    final_events = [e for e in events if (e["L"], e["t0"]) in final_regular]

    treated_ids = {
        m["condition_id"]
        for row in rows.values()
        if regular(row)
        for m in row["markets"]
        if m["group"] != "comparator"
    }
    clean_comparators = {
        m["condition_id"]
        for row in rows.values()
        if regular(row)
        for m in row["markets"]
        if m["group"] == "comparator" and m["screen"] == "clean"
    }
    lengths = [
        ("24 h", DAY, "24 h", DAY),
        ("24 h", DAY, "capture hour", 62 * 60),
        ("12 h", DAY // 2, "24 h", DAY),
        ("12 h", DAY // 2, "capture hour", 62 * 60),
        ("6 h", DAY // 4, "capture hour", 62 * 60),
        ("previous poll pair", 1, "capture hour", 62 * 60),
        ("none", 0, "capture hour", 62 * 60),
    ]
    regular_rows = {pilot: row for pilot, row in rows.items() if regular(row)}
    what_if = [
        dict(
            pre=pre_label,
            post=post_label,
            usable={
                key: upper_bound(rows, "cut", polls, pre, post)[key]
                for key in ("events", "windows")
            }
            | dict(
                increases=upper_bound(rows, "increase", polls, pre, post)[
                    "clean_events_any_window"
                ]
            ),
            regular={
                key: upper_bound(regular_rows, "cut", polls, pre, post)[key]
                for key in ("events", "windows")
            }
            | dict(
                increases=upper_bound(regular_rows, "increase", polls, pre, post)[
                    "clean_events_any_window"
                ]
            ),
        )
        for pre_label, pre, post_label, post in lengths
    ]

    summary = dict(
        as_of=last,
        polls=dict(count=len(polls), first=list(polls)[0], last=last, pairs=len(pairs)),
        role_mismatches=sum(row.get("role_mismatch", 0) for row in rows.values()),
        rostered_markets=sum(len(row.get("markets", [])) for row in rows.values()),
        dispatch=dispatch_account(rows, runs),
        totals=dict(
            captured=totals(rows, lambda row: True),
            usable=totals(rows, usable),
            usable_regular=totals(rows, regular),
        ),
        upper_bound=dict(
            cut=upper_bound(rows, "cut", polls),
            increase=upper_bound(rows, "increase", polls),
        ),
        what_if=what_if,
        large_moves=dict(
            all=len(events),
            regular=len(regular_events),
            final_regular=len(final_events),
            final_regular_clean=sum(e["screen"] == "clean" for e in final_events),
            pending_regular=sum(
                e["screen"] == "screen_incomplete_post"
                for e in regular_events
                if (e["L"], e["t0"]) not in final_regular
            ),
        ),
        brackets=bracket_table(pairs, events),
        batches=batches(pairs, events),
        hourly_turnover=hourly_turnover(pairs),
        venue_change=venue_change(pairs),
        always_listed=always_listed(polls),
        movement=dict(
            treated=spread_stats(movement_frequency(polls, treated_ids)),
            clean_comparators=spread_stats(
                movement_frequency(polls, clean_comparators)
            ),
        ),
        rate_components=rate_components(cache, regular_events, "2026-12-08T09:15:15Z")
        if "2026-12-08T09:15:15Z" in polls
        else None,
        future_dated_configs=future_dated_configs(cache, polls),
        duplicate_rows=duplicate_rows(cache, polls),
        eligible_share_at_freeze=spread_stats(
            [
                1 - row["excluded_at_freeze"] / pair["changed"]
                for row in rows.values()
                if row["status"] != "legacy"
                and epoch(row["start_utc"]) >= epoch(REGULAR_FROM)
                for pair in pairs
                if (pair["L"], pair["t0"]) == (row["poll_L"], row["poll_t0"])
            ]
        ),
        treated_candidates=spread_stats(
            [
                row["treated_candidates"]
                for row in rows.values()
                if row["status"] != "legacy"
                and epoch(row["start_utc"]) >= epoch(REGULAR_FROM)
            ]
        ),
        recurrence=recurrence(rows, regular),
        category_match=category_match(rows),
        pmdata=pmdata_facts(polls, rosters),
        gamma_key_names=sorted(
            {
                name
                for entry in rosters.values()
                for name in entry["roster"]["gamma_key_names"]
            }
        ),
    )
    gamma_path = cache / "gamma_eligibility.json"
    if gamma_path.exists():
        gamma = json.loads(gamma_path.read_text(encoding="utf-8"))
        sizing = gamma_sizing(pairs, events, gamma, screen)
        excluded_brackets = {
            (row["poll_L"], row["poll_t0"])
            for row in rows.values()
            if row["excluded"] and row["status"] != "legacy"
        } | {(pair["L"], pair["t0"]) for pair in pairs if pair["venue_wide"]}
        summary["gamma"] = dict(
            archives=len(gamma),
            acceptance=gamma_acceptance(cache, rows, gamma),
            sizing=sizing,
            totals=gamma_totals(sizing),
            totals_after_exclusions=gamma_totals(sizing, excluded_brackets),
        )
    detail = dict(windows=rows, pairs=pairs, events=events)
    return summary, detail


def window_table(rows):
    lines = [
        "| Window | Bracket L -> t0 | Width (min) | Status | Cuts rostered / clean"
        " | Increases rostered / clean | Comparators rostered / clean | Excluded |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for pilot, row in rows.items():
        short = pilot[4:17]
        if row["status"] == "legacy":
            lines.append(
                f"| {short} | - | - | legacy | - | - | - | {row['excluded'] or ''} |"
            )
            continue
        counts = screen_counts(row)
        cells = [
            f"{counts.get(group, {}).get('rostered', 0)} / {counts.get(group, {}).get('clean', 0)}"
            for group in ("cut", "increase", "comparator")
        ]
        bracket = f"{row['poll_L'][5:16].replace('T', ' ')} -> {row['poll_t0'][11:16]}"
        lines.append(
            f"| {short} | {bracket} | {row['bracket_minutes']} | {row['status']} | "
            + " | ".join(cells)
            + f" | {row['excluded'] or ''} |"
        )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--as-of", help="ignore polls fetched after this UTC instant")
    parser.add_argument("--exclusions", default=str(EXCLUSIONS), help="path, or 'none'")
    args = parser.parse_args(argv)
    exclusions = {} if args.exclusions == "none" else load_exclusions(args.exclusions)
    summary, detail = summarise(args.cache, args.as_of, exclusions)
    args.out.mkdir(parents=True, exist_ok=True)
    outputs = (
        (
            args.out / "accounting_summary.json",
            json.dumps(summary, indent=1, sort_keys=True),
        ),
        (args.out / "window_table.md", window_table(detail["windows"])),
        (args.cache / "accounting_detail.json", json.dumps(detail)),
    )
    for path, text in outputs:
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text + "\n")
    print(
        json.dumps(
            {k: summary[k] for k in ("as_of", "dispatch", "upper_bound")}, indent=1
        )
    )
    return summary


if __name__ == "__main__":
    main()
