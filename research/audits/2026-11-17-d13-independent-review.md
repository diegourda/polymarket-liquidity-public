# D13 Independent Review — Gate 0 ("Institutional truth")

Reviewer: D13 (independent AI reviewer instance; see Independence disclosure at end).
Scope: Polymarket International CLOB; mechanisms = quote-based liquidity rewards, taker fees, fill-based maker rebates.
Rules followed: no Polymarket data API calls; only public documentation pages and Internet Archive captures were fetched (via WebFetch). No repository file other than this one was edited.

Epistemic labels: VERIFIED = I directly read the statement in the cited primary page/capture on 2026-11-17. SUPPORTED = inferred from verified text with an explicit derivation. HYPOTHESIS / UNKNOWN / DISPROVEN as in CLAUDE.md §1.3. "VERIFIED" below means *the source says X*, not that X was true in production.

## Phase A — independent source reading

Written: 2026-11-17T11:32Z (UTC), before opening any project audit, ledger, registry, STATUS, or decision file.

### Sources read (all fetched 2026-11-17)

| Short id | URL | Notes |
|---|---|---|
| CL-0220 | web.archive.org/web/20260220045929/https://docs.polymarket.com/changelog | latest entry Feb 12, 2026 |
| CL-0515 | web.archive.org/web/20260515172252/https://docs.polymarket.com/changelog | latest entry May 14, 2026 |
| CL-live | docs.polymarket.com/changelog (now titled "Predictions Changelog") | latest entries Nov 2026 |
| FEES-0220 | web.archive.org/web/20260220174509/https://docs.polymarket.com/trading/fees | |
| HMR-0226 / HMR-0714 / HMR-1117 | Help Center "Maker Rebates Program" captures 20260226043000 / 20260714203927 / 20261117112438 | 0226 says "Updated over a month ago"; 0714 "Updated over 2 weeks ago"; 1117 dated "July 21, 2026" |
| HTF-0226 / HTF-0610 / HTF-0714 | Help Center "Trading Fees" captures 20260226150207 / 20260610165840 / 20260714203927 | 0226 "Updated over a month ago"; 0610 dated "April 28, 2026"; 0714 "Updated this week" |
| DMR-live | docs.polymarket.com/programs/maker-rebates | |
| UPG | help.polymarket.com/en/articles/14762452-... (dated July 17, 2026) | |
| CA-0329 | web.archive.org/web/20260329233602/https://docs.polymarket.com/resources/contract-addresses | |
| CON-live | docs.polymarket.com/resources/contracts | |
| PV2 | docs.polymarket.com/migrate/polymarket-v2/overview | |
| LR-live | docs.polymarket.com/programs/liquidity-rewards | |
| FEEPAGE | polymarket.com/fees | live; no date on page |
| TOS | polymarket.com/tos | "Effective as of August 11, 2026"; counterparty "Adventure One QSS, Inc." |

I did not hash or archive these fetches myself; the WebFetch tool returns rendered markdown, not raw bytes. Any snapshot hash the project relies on must come from its own archive.

### Q1. February fee scope

- **15-minute crypto**: CL-0220 entry dated Jan 5, 2026: "Taker Fees: Enabled on 15-minute crypto markets." VERIFIED (as a statement). HMR-0226's rebate table starts "Jan 9 – Jan 11, 2026 … 100%" then "Jan 12 – Jan 18, 2026 … 20%". VERIFIED. **Gap:** I found no source stating the rebate percentage for Jan 5–8, or why the rebate table starts 4 days after the fee entry. UNKNOWN whether fees were actually charged from Jan 5 or from Jan 9.
- **5-minute crypto**: CL-0220 entry Feb 12, 2026: "Launched with taker fees enabled." VERIFIED. Launch date = fee date only to the extent the changelog date equals the launch date (SUPPORTED, not independently verified).
- **NCAAB and Serie A**: CL-0220 entry Feb 11, 2026: "Taker fees to be enabled on NCAAB … and Serie A markets on February 18, 2026." FEES-0220: "(starting February 18, 2026 for new markets)". VERIFIED. Treatment is at **market-creation** level ("for new markets"), not calendar-date level: NCAAB/Serie A markets created before Feb 18 stay fee-free after Feb 18. Effective time of day / timezone not stated: UNKNOWN.
- **February parameters** (FEES-0220, VERIFIED): Sports (NCAAB, Serie A) fee rate 0.0175, exponent 1, maker rebate 25%; 5- and 15-min crypto fee rate 0.25, exponent 2, maker rebate 20%.
- **Feb 26 Help Center "only 15-minute crypto markets"** (HMR-0226 and HTF-0226). VERIFIED that it says this. It **cannot be reconciled as a true statement** on Feb 26 with CL-0220/FEES-0220. It **can be reconciled as stale content**: both Help Center pages were labelled "Updated over a month ago" in the Feb 26 capture, which places their last edit before roughly Jan 26, i.e. before the Feb 11/12 changelog entries (SUPPORTED; "over a month ago" is a relative label, so the exact edit date is UNKNOWN). Disposition: developer docs + changelog dominate; Help Center is a lagging, lower-priority source. This also shows that Help Center text cannot be used alone to date any change.
- **March 6 crypto expansion** (CL-0515, Mar 1 entry, VERIFIED): all crypto markets (1H, 4H, daily, weekly) from March 6, 2026, "Only new markets created after March 6 are affected."
- **March 30 "Fee Structure V2"** (CL-0515, VERIFIED): fees extended to Crypto, Sports, Finance, Politics, Economics, Culture, Weather, Tech, Mentions, Other/General; geopolitics stays fee-free. HTF-0610 (VERIFIED): "Sports markets created on or after March 30, 2026" with feeRate 0.03, exponent 1. HTF-0610 also says "Future expansions will include other categories like Finance, Politics…", which contradicts the Mar 30 changelog claim that those categories already had fees on Mar 30. **Conflict, unresolved from text**: were non-sports categories fee-enabled on Mar 30 or later? UNKNOWN.

### Q2. Sports maker rebate by date

