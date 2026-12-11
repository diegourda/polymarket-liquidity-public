# Stacked reward-change study: sample close, day-clustered interval and sign-flip check — 2026-12-11

**Mode:** pre-outcome analysis decision record, written on 11 December 2026 UTC, **before any reward-change event outcome data were opened**. Its inputs are the [27 November identification card](../identification_cards/2026-11-27-stacked-reward-change-event-study.md), the [40-window target decision](2026-12-02-stacked-target-40-windows.md), the [pre-unblinding decisions](2026-12-11-stacked-pre-unblinding-decisions.md), the [collection accounting audit](../audits/2026-12-11-stacked-collection-accounting.md) with its addendum (reward settings, roster metadata and Gamma eligibility codes only) and synthetic power cells. Gate 0 and Gate 2 remain **OPEN**. This record authorises no outcome read.

**Disposition:** the choices are the repository owner's, given on 11 December 2026 and logged in the [owner decisions record](2026-12-11-owner-decisions-collection-and-design.md). This is the record the owner asked for when he said "nothing gets unblinded until decision 1 has its own record". Where this record had to fix a detail the owner did not state, the detail is listed under "Readings made by this record".

## What does not change

- Every registered parameter of the card: the $25 a day and 20% thresholds, the ±24 h settings screen, the 60-minute window, Q = 100, 75% checkpoint support, and every roster, comparator and activation rule.
- The registered minimums: 24 event-window clusters, 60 eligible treated market-events, 12 market-family clusters, 8 eligible comparators in each contributing window, and complete lifecycle, news and interference screens.
- The point estimate: the unweighted mean of window contrasts.
- The registered interval: the 95% percentile bootstrap over event-window clusters, 10,000 replicates, seed 20261127. It is still computed and still printed.
- Cuts stay the primary direction. Increases are reported apart and are never sign-flipped into cuts.
- Rules 1, 2, 4, 5 and 6 and amendment A of the pre-unblinding decisions, except as rule E below amends rule 1.

Rule 3 of the pre-unblinding decisions said that the registered interval is the only interval, and that the rule "must be revisited by a new pre-outcome record" if the read has materially fewer than 40 contributing windows. This record is that revision. The registered interval stays. It is no longer the only interval.

## Why

1. **Completed captures are not contributing windows.** Captures arrived at about three a day on 6–11 December. Under the registered settings screen, and after the owner's exclusions, the upper bound at the 11 December 14:15 UTC poll is one contributing cut window.
2. **Windows cluster by day.** One venue decision can touch several poll brackets of a day. With hourly capture a day can hold up to 24 windows. The registered bootstrap treats each as independent.
3. **Few clusters make a percentile interval too narrow.** For a mean of G independent normal clusters, a nominal 95% percentile bootstrap rejects a true null in 8.7% of samples at G = 12, 7.1% at G = 20, 6.8% at G = 24 and 6.0% at G = 40 (`scripts/stacked_power_roster_cells.py`, closed form).

## Rule A — progress is counted in contributing windows

1. Progress toward a minimum or a target is counted in **contributing windows** only. A contributing window satisfies every card rule for the direction being estimated, passes the lifecycle, news and interference screens, is not on the exclusion list (`configs/stacked/window_exclusions.json`) and is not venue-wide under the owner's 25% rule.
2. Dispatches, completed captures and poll brackets are collection facts. They are never reported as progress toward a read.
3. Until the panel builder exists, only an upper bound can be stated, from the settings screen. It must be called an upper bound.
4. The **day** of a window is the UTC calendar date of its `t0` poll.

## Rule B — read target and sample close

1. **Read target.** The first pooled cut-direction read needs at least **40 contributing cut windows on at least 20 distinct UTC days**, with every registered minimum met. The 40 comes from the 2 December decision. The 20 days are new.
2. **Daily count.** Once a day, at 00:00 UTC, contributing windows are counted. A window is counted only when the stored polls cover the 24 hours after its `t0`.
3. **Close.** At the first daily count that meets the read target, the sample closes. It holds exactly the contributing windows of that count. Later windows do not enter the first read.
4. **Blind count.** The count comes from the estimator in its suppressed mode, which prints status, window counts and screen counts and no outcome magnitude (amendment A). No estimate, interval or per-window contrast may be seen before the close is recorded.
5. **Record of the close.** A dated decision record lists the window ids of the closed sample and the SHA-256 of the exclusion file. It is written before unblinding is approved.
6. **Reading earlier.** A read with fewer than 40 windows or fewer than 20 days needs a new pre-outcome decision record, as the 2 December decision already requires.
7. **Stopping.** The [stop rule](2026-12-11-stacked-stop-rule.md) sets when collection for this study ends without a read.

## Rule C — the day-clustered interval, co-primary

1. **Estimate.** Unchanged: the mean of the window contrasts `c_w` over the `N` contributing windows.
2. **Clusters.** The `G` distinct UTC days of rule A.4.
3. **Resampling.** Draw `G` days with replacement. A drawn day brings all its windows, once for each time it is drawn. The replicate is the mean of the window contrasts over all windows drawn: the sum of their contrasts divided by their number.
4. **Interval.** 10,000 replicates with seed **20261211**. The interval runs from the 2.5th to the 97.5th percentile of the replicates, with the same percentile method as the registered interval (NumPy `linear`).
5. **Scope.** It is computed for every cell that reports the registered interval.
6. **Printed beside it.** `G`, and the smallest, median and largest number of windows on a day.

