# Stacked reward-change study: stop rule — 2026-12-11

**Mode:** pre-outcome decision record, written on 11 December 2026 UTC, **before any reward-change event outcome data were opened**. The rule uses counts of windows, days and families only. Gate 0 and Gate 2 remain **OPEN**. This record authorises no outcome read.

**Disposition:** the dates and thresholds are the repository owner's choice of 11 December 2026 ("8 weeks, 24/12/8", round 3 of the [owner decisions record](2026-12-11-owner-decisions-collection-and-design.md)). The owner asked for a rule "in contributing windows, distinct days and themes", and then chose the registered Gamma event family as the theme. Details the owner did not state are listed under "Readings made by this record".

## Rule

1. **What is counted.** Contributing cut windows, as defined in rule A of the [sample-close and inference record](2026-12-11-stacked-sample-close-and-inference.md); their distinct UTC days; and the distinct Gamma event families of their eligible treated cut events. The family is the one the card registers: the Gamma event id when available, otherwise the condition id.
2. **Interim check: Friday 8 January 2027, 00:00 UTC.** The stacked study stops early if it holds **fewer than 8** contributing cut windows or **fewer than 5** distinct UTC days.
3. **Stop date: Friday 5 February 2027, 00:00 UTC.** The stacked study stops unless it holds **at least 24** contributing cut windows, on **at least 12** distinct UTC days, with treated events in **at least 8** Gamma event families.
4. **If the bar is met.** Collection continues toward the read target of 40 contributing cut windows on 20 UTC days. This record sets no later end date. The owner sets one by a new record at that time.
5. **Counts only.** A check uses the counts of item 1 and nothing else. No outcome magnitude, sign or precision may be used to stop, to continue or to extend.
6. **Changing the rule.** A date or a threshold changes only by a new dated record made before the check it changes.

The bar of 8 families at the stop date is lower than the registered minimum of 12 families. The registered minimums still gate the read. A sample can pass the stop date and still be short of them.

## What stopping means

- Collection for the stacked sample ends. Capture dispatches continue only if another registered design needs them.
- No pooled estimate is computed for this study and its outcome data stay closed. The card already says that below the minimum the study reports "collection and eligibility coverage only" and that a smaller pooled estimate is not presented as preliminary evidence.
- The owner then chooses the next step by a dated record. Two candidates exist today and neither is decided here: the watcher-snapshot design, if its card has been registered by then, and a descriptive measurement and design paper (decision D5 in `research/STATUS.md`; CLAUDE.md §11).

## How a check is made

1. A window is counted only when the stored polls cover the 24 hours after its `t0`.
2. The count comes from the panel builder in the estimator's suppressed mode, which prints counts and no outcome magnitude.
3. If the builder does not exist on a check date, `scripts/blind_collection_accounting.py` gives an upper bound from the settings screen. An upper bound below the bar is enough to stop, because the true count cannot be higher. An upper bound at or above the bar proves nothing. At the interim check collection then continues. At the stop date the owner decides by a new record whether to wait for the builder.
4. Each check is written into `research/STATUS.md` with its counts on the day it is made.

## Basis

All figures come from reward settings, roster metadata and Gamma eligibility codes at the 11 December 14:15 UTC poll ([accounting audit](../audits/2026-12-11-stacked-collection-accounting.md), addendum). They are upper bounds: no lifecycle, book-support or cost-support screen is applied.

- **Today.** After the owner's exclusions the upper bound is 1 contributing cut window, with 1 event, 1 family and 1 day.
- **What all-day capture might add.** In the 37 poll pairs of 6–10 December with a final screen status (4.6 days), 3 brackets hold a clean cut in a metadata-eligible market together with at least 8 eligible, stable, clean markets to compare with, and are not venue-wide: 7 December 14:15 → 20:21, 8 December 05:15 → 08:15 and 9 December 14:15 → 19:15. Only the second was captured.
- **Rate.** 3 brackets in 4.6 days is 0.65 a day. The exact 95% Poisson interval is 0.13 to 1.90 a day.

| Count | Days needed at 0.65 a day | At 1.90 a day | At 0.13 a day |
|---|---|---|---|
| 8 windows (7 more) | 11 | 4 | 52 |
| 24 windows (23 more) | 35 | 12 | 172 |
| 40 windows (39 more) | 60 | 21 | 292 |

- 8 January 2027 is 27 days after 12 December 2026, and 5 February 2027 is 55 days after it. At 0.65 a day the upper bound would be about 19 windows at the interim check and about 37 at the stop date.

Four things make the true rate lower than this, or unknown:

1. The brackets counted are three to six hours wide. With hourly polls the same batch falls into one or more one-hour brackets.
2. Hourly polls make the ±24 h screen stricter, because a rate that moves and moves back between two sparse polls is now seen.
3. Eligibility was read from a Gamma archive taken 3 to 18 hours before the bracket, not at its freeze.
4. The period holds five days in one December week. The weeks to the stop date include the holidays.

The number of families in brackets that were not captured is UNKNOWN: the approved Gamma read holds no event id.

## Readings made by this record

These details are the agent's and stand unless the owner changes them before the check they concern:

1. The time of day of both checks (00:00 UTC) and the 24-hour wait before a window is counted.
2. The handling of a check date on which the builder does not exist ("How a check is made", item 3).
3. The section "What stopping means". It restates the card and names candidates. It decides no pivot.
4. Item 6 of the rule.

## Limits

- The rate rests on three brackets. Its interval spans a factor of fifteen.
- A family is a Gamma event id. One product line can hold several families: the excluded 30 November batch held 8.
- The owner made the choices. The agent that wrote the audits wrote this record. Independence is limited (AGENTS.md §1).
