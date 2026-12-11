# Stacked reward-change study: collection accounting, blind eligibility count and power — 2026-12-11

**Mode:** outcome-blind collection audit, written on 11 December 2026 UTC. **No reward-change event outcome data were opened.** No book, quote, spread, depth, cost, trade, fill, markout or recovery value was read, loaded or summarised. No registered parameter and no registered text changed. Gate 0 and Gate 2 remain **OPEN**. This record authorises no outcome read.

**Authority for private access.** The triage of 11 December 2026 proposed a count "from roster manifests and reward-settings logs in the private data repository only". The owner approved it in chat the same day ("approve now, private metadata only, run it first"). No decision record holds that approval yet. This audit read private **metadata** only. Section 1 lists it.

**Scope.** A dispatch-level account, the approved eligibility count, and power in real units as a proposal. Statements that are not plain counts carry an epistemic label.

**Instruction files inspected:** `AGENTS.md` and `CLAUDE.md` in full; the [27 November card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md) with its 11 December clarifications; the decisions of [29 November](../decisions/2026-11-29-capture-global-change-stop.md), [2 December](../decisions/2026-12-02-stacked-target-40-windows.md) and [11 December](../decisions/2026-12-11-stacked-pre-unblinding-decisions.md); the [power audit](2026-11-29-stacked-power-simulation.md); `docs/ACTIONS.md`; `pmliq/reward_watch.py`, `pmliq/event_roster.py`, `pmliq/event_capture.py`, `pmliq/watch_schedule.py`; the screen functions of `pmliq/stacked_event_study.py`; `scripts/stacked_power_sim.py`; `.github/workflows/capture.yml` and `reward-watch.yml`.

**Independence.** One agent wrote this audit and checked it in a second pass. It wrote none of the watcher, roster or estimator code. Independence is limited (AGENTS.md §1).

## Summary

1. **Dispatch pace (VERIFIED).** Regular polling began on 6 December. From then to 11 December `capture.yml` was dispatched at all four in-band polls every day: 24 dispatches, 17 completed captures, 7 skipped at roster freeze.
2. **Eligibility (VERIFIED on settings and rosters).** Under the registered ±24 h settings screen almost no rostered treated market qualifies. At the 11 December 14:15 UTC poll the upper bound is **2 contributing cut windows and 21 eligible cut events**. Twenty of the 21 sit in one window (30 November) and belong to one product line. No increase qualifies. The registered minimums are 24 windows, 60 events and 12 families.
3. **Regular schedule (VERIFIED).** On 6–11 December 1 of 25 rostered cuts and 0 of 19 rostered increases pass the screen.
4. **Consequence.** "About 40 windows in two weeks" holds for completed captures. It is **DISPROVEN** for contributing windows. The binding constraint is eligible treated events, not the cluster unit.
5. **Cause (VERIFIED on settings).** The registered rate is the venue's native daily rate. For active markets it moves in place at most polls. Rostered treated markets move materially in a median 37% of all poll intervals. Comparators that pass the screen move in 2%.
6. **Where clean cuts are (VERIFIED on settings, all rewarded markets, 6–10 December).** 201 of 209 clean large cuts fall in poll brackets outside the 08:00–12:30 UTC capture band. 192 fall in the two brackets that end at 19:15 and 01:15 UTC. No capture is dispatched there. This loss is running now.
7. **Blinding hazard (VERIFIED).** Roster manifests embed whole Gamma market objects. These carry `bestBid`, `bestAsk`, `spread` and liquidity fields read after the change. The values were not read here. Roster files are not outcome-free.
8. **Power (synthetic only).** With one treated market per window the detectable effect at 40 contributing windows is 0.46 SD. With four batch windows of 20 treated markets it is 0.58 to 0.90 SD, and the registered interval rejects a true null about 20% of the time.
9. **PMData variance (proposal).** The committed PMData outputs hold medians only, so they give no variance. The private PMData states could give a floor. It would likely be too low: 9 of the 24 sample markets were rewarded on 25 November, at $0 to $6 a day.

## 1. What was read, and how blinding was kept

All private reads happened on 11 December 2026 between 17:49 and 18:05 UTC. They used read-only GitHub API calls with the owner's stored git credential. The token was never printed or stored.

| Source | Read | Not read | Integrity check |
|---|---|---|---|
| Release `reward-change-captures-raw` | 32 shard manifests (file names, sizes, hashes). From each tar: the frozen roster JSON and the derived window config, by HTTP range requests on 512-byte tar headers. | Every other tar member: books, quotes, trades, fills, raw frames, run manifests, `STOP.json`, the Gamma archives. | Tar digests equal the manifests' `shard_sha256` (32 of 32). Roster and config bytes equal the manifest hashes (64 of 64). |
| Releases `reward-baselines-202611-raw` and `-202612-raw` | 77 reward tables (`rewards-*`), 76 change logs (`changes-*`), 77 poll manifests. | All 77 watcher book snapshots (`books-*`). | 153 files equal their poll manifest (size and SHA-256). |
| Actions metadata, both repositories | `capture.yml` runs and step conclusions: 5 private, 28 public. | Run logs. | Step times agree with the shard list. |
| Public repository issues | Count and row counts of issues labelled `reward-change`. | Nothing else. | None needed. |

- Range requests: 12,867. Bytes transferred from the tars: 48.9 MB of 2.03 GB (2.4%). No book or trade byte was requested from the server.
- Each roster was projected in memory to a field whitelist: bracket poll times, rule version, counts, exclusion reasons, and per market the condition id, role, family, stratum, category, the `event` block and the pre-change reward terms. The raw roster bytes were then discarded.
- Scratch files sit outside both repositories. They hold reward tables, change logs and the projected rosters. They hold no book snapshot, no tar and no Gamma archive.

