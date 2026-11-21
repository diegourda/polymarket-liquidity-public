# January 2026 maker-rebate pool: official-source verification

**Review date:** 21 November 2026 UTC. **Status:** Conditional research lead, not an accepted single-policy experiment. Gate 0 remains OPEN.

OBJECTIVE: Check the four conditions in the manuscript's January Q2 verdict for 9–18 January 2026.
SCIENTIFIC DEPENDENCY: A published category rule is not market-level activation or an observed charge; unchanged documentation is not evidence of unchanged implementation.
FILES READ: `policy_ledger.csv` (MR-001, MR-002, TF-001), `source_registry.md` (especially SRC-006/024), the S1 card, manuscript definitions/methods, and the earlier external `~/work/event_evidence.md` digest. These guide discovery, not independent corroboration.
PROPOSED CHANGE: Record evidence and proposed corrections here; do not edit ledger/registry rows or construct treatment.
DATA PROVENANCE: Official Polymarket documentation and Wayback captures; four bounded Gamma metadata lookups listed below. No trades, books, receipts, account data, or outcome calculations acquired.
ACCEPTANCE TESTS: Distinguish published dates from rollout; document URLs/access dates; retain unknowns; rebuild manuscript and run unit tests.
EXPECTED OUTPUTS: This memo and a manuscript cross-reference, with no change in verdict.
RISKS: Retrospective text, missing captures, mutable metadata, fee-unit ambiguity and missing historical depth. This is a single-agent source review, not independent scientific sign-off.

**Labels:** **VERIFIED (published)** means the inspected official text says the stated thing, not that production implemented it. **SUPPORTED** denotes an inference consistent with those sources but not established by them. **UNKNOWN** denotes an unresolved condition. Bracketed source keys refer to the table below; access date for every entry is **2026-11-21 UTC**.

## (a) Per-market activation and affected contracts

**VERIFIED (published):** The 6 January developer captures say Polymarket “has enabled taker fees on 15-minute crypto markets,” with daily USDC rebates for filled resting maker orders. They already say “Currently, 100% of collected fees are redistributed as maker rebates” [J1a/J1b]. Thus 9 January is a listed rebate-period start, **not verified program inception**. The 8 and 12 January fee pages repeat the same class-level scope [J2a/J2b]. The later changelog dates enablement to 5 January, without a clock time [J3].

**VERIFIED (published):** The 22 January developer page lists “Jan 9 – Jan 11, 2026 (Until Sunday Midnight UTC)” at 100% and “Jan 12 – Jan 18, 2026” at 20%; calculation is proportional to “executed maker volume in each eligible market” [J4]. **SUPPORTED:** These are the intended consecutive high/low pool periods. **UNKNOWN:** The exact first/last affected fill, second period's timezone, and actual first distribution under either rate. Archive timestamps are observation times of documentation, not deployment times.

**UNKNOWN:** A complete underlying list, condition/token IDs, per-contract fee/rebate activation timestamps, exceptions, and whether all recurring contracts in the class participated throughout 9–18 January. The inspected period documents give the class, not an exhaustive market roster. Their example token IDs and `fee_rate_bps: 1000` payloads are not identified contract evidence. The instruction to fetch rates dynamically explicitly says different markets may have different rates [J1a/J1b/J4].

**VERIFIED (request results):** Four candidate-slug metadata checks for BTC, ETH, SOL and XRP each returned HTTP 200 with `[]` [M1–M4]. These names are lookup candidates, not a verified eligible-underlying list. No condition ID or fee field was returned. Empty lookup results do **not** establish that the contracts never existed or were fee-free. No pagination, alternate-slug search, fee lookup or further market API request followed.

**UNKNOWN / evidence still needed:** A dated official eligible-contract roster or archived per-token settings for both outcomes and each recurring slot, joined to conditions and actual activation evidence. A present-day metadata response alone would not supply the historical fee/rebate path. A future approved lookup would first need an independently verified market slug/ID; any broader historical enumeration needs separate authorization.

## (b) Taker charges across the two periods; 19 January weighting

**VERIFIED (published):** The 6 January technical page prints `F = C × 0.25 × [p(1−p)]^2`, with C shares and p price, and explicitly makes the curve parameters subject to change [J1a/J1b]. Its separate `feeRateBps=1000` example is a signed-order/API field, not a flat realized charge of 10% or a demonstrated conversion to the printed coefficient. The 22 January page's fee table states a maximum effective rate of 1.56% at p=0.5, the same fees for buying/selling, and warns: “The fee rate may vary by market or change over time” [J4]. Fees are described as taker fees funding maker rebates; the filled resting order receives the maker incentive, not the taker [J1/J4].

