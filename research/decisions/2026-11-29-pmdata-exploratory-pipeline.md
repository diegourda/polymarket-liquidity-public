# PMData exploratory historical-book pipeline — 2026-11-29

**Mode:** exploratory. Not preregistered, not part of Gate 0, Gate 1 or the stacked reward-change study, and not evidence for any reward or fee effect.
**Authority:** Diego's 2026-11-27 request for a historical order-book pipeline with an exploratory microstructure analysis, within the [SRC-015 widening](2026-11-21-src015-scope-widening.md) ("PMData free tier for historical books": free only, internal analysis only, no raw redistribution). Choices below were made by the implementing session under Diego's standing delegation.

## What was acquired

- Source: PMData V1 Parquet API, free account (SRC-029 in the source registry). Free tier serves Polymarket days older than 21 days; 600 lifetime downloads, then 50 per month.
- Frozen sample: [`configs/pmdata/exploratory-20261105.json`](../../configs/pmdata/exploratory-20261105.json), frozen before any PMData book or trade file for these markets was opened. 24 binary Yes/No markets (12 in the Gamma `feesEnabled=true` frame, 12 in the `false` frame, as read on 2026-11-29), UTC dates 2026-11-05 and 2026-11-06, `l2` for both outcomes plus `trades`.
- Exclusions: every condition id appearing in the registered reward-change study rosters and manifests (release assets `reward-change-captures-raw`, `public-postchange-20261123-raw`, `reward-baselines-202611-raw`), the 48-hour pilot roster and `research/` records (271 ids; SHA-256 in the sample file). The dates are 17 days before the 23 November window, so no study market or window is used.
- Downloads: 144 requested, 139 files (30,992,883 bytes), 5 trade-file 404s (no trades that day; no quota used). 139 of 600 free quota units spent.
- Raw storage: private pre-release [`pmdata-exploratory-20261105-raw`](https://github.com/diegourda/polymarket-liquidity-data/releases/tag/pmdata-exploratory-20261105-raw) with the tar, its SHA-256 (`a550906d…5d79`) and the per-file download manifest (URL without key, HTTP status, bytes, SHA-256, ETag, retrieval time). Nothing raw is in git.

## Verification of the source before use

| Check | Result |
|---|---|
| Coverage | Catalog (5,361,620 market rows) lists all 24 markets recorded on both dates; 144/144 L2 files present, 43/48 trade files (404 = no trades). |
| Timestamps | Exchange `timestamp` and PMData `local_timestamp`, µs. Receive lag median 3.2–4.9 ms per file, p99 22–373 ms, no negative lag, no time regressions. |
| Ordering | Files replayed top to bottom as documented; never re-sorted. |
| Completeness | No sequence numbers, so feed outages cannot be told from quiet books. Longest row gap per file: median 221 s, max 2,320 s; 20 of 96 files' gaps over 600 s fall in one thin market. Reconstruction is checked against the exchange's own `best_bid`/`best_ask` on every `price_change`: 712 mismatches in 2,107,554 checks (0.034%); states after a mismatch are invalid until the next `book` snapshot (322 resyncs). 97.2% of 10-second states valid; 0 crossed states. |
| Outcome mapping | The `?outcome=No` book equals the mirrored Yes book (`no_bid = 1 − yes_ask`) in 100% of 316,750 jointly valid states, as PMData documents; it carries no independent information. Trade files spell outcomes in lower case (`yes`/`no`), unlike the docs. |
| License / scope | PMData Terms §6–7: no redistribution, publication or sharing of raw data; derived outputs (charts, statistics) may be shared if they cannot substitute the service. The free tier's licence class is not stated; the Plus licence is personal research, not on behalf of a company. The raw release is private and must not be made public or shared beyond the account holder. Whether a private repo with collaborators counts as "making the Data available to others" is unresolved and is a risk to note, not a clearance. |

## Limits on interpretation

- The fee flag is the 2026-11-29 Gamma value, a sampling frame only. Public data show no per-fill fees, rebates or maker/taker identities; `side` is the WebSocket aggressor field, a proxy.
- Selection used still-open markets with Gamma `volumeNum ≥ 50,000` swept on 2026-11-29 (survivorship), ranked by lifetime volume.
- Five markets have empty bid books on the Yes side (price floor long shots) and enter no spread or cost statistic; one fee-frame market (UCL Shakhtar Donetsk) has 168,518 of 170,214 trades, so trade measures are reported market-equal.
- Measures are descriptive and carry no causal or reward interpretation.
