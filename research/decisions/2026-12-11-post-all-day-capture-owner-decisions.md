# Owner decisions after all-day capture merge — 2026-12-11

**Mode:** pre-outcome decision record. No watcher books, capture outcome tables,
trades or receipts were opened. Gate 0 and Gate 2 remain **OPEN**. This record
does not authorize an outcome read, register the draft watcher design or change
the registered stacked parameters.

## Sample and metadata

- **Watcher-snapshot draft.** The already-observed batches are not pooled. The
  hourly period alone is the study sample; the earlier batches can be described
  separately. The owner approves the Gamma event/series ID as a whitelisted
  metadata field on the [draft card](../identification_cards/2026-12-11-watcher-snapshot-reward-change-study.md).
  Theme is the Gamma event family, with the first Gamma tag as the fallback.
  The approval does not extend to watcher books or other outcome data.
- **Registered stacked design.** Windows from the hourly period are primary,
  from the actual hourly cutover under [PR #40](2026-12-11-capture-every-poll-all-day.md),
  not from a presumed merge-time boundary. Report the earlier eight-poll period
  separately and pool it with the hourly period only as a labelled sensitivity,
  subject to the existing exclusions and screens. The ±24 h screen is unchanged;
  the periods have different poll resolution. Only hourly-period contributing
  windows count toward the primary sample, its read target and stop checks.

## Confirmed inference and stopping

The four readings in the [sample-close and inference record](2026-12-11-stacked-sample-close-and-inference.md#readings-made-by-this-record)
are confirmed as written:

1. The daily count at 00:00 UTC and the 24-hour wait for post-`t0` poll coverage.
2. The day bootstrap replicate (sum of contrasts divided by the number of drawn
   windows), its seed and its scope.
3. Placebo informativeness requires both co-primary intervals to exclude zero;
   the margin uses only the day-clustered interval.
4. The sign-flip enumeration limit, draw count, seed, tie rule and duty to
   disclose disagreement as specified in rule F.

The earlier confirmations of rule 1 item 8 and amendment A item 4 in the
[pre-unblinding record](2026-12-11-stacked-pre-unblinding-decisions.md) also stand.
The [stop rule](2026-12-11-stacked-stop-rule.md) is the **8-week, 24/12/8**
package as written: stop on 5 February 2027 at 00:00 UTC unless there are at
least 24 contributing cut windows on at least 12 UTC days and in at least
8 registered Gamma event families. The 8 January interim check (8 windows
on 5 UTC days) and the 40-window/20-day first-read target remain unchanged.
The watcher's first-tag fallback does not change the registered stacked family rule.

## Public capture-dispatch issues

New public `reward-change` issues report aggregate counts only. Do not publish
condition IDs or reward terms. The capture continues to use the private change
log; this decision does not authorize redistribution or revisit past issues.