**Hazard found.** `event_roster.binary_meta` stores the whole Gamma market object under `gamma` in every selected record, and `freeze` writes those records to the roster manifest (`pmliq/event_roster.py`; `docs/LOG_FORMAT.md`, "`gamma` raw market object"). The objects hold 108 distinct key names. Among them are `bestBid`, `bestAsk`, `spread`, `lastTradePrice`, `oneHourPriceChange`, `liquidity`, `liquidityNum`, `liquidityClob`, `competitive` and `volume24hr`. The roster is frozen after `t0`, so these are post-change values for treated and comparator markets. I recorded key names only and read no value. The panel contract also carries a `gamma: dict` field on `Market` (`pmliq/stacked_event_study.py`).

## 2. Dispatch-level account

Sources: shard manifests, rosters and step metadata. Times are UTC.

| Class | Count | Windows |
|---|---|---|
| Legacy generic roster, watcher-triggered | 2 | 26 and 27 November. Capture steps ran 117 and 116 minutes. |
| Legacy generic roster, manual, outside the band | 1 | 1 December 18:35. Capture step ran 27 minutes. |
| Failed before roster freeze | 1 | 1 December 22:27. No roster and no shard. |
| Targeted roster (`reward-change-targeted-v1`) | 29 | 28 November to 11 December. |
| — skipped at freeze | 7 | 6 December (2), 8 December, 9 December (2), 10 December, 11 December. |
| — stopped at 29 minutes | 2 | 28 and 29 November (`STOP.json` present). |
| — completed | 20 | 30 November; 4 December (2); 6–11 December (17). |
| — — excluded by owner decision of 11 December | 1 | 4 December 08:45, the receipt-validation window. |
| — — usable | 19 | |

- All 7 skips have zero treated candidates after the metadata screen. None is due to the 8-comparator rule.
- In the 17 completed windows of 6–11 December the capture step ran 58.2 to 59.1 minutes (median 58.9). The registered window starts at the dispatch minute, before the roster freeze. So about 1 to 2 minutes at the start of each 60-minute window have no states.
- Completed captures per day, 6–11 December: 2, 4, 3, 2, 3, 3.
- Reward polls stored: 77, from 25 November 23:00:48 to 11 December 14:15:17. From 25 November to 5 December there are 1 to 5 polls a day at irregular times. From 6 December the eight-poll schedule holds, with one late poll (7 December 20:21 in place of 19:15).
- Bracket width therefore varies. It is 60 minutes for three windows a day and 180 minutes for the first window of each day. For the five targeted windows before 6 December it is 612 to 1,082 minutes, with one of 72 minutes.

## 3. Blind eligibility count

### Method

- **Rule (card, "Event definition").** A treated or comparator market must have "no material reward change (rate move of at least $5/day or any max-spread/min-size move) in the 24 hours before `L` or the 24 hours after `t0`, once those polls exist".
- **Code used, unchanged.** `stacked_event_study.contamination_screen`, `event_roster.rate_event`, `event_roster.stable_reward_market`, `event_roster.load_reward_rows`, `reward_watch.material` and `reward_watch.diff`.
- **Poll history.** All 77 stored reward tables. Each change log names its predecessor poll, and all 76 predecessors are stored polls. `L` and `t0` of every targeted roster are stored polls.
- **Checks.** My reading of the tables reproduces the watcher's own change logs in 76 of 76 pairs (changed, material and large-rate counts). Roles re-derived from the tables agree with the rosters for 993 of 993 rostered markets.
- **Not applied.** Lifecycle, news and interference screens (none exists), baseline completeness, the 75% book-support rule and cost support. Metadata eligibility and the comparator family rule were applied at freeze and are taken as given. **Every count below is therefore an upper bound.**
- **Limit.** The panel builder does not exist. Feeding every stored poll to the screen is my construction. The builder must fix that choice.
- **Margin of seconds.** Poll times vary by seconds. The poll pair that ends about 24 hours before `L` is counted or not on that margin. The screen therefore reaches back 24 to 28 hours in regular windows.

### Result by window

"Clean" means the registered screen returns `clean`. Short ids drop the `rwc-` prefix and the run suffix.