| Period (source) | Sports taker feeRate | Sports maker rebate | Status |
|---|---|---|---|
| Feb 18 → (NCAAB, Serie A, new markets only) | 0.0175, exp 1 (FEES-0220) | 25% (FEES-0220) | VERIFIED as documented |
| Mar 30 → (sports markets created on/after Mar 30) | 0.03, exp 1 (HTF-0610; HMR-0714) | 25% (HMR-0714) | VERIFIED as documented. HMR-0714 is stale relative to the Jul 10 change, see below |
| Jul 10 "at midnight UTC" → | 0.03 → 0.05 (CL-live Jul 10) | 25% → **15%** (CL-live Jul 10) | VERIFIED as documented |
| Post-Jul 10 corroboration | 0.05 (HTF-0714, DMR-live, HMR-1117) | **15%** in HTF-0714 and DMR-live; **20%** in HMR-1117 | **CONFLICT** |
| Oct 1 → end Oct 2026, NFL & NCAAF | 0.03 (FEEPAGE: "NFL and NCAAF (CFB) at 0.03 from October 1 through the end of October 2026") | about 15%, implied (see below) | SUPPORTED |

Derivation from FEEPAGE "after rebate" ranges (SUPPORTED, derived from rounded figures): Sports v3 1.25% to 1.06%, so ratio 0.848, which fits 15% (1.0625) and not 20% (1.00). Sports v2 0.75% to 0.56%, ratio 0.747, which fits 25%. NFL/NCAAF Oct promo 0.75% to 0.64%, ratio 0.853, which fits 15% (0.6375) and not 25% (0.5625). Crypto v2 1.75% to 1.40% fits 20%. Politics 1.00% to 0.75% fits 25%.

Findings:
1. **A single rate cannot be assigned to a Sports market-date from text alone.** VERIFIED as a structural fact. The rebate appears to attach to the market's **fee schedule** (FEEPAGE lists "Sports fees v2" with 417 active events still at an implied 25%, alongside "Sports fees v3" at an implied 15%). Separately, "Fees apply only to markets deployed on or after the activation date" (HMR-0714, HMR-1117). So a sports market-date's rebate depends on (a) the market's creation date / assigned schedule and (b) the calendar date. The Jul 10 changelog does not say whether the 15% applies to legacy v2-schedule markets. The current FEEPAGE implies they still get 25%. UNKNOWN historically.
2. **Post-Jul 10 conflict, 15% vs 20%:** four sources (CL-live, HTF-0714, DMR-live, the FEEPAGE implication) say 15%; one source (HMR-1117, Help Center dated July 21, 2026) says 20%. The Help Center has already been shown to lag (Q1, and HMR-0714 still showed 0.03/25% four days after the Jul 10 change). Majority-and-hierarchy reading: 15% (SUPPORTED). It is not VERIFIED which rate was paid.
3. **Defensible bound:** for sports markets on the v3 schedule after Jul 10: [15%, 20%], point value 15%. For any sports market-date after Feb 18 whose schedule is unknown: [15%, 25%]. The Jul 10 "midnight UTC" is ambiguous (00:00 UTC on Jul 10 vs Jul 11), so a ±1-day window is needed.

### Q3. Rebate payout asset

- CL-0220 (Jan 5, Feb 12 entries), HMR-0226, HMR-0714, HMR-1117: "Daily USDC rebates" / "Paid daily in USDC". VERIFIED.
- Before Apr 28 the collateral was **USDC.e** (CA-0329: "USDC.e (Bridged USDC) … Collateral token used for all Polymarket trading"; VERIFIED). "USDC" in pre-April rebate text therefore most likely means USDC.e (HYPOTHESIS; no source states the payout token contract).
- DMR-live: "Paid daily in pUSD", "$1 pUSD" minimum. VERIFIED. The rebate read endpoint field is still named `rebated_fees_usdc` and is described as "an exact USDC decimal string". VERIFIED.
- UPG: "pUSD is … backed 1:1 by USDC … one pUSD always converts back to one USDC"; "Deposit and withdrawal may have conversion/routing costs." VERIFIED as a claim; peg maintenance in practice is HYPOTHESIS.
- **Materiality:** for dollar-denominated rebate amounts, the USDC / USDC.e / pUSD distinction is plausibly immaterial at first order (all are intended to be $1). This is SUPPORTED by the 1:1 claims; peg deviations are untested. It **is material for on-chain identification**: an S1 pipeline that detects rebate payouts by scanning ERC-20 transfers must know the token contract by date (USDC.e 0x2791…4174 before the cutover; pUSD 0xC011…2DFB after, per CON-live). Neither the payout sender address nor the token for the post-cutover period is documented in the pages I read: UNKNOWN. Help Center text still saying "USDC" after the cutover is another staleness signal.
- Fee **collection** asset also changed. Pre-V2: "fees are collected in shares on buy orders and USDC on sell orders" (FEES-0220; VERIFIED). UPG: "Fees are now charged in USDC instead of in shares" (VERIFIED). This is material for reconstructing taker fees from on-chain fills: share-denominated fees on buys must be converted at the fill price.

### Q4. April 28, 2026 exchange upgrade and contract taxonomy

- CL-0515/CL-live Apr 28 entry: "CLOB V2 is live on production … Open orders wiped … No V1 compatibility." VERIFIED that the venue published a go-live statement dated Apr 28. Apr 17 entry and UPG: planned at ~11:00 UTC with ~1 hour downtime (to ~12:00 UTC). VERIFIED as plan. **Actual cutover/reopen timestamps: UNKNOWN** from the docs I read. UPG is dated July 17, 2026 and still uses future tense, so it is not evidence of completion time. Needs status.polymarket.com archive or on-chain evidence (last V1 fill / first V2 fill); I did not inspect any.
- **Contract taxonomy** (Polygon, chain 137):