**SUPPORTED, not verified stable:** The contemporaneous 8 and 12 January fee pages have the same substantive class-level description [J2a/J2b]. This was a check against the hypothesis that the scope page documented a simultaneous change on 12 January: it does not. But neither page supplies a formula, activation list or within-window rate history. The 6 January equation and 22 January table bracket, rather than observe, the target periods. They cannot establish unchanged gross or net taker charges throughout 9–18 January.

**VERIFIED (later published terms), UNKNOWN (January implementation):** The 20 February fee guide repeats coefficient 0.25 and exponent 2, says buy fees are collected in shares and sell fees in USDC, and labels its table cash amounts in USDC [J5]. The displayed equation omits the extra p used in the same day's maker-program capture: `fee_equivalent = C × p × feeRate × [p(1−p)]^exponent` [J6]. The existing S1 February table audit distinguishes these units; it does not validate January collection. Do not silently interpret F as USDC, backdate the February asset convention, or claim constant effective charges from a shared printed coefficient. January order-side debits, rounding, refunds, payment asset and deployed formula remain **UNKNOWN**; no receipts were fetched.

**VERIFIED (published chronology):** The 20 February maker schedule dates **20%, fee-curve weighted** 15-minute crypto rebates to **19 January**. It allocates the market pool in proportion to each maker's fee-equivalent contribution [J6]. This is a maker-allocation change, **not evidence of a change in the taker fee curve**. The changelog labels 16 January as a documentation update covering volume versus fee-curve weighting; 11 February describes per-market calculation [J3]. Yet the 22 January capture still says executed-volume weighting [J4]. **UNKNOWN:** Whether the later 19 January date governed production, the precise switch time, and which allocation actually applied on 16–18 January. Neither 16 January nor 19 January is independently verified as a technical cutover.

## (c) Quote-reward stability on those markets

**VERIFIED (published):** The 22 January liquidity-rewards page describes resting-order scoring, quadratic distance scores, market-specific maximum spread/minimum size, per-market reward amounts and daily midnight-UTC distribution. It says those cutoffs and epoch allocations can be read with market objects [J7]. This is a separate quote incentive from filled-maker rebates. Current market-details documentation likewise exposes separate fee schedule/rebate and liquidity-reward configurations [J8].

**UNKNOWN:** Whether any identified 15-minute contracts had positive quote rewards on 9–18 January, or whether allocations, cutoffs, scoring, eligibility or program overlap were constant. A post-window generic methodology does not establish historical per-condition settings; neither a missing reward record nor absence of a changelog announcement establishes zero rewards or stability. The earlier rewards-overview URL's 8 January capture is a **soft 404**, not a pre-period rulebook [X1].

**UNKNOWN / evidence still needed:** Dated condition-level reward allocations and their start/end times, minimum size/maximum spread and applicable scoring revisions for both periods, including explicit zero configurations where relevant. No reward API was called; current fields cannot certify the historical path.

## (d) Historical order books versus trades/price histories

**VERIFIED (published interface):** The 18 January “Historical Timeseries Data” page documents `/prices-history`, whose response is a series of `t` and `p`, not bid/ask price-level quantities [J9]. Current CLOB `/book` documentation accepts a token ID but no historical time selector [J10]. The prediction-market stream documents live `book` and `price_change` events, not a January replay service [J11]. These are prediction-market sources; a similarly named US/perpetuals book endpoint would not establish International CLOB coverage.

**UNKNOWN, not demonstrated obtainable:** No reviewed official source offers a public historical multi-level book archive covering the target contracts at the needed resolution. This is not proof none exists. Price histories and executed trades do not reconstruct resting depth, unexecuted/cancelled orders or executable cost of a fixed-size marketable order. A live stream now cannot backfill January. SRC-006's present public maker/date rebate read is an accounting lookup, not a historical order-book service; it does not promise January coverage [J12]. It was not called.

**UNKNOWN / evidence still needed:** An official archive or official access commitment covering each condition and both outcome tokens, multi-level price/size states, timestamps and gaps, adequate depth for the reference order and prespecified slot/time-to-expiry matching. The current manuscript sets Q=100 shares and Δmax=30 s, not a guarantee about historical availability. Applying its two-clock rule would additionally require compatible exchange and receipt timestamps; no archived source here establishes those clocks. Observation cadence alone cannot certify state validity. The S1 card's third-party archive lead is outside this task's source restriction and is not verified or relied on here. No books, trades or price series were pulled.

## Sources and access record

All entries below were accessed **2026-11-21 UTC**. Archive links use the raw `id_` replay. “None used” means no archive was consulted for that current source, not that no capture exists. J1 denotes both J1a and J1b. Current schemas are evidence about documented access now, not January rollout.