| Window | Bracket `L` → `t0` | Width (min) | Status | Cuts rostered / clean | Increases rostered / clean | Comparators rostered / clean | Note |
|---|---|---|---|---|---|---|---|
| 20261126T0936 | - | - | legacy | - | - | - | generic roster, 60 markets |
| 20261127T0943 | - | - | legacy | - | - | - | generic roster, 60 markets |
| 20261128T0857 | 11-27 22:44 → 08:55 | 612 | stopped at 29 min | 4 / 0 | 6 / 0 | 40 / 17 | |
| 20261129T0851 | 11-28 21:46 → 08:50 | 664 | stopped at 29 min | 7 / 0 | 9 / 0 | 40 / 16 | |
| 20261130T0955 | 11-29 21:47 → 09:54 | 727 | completed | 20 / 20 | 0 / 0 | 40 / 22 | |
| 20261201T1835 | - | - | legacy | - | - | - | generic roster, manual |
| 20261204T0845 | 12-03 14:42 → 08:44 | 1082 | completed | 7 / 1 | 6 / 0 | 40 / 21 | excluded by owner decision |
| 20261204T0957 | 12-04 08:44 → 09:56 | 72 | completed | 9 / 0 | 1 / 0 | 40 / 10 | |
| 20261206T0816 | 12-06 05:15 → 08:15 | 180 | completed | 1 / 0 | 0 / 0 | 40 / 22 | |
| 20261206T0916 | 12-06 08:15 → 09:15 | 60 | skipped at freeze | 0 | 0 | 0 | no eligible primary rate event |
| 20261206T1016 | 12-06 09:15 → 10:15 | 60 | completed | 1 / 0 | 0 / 0 | 40 / 21 | |
| 20261206T1116 | 12-06 10:15 → 11:15 | 60 | skipped at freeze | 0 | 0 | 0 | no eligible primary rate event |
| 20261207T0816 | 12-07 05:15 → 08:15 | 180 | completed | 1 / 0 | 2 / 0 | 40 / 32 | |
| 20261207T0916 | 12-07 08:15 → 09:15 | 60 | completed | 1 / 0 | 2 / 0 | 40 / 15 | |
| 20261207T1016 | 12-07 09:15 → 10:15 | 60 | completed | 3 / 0 | 0 / 0 | 40 / 34 | |
| 20261207T1115 | 12-07 10:15 → 11:15 | 60 | completed | 3 / 0 | 2 / 0 | 40 / 13 | |
| 20261208T0816 | 12-08 05:15 → 08:15 | 180 | completed | 1 / 1 | 2 / 0 | 40 / 16 | |
| 20261208T0915 | 12-08 08:15 → 09:15 | 60 | completed | 0 / 0 | 1 / 0 | 40 / 28 | |
| 20261208T1016 | 12-08 09:15 → 10:15 | 60 | skipped at freeze | 0 | 0 | 0 | no eligible primary rate event |
| 20261208T1116 | 12-08 10:15 → 11:15 | 60 | completed | 1 / 0 | 0 / 0 | 40 / 32 | |
| 20261209T0816 | 12-09 05:15 → 08:15 | 180 | skipped at freeze | 0 | 0 | 0 | no eligible primary rate event |
| 20261209T0916 | 12-09 08:15 → 09:15 | 60 | completed | 3 / 0 | 1 / 0 | 40 / 19 | |
| 20261209T1016 | 12-09 09:15 → 10:15 | 60 | completed | 1 / 0 | 1 / 0 | 40 / 9 | |
| 20261209T1116 | 12-09 10:15 → 11:15 | 60 | skipped at freeze | 0 | 0 | 0 | no eligible primary rate event |
| 20261210T0816 | 12-10 05:15 → 08:15 | 180 | completed | 2 / 0 | 1 / 0 | 40 / 17 | |
| 20261210T0916 | 12-10 08:15 → 09:15 | 60 | skipped at freeze | 0 | 0 | 0 | no eligible primary rate event |
| 20261210T1016 | 12-10 09:15 → 10:15 | 60 | completed | 1 / 0 | 1 / 0 | 40 / 7 | fewer than 8 clean comparators |
| 20261210T1116 | 12-10 10:15 → 11:15 | 60 | completed | 2 / 0 | 3 / 0 | 40 / 8 | |
| 20261211T0816 | 12-11 05:15 → 08:15 | 180 | completed | 1 / 0 | 1 / 0 | 40 / 0 | 20 comparators await the post-24 h polls |
| 20261211T0916 | 12-11 08:15 → 09:15 | 60 | completed | 0 / 0 | 1 / 0 | 40 / 0 | 22 comparators await the post-24 h polls |
| 20261211T1016 | 12-11 09:15 → 10:15 | 60 | completed | 3 / 0 | 1 / 0 | 40 / 0 | 26 comparators await the post-24 h polls |
| 20261211T1116 | 12-11 10:15 → 11:15 | 60 | skipped at freeze | 0 | 0 | 0 | no eligible primary rate event |

### Totals

| Set of windows | Cuts rostered | Cuts clean | Cuts failing before `L` | Cuts failing after `t0` | Increases rostered | Increases clean | Comparators rostered | Comparators clean |
|---|---|---|---|---|---|---|---|---|
| All 22 captured targeted windows | 72 | 22 | 48 | 2 | 41 | 0 | 880 | 359 |
| 19 usable windows | 54 | 21 | 32 | 1 | 20 | 0 | 760 | 305 |
| 17 usable windows of 6–11 December | 25 | 1 | 23 | 1 | 19 | 0 | 680 | 273 |

- **Contributing cut windows, upper bound: 2.** They are 30 November (20 clean cuts, 22 clean comparators) and 8 December 08:16 (1 clean cut, 16 clean comparators).
- **Eligible cut events, upper bound: 21**, in 9 Gamma event families. The registered minimums are 24 windows, 60 events and 12 families.
- **Increases: none.** All 20 rostered increases in usable windows fail the screen.
- The three completed windows of 11 December cannot contribute. All their rostered treated markets already fail the screen before `L`, and that status is final.
- In the 14 usable windows of 6–10 December, clean comparators per window range from 7 to 34 (median 18). One window falls below 8.
- Check on the main result: of the 41 rostered treated markets of 6–11 December that fail before `L`, 38 fail on a rate or rule move while on the rewarded list (median 3 material moves in the 24 hours before `L`). Three fail only because they were absent from the list at a poll. Stored tables hold 8,232 to 9,359 rows, so no partial fetch explains the result.

### The one large window

The 30 November window holds 20 of the 21 eligible cut events (VERIFIED on settings and roster metadata).

- Its 20 treated markets lie in 8 Gamma families. All 20 share ten event tags, among them "GPU Prices", "NVIDIA", "Compute" and "Recurring". They are one product line of recurring GPU-price markets. All are in the fee stratum.
- Their native rate fell from $640 or $960 a day to $285 (17 markets) or $15 (3 markets). The rates were flat at every stored poll from 28 November 08:55 to `L`, and from `t0` to 1 December 18:39.
- 254 of the 257 large cuts at that poll came with a new allocation start date, 30 November in 253 of them. For the 20 rostered markets the old start date was 26 November. This is a batch replacement of allocations.
- Its bracket is 727 minutes wide. The baseline snapshot is from 29 November 21:47. The capture ran from 09:55 to 10:55 on 30 November.
- Its 22 clean comparators carry other themes: technology companies (9), Iran and geopolitics (8), rate decisions (4) and one other. None is a GPU-price market. Four carry the tag NVIDIA, which all 20 treated markets also carry.
- Among stored polls with full screen coverage, that poll is the only in-band poll with more than 3 clean large cuts over all rewarded markets.

### Legacy windows

- **26 November.** `L` is the first stored poll, so no reward history exists before it. All 44 rostered markets that are on the rewarded list return `screen_incomplete_pre`.
- **27 November.** 30 rostered markets return `screen_incomplete_pre` and 12 return `contaminated_pre`. The roster holds no cut-direction rate event.
- **1 December 18:35.** A manual run with a generic roster, outside the band, with a 27-minute capture. `docs/ACTIONS.md` says such a run "is not eligible for the registered stacked sample".
- Conclusion (VERIFIED on settings): under the screen as implemented, no legacy window can contribute a market. The registered legacy-roster sensitivity has nothing to act on.

