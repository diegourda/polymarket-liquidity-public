# Watcher-Snapshot Quote-Reward Study: Signed-Off Design Upgrade (Path A) — 2026-12-11

**Status: OWNER SIGNED OFF (2026-12-11/12 UTC) — pre-outcome design record; no outcome data opened. Gate 0 and Gate 2 remain OPEN.**

**Epistemic and blinding state:** Written on 11 December 2026 UTC in strictly outcome-blind mode. **No private watcher book snapshot (`books-*.json.gz`), capture book, fill, quote, or real outcome value was opened or read.** Every empirical number in Section 6 comes from deterministic synthetic order books generated inside `pmliq/watcher_snapshot_study.py`. The registered [27 November stacked identification card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md) is unchanged. The [11 December draft watcher-snapshot card](../identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md) remains unregistered. Gate 0 and Gate 2 remain **OPEN**. This memo authorizes no outcome read.

**Independence notice (AGENTS.md §1):** One engineering/research subagent drafted this design upgrade, implemented `pmliq/watcher_snapshot_study.py`, and wrote `tests/unit/test_watcher_snapshot_study.py`. Independent review by a reviewer who did not write the code is required before registration or unblinding.

---

## 1. Executive Summary and Proposed Manuscript Narrowing

The [11 December adversarial review](../audits/2026-12-11-stacked-adversarial-review-proposed.md) identified three structural blockers/majors in the 60-minute capture design:

1. **Sample starvation (BLOCKER A1):** Because captures only ran inside a narrow UTC band and 96% of clean cuts fell outside it, the stacked design had an upper bound of 1 contributing cut window after excluding the venue-wide 30 November batch.
2. **Construct validity (MAJOR B1 / B2 — BLOCKER for executable-liquidity claims):** At `Q = 100` shares, walk cost equals the quoted half-spread in 16 of 19 committed PMData markets, and 26 of 64 rostered treated markets have `rewards_min_size >= 100`. Measuring only `C(100)`, spread, and `in_band_depth` tests the mechanically rewarded first stage, not deeper executable liquidity.
3. **Asymmetric instrument & exposure drift (MAJOR A2, A3, A4, B3, B4, B5):** Comparing a single top-20 snapshot against a later 60-minute `±0.10` mean mixes retention rules and times of day; 74% of large native rate moves keep the same `start_date` (in-place drift rather than discrete allocation replacement); thinning books drop out of conditional means; and price-unit pooling mixes heterogeneous tick sizes.

### Proposed narrowing of title and core hypothesis

We propose narrowing the manuscript's title and headline empirical hypothesis strictly to **quote-based rewards**:

> **Proposed Working Title:** *Does Paying for Quotes Buy Executable Liquidity? Evidence from Prediction-Market Order Books*

**Rationale (CLAUDE.md §1, §2, §11):**
- **What our data can credibly identify:** Market-level changes in displayed daily quote-reward rates (and, cleanly within them, third-party `sponsor_change` overlays and discrete `allocation_replacement` events) measured symmetrically across multi-poll watcher snapshots before and after the change.
- **What public data cannot identify cleanly:** Fill-based maker rebates remain unobserved at the market-hour level (Referee B6), and capture-window fill/resilience metrics have no pre-change baseline (Referee B9). Promising causal identification of "paying for quotes versus paying for fills" or "post-adverse-selection resilience" overclaims beyond the data.
- **Role of Polygon on-chain charged fees:** Retain verified Polygon settlement-receipt taker/maker fees as **observed economic scaling context** (e.g., comparing quote-reward-induced changes in `C(Q)` against explicit on-chain per-share fee magnitudes in the fee stratum), rather than claiming causal identification of fill-rebate elasticity.

---

## 2. Resolution of All 8 Open Choices in the Draft Watcher-Snapshot Card

Each choice below maps one-for-one to the numbered "Open choices for the owner before registration" in `research/identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md`.