| Key | Official URL | Archive URL / capture used | Evidence / limitation |
|---|---|---|---|
| J1a | https://docs.polymarket.com/developers/market-makers/maker-rebates-program | https://web.archive.org/web/20260106022033id_/https://docs.polymarket.com/developers/market-makers/maker-rebates-program | 6 Jan 02:20:33 UTC; class, formula, volume weighting, already 100% pool. |
| J1b | https://docs.polymarket.com/developers/market-makers/maker-rebates-program | https://web.archive.org/web/20260106155509id_/https://docs.polymarket.com/developers/market-makers/maker-rebates-program | 6 Jan 15:55:09 UTC; same substantive terms. |
| J2a | https://docs.polymarket.com/polymarket-learn/trading/fees | https://web.archive.org/web/20260108045112id_/https://docs.polymarket.com/polymarket-learn/trading/fees | 8 Jan scope page, no rate history. |
| J2b | https://docs.polymarket.com/polymarket-learn/trading/fees | https://web.archive.org/web/20260112093240id_/https://docs.polymarket.com/polymarket-learn/trading/fees | 12 Jan scope page, no rate history. |
| J2c | https://docs.polymarket.com/polymarket-learn/trading/fees | https://web.archive.org/web/20260122070830id_/https://docs.polymarket.com/polymarket-learn/trading/fees | 22 Jan; same substantive scope, still no rate history. |
| J3 | https://docs.polymarket.com/changelog | https://web.archive.org/web/20260220045929id_/https://docs.polymarket.com/changelog | Actual capture returned when requesting 20260220115750; Jan 5/16, Feb 11/12 entries. |
| J4 | https://docs.polymarket.com/developers/market-makers/maker-rebates-program | https://web.archive.org/web/20260122073220id_/https://docs.polymarket.com/developers/market-makers/maker-rebates-program | Published pool calendar, volume weighting, fee table. |
| J5 | https://docs.polymarket.com/trading/fees | https://web.archive.org/web/20260220174509id_/https://docs.polymarket.com/trading/fees | Later curve/collection documentation, not January implementation. |
| J6 | https://docs.polymarket.com/market-makers/maker-rebates | https://web.archive.org/web/20260220115335id_/https://docs.polymarket.com/market-makers/maker-rebates | Dates fee-weighted pool allocation to Jan 19. |
| J7 | https://docs.polymarket.com/developers/market-makers/liquidity-rewards | https://web.archive.org/web/20260122064111id_/https://docs.polymarket.com/developers/market-makers/liquidity-rewards | Post-window generic quote rules; no contract panel. |
| J8 | https://docs.polymarket.com/market-data/market-details | None used | Current fee/reward field documentation only. |
| J9 | https://docs.polymarket.com/developers/CLOB/timeseries | https://web.archive.org/web/20260118080101id_/https://docs.polymarket.com/developers/CLOB/timeseries | Price/time schema, not historical depth. |
| J10 | https://docs.polymarket.com/api-reference/market-data/get-order-book | None used | Current `/book` parameters/schema; no time selector. |
| J11 | https://docs.polymarket.com/market-data/websocket/market-channel | None used | Current prediction-market stream, not retrospective replay. |
| J12 | https://docs.polymarket.com/programs/maker-rebates | None used | Current SRC-006 lineage; date/maker accounting read, no January coverage promise. Also fetched via legacy `/developers/market-makers/maker-rebates-program`, which serves current rules. |
| X1 | https://docs.polymarket.com/developers/rewards/overview | https://web.archive.org/web/20260108092108id_/https://docs.polymarket.com/developers/rewards/overview | HTTP 200 “Page Not Found”; excluded as rule evidence. |