### What-if counts for the screen length

*Information for the owner. No rule is changed here. A change needs a pre-outcome decision record.* The variant function reproduces the registered function for 993 of 993 rostered markets at 24 h and 24 h. "Capture hour" means the poll pairs that overlap the 62 minutes after `t0`. A window counts when it holds at least one clean cut and at least 8 clean comparators.

| Pre-window | Post-window | 19 usable windows: cut events / windows / clean increases | 17 windows of 6–11 December: cut events / windows / clean increases |
|---|---|---|---|
| 24 h (registered) | 24 h (registered) | 21 / 2 / 0 | 1 / 1 / 0 |
| 24 h | capture hour | 22 / 3 / 0 | 2 / 2 / 0 |
| 12 h | capture hour | 24 / 5 / 0 | 4 / 4 / 0 |
| 6 h | capture hour | 24 / 5 / 1 | 4 / 4 / 1 |
| previous poll pair only | capture hour | 25 / 6 / 2 | 5 / 5 / 2 |
| none | capture hour | 33 / 9 / 6 | 7 / 7 / 6 |

Reading: even with no pre-window, only 7 of the 25 rostered cuts of 6–11 December keep their new rate through the capture hour. The other 18 change materially again within the poll pairs that overlap the capture. For increases the figure is 6 of 19.

## 4. Why so few treated markets pass

All figures use settings only, over all rewarded markets, with the registered definitions.

**4.1 The registered rate is the native rate.** In the reward table of 8 December 09:15 (8,955 markets) the sum of `rewards_config.rate_per_day` equals `native_daily_rate` in every row, and native plus sponsored equals `total_daily_rate` in every row. Fourteen markets carry a sponsored rate, $119 a day in total against $98,740. The fields `native_daily_rate`, `sponsored_daily_rate` and `sponsors_count` appear nowhere in the code, the ledger or the manuscript.

**4.2 The rate moves in place.** The `id` field of `rewards_config` has one distinct value across 8,954 configs, so it does not identify an allocation. Of the 4,497 large-rate moves in the 46 poll pairs from 6 December, 3,342 (74%) kept the same allocation start date, 1,152 (26%) came with a new start date and 3 dropped the config. The manuscript defines the exposure as "a replacement of a market's reward allocation accompanied by a new displayed daily rate" (`definitions.tex`, "Reward-change exposure"). That fits the batch of 30 November. It does not fit three quarters of the moves since 6 December. What sets the native rate between replacements is UNKNOWN in the project record.

**4.3 Terms move all the time.** In the 18 in-band poll pairs of exactly 60 minutes since 6 December:

- a median 3.5% of all rewarded markets moved materially within the hour;
- gross cuts averaged $3,687 a day and gross increases $2,976 a day, against a total displayed rate of about $97,500 a day;
- turnover was a median 6.8% of the total per hour, and the net change was a median 11% of gross turnover.

So cuts and increases of similar size occur in the same hour. SUPPORTED: this is what a reallocation of a slowly moving total looks like. The allocation rule itself is UNKNOWN.

**4.4 The moves concentrate in few markets.** 5,657 markets were on the rewarded list at every poll from 6 December. 69.2% of them had no material move at all. 3.4% moved in at least a quarter of all poll pairs. The 36 distinct markets rostered as treated on 6–11 December moved materially in a median 37% of their poll pairs (quartiles 22% and 56%). The 151 comparators that pass the screen moved in a median 2%. One rostered cut market showed these displayed rates at consecutive polls: 297, 319, 336, 349, 311, 240, 188, 237, 250, **141**, 164, 182, 209, 302, 427, 395, 439, 257. The registered event is the step from 250 to 141.

**4.5 Few changing markets are eligible.** At the 24 dispatches of 6–11 December a median 4.0% (range 2.1% to 5.7%) of markets with changed terms passed the metadata screen: active binary market, known fee flag, 24-hour volume of at least 5,000. Treated candidates per bracket ranged from 0 to 5. The cap of 20 treated markets bound once, on 30 November (104 candidates).

**4.6 Clean cuts come in batches, outside the capture band.** The table covers the 38 poll pairs from 6 December 01:15 to 10 December 14:15. All their events have a final screen status.

| Bracket (UTC) | Band | Pairs | Large cuts | Clean cuts | Large increases | Clean increases |
|---|---|---|---|---|---|---|
| 01:15 → 05:15 | out | 5 | 304 | 7 | 291 | 1 |
| 05:15 → 08:15 | in | 5 | 203 | 2 | 250 | 0 |
| 08:15 → 09:15 | in | 5 | 178 | 4 | 145 | 0 |
| 09:15 → 10:15 | in | 5 | 152 | 1 | 117 | 1 |
| 10:15 → 11:15 | in | 5 | 167 | 1 | 143 | 0 |
| 11:15 → 14:15 | out | 5 | 304 | 2 | 262 | 10 |
| 14:15 → 19:15 | out | 4 | 309 | 87 | 280 | 2 |
| 19:15 → 01:15 | out | 4 | 331 | 105 | 313 | 7 |

- Totals: 3,749 large-rate moves, 230 clean (6.1%). In band: 9 clean of 1,355 (0.7%). Out of band: 221 clean of 2,394 (9.2%).
- Clean large cuts: 209. Out of band: 201 (96%). In the two brackets ending 19:15 and 01:15 UTC: 192 (92%).
- Poll pairs with at least 10 clean large cuts in the whole stored history:

| Bracket | Width (min) | Band | Clean cuts / large cuts | Gross cut ($/day) |
|---|---|---|---|---|
| 27 Nov 18:13 → 22:44 | 271 | out | 14 / 86 | 9,368 |
| 29 Nov 21:47 → 30 Nov 09:54 | 727 | in | 175 / 257 | 41,758 |
| 1 Dec 04:44 → 18:35 | 831 | out | 10 / 98 | 13,151 |
| 2 Dec 20:48 → 3 Dec 14:42 | 1,074 | out | 15 / 178 | 21,415 |
| 4 Dec 17:28 → 5 Dec 00:07 | 399 | out | 36 / 103 | 11,737 |
| 6 Dec 19:15 → 7 Dec 01:15 | 360 | out | 95 / 151 | 14,110 |
| 7 Dec 14:15 → 20:21 | 366 | out | 26 / 82 | 10,686 |
| 9 Dec 14:15 → 19:15 | 300 | out | 56 / 131 | 14,418 |
| 9 Dec 19:15 → 10 Dec 01:15 | 360 | out | 10 / 67 | 10,298 |

- These counts cover all rewarded markets. How many of the clean cuts are in volume-eligible markets is UNKNOWN outside the band, because no roster is frozen there. On 30 November 104 of 332 large-rate moves were eligible treated candidates (31%). In routine in-band brackets about 4% of changed markets are eligible.
- HYPOTHESIS: batch changes are made in United States working hours. The span 14:15 to 01:15 UTC is 09:15 to 20:15 Eastern time. Five days are too few to establish this.
- The band comes from a note of 25 November that changes "so far landed about 08:20-11:30 UTC" (`configs/event/reward-change.json`, `capture_band_source`). The changes on record by then are those of 23, 24 and 25 November. The band is a scheduling default, not a registered parameter.
- Before 6 December the morning poll followed a gap of 10 to 18 hours, so it also collected the previous evening's changes. That is how the 30 November batch entered a captured bracket.
- Storage: one stored poll takes about 4.7 MB (December mean). Hourly polls all day would take about 113 MB a day, or 3.4 GB in 30 days. The monthly cap is 2 GB (`raw_cap_bytes`).

## 5. Projection

| Quantity | On 11 December | Observed rate | Time to target |
|---|---|---|---|
| Completed, usable captures | 19 | 17 in 6 days (71% of 4 dispatches a day) | 40 on about 19 December |
| The same at the power audit's 75% and 50% completion | 19 | 3 and 2 a day | 40 on about 18 and 22 December |
| Contributing cut windows, upper bound | 2 | 1 in 6 days of regular schedule | 24 after about 132 more days; 40 after about 228 more days |
| Eligible cut events, upper bound | 21 | 1 in 6 days of regular schedule | 60 after about 234 more days |

- The rate of one window in six days rests on one event. Its exact 95% Poisson interval is 0.004 to 0.93 a day. The date for 40 windows therefore lies anywhere from 41 days to many years away. This is not a forecast. It shows that the current path does not reach the minimums in a planned time.
- A batch inside a captured bracket changes the picture at once. One such window on 30 November supplied 20 events. But each batch is one window, so batches do not help the 24-window minimum.

## 6. Facts for the cluster decision

Owner decision 1 (chat, 11 December) makes a day-clustered interval co-primary. These facts bear on its record.

- Contributing windows so far fall on 2 UTC days. No day holds two. Window clusters and day clusters coincide today.
- Rostered cuts per completed window, 6–11 December: 0 to 3 (median 1). Five of 17 windows hold exactly one treated market of any direction.
- Comparator recurrence is modest. The 680 comparator slots of those 17 windows are filled by 328 distinct markets (median 2 appearances, maximum 8). The 40 most used markets fill 29% of slots. Two windows share a median 2 of 40 comparators, on the same day or not.
- Treated recurrence: 44 treated slots, 36 distinct markets, 7 markets treated in more than one window. 21 markets are a comparator in one window and treated in another.
- All 44 treated markets are in the fee stratum. Comparators are 595 fee and 85 no-fee.
- Category matching rarely happens. In the 22 captured targeted windows, 91 of 880 comparators (10.3%) share the fee stratum and category label of a treated market in their window. Nine windows have none. The label is the full sorted tag string, and same-family markets are excluded, so most slots come from the global fill by reward rate.
- Size of a percentile bootstrap of a mean with G independent normal clusters. This is the analytic formula of the [11 December citation audit](2026-12-11-stacked-design-citation-audit.md), evaluated again here:

| G clusters | 4 | 8 | 12 | 14 | 16 | 24 | 40 |
|---|---|---|---|---|---|---|---|
| Null rejection (nominal 5%) | 18.8% | 10.9% | 8.7% | 8.1% | 7.7% | 6.8% | 6.0% |
| Extra width of a *t* interval with G − 1 df | 87.5% | 29.0% | 17.3% | 14.4% | 12.3% | 7.8% | 4.5% |

- Rule 3 of the 11 December record says it "must be revisited by a new pre-outcome record" if the read has materially fewer than 40 windows. That is now the expected case.

## 7. Power for the observed roster structure (synthetic only)

Committed simulator `scripts/stacked_power_sim.py` (`Scenario`, `run`), new scenarios, seed 20261211, 1,000 replications, 2,000 bootstrap draws. Units are the SD of one market's change in C(100), as in the 29 November audit. Window ICC 0.05 and family ICC 0.10 unless stated. Every window contributes (eligibility 1.0). Each cell shows the 80%-power detectable effect and the null rejection rate of the registered interval.

