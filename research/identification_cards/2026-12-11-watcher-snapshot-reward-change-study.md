# Identification card (DRAFT): watcher-snapshot reward-change study — 2026-12-11

**Status: DRAFT, not registered.** Written on 11 December 2026 UTC at the repository owner's request ("Draft a new identification card for a watcher-snapshot design, and record it before anyone opens those books"). It becomes a registered card only through an owner decision record that settles the open choices in the last section. Until then **no watcher book snapshot may be opened** for any price, size, spread, depth or cost. This draft closes no gate and authorises no outcome read. Gate 0 and Gate 2 remain **OPEN**.

**State of the data on this date.** The watcher has stored one book snapshot per rewarded outcome token at every poll since 25 November 2026 (`books-<stamp>.json.gz` in the private baseline releases). The count rebuild of 29 November parsed the book files of the first 11 polls for hash checks and for counts of books per poll. No price, size, spread, depth or cost has been computed or printed from any watcher book file. The metadata fetch of this date never requests those files (`scripts/blind_metadata_fetch.py`).

**Relationship to the stacked study.** The [stacked card of 27 November](2026-11-27-stacked-reward-change-event-study.md) stays the registered design and nothing in it changes. This draft uses the same events and the same primary outcome, measured with a different instrument. While the stacked study runs, this design is secondary to it. If the stacked study stops under its [stop rule](../decisions/2026-12-11-stacked-stop-rule.md), the owner may make this design primary by a dated record made before its outcomes are opened. The two designs are reported apart and are never pooled.

## Why a second design

The [collection accounting audit](../audits/2026-12-11-stacked-collection-accounting.md) and the [adversarial review](../audits/2026-12-11-stacked-adversarial-review-proposed.md) of this date found three limits of the stacked design that watcher snapshots avoid:

1. **Coverage.** A capture window exists only where one was dispatched. On 6–10 December, 201 of 209 clean large cuts fell in brackets with no capture. The watcher has a snapshot of every rewarded token before and after each of them.
2. **Like with like.** The stacked design compares one snapshot with the mean of a 60-minute capture, taken with a different depth cut-off. Here both sides are watcher snapshots of the top 20 levels.
3. **A pre-period.** Several polls before `L` give a path before the change, not one state.

What it gives up: a snapshot is one state, not an hour of states; the time of the change is known only to the width of the poll bracket; and it has no trades.

## Question and estimand

Question: after a large cut in a market's displayed daily quote-reward rate, does displayed executable liquidity at the watcher polls one to three hours after detection differ from its level at the last polls before the change, relative to rewarded markets with stable terms in the same bracket?

The estimand is descriptive and associational, as in the stacked card:

1. For each eligible market-event, take the mean of the outcome over the post polls minus its mean over the pre polls.
2. Within a bracket, average those changes over treated markets and over comparator markets, and subtract the comparator mean from the treated mean.
3. Average the bracket contrasts with equal weights.

No treatment effect is claimed. Reward rates may respond to attention and liquidity, and the review found that the native rate of active markets moves at most polls.

## Event definition

An event is a market-by-poll-bracket `(c, L, t0)` exactly as in the stacked card: `L` is the last poll with the old terms, `t0` the first with the new terms, and the change time is unknown inside `(L, t0]`.

A **primary rate event** needs all of the following, each taken unchanged from the stacked card:

- the market is on the rewarded list at both polls, with a positive rate at `L`;
- `rewards_max_spread` and `rewards_min_size` are unchanged;
- the rate moves by at least $25 a day and at least 20% of the rate at `L`;
- no material reward change in the 24 hours before `L` or the 24 hours after `t0`, by the registered function `contamination_screen`;
- the market is an active, non-closed binary YES/NO market with a known fee flag and a 24-hour volume of at least 5,000.

The draft differs from the stacked card as follows:

- **Metadata source.** The stacked card reads market metadata from the roster frozen for the capture. Here it comes from the Gamma archive of the capture shard frozen at the same `t0`. If none exists, it comes from the last archive finished before `L`, provided that archive is at most 24 hours older than `L`. Otherwise the market is ineligible: unknown is never eligible.
- **Whitelisted theme metadata.** In addition to the five eligibility fields already approved, the owner approves the Gamma event/series ID for theme assignment. The theme is the Gamma event family, falling back to the first Gamma tag if the family is unavailable. See the [post-merge owner decision](../decisions/2026-12-11-post-all-day-capture-owner-decisions.md#sample-and-metadata). This is not approval to open any watcher book.
- **No roster cap.** Every eligible primary rate event of a bracket is used. The cap of 20 treated markets and of 3 per family belongs to capture slots and does not apply.

Cuts are the primary direction. Increases are reported apart and are never sign-flipped into cuts. A bracket that is venue-wide under the owner's 25% rule of 11 December 2026 is excluded.

## Comparators

A comparator for a bracket is on the rewarded list at both polls, meets the same metadata rule, has unchanged `rewards_max_spread` and `rewards_min_size`, moves by less than $5 a day in the bracket, passes the same ±24 h screen, is not a treated market of the bracket, and shares no Gamma event family with any primary rate-event candidate of the bracket.

Every such market is used, with equal weight. A bracket with fewer than 8 comparators gives no contrast.

## Polls and measurement

- **Hourly period only.** The study sample holds events whose `t0` lies after the watcher began polling every hour (pull request #40). Before that, polls were one to six hours apart, and irregular before 6 December. The already-observed batches may be described separately as **sparse-poll** but are not pooled with the hourly sample.
- **Pre polls.** The polls taken in the 2.5 hours up to and including `L`: three polls on the hourly schedule.
- **Post polls.** The polls taken from 0.5 to 3.5 hours after `t0`: three polls on the hourly schedule. The snapshot at `t0` itself is not used, because the change may have happened seconds before it.
- **Support.** A token is supported in a window when at least 2 of its 3 polls hold a valid, two-sided, uncrossed state. A market needs both tokens supported in both windows. Unsupported is missing, never zero, and nothing is carried forward.
- **Primary outcome.** The market average of the side-specific book-walk costs `C_buy(Q)` and `C_sell(Q)` at `Q = 100` shares, in price units and before fees, from the retained top 20 levels per side. When the walk runs out of retained levels the cost is missing for that state. The share of states with a defined cost is reported beside every estimate, for treated and comparator markets.
- **Secondary outcomes.** Quoted spread; the fillable share at `Q = 100`; displayed depth inside the reward band when the retained levels reach the band's edge.
- **Tokens.** Both outcome tokens are measured. YES and NO books are never summed. Market values average token values.
- **Timing fields.** A snapshot is used only if its file carries the reward-fetch and book-fetch times. The seconds between the two fetches of the `L` poll are reported as the residual window in which the baseline may already be affected.
- **Longer horizons, secondary.** The same change measured to the polls 6 to 12 hours and 18 to 24 hours after `t0`. Both lie inside the 24 hours in which the terms are screened as stable.
- **Screens.** Lifecycle, news and interference screens must be complete for every contributing market before any outcome read. No procedure for them is written yet.

## Missing books

A book that thins out leaves the cost sample. For every estimate the treated-minus-comparator difference is reported for three rates: window support, the fillable share and the defined-cost share. If the defined-cost share differs by more than 10 percentage points between the groups, the cost contrast is printed but not interpreted.

## Minimum sample, aggregation and inference

- **Minimums.** As in the stacked card, with the bracket as the cluster: 24 brackets, 60 eligible treated market-events, 12 Gamma event families, at least 8 comparators in every contributing bracket, and complete screens. Below the minimum only coverage counts are reported.
- **Estimate.** The unweighted mean of bracket contrasts.
- **Intervals.** The two co-primary intervals of the [sample-close and inference record](../decisions/2026-12-11-stacked-sample-close-and-inference.md): a 95% percentile bootstrap over brackets and one over UTC days of `t0`, 10,000 replicates each. A contrast is called different from zero only when both exclude zero. The sign-flip check of that record is a labelled secondary report.
- **Placebo.** The same contrast between two windows that both lie before the change: the polls from 5.5 to 3 hours before `L`, against the pre polls. It is judged by rule 1 of the pre-unblinding decisions as amended by the sample-close and inference record.
- **Path.** The bracket contrast at each poll from 6 hours before `L` to 6 hours after `t0`, as a figure. It is descriptive.
- **Robustness, labelled.** Comparators restricted to the fee stratum of the treated markets; treated changes averaged within a Gamma event family first; baseline mids outside `[0.05, 0.95]` dropped.

## What would stop this design

- Too few tokens have snapshots at the polls needed, or the top 20 levels too often fail to fill 100 shares.
- The placebo fails, or the pre-period path shows treated and comparator markets already diverging.
- The registered minimums cannot be reached in a planned time. No stop date is proposed here.

## Open choices for the owner before registration

1. **Role.** Secondary to the stacked study, as drafted, or a replacement for it.
2. **Period (resolved).** The hourly period alone is the sample; the already-observed batches are not pooled.
3. **Windows.** Three-poll means, as drafted, or single snapshots at `L` and at the first poll at least one hour after `t0`.
4. **Population.** The metadata rule of the stacked card, as drafted, or every rewarded market with supported books. The second needs no Gamma archive and uses no volume figure that may postdate the change.
5. **Outcomes.** Whether to add costs at 500 and 1,000 shares and a depth measure outside the reward band. The review argues that at 100 shares the cost is close to the quoted half-spread, which the reward formula pays for.
6. **Minimums, target and stop date** for this design.
7. **Metadata fields (resolved).** The Gamma event/series ID is approved for theme assignment, with the first Gamma tag as fallback.
8. **A coverage-only read.** Whether to count, before registration, how many tokens have a snapshot at each poll. Such a count must print presence and timing fields only, never a price or a size.

## Limits

- One agent drafted this card on the day it wrote the audits it cites. It is not reviewed. Independence is limited (AGENTS.md §1).
- No literature was searched for this draft.
- The counts quoted are upper bounds from reward settings and Gamma eligibility codes. Snapshot coverage is UNKNOWN until a coverage-only read is approved.