| Generation | Exchange (standard) | Exchange (neg-risk) | Position token | Collateral | Period | Source / status |
|---|---|---|---|---|---|---|
| G1 "CTF Exchange" (V1) | 0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E | 0xC5d563A36AE78145C45a50134d48A1215220f80a | CTF 0x4D97DCd97eC945f40cF65F87097ACe5EA0476045 | USDC.e 0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174 | until the Apr 28, 2026 cutover (~11:00 UTC planned) | CA-0329, VERIFIED as documented |
| G2 "CTF Exchange V2" | 0xE111180000d2663C0091e4f400237545B87B996B | 0xe2222d279d744050d28e00520010520000310F59 | same CTF | pUSD 0xC011a7E12a19f7B1f670d46F03B03f3342E82DFB (CtfCollateralAdapter 0xAdA1…Fce1f; NegRiskCtfCollateralAdapter 0xadA2…eAab) | from the Apr 28 cutover; continues for existing CTF markets | CON-live, VERIFIED as documented |
| G3 "Polymarket Protocol V2" | ExchangeV3 proxy 0xe3333700cA9d93003F00f0F71f8515005F6c00Aa | (modules: Binary 0x1000…00Ba, NegRisk 0x2000…8933, Combinatorial 0x3000…31A8) | PositionManager 0x006F54F7f9A22e0000CC2AB60031000000ae9fEF (new position IDs) | pUSD | phased **new-market** rollout from **Mon Nov 23, 2026 08:30 ET** (= 13:30 UTC, assuming EST), Nov 24, Dec 1; later phases conditional | PV2, CON-live, VERIFIED as documented |

- Shared/legacy: Neg Risk Adapter 0xd91E80cF2E7be2e162c6513ceD06f1dD0dA35296 is still listed on CON-live for CTF neg-risk approvals. CL-live (Jul 14) says relayer calls to this "CLOB v1 Neg Risk Adapter" were deprecated from Jul 17. That is a documentation tension, MINOR for Gate 0.
- **New version boundary after April:** G3 / Protocol V2 (ExchangeV3, EIP-712 domain "3", PositionManager position IDs, new oracle stack with OracleAggregator/Chainlink reporter). PV2 says it starts Nov 23, 2026. **But** CL-live Oct 7 already documents Data API support for "polymarket-v2 condition id[s]", "polymarket-v2 neg-risk structure[s]" and "combo tokens", and the audit table lists Combinatorial Module audits (May 2026). **Whether any G3 contracts (e.g. combos via CombinatorialModule/ExchangeV3) carried mainnet fills before Nov 23 is UNKNOWN.** If they did, an S1 pipeline scanning only G1/G2 exchanges would silently omit those fills. This is consequential for taxonomy completeness.
- Order/fee mechanics boundary at G1→G2 (VERIFIED, CL Apr 17): `feeRateBps`, `nonce`, `taker` removed from the signed order; fees set at match time; builder attribution via `builderCode`; EIP-712 domain "1"→"2". All resting orders wiped at cutover.

### Q5. Rebate variation independent of taker-fee changes

- **Yes, documented, small:** 15-min crypto rebate 100% (Jan 9–11) → 20% (Jan 12–18) with no documented fee change (HMR-0226; VERIFIED). Very short window, launch period, with the confounders of a program start.
- **Distribution-rule changes without rate changes:** Jan 16 docs update, "volume-weighted vs fee-curve weighted" distribution (CL-0220; VERIFIED, effective date of the method change itself UNKNOWN). Feb 11 rebates "now calculated per market" (CL-0220; VERIFIED). These change incidence across makers, not the pool rate.
- **Cross-sectional, same fee rate, different rebate (SUPPORTED, derived):** FEEPAGE implies Sports v2 (feeRate 0.03) at 25% while the Oct-2026 NFL/NCAAF schedule (feeRate 0.03) is at about 15%.
- **Not independent:** the Jul 10 sports change moved fee (0.03→0.05) and rebate (25%→15%) simultaneously (CL-live; VERIFIED). Fee holidays set the rebate to 0 because the fee is 0 (DMR-live; VERIFIED). Category rebate rates otherwise co-move with fee schedules.
- Conclusion: no clean, sustained, documented rebate-only variation exists for a main design; the Jan 9–18 change is the only dated, documented rebate-only change I found.

### Q6. Data rights (not a legal opinion; unresolved items only)

VERIFIED TOS text (effective Aug 11, 2026):
- "Features" include "software, including but not limited to the blockchain-based, smart contract protocol (the 'Protocol')".
- Prohibited: "Use any data mining tools, robots, crawlers, or similar data gathering and extraction tools to scrape or otherwise remove data from the Site, any other Interface, or Features".
- Prohibited: "Access or use any data, content, or information contained on our Site, any Interface or Features directly or through an API, or any other means, **including on-chain**, whether in raw, derived, aggregated, or anonymized form (the 'Data') if you are (i) … a 'Capital Market Client' [incl. 'financial technology companies', 'investment managers', … 'or an affiliate of any such entity'] or (ii) a market data distributor … unless otherwise agreed to in writing by us".
- Prohibited: redistributing/commercially exploiting the Data to Capital Market Clients or data distributors.
- "Harvest or otherwise collect information … for any unauthorized purpose"; "Use any manual process to monitor or copy any of the material … without our prior written consent".
- "the Company reserves the right to grant access to public on-chain infrastructure and the Company's builder program."

(a) **API metadata collection:** automated retrieval of market metadata via API is arguably within the "data gathering and extraction tools … remove data from … Features" clause. The TOS does not expressly carve out documented public APIs. The docs separately publish rate limits and unauthenticated endpoints, which suggests intended programmatic use but is not an express licence. UNRESOLVED.
(b) **Reading Polygon logs from a third-party node:** the "Data" definition expressly reaches "on-chain" data, but the restriction in that bullet binds only Capital Market Clients and market data distributors. The scraping clause's object is "the Site, any other Interface, or Features", and Features includes the Protocol, so whether reading public chain state via a non-Polymarket node is "removing data from Features" is UNRESOLVED. The TOS also states the Company does not own or control the Protocol or Polygon (line on Protocol ownership), which cuts the other way.

Missing facts / permissions (UNKNOWN): (1) whether the researcher or their institution or funder, or any affiliate, could be a "Capital Market Client" (e.g. a "financial technology compan[y]" affiliation); (2) whether the researcher has accepted the TOS (e.g. via an account or API key), which determines whether they bind at all; (3) the TOS versions in force during the study window (only the Aug 11, 2026 version was read) and whether earlier versions had the on-chain clause; (4) the third-party node provider's own terms; (5) whether replication-package redistribution of derived on-chain data is permitted; (6) whether written permission from Polymarket (the clause's own carve-out) has been sought; (7) institutional/ethics review requirements. Counsel or written permission is required to close these; this review does not close them.