When every day holds one window, the day clusters are the window clusters, and the two intervals differ only by their seeds.

## Rule D — how the two intervals are read

1. The registered window-clustered interval and the day-clustered interval are **co-primary**. Both are always printed.
2. A main contrast is called **different from zero only when both intervals exclude zero**. An endpoint exactly at zero counts as including zero.
3. Otherwise the contrast is reported as not distinguishable from zero.
4. No third interval may take the place of either.

## Rule E — the placebo rule uses the day-clustered interval

Rule 1 of the pre-unblinding decisions is amended in two places. Its thresholds do not change.

1. **Margin.** `half_width` is half the width of the **day-clustered** interval of the main cell. The placebo still passes only if |placebo| is below half of that `half_width` and below half of |main estimate|.
2. **Informative main.** `main_significant` is true when the main estimate is not zero and the main contrast is different from zero under rule D.
3. Everything else in rule 1 stands: the scope, the strict inequalities, the reported fields, the consequence of a failure, and the fact that neither an uninformative nor a non-evaluable check is ever a pass.

## Rule F — sign-flip check, a labelled secondary report

This is the labelled small-sample report of round 1, decision 6.

1. **Day sums.** For each day `d`, `S_d` is the sum of the contrasts of its windows. The statistic is the point estimate, `T = (sum of S_d) / N`.
2. **Reference values.** `T*(e) = (sum of e_d × S_d) / N`, where each `e_d` is +1 or −1.
3. **Enumeration.** If `G` is at most 20, all `2^G` sign vectors are used and `p` is the share of them with |T*| at least |T|.
4. **Sampling.** If `G` is above 20, 100,000 sign vectors are drawn with seed **20261212**, and `p = (1 + number with |T*| at least |T|) / 100,001`.
5. **Ties.** |T*| counts as at least |T| when it is within 1e-12 × max(1, |T|) of it.
6. **Printed.** The two-sided `p`, `G`, and the smallest value `p` can take, which is `2 / 2^G` under enumeration.
7. **What it tests.** The check is exact when the day sums are independent and each is symmetric about zero. It is not a test of the same null as the intervals.
8. **Role.** It is labelled "sign-flip check (secondary)". It never replaces a co-primary interval and cannot make a contrast different from zero. If both intervals exclude zero and `p` is 0.05 or more, the write-up prints `p` beside the estimate and says that the small-sample check does not agree.
9. **Scope.** The primary cell (cuts, C(100), main specification) and every other activated main cell.

No source is cited for this check. A paper may be cited for it in the manuscript only after its citation is verified (AGENTS.md §10).

## Readings made by this record

The owner chose the rules. These details are the agent's and stand unless the owner changes them before any outcome is opened:

1. The daily count at 00:00 UTC and the 24-hour wait in rule B.2 and B.3.
2. The replicate in rule C.3, its seed, and the scope in rule C.5.
3. In rule E.2, `main_significant` follows rule D, so it needs both intervals. Read alone, the owner's sentence on the placebo could mean the day-clustered interval only. The reading here can turn a pass or a fail into "uninformative". It cannot create a pass.
4. The enumeration limit, the number of draws, the seed and the tie rule in rule F, and the wording duty in rule F.8.

## Not implemented yet

`pmliq/stacked_event_study.py` (`stacked-event-study-v2`) computes the registered interval only. Before any read:

- rules C to F are implemented with synthetic tests, the pipeline version changes, and the synthetic dry run is regenerated;
- the panel builder gives each window its `t0` date, applies the exclusion file and the venue-wide rule, and supplies the blind daily count;
- a reviewer who did not write the code checks both.

## File hashes

SHA-256 of the committed (LF) content. No third-party timestamp has been made yet; the owner accepted one before any read (round 1, decision 17).

| File | SHA-256 |
|---|---|
| Card as registered on 27 November 2026 (the first 12,168 bytes of the card file) | `c13efbd7a77e4aa7b0306a20fd34adb46167e640973ad1884001f46e2f2688cd` |
| `research/decisions/2026-12-02-stacked-target-40-windows.md` | `9e948523c5893b48c2d641c32417def6424649d239191005423b65d243516ec2` |
| `research/decisions/2026-12-11-stacked-pre-unblinding-decisions.md` | `14ae71d81cc90baa937ce91bba985f27fd5fa64edd6747698a72321706e86b76` |
| `configs/stacked/window_exclusions.json` | `215f85cd626e0c99ad038f82c15c65d31e406f3f1b1f1fbc1b46875e09cb43fe` |
| `research/decisions/2026-12-11-stacked-stop-rule.md` | `d604491151a6d520e268bcc67e701a28cd563e9ca96aa866c0641c2c80313e19` |

## Limits

- A UTC day is a rough cluster. It splits two windows on either side of midnight and joins unrelated windows of one day. A venue decision can also span days.
- The 40-window and 20-day targets rest on synthetic power in SD units. No variance in price units is available, and the owner chose not to estimate one from PMData.
- Once pull request #40 is merged the watcher polls hourly. The ±24 h screen then sees 24 poll pairs a day instead of 8, so windows before and after the change are screened at different resolution. How the two periods are reported is not decided here.
- Rule 1's false-failure rate under a true null is still UNKNOWN.
- The owner made the choices. The agent that wrote the audits wrote this record. Independence is limited (AGENTS.md §1).
