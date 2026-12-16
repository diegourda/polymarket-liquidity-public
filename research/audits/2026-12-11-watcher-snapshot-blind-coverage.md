# Watcher-Snapshot Study: Strictly Blind Coverage Audit — 2026-12-12

**Mode:** strictly outcome-blind coverage-only check (`outcomes_read = false`), approved by owner sign-off on open choice #8 of the [watcher-snapshot card](../identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md) and the [signed-off design upgrade](../decisions/2026-12-11-watcher-snapshot-design-upgrade.md).

**Blinding guarantee:** `scripts/blind_watcher_coverage.py` downloaded `rewards-*.json.gz` and `manifest-*.json` to an outside-git cache and streamed `books-*.json.gz` **in memory only** (`raw_book_files_written_to_disk = 0`), verifying every SHA-256 against its poll manifest (`integrity_problems = []`) and projecting strictly to presence and timing metadata (`fetched_at`, fetch epochs, `asset_id`, `market`, `received_at`). Zero prices, sizes, bids, asks, spreads, midpoints, or level counts were read, kept, printed, or written. Output validated through `pmliq.watcher_snapshot_study.audit_poll_coverage_blind`.

## Summary (`2026-11-25T23:00:48Z` to `2026-12-12T10:15:25Z`)

| Metric | Value |
|---|---|
| Releases audited | `reward-baselines-202611-raw`, `reward-baselines-202612-raw`, `reward-baselines-20261212-raw` |
| Polls audited / SHA-256 verified | **88 / 88** (0 integrity problems) |
| Polls with complete timing fields | **82 / 88** (only the first 6 legacy Nov 25–27 polls lack timing) |
| Brackets audited | **87** (`30` hourly, `57` sparse; `5` venue-wide $\ge 25\%$ excluded) |
| All-day hourly cutover (PR #40) | Live since `2026-12-12T02:15:16Z` (9 consecutive hourly polls through `10:15:25Z`) |
| Token snapshot availability (`present / requested`) | min **0.9999**, median **1.0000**, max **1.0000** |
| Both-token condition coverage (`both / requested`) | min **0.9900**, p10 **0.9942**, median **0.9995**, max **1.0000** |
| Poll fetch start lag (`books_start - rewards_finish`) | min **0.117 s**, median **0.172 s**, max **0.232 s** |
| Per-token median fetch lag (`token_rx - rewards_finish`) | min **9.95 s**, median **13.49 s**, max **20.56 s** |

## Clean ±24 h Event Breakdown (Non-Venue-Wide Brackets, All Rewarded Markets)

| Cadence | Direction | Brackets w/ clean | Days w/ clean | Clean events | By exposure type |
|---|---|---:|---:|---:|---|
| Hourly (pre-cutover morning + live) | Cut | 4 | 3 | 6 | `allocation_replacement`: 5, `in_place_drift`: 1 |
| Hourly (pre-cutover morning + live) | Increase | 2 | 2 | 2 | `allocation_replacement`: 1, `in_place_drift`: 1 |
| Sparse (pre-PR #40) | Cut | 29 | 14 | **189** | **`allocation_replacement`: 189** (`in_place_drift`: 0) |
| Sparse (pre-PR #40) | Increase | 21 | 13 | **43** | `allocation_replacement`: 34, `in_place_drift`: 9 |

### Key takeaways
1. **Snapshot infrastructure passes feasibility cleanly:** 99.95% median both-token presence across ~8,800 rewarded markets per poll, with 0.17 s median poll-start lag and 13.5 s median per-token lag.
2. **The ±24 h stability screen isolates discrete allocation replacements:** Although `in_place_drift` accounts for the majority of raw large moves (`3,036` of `4,636` non-venue-wide large cuts), **194 of 195 clean ±24 h cuts (99.5%) are true `allocation_replacement` events** (new `start_date`).
3. **Why 3-poll window presence is `0` today:** Pre-PR #40 sparse polls were 3–6 hours apart (so `[-2.5h, L]` and `[t0+0.5h, t0+3.5h]` rarely contain $\ge 2$ polls), and the live all-day hourly schedule (`2026-12-12T02:15Z+`) is still `< 24h` old (`34` events currently `screen_incomplete_post`). Full 3-poll hourly windows begin clearing the +24 h screen starting `2026-12-13`.

Machine-readable summary: `research/audits/watcher_coverage/coverage_summary.json`.
Reproduce: `python scripts/blind_watcher_coverage.py --cache /tmp/pml-watcher-cov --out-json research/audits/watcher_coverage/coverage_summary.json`.