### Q7. Concurrent non-incentive (or non-studied-incentive) events in 2026 (all VERIFIED as documented in CL-0515/CL-live unless marked)

- Jan 6: post-only orders; heartbeats API (cancel-on-disconnect).
- Jan 28: bridge withdrawal endpoint.
- Mar 17: March Madness, $2M+ liquidity rewards with per-market daily rates and a 3.5 s minimum order age, which coincides with NCAAB fee/rebate treatment. This is a direct quote-reward confounder for NCAAB.
- Mar 30/31: Fee Structure V2 and switch to `feeSchedule` object.
- Apr 8 and Jun 1: large CLOB order/cancel rate-limit increases (cancel-capacity change affects quoting behaviour).
- Apr 9/10, May 14: market-listing API changes (affect metadata retrieval completeness, not trading).
- **Apr 28: G1→G2 cutover**: order wipe, collateral change, fee-at-match, fee collected in USDC rather than shares, builder codes.
- Jun 15: DELETE /orders batch cap 1000.
- Jul 2: World Cup markets moved to a 0.0025 tick size. A tick-size change confounds spread/depth in sports during the sports fee change window.
- Taker Rebate Program: HTF-0714 states "Takers can also earn a portion of fees back through the tiered Taker Rebate Program". This is a **taker-side incentive that changes effective taker fees**. Start date and terms UNKNOWN.
- Referral Program, Builder fees/codes (nav items by May 2026): fee-sharing that may alter effective fees. Terms UNKNOWN.
- Jul 24: async commit pipeline / latency change.
- Aug 7 / Aug 14: crypto up/down resolution switched to Chainlink TWAP (30 s → 60 s for 5-min); Aug crypto TWAP $1M liquidity rewards (LR-live; program ended).
- Taker delay on crypto: 250 ms → 50 ms (Aug 17, 11:00 UTC) → 150 ms (Sep 4, 14:00 UTC). Sports in-game taker delay exists (LR-live). Introduction dates of taker delays UNKNOWN.
- Aug 11: TOS revision (effective date).
- Sep 4 / Nov 2: Data API v2 launch / v1 retirement (data-access continuity).
- Fee holidays: DMR-live mentions "markets temporarily made fee-free during a fee holiday". Dates UNKNOWN.
- Oct 1–31: NFL/NCAAF promotional 0.03 schedule (FEEPAGE).
- Nov 23 onward: Protocol V2 phased rollout; Dec 14 CLOB API deprecations.
- External event shocks (not from sources; HYPOTHESIS that they matter): NCAA tournament (Mar–Apr), FIFA World Cup (Jun–Jul 2026), US midterm elections (Nov 3, 2026).

### Q8. Other consequential items for the Gate 0 record

1. **Fee formula is internally inconsistent across official pages.** FEES-0220 states `fee = C × feeRate × (p(1−p))^exponent`, but its own table (100 shares at $0.50 → $0.78 fee, 1.56%) only matches `C × p × feeRate × (p(1−p))^exponent` (100×0.5×0.25×0.0625 = 0.78; the stated formula gives 1.56). Sports table: 100×0.5×0.0175×0.25 = 0.219 → $0.22, also needing the extra p. HTF-0610 uses the extra-p form (`C × p × feeRate × (p(1−p))^exponent`, 0.03 → $0.38 per 100 shares at 0.50 = 0.75%) but then says "maximum effective fee rate is 1.80%", which matches neither form. HTF-0610 also says "Sell orders are not subject to taker fees" and "maker fees apply to executed trades", contradicting "collected … in pUSD for sell orders" on the same page and "Makers are never charged fees" (HTF-0714). Post-V2 pages (HMR-0714, HTF-0714, DMR-live) state `fee = C × feeRate × p × (1 − p)` with exponent 1 for all categories and say the dollar fee is symmetric around 0.5 (true only without the extra p). FEEPAGE "Fee Range 0–1.25%" for feeRate 0.05 equals feeRate×0.25, i.e. a per-$1-share rate, not a per-notional rate. **The functional form and the unit of "effective rate" are therefore not established from text (UNKNOWN), and crypto changed from feeRate 0.25/exponent 2 to 0.07/exponent 1 at some date I could not pin down.** Before S1 builds any fee variable, the formula must be checked empirically against fee amounts recorded in on-chain fills. This is a ledger-accuracy issue, not just a measurement issue.
2. **Treatment is assigned at market creation, not calendar date** (Feb 18 sports, Mar 6 crypto, Mar 30 sports, and "Fees apply only to markets deployed on or after the activation date"). Constructing treatment therefore requires market-level `feesEnabled`/`feeSchedule` and creation timestamps. Those come from Polymarket APIs, whose collection is rights-gated (Q6). Market-level treatment coverage is UNKNOWN until rights are resolved.
3. **Jan 5 vs Jan 9** start discrepancy for 15-min crypto fees vs rebates (Q1).
4. **Help Center is systematically stale** (Feb 26 pages pre-date Feb changes; Jul 14 Maker Rebates page shows pre-Jul-10 sports values; Nov Help Center shows 20% vs 15%; "USDC" after pUSD). Ledger source hierarchy should rank changelog/developer docs above the Help Center, and Help Center text should not be used to date events.
5. **Liquidity-rewards mechanics** (LR-live; VERIFIED as current text only): per-market min size / max spread / daily allocation; quadratic score; one random sample per minute (≤1,440 per UTC day); two-sided requirement outside [0.10, 0.90]; minimum order age tied to taker delay on sports in-game. Historical reward configs by market-date are not in docs. They require API data (rights-gated). The reward "asset_address" and "asset_rate" fields imply rewards may be paid in non-USD assets; amounts across assets "should not be added without accounting for their exchange rates" (VERIFIED). So reward payouts are not necessarily USD.
6. **Jul 10 "midnight UTC"** ambiguity (Q2).
7. **Scope check**: docs site has a "US" toggle. Nothing I read pins which pages apply to Polymarket US vs International. Not resolved here; HYPOTHESIS that the documents read are International.
8. **Polymarket Protocol V2 start "8:30 AM ET"**: the source timezone is ET; the UTC conversion (13:30 UTC) assumes EST after the Nov 1 DST end. SUPPORTED.

