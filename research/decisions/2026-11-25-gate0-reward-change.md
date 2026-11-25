# Reward-change event study | Gate 0 decision and pre-outcome amendments — 25 November 2026

**Disposition.** Poke decided under Diego's delegation on 25 November 2026 that Gate 0 remains **OPEN** for the reward-change event study. The decision adopts the independent review verdict of **FAIL / keep Gate 0 OPEN**. No outcome read is authorized. No treatment-effect, descriptive-outcome, or treated–comparator contrast may be opened or computed under the registered design.

**Outcome visibility.** The review and this decision use policy documents, registration files, coverage counts, run metadata, settings rows, lifecycle-status rows, hashes and timestamps. They do not use spreads, depths, prices, sizes or markouts as outcomes, and they compute no outcome values or treated–comparator contrasts. Because no post-change outcome read has occurred, the amendments below are pre-outcome amendments, not exploratory revisions.

**Review cited.** The independent review is preserved at [2026-11-25-gate0-independent-review-reward-change.md](../audits/2026-11-25-gate0-independent-review-reward-change.md). It verified the release hashes, reproduced the full-window coverage object, independently scanned immutable settings/run/market/lifecycle rows, and reported pass/fail by Gate 0 requirement.

## Decision

Gate 0 remains **OPEN** for the reward-change event study. The registered Event 1 and Event 2 contrasts are not activated. A later outcome read would require a new dated decision supported by completed eligibility, lifecycle/news, matched-clock baseline, shared-support, fill-horizon, interior and cluster checks. No gate, bin, time origin or market-count threshold may be relaxed to recover a result.

The immediate blocking findings are:

1. Event 1 has only 2/5 cuts passing the primary pre-13:30 coverage bin in the reproduced coverage count, below the registered minimum of three cuts for any contrast.
2. Event 2 is contaminated inside its `[6,24h)` windows. Independent post-reset `data-b/pilot_fee_regimes` rows show further reward-rate changes at `2026-11-25T08:19:57Z`: `0xc2ea0e9b` 90→50, `0x73a0ebbe` 200→80, `0x39037b0f` 80→175, `0x32018ac6` 385→365, and `0x117f9132` 30→15. These are all four Event 2 cuts plus the linked raise. Under the registered card, a further reward change during a window disqualifies the condition for that contrast.
3. Data rights are not verified as written permission. The project record contains owner-scoped internal-use authorization only.
4. Complete lifecycle/news/terms and matched-support screening has not been performed.

## Pre-outcome amendments

### 1. Exposure definition

The candidate exposure is amended as follows: it is a **replacement of the market's reward allocation accompanied by a new displayed daily quote-reward rate**, at unchanged observed fee settings, reward asset, reward minimum size, reward maximum spread, configured reward amount and allocation end date. It is not a verified activation time, not a verified payment change, and not a pure rate-only change.

The immutable rows show allocation `startDate` replacement in the Event 1 and Event 2 rows and allocation `id` changes in at least some rows. Rates remain reported reward-asset units. The reward asset in the six Event 1 post-change rows and the six Event 2 first-new rows is `0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174`; `rewardsAmount` is `0` and `endDate` is `2500-12-31` in those rows.

### 2. Scheduled-boundary wording

Every use of “post-rollout” or “across-rollout” for the 23 November 13:30 UTC boundary is amended to **“post-13:30 scheduled boundary”** or **“across the scheduled boundary.”** The archived phase plan was a schedule, not an observed rollout. The live Protocol V2 page inspected on 25 November says Phases 2 and 3 are TBA. No comparison may be interpreted as an ExchangeV3 rollout effect unless independent observed-rollout evidence is added in a dated pre-outcome amendment.

### 3. Data-rights disposition

The data-rights disposition is owner-scoped internal use only:

- use is limited to internal analysis of already collected free, public, read-only API data;
- raw data are not redistributed;
- the disposition is Diego's owner-scope decision as relayed and decided by Poke, not written Polymarket permission and not a legal determination;
- wider or later collection requires separate written scope.

This disposition does **not** close the data-rights requirement in Gate 0. It records the risk boundary under which the project is holding the existing data while Gate 0 remains open.

### 4. Eligibility derivation

Comparator and registered-market exclusions must be derived directly from immutable YES `pilot_fee_regimes` rows in the hash-verified shards, not by parsing decision markdown. The original post-change pilot's 14 exclusions carry forward into `data-b/` from their first new-terms rows. The reset of `data-b/` does not erase them.

Post-reset `data-b/pilot_fee_regimes` rows are eligibility evidence. In particular, the `2026-11-25T08:19:57Z` rows listed above are later reward changes for registered Event 2 markets. The eligibility implementation must use the first post-registered-`t0` change for a registered changed market and the first post-change-capture change for a comparator.

### 5. Event separation and lifecycle screen

Event 1 and Event 2 remain separate and are never pooled. The `50→350` Event 2 case remains an unpooled single-market descriptive case with no contrast.

Before any future outcome read, apply the registered symmetric terms, news, lifecycle, resolution, interference, interior-price, matched-clock baseline, shared-support, fill-horizon and cluster checks. Resolution-status transitions in `market_lifecycle` rows, including the `0x32018ac6` `proposed` and `disputed` transitions during the Event 2 window, must be classified under those rules rather than ignored.

## Implementation consequence

`scripts/reward_change_full_coverage.py` is amended as a coverage/eligibility checker so that it:

- derives the 14 original post-change exclusions from immutable shard rows directly;
- retains every YES exclusion observation across the pilot-ID reset;
- applies post-reset `data-b/` reward changes to eligibility, including the 25 November 08:19:57Z registered-market changes;
- records post-reset exclusion observations in the coverage output.

This amendment is methodological and outcome-blind. It does not authorize an outcome read.
