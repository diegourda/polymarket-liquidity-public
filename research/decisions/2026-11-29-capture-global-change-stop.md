# Capture windows: disable the pilot's global 20% change stop — 2026-11-29

**Disposition:** Operational collection fix by Poke (repository owner). It changes no registered research parameter of the [stacked reward-change identification card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md): window length, thresholds, roster sizes, comparator rules and eligibility screens are unchanged. No outcome data were opened; only settings rows, pilot state and run manifests were read.

## Problem

The two watcher-triggered capture windows on the registered treated/comparator roster both stopped at the end of their first 30-minute logical run with `STOP.json` reason `rule_fee_reward_change_over_20_percent`, so neither reached its 60-minute `end_utc`:

| Window | Roster markets | Changed during run | Treated changed | Comparators changed | Stopped at (UTC) |
|---|---|---|---|---|---|
| `rwc-20261128T0857Z` ([run](https://github.com/diegourda/polymarket-liquidity/actions/runs/46128151436)) | 50 | 11 | 6 of 10 | 5 of 40 | 2026-11-28 09:27:12 |
| `rwc-20261129T0851Z` ([run](https://github.com/diegourda/polymarket-liquidity/actions/runs/46244527544)) | 56 | 24 | 14 of 16 | 10 of 40 | 2026-11-29 09:20:48 |

Every changed market was first excluded by the end-of-run settings pass. The changes are genuine reward-allocation replacements (new allocation id and rate, for example 500 → 271 per day), not parsing noise. The pilot stop counts any market whose fee/reward settings differ from its job-start baseline and halts the whole job when more than 20% of the roster has changed. A roster built from markets whose rewards just changed, during the morning band when changes arrive in waves, is expected to exceed that share.

The workflow's `--minutes 30` is the per-logical-run span (the collector caps it at 30); the 60-minute window comes from `end_utc` in the derived config, so it is not the cause and is left as is.

## Decision

The event template `configs/event/reward-change.json` sets `"global_change_stop_enabled": false` (the existing opt-out from PR #27). Per-market behavior is unchanged: a market is excluded from its first new-terms observation, `pilot_fee_regimes`, `excluded_from` and first-new-terms flags are still written, each above-threshold check writes a `stop_suppressed` gap marker with the counts, and the job still stops with `no_eligible_markets` if every roster market has changed. A market that changes inside the window fails the card's 24-hour post-`t0` stability screen at analysis time, which is where that exclusion belongs; the remaining treated and comparator markets keep their capture coverage.

## Limits

The two stopped windows are not repaired or recaptured. Their first 30 minutes stay as collected and their eligibility is assessed under the card's existing rules. The high in-window re-change share among treated markets is an eligibility/feasibility observation for the registered minimum-cluster rule, not an outcome result.