---

## Phase B — comparison with the project audit

Written: 2026-11-17T11:36Z (UTC) onward. Files read only after Phase A was saved: `research/audits/2026-11-17-gate0-source-resolution.md` ("RES"), `research/audits/phase1-gate0-review-packet.md` ("PKT"), `research/policy_ledger.csv` ("LEDGER"), `research/source_registry.md` ("REG"). I did not read `2026-11-15-gate0-findings.md`, `STATUS.md`, or `research/decisions/*`.

### B.0 New evidence gathered during Phase B (Internet Archive only)

Prompted by a mismatch between the Wayback banner on CL-0220 ("9 captures, 20 Feb 2026 – 21 Oct 2026") and REG's claim of no captures after June, I queried the Wayback CDX index and raw (`id_`) captures:

- CDX for `docs.polymarket.com/changelog` (2026): 20260220045929, 20260224032458, 20260311071831, 20260414210910, 20260417201347 (308), 20260515105915, 20260515172252, 20260618154907, 20261021152320 (308). VERIFIED.
- CDX for `docs.polymarket.com/changelog/predictions` (2026): **20260810171411, 20260810194543, 20260814010138, 20260824194505, 20261001201950, 20261021152321, 20261104113235**, 20261117112146. VERIFIED.
- The **2026-08-10 17:14:11 UTC** capture of `/changelog/predictions` contains the Jul 10, 2026 entry verbatim ("The sports taker fee rate increases from 0.03 to 0.05 at midnight UTC … The sports maker rebate decreases from 25% to 15% of collected taker fees"), as well as the Jul 2 and Jul 17 entries. VERIFIED (string match on raw capture).
- **Backdating evidence:** the "Aug 7, 2026" Chainlink TWAP entry is **absent** from the 2026-08-10 and 2026-08-14 captures and **first present** in the 2026-08-24 capture. The "April 8, 2026" rate-limit entry is absent from the 2026-04-14 capture (first seen 2026-05-15). The Mar 1 entry is present by 2026-03-11 (absent 2026-02-24). Mar 17/30/31 are present by 2026-04-14. VERIFIED (string matches). **Conclusion: changelog entries can be posted one to several weeks after their stated date.** A changelog date is a stated date, not a publication timestamp. An entry first seen in a later capture does not prove a contemporaneous announcement.

### B.1 Issue-by-issue dispositions

| Issue | RES proposed | D13 | Reason |
|---|---|---|---|
| G0-01 February fee scope | RESOLVED at date and market-type level | **AGREE in substance; relabel "RESOLVED (source level) / BOUNDED (activation)"** | I independently reach the same reading: the Help Center Feb 26 text is stale. But (i) RES's table omits that NCAAB/Serie A applies to **new markets only** (stated in FEES-0220 and recorded in LEDGER TF-003/004, but missing from the disposition text); (ii) the 15-min crypto fee date (Jan 5 changelog) and the first rebate period (Jan 9) disagree by 4 days and RES does not mention this; (iii) given B.0, the Jan 5 entry is only known to exist by the 2026-02-20 capture, so "Jan 5" is the stated date, not a verified effective date. |
| G0-02 Sports rebate | BOUNDED to 15% or 20% after Jul 10 | **DISAGREE with the bound as written** | The 15%/20% bound is defensible only for sports markets on the **v3** schedule. FEEPAGE lists "Sports fees v2" (417 active events) with after-rebate figures that imply **25%**, and the Jul 10 changelog does not say whether existing (v2-schedule) markets were moved. The defensible bound for any sports market-date after Jul 10 whose schedule is unknown is **[15%, 25%]**. RES/LEDGER also miss that the FEEPAGE figures independently imply 15% for v3 (1.25→1.06) and about 15% for the October NFL/NCAAF 0.03 schedule (0.75→0.64), which corroborates 15% over 20%. RES's core instruction (do not use a category rate; use per-market `rebateRate` and realized rows) is correct. |
| G0-03 Payout unit | BOUNDED; MINOR for Gate 0 | **AGREE, with two caveats** | (i) The `GET /rebates/current` endpoint RES relies on for Gate 1 verification is itself a Polymarket API path, so it is rights-gated (G0-05); "Gate 1 can verify" should be conditional on rights. Also, the illustrative `asset_address` in DMR-live (0x9c4E…FA78) is neither USDC.e nor pUSD, so the field's semantics (payout token vs something else) are UNKNOWN. (ii) The **fee-collection** asset change (shares on buys pre-cutover, USDC/pUSD after; FEES-0220 vs UPG) is MAJOR for S1 fee reconstruction. LEDGER EX-001 records it, but RES does not carry it into any condition. |
| G0-04 April 28 / taxonomy | RESOLVED at date level; reopen BOUNDED | **AGREE with date-level and the exclude-the-day bound; DISAGREE that taxonomy is complete** | See B.2 errors 5 and 6: the token-ID-continuity citation is wrong, and pre-Nov-23 Protocol V2 / combo activity is not ruled out. Classifying fills by emitting contract must apply to the **whole window**, not only around Apr 28. |
| G0-05 Data rights & coverage | OPEN for collection; scope-bounded for Gate 0 | **AGREE, conditionally** (see Verdict) | RES §4 is accurate to the TOS text I read. Missing from RES: whether the researcher has accepted the TOS at all; which TOS version(s) applied during the study window (only the Aug 11, 2026 version has been read); the third-party node provider's terms; redistribution limits for a replication package; and the TOS's own written-permission route ("unless otherwise agreed to in writing by us"; "reserves the right to grant access to public on-chain infrastructure"). |
| G0-06 Fee/rebate linkage | CONFIRMED; joint study | **AGREE with the joint-study scope; DISAGREE with the wording** | RES says "Every documented rebate change coincides with a fee change … No source shows rebate variation independent of the fee", then names the Jan 9–11→Jan 12–18 rebate-only change. That is internally contradictory. RES also omits (a) the distribution-rule changes with no rate change (Jan 16 volume-weighted vs fee-curve weighted; Feb 11 per-market calculation) and (b) the FEEPAGE-implied cross-sectional difference at equal feeRate 0.03 (Sports v2 at 25% vs NFL/NCAAF October at ~15%; SUPPORTED, derived). None of these supports a sustained rebate-only design, so condition 2 stands. |
| G0-07 Quote score validity | Unchanged, MAJOR, to Gate 3 | **AGREE** | LR-live confirms one random sample per minute, two-sided rule outside [0.10, 0.90], and taker-delay-linked minimum age. Add: reward rows carry `asset_address`/`asset_rate`, so quote-reward payouts are not necessarily USD-denominated (LR-live). |
| G0-08 Overlapping programs | BOUNDED by chronology | **AGREE in principle; condition 6 is incomplete** | Condition 6 hand-lists Q-003, Q-004, Q-006, OTH-004–009, EX-001, EX-002. It omits ledger rows that overlap any 2026 window (Q-002 native rewards, Q-005 sponsored rewards, OTH-002/003 holding rewards, TF-005, TF-006, TF-SPORTS/MR-SPORTS-2026-07-10, TF-NFL-CFB-2026-10). It also omits chronology items absent from the ledger: Jan 6 post-only orders and heartbeats; Jan 16 and Feb 11 rebate distribution changes; Apr 8 and Jun 1 rate-limit increases; Jun 15 cancel-batch cap; sports in-game taker delay (start UNKNOWN); Referral Program and Builder fees (terms UNKNOWN); Data API v1→v2 (Sep 4 / Nov 2, a data-continuity risk); Aug 11 TOS revision. |
| G0-09 S2 novelty | Unchanged | **AGREE** | Not an institutional fact. I did not review the literature. |
| G0-10 Protocol V2 | BOUNDED by window end 2026-11-22 23:59 UTC | **AGREE with the cutoff; require emitter-based classification as well** | PV2 says "some markets are created 24 hours before the planned trading dates", so Protocol V2 markets can exist from about 2026-11-22 13:30 UTC. That is harmless for fills but not for a market universe drawn from metadata. Separately, CL-live Oct 7 already documents Data API support for polymarket-v2 condition IDs, neg-risk structures and combo tokens, and REG notes a secondary report of test markets Oct 5–30. A calendar cutoff does not exclude possible earlier V2 activity. |

