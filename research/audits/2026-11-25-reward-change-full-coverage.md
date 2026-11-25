# 23–25 November UTC reward-change follow-up: coverage only

[Review-corrected per-market coverage and gap ledgers](../../data/manifests/reward-change-full-coverage-20261125-review-corrected.json) · [Immutable corrected run manifest](../../data/manifests/reward-change-full-coverage-run-20261125-review-corrected.json) · [Original run manifest](../../data/manifests/reward-change-full-coverage-run-20261125.json) · [Registration and deviations](../decisions/2026-11-23-reward-change-event-study.md)

Gate 0 remains **OPEN**. This checks the registered **post** book and deduplicated-fill count floors, not eligibility for any analysis. It does not assess matched-clock baseline or shared support, fill-horizon matching, complete terms/news/lifecycle screening, interior sensitivity, or a contrast's condition/cluster minimum. No spreads, depths, prices, sizes, markouts, or treated–comparator contrasts were computed.

**25 November Gate 0 postscript.** The [Gate 0 decision](../decisions/2026-11-25-gate0-reward-change.md) supersedes any reading of these counts as eligibility. It records that post-reset `data-b/` reward changes at `2026-11-25T08:19:57Z` disqualify all four Event 2 cuts and the linked raise in the `[6,24h)` windows. The original count table below is preserved as the historical coverage-only output; it is not an outcome-read authorization. “Post-rollout” wording anywhere in the legacy artifacts means only **post-13:30 scheduled boundary**, not an observed ExchangeV3 rollout.

## Windows and exclusions

- Event 1 uses the frozen YES event clocks and the scheduled 13:30 UTC boundary, with primary and hourly diagnostics, secondary bins, the separate post-boundary segment, and the reported 13:00–14:00 rollout-mask sensitivity. The scheduled bins stay fixed; capture used in Event 1 cells for the six conditions and their aligned candidates stops at **24 November 10:20:45.24 UTC**. The 24–48 h bin is unavailable.
- A catch-up fill can enter an earlier event-time bin, but both its exchange time and receipt must precede the applicable event or exclusion cutoff. The review-corrected run requires every hourly shard from the startup hour through collection close.
- Event 2 uses each of the six hash-verified first new-terms YES observations. Each is at or later than the reported earliest new observation; no post support is admitted before the **11:22:00.388 UTC** restart. The cutoff is **25 November 12:50:59.900 UTC**; the scheduled time after close is not observed and remains in the denominator. The two raises are separate, and the 50 → 350 case is a standalone description, without candidate cells at its clock.
- All 14 old-pilot exclusions are verified against first new-terms `collected_at` settings observations and carried forward for comparator eligibility. The six registered changed conditions remain in their own event's changed-condition coverage rows, not in candidate pools. The `data-b/` exclusion reset does not admit any candidate. Exclusion at or before a window ends the usable portion; passing a raw count before a within-bin exclusion does not make the bin eligible.

## Gaps and late fetch

The book gap ledger cross-references the per-window rows to the startup, legacy-boundary, continuous cold-start, halt, split/reconnect, stopped/restart, VM suspension and trades-reenabled boundaries in the logger's notes, all positive inter-run manifest gaps, and observed global book-event receipt silences longer than 30 seconds. These can overlap and must not be summed as lost time. The scheduled venue boundary is not an observed capture outage. Valid independent REST checkpoints can contribute during WS-only loss; no state is carried forward. Trade-poll failures, truncated or unconfirmed bounds, trades-off and catch-up periods, and end-of-window deadline failures are distinct from book support. No WS or trade receipt was used to bridge missing book support. Manifest time is a logger exposure bound, not per-market uptime; two-token REST-supported minutes are reported separately.

The coverage-only export is byte-identical to the copy in the hash-verified 60-file late-fetch shard. Its rows are linked by ID to the overlapping event cells. The audit records **103 windows across 53 markets**, all covered on page 1, none short; **51 fills in 19 markets** were already in `data-b/`, with **zero new fills**. Original poll gaps remain visible alongside the audit confirmations. A successful poll using an unknown previous-capture bound is flagged, not treated as verified coverage of an earlier interval. Late-fetch rows were not appended or counted twice, so **no post-count pass/fail verdict changes from that audit**, including the five-fill primary floor (the audit windows are the following day).

## Post-count passes by pool

Entries pass both the book minimum and the deduplicated event-time fill floor. Candidates must pass at every reported event clock to count in the table; the JSON also has each individual clock's counts and verdict.