**Discovery and limits (VERIFIED search record):** Wayback CDX exact-URL searches used `from=20260101`, `to=20260122`, `output=json`, `filter=statuscode:200`, `collapse=digest`, `fl=timestamp,original,digest`, `limit=10`, for the legacy maker page, both Help Center fee/maker article URLs in the registry, rewards overview, legacy/current liquidity-rewards paths, legacy/current fee paths and CLOB timeseries. Help Center and current-path empty results are not proof of no earlier publication; X1 demonstrates why HTTP 200 is insufficient. Searches for official January announcements/X posts did not yield an additional directly inspected in-window announcement. Third-party search hits and US program material were excluded. The February liquidity-rewards capture already in the registry was also checked; it adds no January contract settings ([official URL](https://docs.polymarket.com/market-makers/liquidity-rewards), [archive](https://web.archive.org/web/20260223085000id_/https://docs.polymarket.com/market-makers/liquidity-rewards)). Current changelog and price-history documentation were inspected as discovery checks, not substituted for January evidence ([changelog](https://docs.polymarket.com/changelog), [price-history](https://docs.polymarket.com/api-reference/markets/get-a-tokens-price-history); no current-page archives used).

### Exact Polymarket API request inventory

Access date **2026-11-21 UTC**; archive URLs **none used**. Each was one unauthenticated GET, no retries or pagination. Each returned **HTTP 200, body `[]`**. Only metadata fields were selected for retention; no market rows were returned.

| Key | Exact request |
|---|---|
| M1 | `GET https://gamma-api.polymarket.com/markets?slug=btc-updown-15m-1768014900` |
| M2 | `GET https://gamma-api.polymarket.com/markets?slug=eth-updown-15m-1768014900` |
| M3 | `GET https://gamma-api.polymarket.com/markets?slug=sol-updown-15m-1768014900` |
| M4 | `GET https://gamma-api.polymarket.com/markets?slug=xrp-updown-15m-1768014900` |

These are the only Polymarket API calls made for this task. Documentation/Wayback retrievals are not market-data API calls. No call was made to `/fee-rate`, `/rebates/current`, rewards, trades, price-history or book endpoints. No pilot authorization was extended to historical collection.

### Reproducibility fingerprints

SHA-256 of decompressed archived HTML (not rendered text); these cover the main rule and access evidence. No HTML payload is committed.

| Source | SHA-256 |
|---|---|
| J1a | `0d1d36fbeb2923272564010c3fe6ec34e6618d92c333190853e558bd4ea22795` |
| J1b | `707943fe95f3759f22b34e5a44979b01463354d1e4c2b710db8e318944c46ac2` |
| J2a | `3c78c66776d83d13eaa2012df2995fec381256c14fcf29d70223a820d33a4032` |
| J2b | `002717cbe5c6baad6881d0c135a2823be24d3586e3f62d55f9951ef1aa0da91b` |
| J3 | `9fc5713b8ce8529462361cc1ea8b7e9d023c7d94d3f992f019be557fcf45ee62` |
| J4 | `e55e646327b74c982af3c10db85585742a581f943e95d73ff3856a6c91b05130` |
| J5 | `bbae65b5b876abf42231f52b1d7febfabce5af60797d8bb95ad56d30ec405eb8` |
| J6 | `f80eb5888b25fbfb3f2589e3cc1ee722a1b221175e3dd585a0326d5f69bca45e` |
| J7 | `08045ad772c6adbcbb7c9faf254cd5610b2d4d82bdf61d84301d9748539b0bf4` |

## Proposed ledger/registry corrections — not applied

1. **MR-001/MR-002; SRC-024:** Retain the published percentages/periods and UNKNOWN implementation/payout flags. Add J1a/J1b's already-100% statement before 9 January; do not label 9 January the program launch. Add J4's retrospective-capture limitation and keep the second period's timezone unknown. No condition-level assignment has been established.
2. **TF-001:** Retain 5 January as the changelog's stated date, not observed first charge. Add J1's contemporaneous equation and parameter-change warning plus J2a/J2b's unchanged but non-numeric scope statements. Do not upgrade rate stability, fee units, activation or collection assets to verified implementation. The S1 February arithmetic check is not a January receipt check.
3. **SRC-024 / January weighting:** Distinguish the 16 January documentation entry, later 19 January allocation-effective claim and 22 January volume-weighted text. Keep actual production switch UNKNOWN; do not turn 19 January into a taker-fee-rate event.
4. **SRC-006:** Separate current accounting access from the January developer captures. Current tier/pUSD/coverage language must not be backdated to January's volume-share USDC pool. The date-parameter read is not proof of January retention, payment reconciliation or historical books.
5. **Quote/book feasibility:** Add J7 and J9 as historical official documentation leads with explicit missing per-contract reward settings and missing book archive. Record X1 as a soft-404 discovery failure, not corroboration. No third-party coverage claim is upgraded by this review.

## Verdict

**CONDITIONAL — January still does not qualify as an established single-policy event for Q2; retain the manuscript's “not yet” verdict, not an unconditional drop.** The published 100%→20% pool calendar is verified, and contemporaneous official fee pages support unchanged class-level scope, but per-contract activation, stable implemented taker charges, quote-reward stability and usable historical depth remain unknown. The later 19 January claim concerns maker allocation, not demonstrated taker-rate stability, and conflicts in documentary timing remain unresolved. Even resolving these four conditions would leave the S1 card's recurring-contract calendar and comparison-group problems: one matched weekend per rule is not an independently identified rebate effect. Keep institutional evidence of the published change; do not estimate or claim a separate rebate effect without the missing activation, fee, reward, book and counterfactual evidence. The manuscript receives a cross-reference to this audit, not a change in verdict.