### B.2 Factual errors, overstatements, and missing caveats

Each item gives the file, the claim, and the corrected statement.

1. **REG, SRC-016 "Limits"** says: "No capture exists between 2026-06-18 and 2026-11-17, so entries dated in that period were first archived by this project and could have been edited after publication." **DISPROVEN.** `/changelog/predictions` was captured on 2026-08-10 (×2), 08-14, 08-24, 10-01, 10-21 and 11-04 (B.0). The CDX check appears to have queried only the pre-redirect `/changelog` URL.
2. **REG, SRC-016 bullets** mark the 2026-07-02, 07-10, 07-24, 08-07/08-14 and 08-17/09-04 entries "(2026-11-17 capture only)". **Incorrect.** Jul 2, Jul 10 and Jul 17 are present by 2026-08-10. Aug 7, Aug 14 and Aug 17 are present by 2026-08-24. Sep 4 was not checked; it is probably in the 2026-10-01 capture (UNKNOWN until checked).
3. **LEDGER TF-SPORTS-2026-07-10** says: "The changelog entry was first archived on 2026-11-17." **DISPROVEN** (present in the 2026-08-10 capture). The same row's status "VERIFIED (rate change in effect by the 2026-07-14 capture)" overstates the evidence. A documentation capture shows what the docs **stated** by Jul 14, not that the rate was **in effect** in production. Correct form: "VERIFIED (documented by 2026-07-14 Help Center and 2026-08-10 changelog captures); production effect UNKNOWN."
4. **RES §1** says the entries "appear in Internet Archive captures from 2026-02-20 or 2026-05-15, so they were published at that time and were not added later." **Overstatement.** A capture proves an entry existed **no later than** the capture time, not that it was published on its stated date. B.0 shows entries posted weeks after their stated date (Aug 7, Apr 8). Correct form: "existed by the first capture containing them; stated dates are not publication timestamps". For the Jan 5 entry, contemporaneity is unestablished (first seen Feb 20).
5. **RES §3** says: "Conditional Tokens … is the same for the first two generations, so market and token IDs continue across the April cutover (SRC-016; …)". **Mis-citation.** The changelog entries (SRC-016) I read do not say this. The support is UPG/SRC-009 ("Positions in active markets carry over") plus CON-live listing the same CTF address. Even then, continuity is only SUPPORTED for **pre-existing** markets. Whether post-cutover CTF conditions use a different collateral (and so a different position-ID derivation) via the CtfCollateralAdapter is UNKNOWN.
6. **RES §3 taxonomy / G0-10** gives no caveat that Protocol V2 contracts (ExchangeV3, CombinatorialModule) may have carried mainnet activity before 2026-11-23 (combos; Data API polymarket-v2 support from Oct 7; Combinatorial Module audits May 2026). **Missing caveat.** The exchange on which combos trade is UNKNOWN. LEDGER TF-C-COMBOS/MR-C-COMBOS do not record a contract.
7. **RES G0-02 / condition 4**: "the category rate is bounded to 15% or 20%". **Too narrow** for sports markets whose schedule is unknown, because Sports v2 implies 25% on the current FEEPAGE (B.1). Correct form: [15%, 20%] for v3-schedule markets only; [15%, 25%] otherwise. Whether the Jul 10 change applied to pre-existing sports markets is UNKNOWN.
8. **RES G0-06**: "No source shows rebate variation independent of the fee." **Overstatement and internal contradiction** with RES's own Jan 9–18 example. Also omits the distribution-rule changes and the FEEPAGE-implied variation (B.1).
9. **RES §5**: "Gate 0 now verifies the assignment rule for each fee-class change". **Overstatement.** These assignment rules are not verified: (a) non-sports category activation after Mar 30 (LEDGER TF-006 itself is SUPPORTED with an unresolved conflict); (b) whether the Jul 10 change applied to existing markets; (c) fee-holiday selection (OTH-009, UNKNOWN); (d) 15-min crypto Jan 5 vs Jan 9; (e) the date crypto moved from feeRate 0.25/exponent 2 to 0.07/exponent 1 (TF-C-CRYPTO says UNKNOWN). Correct form: "Gate 0 documents the assignment rule where a source states one; rules (a)–(e) remain UNKNOWN."
10. **LEDGER TF-001, TF-002, TF-003, TF-004, TF-005** record `fee=C*rate*[p*(1-p)]^exp` as "VERIFIED (documented rule)" next to "old docs table shows a 1.56% maximum effective rate". **Missing caveat: the source is internally inconsistent.** The documented formula gives $1.5625 per 100 shares at p = 0.50 (3.1% of $50 notional), while the same page's table gives $0.78 (1.56%). Only `C × p × rate × (p(1−p))^exp` reproduces the table; the sports table ($0.22) needs the same extra p. HTF-0610 (Sports 0.03) uses the extra-p form but also states a "1.80%" maximum that matches neither form. Post-cutover pages state `C × rate × p(1−p)`. The functional form and the effective-rate base must be marked **UNKNOWN pending validation against fee amounts recorded in on-chain fills**.
11. **LEDGER TF-C-SPORTS-V2 / TF-C-SPORTS-V3** say: "Gross fee range 0-0.75% [0-1.25%] of trade value". **Unsupported unit.** FEEPAGE does not label the base. 1.25% = 0.05 × 0.25, which under the current documented formula is the fee per share (per $1 payoff), not per trade value (that would be 2.5% at p = 0.50). LEDGER TF-NFL-CFB-2026-10 correctly says "the fee page does not label its unit", so the rows are inconsistent with each other.
12. **RES G0-03**: "The rebate read endpoint returns `asset_address` per row (SRC-006), so Gate 1 can verify the token by date." **Missing caveat**: that read is a Polymarket API call and is rights-gated under G0-05. The field's semantics are not documented beyond an illustrative address that matches no listed collateral.
13. **RES G0-02** treats HMR-0714 as "page last updated before 2026-07-10". **Correct** ("Updated over 2 weeks ago" on Jul 14). No error; noted because it is the only staleness inference in RES that I could check exactly.
14. **REG SRC-015 / RES §4**: accurate quotations as far as I read. **Missing caveats**: TOS counterparty is "Adventure One QSS, Inc." (effective Aug 11, 2026); earlier TOS versions covering Jan–Aug 2026 are not in the record; the Protocol-ownership disclaimer ("Neither the Company nor Blockratize owns or controls the Protocol or the Polygon blockchain network") bears on the on-chain path and is not recorded.
15. **PKT §6 chronology** lists "May 28, 2026 Taker rebate program", but G0-08 and RES do not record that HTF-0714 already references the Taker Rebate Program. This is consistent and not an error; noted only as corroboration of OTH-004.