| Event | Scheduled window | Cuts | Separate raise | Standalone raise | Fee | Additional no-fee | Unknown rate |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Primary through 13:30 | 2/5 | 1/1 | — | 4/11 | 12/20 | 1/13 |
| 1 | First-hour diagnostic | 0/5 | 0/1 | — | 0/11 | 0/20 | 0/13 |
| 1 | Second short diagnostic | 0/5 | 1/1 | — | 4/11 | 7/20 | 1/13 |
| 1 | 0–6 h | 0/5 | 0/1 | — | 0/11 | 0/20 | 0/13 |
| 1 | Post-13:30 segment of 0–6 h | 4/5 | 1/1 | — | 3/11 | 16/20 | 3/13 |
| 1 | 6–24 h, cut off before Event 2 | 0/5 | 0/1 | — | 0/11 | 0/20 | 0/13 |
| 1 | 24–48 h, unavailable | 0/5 | 0/1 | — | 0/11 | 0/20 | 0/13 |
| 2 | 0–6 h | 0/4 | 0/1 | 0/1 | 0/11 | 0/20 | 0/13 |
| 2 | 6–24 h | 3/4 | 1/1 | 1/1 | 3/11 | 15/20 | 4/13 |
| 2 | 24–48 h, truncated at close | 0/4 | 0/1 | 0/1 | 0/11 | 0/20 | 0/13 |

Under Event 1's rollout mask the post-13:30 segment passes **4/5, 1/1, 3/11, 15/20, 3/13**, respectively; all other masked bins have zero joint passes, including the primary reference. Neither the ordinary nor masked post-boundary pass alone establishes feasibility for the across-rollout comparison. The 6–24 h Event 1 bin stays on its fixed denominator: the six changed-market book counts were 2,073–2,104 of 4,320 slots.

The [first read](2026-11-23-reward-change-primary-coverage.md) stopped taking receipts at 13:30. Ordinary pilot receipts after 13:30 but before Event 1's cutoff held one more primary-bin fill for `0x9b786700` (**4 → 5**) and seven for `0x506a2f7a` (**0 → 7**). That changes primary joint passes from **1 → 2 cuts** and **11 → 12 additional no-fee candidates**, not from the separate 24 November late fetch. Receipt counts and exchange-time fill counts are therefore reported separately. The table uses the registered first-new YES clocks; last-old-origin sensitivity and common-field version-specific passes were not computed in this read.

The review-corrected run removes one fill received after the Event 1 cutoff: `0xf2bf0460` goes from **52 → 51** event-time fills in the 6–24 h bin, at every aligned clock and with or without the rollout mask. Unknown-bound poll flag counts increased in 1,620 Event 1 and 186 Event 2 window-by-market-by-clock cells (overlapping cells can count the same poll). No per-market verdict, pool pass count, or late-fetch reconciliation changed.

## Logger reconciliation

| Stream or inventory | `data/` | `data-b/` |
|---|---:|---:|
| Runs with completed capture bounds | 47 | 57 |
| Run IDs found in CSVs, before excluding the never-captured successor | 48 | 58 |
| Book events (unknown receipt) | 146,932 (5,428) | 214,448 (0) |
| Raw WS rows | 170,539 | 221,735 |
| Trade-poll rows | 85,342 | 127,810 |
| Fill rows / distinct trade keys | 8,207 / 8,207 | 4,547 / 4,547 |

The original pilot's stopped settings pass remains part of its 48 run IDs. In `data-b/`, **60495c30** is a prepared successor that never captured; it is excluded from the run total, which matches the logger's 57. Its start pass began at 18:19:50.7 UTC. **54b85f15** reached `EXIT_AT_BOUNDARY` at 18:20:49.0 UTC, and the process exited before the prepared run could take over. **130c7f86** took over at about 18:20:50 UTC; the later first book receipt and manifest capture bound are retained separately. The successor contributes no quotes, books, WS or trades. Its shared process `created_at` is not a capture start.

The 49 hourly shards contain 150,043 unique manifested files. The final shard contains the 3,086 files the end-summary snapshot listed as unshipped before publication. The released rows reproduce 141 global book-receipt silences over 30 s and 35 manifest gaps over 1 s; the derived ledger also retains one shorter positive manifest gap. The reported 12:54:01 UTC launch on 23 November is distinct from the first capture bound at 12:54:33.783808 UTC. Summed capture spans from CSV bounds are 83,656.913613 s and 82,726.887065 s, respectively, versus the logger's 83,656.913629 s and 82,726.887077 s (16 µs and 12 µs lower; the summary used UTC-bound fallback for eight original-pilot runs). No correction was applied.