| # | Open Choice | Proposed Resolution | Trade-off & Rationale | Code Anchor (`pmliq/watcher_snapshot_study.py`) |
|---|---|---|---|---|
| 1 | **Role** | **Promote Path A (watcher-snapshot study) to primary design** upon owner registration (or automatic primary if the stacked stop rule triggers); keep the 60-minute capture study as a separate, never-pooled high-resolution fill/trade subsample. | Watcher snapshots cover every rewarded token at every hourly poll with identical top-20 retention pre and post, resolving A1, A3, and B4 simultaneously. Captures retain value for fill/fee scaling without bottlenecking the main event study. | `PIPELINE_VERSION = "watcher-snapshot-study-v1"`, `run_watcher_study` |
| 2 | **Period** | **Hourly period only** (post-PR #40, `poll_cadence == "hourly"`) for the primary contrast; keep earlier 1–6 h polls in a separate, labelled **sparse-poll sample** (never pooled into primary). | Mixing 1-hour and 6-hour brackets confounds horizon length, change-time uncertainty, and ±24 h screen resolution (C4). Keeping sparse-poll brackets separate preserves the ~38 clean cuts of 6–10 Dec as transparent sensitivity without contaminating primary timing. | `WatcherBracket.poll_cadence`, `HOURLY_BRACKET_MAX_SECONDS` |
| 3 | **Windows** | **Three-poll means**: pre `[-2.5h, L]` (3 polls), placebo-pre `[-5.5h, -3h]` (3 polls), primary post `[t0+0.5h, t0+3.5h]` (3 polls, strictly skipping `t0`); require `>= 2` of 3 valid two-sided uncrossed states per token-window. Add secondary horizons `6–12h` and `18–24h`, plus descriptive poll-by-poll path `k in [-6, ..., +6]`. | Averaging 3 like-for-like snapshots sharply cuts single-state variance (A3), avoids immediate `t0` transition lag, gives a symmetric 3-poll vs 3-poll placebo, and tests persistence over 24 h inside the clean ±24 h window (A13). | `_window_bounds`, `MIN_VALID_POLLS_IN_3 = 2`, `POST_SECONDARY_HORIZONS`, `PATH_OFFSETS` |
| 4 | **Population** | **All active, non-closed binary YES/NO rewarded markets with known `feesEnabled` and supported books** — drop the post-`t0` `volume24hr >= 5,000` filter from primary eligibility. Retain `volume24hr_pre_L >= 5,000` only as an optional labelled sensitivity when a verified pre-`L` Gamma archive exists. | Eliminates post-treatment look-ahead in 24-hour rolling volume (A6 item 3) and removes dependency on capture-shard Gamma archives for uncaptured brackets. Retains clean structural binary filtering and fee-stratum observability. | `_parse_structural_gamma(..., volume_floor=None)` |
| 5 | **Outcomes** | Keep `cost_q100` (price units, pre-fee) as primary continuity benchmark, and pre-register the full **Compliance vs. Executable Liquidity** hierarchy: First-stage (`spread`, `spread_ticks`, `in_band_depth`, `cost_q100`), Executable (`cost_q500`, `cost_q1000`, `cost_q2500`, `cost_2x_min`, `cost_5x_min`), Substitution (`out_of_band_depth` strictly outside `rewards_max_spread` up to `min(band + 0.05, 0.10)`), and Fillability (`fillable_*` with explicit retained vs displayed exhaustion). | Directly resolves B1, B2, and B5. Multiples of `rewards_min_size` (`2x`, `5x`) guarantee the walk clears at least multiple qualifying orders even when `min_size = 200`. `out_of_band_depth` directly separates band-substitution from genuine book deepening. | `watcher_state_measures`, `COMPLIANCE_OUTCOMES`, `EXECUTABLE_OUTCOMES`, `FILLABLE_OUTCOMES` |
| 6 | **Minimums, target, stop date** | **Activation minimums:** 24 brackets, 60 eligible treated market-events, 12 Gamma event families, `>= 8` comparators per bracket, and complete lifecycle/news/interference screens (`lifecycle_screen == "pass"`). **First-read sample-close target:** 40 contributing cut brackets across `>= 20` distinct UTC days (aligned with `2026-12-11-stacked-sample-close-and-inference.md`). **Proposed stop rule:** interim check 8 January 2027 (`< 12` brackets or `< 6` days -> pivot); stop date 5 February 2027 (`< 24` brackets, `< 12` days, or `< 12` families -> close and pivot to descriptive microstructure paper). | Keeps activation and sample-close standards identical across designs so moving to watcher snapshots never relaxes statistical discipline. With 24 hourly polls/day capturing every bracket, reaching 40 brackets on 20 days is materially more feasible than under 4-hour banded captures. | `MIN_BRACKETS = 24`, `MIN_TREATED_EVENTS = 60`, `MIN_FAMILIES = 12`, `DECISION_TARGET_BRACKETS = 40`, `DECISION_TARGET_DAYS = 20` |
| 7 | **Metadata fields** | Expand the blind Gamma read from 5 fields to the exact **8 structural identifiers** enforced by strict allow-list: `conditionId`, `active`, `closed`, `outcomes`, `clobTokenIds`, `feesEnabled`, `events` (sanitized strictly to `id` and `tags` `{id, label, slug}`), and `orderPriceMinTickSize`. | Supplies Gamma event-family IDs (`events[0].id`) and tick sizes (`orderPriceMinTickSize`, solving B5) while mathematically guaranteeing that `bestBid`, `bestAsk`, `spread`, `lastTradePrice`, `oneHourPriceChange`, `liquidity*`, `competitive`, `volume*`, and `outcomePrices` can never enter the pipeline (C2). | `whitelist_gamma_metadata`, `GAMMA_STRUCTURAL_ALLOWLIST` |
| 8 | **Coverage-only read** | **Approve a strictly blind coverage-only audit before registration** using presence and timing metadata ONLY (`tokens_requested`, `tokens_present`, `rewards_fetch_finished_epoch`, `books_fetch_started_epoch`, `token_received_epochs`, and venue-wide rate shares). | Resolves the open feasibility unknown ("how many tokens have valid timing and snapshots at each hourly poll?") before committing to registration, while raising `BlindingError` on any `books-*` path or any price/size/bid/ask/spread key. | `audit_poll_coverage_blind`, `FORBIDDEN_BLIND_KEYS` |

---

## 3. Compliance vs. Real Liquidity Identification Matrix

To answer *"Does paying for quotes actually generate executable liquidity, or only in-band compliance?"* without conflating mechanical scoring responses with market quality (AGENTS.md §12 red flag 10; Referee B1/B2), we pre-specify a joint reading across **four outcome groups** and **three exposure strata**.

### 3.1 Outcome Matrix and Falsifiable Predictions (Primary Direction: Large Cuts)

| Empirical Regime | First-Stage Compliance (`in_band_depth`, `spread`, `spread_ticks`, `cost_q100`) | Substitution (`out_of_band_depth` in `(band, min(band+0.05, 0.10)]`) | Deeper Executable Liquidity (`cost_q500`, `cost_q1000`, `cost_q2500`, `cost_2x_min`, `cost_5x_min`) | Pre-Period Placebo (`[-2.5h, L]` vs `[-5.5h, -3h]`) & Pre-Path (`k = -6..-1`) | Scientific Interpretation |
|---|---|---|---|---|---|
| **A. Compliance-Only / Band Substitution** | `in_band_depth` falls sharply; `spread` / `spread_ticks` / `cost_q100` widen | `out_of_band_depth` **increases** (or is flat while `in_band` drops) | Deep costs (`cost_q1000`, `cost_q2500`, `cost_5x_min`) **unchanged** (null) | Placebo **passes**; pre-path flat near 0 | Quote rewards buy *in-band score compliance* by relocating existing resting depth inside `rewards_max_spread`, not net executable liquidity. |
| **B. Genuine Executable Liquidity Effect** | `in_band_depth` falls; `spread` / `cost_q100` widen | `out_of_band_depth` **also falls** (no offsetting migration outside the band) | Deep costs (`cost_q500`, `cost_q1000`, `cost_5x_min`) **rise significantly** | Placebo **passes**; pre-path flat near 0 | Quote rewards expand net market-making capacity across the book, improving executable depth beyond the touch. |
| **C. Null / Irrelevant Displayed Rates** | No change (both co-primary CIs include 0) | No change | No change | Uninformative (main null) | Displayed rate moves do not materially alter quoting behavior over 1–24 h (e.g., makers ignore noisy displayed rates or pool share offsets). |
| **D. Endogenous Tuning / Pre-Trend** | Moves before `L` | Moves before `L` | Moves before `L` | Placebo **fails** (`fail_main_downgraded_to_descriptive`); pre-path drifts before `L` | Reward cuts respond to pre-existing liquidity/attention shifts (Referee A2); causal interpretation is falsified and downgraded to descriptive. |

### 3.2 Exposure-Type Decomposition (Solving Referee A2 & A4)

Every qualifying large rate event (`|delta| >= $25/day` and `>= 20%`, unchanged `rewards_max_spread` and `rewards_min_size`, prior rate `> 0`) is classified deterministically from raw `/rewards/markets/current` rows by `classify_rate_event`:

1. **`sponsor_change`** — `sponsored_daily_rate` moves by at least `$25/day` and `>= 20%` (even if the native config rolls its daily `start_date` with unchanged native rate). **Cleanest exogenous variation:** third-party sponsor overlays are not set by Polymarket's automated native liquidity-tuning algorithm.
2. **`allocation_replacement`** — `rewards_config` `start_date` changes (or a config row is added/removed) with native rate moving large. Represents discrete batch reallocations rather than continuous drift.
3. **`in_place_drift`** — Same `start_date`, native daily rate modified in place (the 74% majority observed in the accounting audit). Most vulnerable to mechanical or liquidity-reactive tuning; reported separately from replacements and sponsor overlays.

All estimates are reported for `all_clean` plus the three exposure strata (`allocation_replacement`, `sponsor_change`, `in_place_drift`) and for fee-stratum heterogeneity (`fee` vs `no-fee`), gated strictly behind primary activation so no subgroup can leak outcomes before the primary cell activates.

---

## 4. Addressing Remaining Referee Objections in Code

| Objection | Mechanism in `pmliq/watcher_snapshot_study.py` |
|---|---|
| **A5 (Venue-wide reallocation)** | `is_venue_wide_bracket(before, after, threshold=0.25)` excludes any bracket whose total venue `rate_per_day` moves by `>= 25%` up or down. |
| **B3 (Thinning books leaving the cost sample)** | For every cell, `support_diagnostics` reports treated, comparator, and treated-minus-comparator differences for (i) window support, (ii) fillable share, and (iii) defined-outcome share, plus retained vs displayed exhaustion shares. Whenever `|defined_outcome_diff| > 0.10`, `support_diff_exceeds_10pp = True` and `interpretation_status = "printed_not_interpreted_support_diff_exceeds_10pp"`. `lee_trimming_bounds` computes both pooled and bracket-averaged Lee-style non-parametric trimming bounds as labelled secondary sensitivity. |
| **B4 (Asymmetric book truncation)** | Both pre and post windows use identical top-20 watcher snapshots with exact doubled-tick (`SCALE = 10_000`) integer math. Walks distinguish `insufficient_retained_depth` from `insufficient_displayed_depth`; `in_band_depth` and `out_of_band_depth` are `None` whenever the worst retained level does not reach the relevant edge. Costs are never imputed. |
| **B5 (Heterogeneous tick sizes)** | `spread_ticks = (best_ask_tick - best_bid_tick) / market_tick` normalizes spreads by whitelisted `orderPriceMinTickSize`. |
| **B7 (Mirrored YES/NO single-token drop)** | Default requires both YES and NO tokens (`require_both_tokens=True`), reports `single_token_drop_count`, and provides `require_both_tokens=False` as a labelled single-token mirror diagnostic. |
| **C4 (Sponsor moves unseen by contamination screen)** | `material_including_sponsor` and `watcher_contamination_screen` flag any rule change or `$5+` move in native, sponsored, OR total daily rate within `±24h`, closing the 11-event blind spot. |
| **Small-cluster inference (A9, A10)** | **Co-primary:** 95% bracket percentile bootstrap (10,000 draws, seed `20261127`) AND 95% UTC-day percentile bootstrap (10,000 draws, seed `20261211`); non-zero requires **both** to strictly exclude zero (Rule D). **Secondary (labelled):** exact (`G <= 20`) or 100,000-draw MC (seed `20261212`) day-level sign-flip randomization p-value (Rule F), PLUS textbook CR1 day-clustered Student-$t$ interval with `G - 1` degrees of freedom (`day_t_interval`, using pure-stdlib exact `student_t_quantile` verified to `< 1e-13` error against closed forms). |

**Calibration note on Rule E placebo (Referee A10):** Rule E (`|placebo| < day_CI_half_width / 2` and `|placebo| < |main| / 2`) uses the day-clustered CI half-width. During synthetic calibration we verified analytically that when treatment effects are strictly constant across brackets (zero cluster heterogeneity, so `SE(placebo) == SE(main)`), `P(|placebo| > 0.98 * SE(main)) ≈ 33%` under a true null placebo. Under realistic bracket-level dose heterogeneity (e.g., cut sizes varying ±25% across brackets), `SE(main) > SE(placebo)` and Rule E passes reliably while still failing cleanly on genuine pre-trends. This sensitivity should be noted when interpreting any marginal placebo failure on low-variance outcomes.

---

## 5. Implementation Summary

Three self-contained artifacts were created without modifying any existing repository file:

1. **`pmliq/watcher_snapshot_study.py`** (`PIPELINE_VERSION = "watcher-snapshot-study-v1"`, stdlib + NumPy only; no SciPy or Pandas):
   - Blinding & metadata hygiene: `require_unblind_approval`, `load_real_watcher_panel`, `audit_poll_coverage_blind`, `whitelist_gamma_metadata`.
   - Exposure & venue screens: `classify_rate_event`, `material_including_sponsor`, `is_stable_comparator`, `is_venue_wide_bracket`, `watcher_contamination_screen`, `screen_watcher_market`.
   - Exact integer-tick measures: `watcher_state_measures` (spread, `spread_ticks`, `in_band_depth`, `out_of_band_depth`, `cost_q100/500/1000/2500`, `cost_2x_min/5x_min`, `fillable_*`, retained vs displayed exhaustion).
   - Inference & attrition bounds: `bracket_bootstrap_ci`, `day_bootstrap_ci`, `day_sign_flip_pvalue`, `day_t_interval`, `student_t_cdf`, `student_t_quantile`, `lee_trimming_bounds`, `watcher_placebo_check`.
   - Full panel runner & synthetic generator: `run_watcher_study`, `generate_synthetic_watcher_brackets`.
2. **`tests/unit/test_watcher_snapshot_study.py`**: 20 unit and synthetic validation tests covering blinding refusals, blind coverage audit, Gamma allow-listing, exposure classification, 25% venue-wide exclusion, sponsor contamination, exact doubled-tick hand-computed fixtures and top-20 exhaustion, Student-$t$ textbook accuracy (`df = 1, 2, 5, 10, 20, 39`), co-primary bootstraps, exact and MC sign-flip p-values, Lee trimming bounds, strict lifecycle and suppression gating, single-token diagnostics, all four synthetic scenarios, and 25% thinning-book injection.
3. **`research/decisions/2026-12-11-watcher-snapshot-design-upgrade-proposed.md`**: This proposed design record.

---

## 6. Synthetic Verification Results (BLIND DRY RUN — NOT REAL DATA)

All results below were generated by `generate_synthetic_watcher_brackets(scenario, n_brackets=28, n_days=21, treated_per_bracket=3, comparators_per_bracket=16, seed=20261215)` and evaluated by `run_watcher_study(..., synthetic=True, replicates=10_000, sign_flip_draws=100_000)`. All 20 pytest unit tests and `ruff check` passed cleanly.

### 6.1 Four-Scenario Recovery (Primary Cut Direction, `[t0+0.5h, t0+3.5h]` vs `[-2.5h, L]`)

| Scenario | Outcome | Estimate | Bracket 95% CI | UTC-Day 95% CI | Both Exclude 0? | Sign-Flip $p$ (sec.) | Day $t_{20}$ $p$ (sec.) | Placebo Verdict |
|---|---|---:|---|---|---|---:|---:|---|
| **A. `compliance_only`** | `in_band_depth` | `-199.17` | `[-210.32, -187.70]` | `[-208.83, -189.77]` | **Yes** | `0.00001` | `<0.00001` | `pass` |
| | `cost_q100` | `+0.00402` | `[+0.00378, +0.00426]` | `[+0.00383, +0.00422]` | **Yes** | `0.00001` | `<0.00001` | `pass` |
| | `spread_ticks` | `+7.94` | `[+7.50, +8.37]` | `[+7.60, +8.30]` | **Yes** | `0.00001` | `<0.00001` | `pass` |
| | `out_of_band_depth` | **`+196.73`** | `[+184.56, +208.79]` | `[+186.06, +208.48]` | **Yes** (substitution!) | `0.00001` | `<0.00001` | `pass` |
| | `cost_q1000` | **`+0.00000`** | `[-0.00007, +0.00007]` | `[-0.00007, +0.00008]` | **No** (clean null!) | `0.91845` | `0.91647` | `uninformative` |
| **B. `real_liquidity_effect`** | `in_band_depth` | `-238.85` | `[-252.06, -225.35]` | `[-250.30, -227.87]` | **Yes** | `0.00001` | `<0.00001` | `pass` |
| | `cost_q100` | `+0.00571` | `[+0.00525, +0.00617]` | `[+0.00533, +0.00613]` | **Yes** | `0.00001` | `<0.00001` | `pass` |
| | `cost_q500` / `cost_5x_min` | `+0.01395` | `[+0.01304, +0.01485]` | `[+0.01322, +0.01475]` | **Yes** | `0.00001` | `<0.00001` | `pass` |
| | `cost_q1000` | **`+0.01642`** | `[+0.01529, +0.01754]` | `[+0.01551, +0.01741]` | **Yes** | `0.00001` | `<0.00001` | `pass` |
| | `out_of_band_depth` | **`-993.87`** | `[-1047.84, -939.36]` | `[-1040.58, -950.53]` | **Yes** (full withdrawal!) | `0.00001` | `<0.00001` | `pass` |
| **C. `null`** | `cost_q100` | `-0.00000` | `[-0.00006, +0.00006]` | `[-0.00006, +0.00005]` | **No** | `0.92304` | `0.92464` | `uninformative` |
| | `cost_q1000` | `+0.00002` | `[-0.00006, +0.00010]` | `[-0.00006, +0.00010]` | **No** | `0.67025` | `0.66202` | `uninformative` |
| | `in_band_depth` | `-0.73` | `[-3.51, +2.11]` | `[-3.59, +2.36]` | **No** | `0.65881` | `0.64755` | `uninformative` |
| | `out_of_band_depth` | `-1.70` | `[-8.18, +4.93]` | `[-8.37, +5.51]` | **No** | `0.65881` | `0.64755` | `uninformative` |
| **D. `pretrend`** | `cost_q100` | `+0.00320` | `[+0.00314, +0.00326]` | `[+0.00314, +0.00325]` | Yes | `0.00001` | `<0.00001` | **`fail_main_downgraded_to_descriptive`** (`plac = +0.00238`) |
| | `in_band_depth` | `-32.73` | `[-35.51, -29.89]` | `[-35.59, -29.64]` | Yes | `0.00001` | `<0.00001` | **`fail_main_downgraded_to_descriptive`** (`plac = -23.04`) |
| | `out_of_band_depth` | `-97.70` | `[-104.18, -91.07]` | `[-104.37, -90.49]` | Yes | `0.00001` | `<0.00001` | **`fail_main_downgraded_to_descriptive`** (`plac = -69.75`) |

### 6.2 Thinning-Book Attrition Injection (`real_liquidity_effect`, `thinning_prob = 0.25`, `treated_per_bracket = 4`)

- Observed `cost_q100` contrast: `+0.00575` (unthinned ground truth: `+0.00571`).
- Treated-minus-comparator `defined_outcome_share` differential: **`-25.89 pp`** (`support_diff_exceeds_10pp = True`).
- Interpretation status automatically locked to **`printed_not_interpreted_support_diff_exceeds_10pp`**.
- Pooled Lee trimming bounds (`trim_fraction = 0.2589`, trimming higher-support comparators): **`[+0.00555, +0.00600]`**, covering both the observed estimate and the unthinned truth.

---

## 7. Next Actions Required From the Owner (Before Any Unblinding)

1. Decide on the 8 open choices in Section 2 and the proposed manuscript scope narrowing in Section 1.
2. Approve a blind coverage-only run (`audit_poll_coverage_blind`) on stored reward tables + presence/timing indices (zero prices or sizes) to verify snapshot availability and fetch lags before registering the card.
3. Authorize an independent code and methodology review of `pmliq/watcher_snapshot_study.py` and the raw watcher-snapshot panel builder (to be written only after registration).
4. Establish the written lifecycle, news, and interference screen procedure (Referee C1) before any unblinding.