I found no error in RES's contract addresses (all six G1/G2/G3 exchange and collateral addresses match CA-0329 and CON-live exactly), the Apr 28 go-live wording, the Mar 1 "only new markets created after March 6" quote, the March Madness parameters, the taker-delay times, the World Cup tick, or the PV2 phase dates.

## Adversarial critiques

### Referee A — Causal identification

- **Objection:** The identifying variation RES highlights (fee-enabled vs fee-free markets that coexist because treatment is assigned by **market creation date**) is an assignment rule correlated with the outcome. Creation-date cohorts differ in market type, popularity, time to resolution, the reward allocations set at listing, and the concurrent events in Q7 (Fee Structure V2, the Apr 28 cutover, the World Cup tick change, taker-delay changes, the Taker Rebate Program). The Jul 10 sports change moves fee and rebate together, so no rebate-only effect is identified. The single rebate-only change (Jan 9–18) sits in a program launch week. Fee holidays are selected by Polymarket by an unknown rule.
- **Severity:** MAJOR at Gate 0 (it does not falsify institutional facts); it becomes a BLOCKER for any causal claim at Gate 2 unless addressed.
- **Proposed test:** At Gate 2, compare pre-treatment characteristics of markets just before and after each creation cutoff within the same event series (e.g. recurring 15-min crypto or the same sports league). Run placebo cutoffs on non-activation dates. Check whether listing-time reward configs differ across the cutoff. Require the joint fee+rebate estimand (condition 2).
- **Evidence:** "Only new markets created after March 6 are affected" (CL-0515). "Fees apply only to markets deployed on or after the activation date" (HMR-0714/1117). Jul 10 joint change (CL-live; captured 2026-08-10).
- **Resolution:** Accept condition 2 (joint study). Add to the Gate 0 record that creation-date variation is a HYPOTHESIS for identification, not an established design. Gate 2 identification cards must address it.

### Referee B — Microstructure

- **Objection:** The fee variable that S1 would study is not pinned down. Official pages disagree on the functional form (an extra factor p) and on the base of the "effective rate". Crypto parameters changed from 0.25/exponent 2 to 0.07/exponent 1 on an unknown date. Pre-cutover buy fees were collected **in shares**, post-cutover in USDC/pUSD. Taker delays (250 → 50 → 150 ms on crypto; in-game sports) and the World Cup tick change alter adverse selection and quoted spreads independently of fees. The rebate is paid per market on fee-equivalent, so rebate-weighted measures are mechanically tied to the fee formula.
- **Severity:** MAJOR.
- **Proposed test:** Once a rights path is approved, take a small sample of on-chain fills on each exchange generation and price level. Compare recorded fee amounts with both candidate formulas and both parameter sets. Confirm the fee asset (share vs collateral) by side and generation. Encode both forms in unit tests with hand-computed fixtures (p = 0.30, 0.50, 0.70) before choosing one.
- **Evidence:** FEES-0220 formula vs table; HTF-0610 internal contradictions; HTF-0714/DMR-live formula; FEEPAGE ranges; UPG "Fees are now charged in USDC instead of in shares".
- **Resolution:** Relabel the ledger formula rows as UNKNOWN functional form (required change 3). Carry the empirical fee reconciliation to Gate 1 as a pass criterion.

### Referee C — Data and reproducibility