| Scenario | 4 windows | 8 | 12 | 16 | 24 | 40 |
|---|---|---|---|---|---|---|
| 5.5 treated, 40 comparators (the audit's assumption) | 0.76 / 20.5% | 0.58 / 10.8% | 0.48 / 8.4% | 0.42 / 7.6% | 0.34 / 6.1% | 0.28 / 4.7% |
| 1 treated, 20 comparators | >1 / 19.9% | 0.96 / 12.8% | 0.84 / 9.0% | 0.72 / 7.7% | 0.62 / 7.1% | 0.46 / 4.9% |
| 2 treated, 20 comparators | >1 / 18.1% | 0.84 / 12.0% | 0.70 / 8.3% | 0.62 / 8.1% | 0.52 / 6.4% | 0.40 / 8.2% |
| 20 treated (batch), 20 comparators | 0.58 / 21.1% | 0.44 / 12.8% | 0.36 / 9.0% | 0.32 / 7.4% | 0.26 / 6.9% | 0.20 / 7.1% |
| 20 treated (batch), window ICC 0.20 | 0.90 / 21.9% | 0.68 / 11.2% | 0.58 / 9.2% | 0.50 / 7.8% | 0.40 / 6.4% | 0.32 / 6.3% |
| 1 treated, 20 comparators, t3 tails | >1 / 19.9% | 0.92 / 12.2% | 0.72 / 7.3% | 0.66 / 7.4% | 0.56 / 8.0% | 0.46 / 6.7% |

- The effect grid has steps of 0.02. Monte Carlo error on the rejection rates is about 1 point.
- With one treated market per window, 24 windows hold 24 events. The 60-event minimum then needs 60 windows.
- A sample of a few batch windows meets the event minimum early but not the window minimum. The registered interval is badly sized at 4 to 12 clusters.
- The cells do not model links between families inside a batch. The 30 November batch is one product line, so its window ICC may be far above 0.20 (HYPOTHESIS).

## 8. Power in real units: can PMData supply the variance? (proposal only)

**Question.** The power study works in SD units because it has no outcome-blind variance source. Could the PMData exploratory sample (24 markets, 5–6 November) supply the SD of one market's change in C(100)?

**What is needed.** The SD across market-events of this difference: mean C(100) over a 60-minute window, minus C(100) at one snapshot taken 61 to 181 minutes before the window starts.

**Findings (VERIFIED on committed files and settings).**

- The committed PMData outputs hold per-market medians only (`output/pmdata-exploratory-20261105/book_by_market.csv`). They hold no dispersion over time. No variance can be computed from them.
- The private PMData replay holds 10-second states for the same markets. The difference above could be emulated on those. That is a new computation on licensed data and needs the owner's approval. An SD is a derived statistic of the kind the recorded PMData terms review allows to be shared.
- The sample is far from the study population. 9 of its 24 markets were on the rewarded list on 25 November, at $0 to $6 a day. 4 were on it on 8 December. Lifetime volume runs from $3.6 million to $70 million. Rostered cuts of 6–11 December had prior rates of $30 to $293 a day.
- In the committed medians, all 8 fee-frame markets with a two-sided book have a median C(100) of 0.0005, half of a 0.001 tick. The 11 no-fee-frame markets range from 0.0005 to 0.0070. In 16 of 19 markets the median C(100) equals half the median spread.
- The sample is no longer disjoint from study rosters. One sample market is a comparator that passes the screen in the 8 December 08:16 window. Another sits in the manual legacy roster of 1 December. The exclusion list was frozen on 29 November, before those rosters.

**Direction of bias (each a HYPOTHESIS).**

1. Volume selection. The largest markets have tight one-tick books. Their costs vary less. The SD would be too small.
2. Survivorship. The sample took markets still open on 29 November. Markets near resolution on 5–6 November are missing. Too small.
3. Reward status. Most sample markets carry no reward. Direction unknown.
4. Tick regime. A 0.01-tick market has a minimum C(100) ten times that of a 0.001-tick market. A pooled SD mixes regimes. It should be reported by tick size and in ticks.
5. Two days. No day-level or window-level shock can be estimated. The ICC parameters stay assumptions.
6. No event. Pseudo-events carry no reward change. Variance around real changes may be higher.
7. Measurement. PMData states come from a replayed feed. The study baseline is one REST snapshot of the top 20 levels. Snapshot noise may differ.

**What it would imply.** Detectable effect in price units = detectable effect in SD units × SD. The SD values below are placeholders, not estimates.

| SD of one market's change (price units) | at 0.28 SD | at 0.46 SD | at 0.62 SD | at 0.90 SD |
|---|---|---|---|---|
| 0.0005 (half a 0.001 tick) | 0.00014 | 0.00023 | 0.00031 | 0.00045 |
| 0.0010 | 0.00028 | 0.00046 | 0.00062 | 0.00090 |
| 0.0050 (half a 0.01 tick) | 0.0014 | 0.0023 | 0.0031 | 0.0045 |

**Assessment.** PMData can give a floor for the SD, not a calibrated value. Three routes exist.

- (a) Emulate the difference on the private PMData states under a short dated note fixed in advance. Report the SD by tick size, as a floor.
- (b) Compute a pooled, label-blind SD from the study's own windows with a sealed script that prints one number per tick regime and no group contrast. This is closer to the study population. It touches outcome data, so it needs its own pre-outcome decision record. Any supporting citation must be verified first.
- (c) Keep SD units and convert after unblinding.

Recommendation: (a) now. Decide (b) inside the record for decision 1.

## 9. Red flags (AGENTS.md §12)

| # | Flag | Severity | Evidence | Likely bias | Resolution |
|---|---|---|---|---|---|
| 1 | Item 9: results would rest on few markets and dates | BLOCKER for a pooled read | 20 of 21 eligible cut events are in one window and one product line | No bias of sign. The estimate would describe one batch. | Owner decision on rule and collection (section 10) |
| 2 | Item 5: treatment tracks market type | MAJOR | Treated markets move in 37% of poll pairs, clean comparators in 2% | Treated and comparator markets are managed differently. Direction unknown. | Adversarial review; comparator rule |
| 3 | Item 7: the screen and the band set the sample | MAJOR | 96% of clean large cuts fall outside the band | Routine churn is captured; batches are missed | Band and cadence decision |
| 4 | Item 1: exposure definition differs between record and data | MAJOR | 74% of large moves keep the allocation start date; `id` has one value | The stated exposure does not describe most events | Gate 0 check of what sets the native rate |
| 5 | Item 6: concurrent rule change | MINOR now | 904 markets changed max spread or min size between 3 December 14:42 and 4 December 08:44 | Touches the owner-excluded window and its neighbours | Add to the policy ledger |
| 6 | Blinding: roster files carry post-change Gamma quote and spread fields | MAJOR | Section 1 | A roster read without a whitelist would open outcome-like values | Builder must strip `gamma`; disclose earlier roster reads |
| 7 | Separation of the PMData sample | MINOR | One sample market is a clean comparator on 8 December | None on outcomes. The manuscript's "separate from every registered reward-change market" is no longer true. | Caveat or exclusion rule |
| 8 | Public issues carry reward rows | MINOR | 26 open `reward-change` issues with 2,315 table rows of condition ids and terms | None on outcomes. Bears on the "no redistribution" position. | Data-rights record |

## 10. What this means for the owner's decisions

Nothing below is applied. Each item needs the owner. The ranked list with options is in the adversarial review of the same date.

1. **Decision 1 (sample close and day clusters).** Its premise was 40 brackets in 14 days. The record should rest on contributing windows instead. Today those are at most 2, on 2 days.
2. **Collection (time-sensitive, operational).** The band and the poll times decide which brackets can be captured. Batches of clean cuts landed outside the band on 6, 7 and 9 December. Each day on the current schedule may lose one.
3. **The ±24 h rule.** It is registered. Kept as it is, the eligible sample is batch replacements plus rare isolated moves. Any change alters the estimand and needs a pre-outcome record.
4. **The roster.** It fills treated slots with markets whose rate moves at most polls, and it fills comparator slots without looking at their history. A screen at freeze that uses only pre-`L` settings is possible. It needs a decision.
5. **Stop test (CLAUDE.md §11).** On the current path the design cannot reach its registered minimums in a planned time. No stop criterion for the stacked study is written yet.

## 11. Limits

- All counts are upper bounds. No lifecycle, book-support, baseline or cost-support screen was applied.
- The regular schedule covers six days. Rates and shares from it are imprecise.
- Volume eligibility of clean cuts outside the band is unknown.
- The poll history fed to the screen is my construction, not the builder's.
- The scripts are not committed. They call the registered functions named in section 3 and the committed simulator named in section 7. They can be committed if the owner wants them in `scripts/`.
- I did not open any book snapshot, capture table, Gamma archive, run manifest or `STOP.json`. I did not verify the completeness of any capture beyond step times.
- The analytic sizes in section 6 assume independent normal clusters. The simulated cells in section 7 use the assumptions of the 29 November audit.

## Addendum — 11 December 2026, after the owner's decisions

*Appended on 11 December 2026 UTC. The text above is unchanged from the version the owner decided on.* No outcome data were opened for this addendum. The owner's decisions are in the [owner decisions record](../decisions/2026-12-11-owner-decisions-collection-and-design.md).

### A1. What the decisions change

| Section above | Decision | Effect |
|---|---|---|
| 3, 5 and 6 | The 30 November window is excluded from every count. So is any window whose bracket shows the total displayed rate changing by 25% or more. | Counts in A3 |
| 4.6 and 10, item 2 | Polls and captures at every hour, all day UTC | Pull request #40 |
| 5 | A dated stop rule | [Stop rule](../decisions/2026-12-11-stacked-stop-rule.md). Its basis replaces the projection of section 5. |
| 6 | Day-clustered interval co-primary; sign-flip check | [Sample-close and inference record](../decisions/2026-12-11-stacked-sample-close-and-inference.md) |
| 8 | "PMData variance. Skip it." | Section 8 stays a proposal that was not taken up. |
| 10, item 3 | "Keep the stacked card and the ±24 h rule." | No change to the rule |
| 1, hazard | A whitelisted read of five Gamma fields | A4 |

### A2. Checks and corrections from the committed scripts

The scratch scripts are now `scripts/blind_metadata_fetch.py`, `scripts/blind_collection_accounting.py` and `scripts/stacked_power_roster_cells.py`, with unit tests. A fresh fetch on 11 December 20:15 to 20:20 UTC and a run limited to polls up to 14:15:17 UTC reproduce what the scripts compute: the dispatch counts, the window table and totals, the what-if table, the figures of sections 4.1 to 4.6, the recurrence and category figures of section 6 and the power cells of section 7. They do not recompute the details of the 30 November window, the screen results of the legacy windows or the rate path quoted in section 4.4. Four points differ or are new:

1. **Section 4.6 counted one pair too many.** Its last pair, 10 December 11:15 → 14:15, lacks 3 seconds of the 24 hours after `t0`. All 134 of its large moves had already failed the screen, so the sentence that every event had a final status holds. But a pair should enter by coverage alone. With the 37 pairs that are fully covered:

| | As delivered (38 pairs) | Fully covered (37 pairs) |
|---|---|---|
| Large-rate moves | 3,749 | 3,615 |
| Clean | 230 (6.1%) | 230 (6.4%) |
| In band: clean of large | 9 of 1,355 (0.7%) | 9 of 1,355 (0.7%) |
| Out of band: clean of large | 221 of 2,394 (9.2%) | 221 of 2,260 (9.8%) |
| Row 11:15 → 14:15: pairs, large cuts, clean cuts, large increases, clean increases | 5, 304, 2, 262, 10 | 4, 225, 2, 207, 10 |

The counts of clean large cuts do not change: 209, of which 201 out of band and 192 in the two evening brackets. In the nine later pairs, 31 large moves have not failed the screen and wait for their polls.

2. **Section 4.3, total rate.** The "about $97,500 a day" is the mean total at `t0` ($97,517). At `L` the mean is $98,395.
3. **Duplicate rows, new.** A reward table lists a median of 4 condition ids twice (range 0 to 55 over 77 tables). In 8 cases the two rows differ. The registered loader keeps the last row. No count above depends on this, but the builder needs a stated rule.
4. **A link that does not resolve yet.** Section 6 links to the citation audit of 11 December. That file is uncommitted work in a shared checkout and is not in the repository (round 1, decision 4 of the owner decisions record).

The power cells of section 7 and the analytic sizes of section 6 are reproduced exactly.

### A3. Counts after the exclusions

At the 11 December 14:15 UTC poll, under the registered ±24 h settings screen. Still upper bounds.

| Quantity | Section 3 | After the exclusions |
|---|---|---|
| Completed targeted windows that can be used | 19 | 18 |
| Rostered cuts in them: all, clean | 54, 21 | 34, 1 |
| Rostered increases in them: all, clean | 20, 0 | 20, 0 |
| Rostered comparators in them: all, clean | 760, 305 | 720, 283 |
| Contributing cut windows | 2 | 1 |
| Eligible cut events | 21 | 1 |
| Gamma event families of those events | 9 | 1 |
| UTC days of those windows | 2 | 1 |

The one window is 8 December 08:16, with one clean cut and 16 clean comparators.

The venue-wide rule looks at the total displayed rate over all rewarded markets at `L` and at `t0`. Five of the 76 poll pairs change it by 25% or more: 30 November 09:54 (−50.9%), 2 December 20:48 (+167.8%), 3 December 14:42 (−69.1%), 6 December 19:15 (+154.3%) and 7 December 01:15 (−64.4%). The largest change below the threshold is 21.9%. Only the first of the five brackets was captured. The other 21 captured targeted windows have brackets with changes of at most 8.9%.

### A4. The Gamma read: how many missed clean cuts were eligible

**What was read.** The Gamma archive of each of the 32 capture shards, by range request, on 11 December 20:15 to 20:20 UTC.

- Each archive was checked against the hash in its shard manifest and then reduced in memory to one code per condition id. The code is the result of the registered function `event_roster.binary_meta` on five fields: `active`, `closed`, `outcomes`, `feesEnabled` and `volume24hr`. No other field was kept, printed or written.
- 12,911 range requests asked for 700.6 MB, which is 34.5% of the tar bytes. No book, quote, trade or fill byte was requested.
- **Check.** For each of the 29 targeted shards, the treated candidates and the freeze-time exclusions recomputed from the codes equal the counts in that shard's own roster (29 of 29).
- **Limits.** `clobTokenIds` is not among the five fields, so the two-token check is not applied. A bracket that was not captured has no archive of its own. Its markets are read from the last archive finished before `L`, which uses no information from after the change, and from the first archive after `t0` as a check.

**Result.** Brackets with a final screen status that hold a clean large cut in a market eligible under the earlier archive:

| Bracket (UTC) | Band | Clean large cuts | Eligible: earlier / later / both archives | Eligible, stable, clean markets | Hours from the earlier archive to `L` | 25% rule |
|---|---|---|---|---|---|---|
| 27 Nov 18:13 → 22:44 | out | 14 | 3 / 6 / 2 | 148 | 8.5 | |
| 29 Nov 21:47 → 30 Nov 09:54 | in | 175 | 64 / 89 / 43 | 87 | 12.9 | venue-wide |
| 1 Dec 04:44 → 18:35 | out | 10 | 1 / 1 / 1 | 99 | 18.8 | |
| 2 Dec 20:48 → 3 Dec 14:42 | out | 15 | 6 / 9 / 6 | 85 | 26.2 | venue-wide |
| 3 Dec 14:42 → 4 Dec 08:44 | in | 3 | 2 / 1 / 1 | 79 | 44.1 | |
| 4 Dec 17:28 → 5 Dec 00:07 | out | 36 | 5 / 2 / 1 | 171 | 7.5 | |
| 6 Dec 19:15 → 7 Dec 01:15 | out | 95 | 4 / 5 / 4 | 182 | 8.0 | venue-wide |
| 7 Dec 14:15 → 20:21 | out | 26 | 10 / 10 / 5 | 183 | 3.0 | |
| 8 Dec 05:15 → 08:15 | in | 1 | 1 / 1 / 1 | 191 | 18.0 | |
| 9 Dec 14:15 → 19:15 | out | 56 | 27 / 17 / 15 | 107 | 3.0 | |

"Eligible, stable, clean markets" counts markets that are eligible under the earlier archive, have stable terms in the bracket and pass the ±24 h screen. The roster would draw its comparators from them. Every bracket has far more than 8.

Reading, for the regular schedule of 6–10 December:

- Of the 201 clean large cuts outside the band, 41 are in markets eligible under the earlier archive, 32 under the later one and 24 under both.
- The batch of 95 clean cuts on the night of 6 to 7 December held only 4 eligible markets, and its bracket is venue-wide.
- After the exclusions, 3 brackets hold an eligible clean cut: 7 December 14:15 → 20:21, 8 December 05:15 → 08:15 and 9 December 14:15 → 19:15. They hold 38 such events under the earlier archive and 21 under both. Only the second bracket was captured.
- Three brackets in 4.6 days is 0.65 a day, with an exact 95% Poisson interval of 0.13 to 1.90. The stop rule uses this rate and states why the true rate is likely lower.
- The families of events in brackets that were not captured are UNKNOWN. The approved read holds no event id.

### A5. How to reproduce

```
python scripts/blind_metadata_fetch.py --cache DIR --gamma
python scripts/blind_collection_accounting.py --cache DIR --out OUT --as-of 2026-12-11T14:15:17Z
python scripts/stacked_power_roster_cells.py --out FILE
```

- `DIR` must lie outside every git work tree. The fetch needs read access to the private data repository, through `DATA_REPO_TOKEN` or a git credential helper.
- The accounting writes aggregates to `OUT`. Rows that name a market stay in `DIR`.
- The aggregates of that run are committed as `research/audits/stacked_collection/accounting_summary_asof_20261211T141517Z.json`, and the power cells as `research/audits/stacked_power/roster_cells_20261211.json`. Neither names a market.
- To reproduce section 3 as delivered, pass an exclusion file that names only the 4 December window.
- The fetch stored 78 polls, one more than at the 14:15 poll, so `--as-of` is needed for the numbers above.

### A6. Housekeeping

The scratch directory of section 11, with its reward tables and projected rosters, and the cache of the 20:15 fetch were deleted after this addendum was committed.