- **Objection:** The chronology's dating relies on changelog entries and archive captures. I found (i) a material error in the project's own archive coverage claim (B.2 items 1–3), produced by a CDX query that missed the redirect target; and (ii) direct evidence that the changelog is backdated (the Aug 7 entry was posted between Aug 14 and Aug 24). The Help Center is demonstrably stale at several points. WebFetch-style renders are not raw bytes, and captures requested by the project on 2026-11-17 show only the current state. The source-to-ledger chain is therefore weaker than the "VERIFIED" labels imply.
- **Severity:** MAJOR (correctable; no evidence that a key date is wrong, and the correction strengthens the Jul 10 date).
- **Proposed test:** For every ledger date, record the first capture containing the entry and the last capture without it (a bracket), using CDX on both the original and redirect URLs. Store raw `id_` bytes with SHA-256. Re-run the Help Center vs changelog comparison by bracket.
- **Evidence:** B.0 CDX listings and string matches.
- **Resolution:** Required changes 1 and 2 below. Treat changelog dates as "stated date", with a publication bracket as a separate field.

## Verdict on Gate 0

**CONCUR WITH CHANGES**

The project's proposed PASS WITH CONDITIONS is defensible in structure, and most of its factual claims check out against the primary sources. But several bounds and labels are wrong or overstated, and they must be corrected **before** the gate decision record is written. Required changes to the conditions and records:

1. **Archive record (REG SRC-016, LEDGER TF-SPORTS-2026-07-10):** correct the "no capture between 2026-06-18 and 2026-11-17" claim and the "(2026-11-17 capture only)" labels. Add the 2026-08-10/08-24/10-01/10-21/11-04 `/changelog/predictions` captures. Record that the Jul 10 entry existed by 2026-08-10.
2. **Changelog dating rule:** record that changelog entries can be backdated (Aug 7 entry first seen 2026-08-24; Apr 8 first seen 2026-05-15). Add a publication-bracket field (last capture without, first capture with) separate from the stated date. Strike "were not added later" from RES §1.
3. **Fee formula (LEDGER TF-001–TF-005 and the TF-C-* formula fields):** mark the functional form and effective-rate base UNKNOWN because official pages contradict each other. Remove "of trade value" from TF-C-SPORTS-V2/V3. Add a Gate 1 pass criterion: reconcile documented formulas with fee amounts in on-chain fills for each exchange generation and fee asset (shares vs collateral).
4. **Condition 4 (Sports rebate):** replace "bounded to 15% or 20%" with "[15%, 20%] for v3-schedule markets, point value 15% (changelog, developer docs, 2026-07-14 Trading Fees, FEEPAGE implication); [15%, 25%] for sports markets whose schedule is unknown; whether the Jul 10 change applied to pre-existing markets is UNKNOWN". The ±1-day ambiguity around "midnight UTC" on Jul 10 stays.
5. **Condition 5 / taxonomy:** classify every fill by emitting contract across the **entire** window, including ExchangeV3 (0xe333…00Aa) and PositionManager events, so that any pre-2026-11-23 Protocol V2 or combo activity is detected rather than assumed absent. Record the combo exchange as UNKNOWN. Correct the token-ID-continuity citation (SRC-009 + CON-live, pre-existing markets only). Add the pre/post-cutover fee-collection asset change as an explicit S1 measurement boundary.
6. **RES §5 and G0-01/G0-06 wording:** strike "verifies the assignment rule for each fee-class change" and list the five unverified rules (B.2 item 9). Relabel G0-01 as "RESOLVED at source level; activation BOUNDED", with the "new markets only" and Jan 5 vs Jan 9 caveats. Remove G0-06's internal contradiction and record the distribution-rule changes and the FEEPAGE-implied variation as SUPPORTED, non-design-grade.
7. **Condition 6:** replace the hand list with "every ledger row whose dates overlap the window". Add the missing chronology rows from B.1 (G0-08), with unknown dates kept as UNKNOWN.
8. **Condition 7 / data rights (G0-05):** the Gate 0 decision record must state, in these terms, that data rights are **documented but UNRESOLVED for every data path, and no lawful collection path is confirmed**. It must list the missing facts: the user's or institution's Capital-Market-Client or affiliate status; whether the TOS has been accepted; TOS versions in force over the window; the node provider's terms; replication redistribution; whether written permission has been sought. It must state that if no path is resolved, the CLAUDE.md §11 kill criterion ("Data licensing prevents meaningful verification…") is formally reviewed. Also make G0-03's Gate 1 verification route conditional on rights.

**On whether G0-05 and unknown market-level coverage block an institutional-truth gate:** in my judgment they do **not** block Gate 0 *if and only if* the pass is explicitly limited to **rule-level** institutional truth (documented rules, dates as stated, a bounded taxonomy, and documented-but-unresolved rights). This holds because (a) all collection remains stopped, (b) the conditions forbid assigning treatment to any named market until Gate 1 verifies per-market `feesEnabled`/`feeSchedule`/creation date/emitter, and (c) Gate 1 cannot pass without a resolved rights path. Gate 0's "data rights" item is satisfied by documentation of the rights position, not by its resolution. That reading must be stated in the decision record, not left implicit. If the user or a human reviewer reads Gate 0's "data rights" requirement as "established permission for at least one path", then the correct verdict is DO NOT CONCUR — keep OPEN, and I would not object to that stricter reading. Unknown market-level coverage is a Gate 1 feasibility fact, not an institutional fact. It is consequential only because treatment is assigned at market creation, which conditions 3 and 5 already handle.

No item I found is a BLOCKER for a rule-level Gate 0 once changes 1–8 are adopted. If changes 3, 4, 5 and 8 are not adopted, I do not concur.

## Independence disclosure

I am an AI agent instance of the same model family used by the project team. I was launched by the agent that wrote the resolution audit under review (`2026-11-17-gate0-source-resolution.md`). I had a fresh context with no access to that agent's reasoning, and I followed source-first ordering: Phase A notes were written and saved before I opened any project audit, ledger, registry, STATUS or decision file. I did not read `2026-11-15-gate0-findings.md`, `STATUS.md`, or `research/decisions/*`. Shared model priors, a shared tool environment, and the launcher's framing of the task (which listed the issues and sources to read) mean that **independence is limited**. This review should not be recorded as satisfying a human or coauthor independent-review requirement. I recommend a human reviewer check at least B.0, B.2 items 1–4 and 7–11, and the verdict's data-rights reasoning before the gate decision is recorded.
