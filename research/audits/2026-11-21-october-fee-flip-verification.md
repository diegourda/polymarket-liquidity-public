# October 2026 NBA/NHL fee change: consolidated policy and settlement audit

21 November 2026 UTC. Gate 0 remains **OPEN** on independent review and final pilot coverage.

## Scope and provenance

October is retained **only as an institutional policy and settlement audit**. No liquidity comparison, including descriptive spreads, depth, volumes or trade-count outcomes, is authorized here. No fill-quality conclusion follows. **PMData stays on hold.** Earlier proposed release checks below are retained as provenance, not an acquisition plan or approval.

This record consolidates the three supplied audit notes listed below. Public-source checks and decoded receipts were performed by their authors; this consolidation makes no new HTTP/RPC requests and does not independently reproduce them. In the reproduced notes, V means a directly checked source/receipt in that author's audit, R means previously audited source evidence not re-fetched by the logger, and U means unknown. Here VERIFIED is limited to those source observations, SUPPORTED to their bounded interpretation, and UNKNOWN to unestablished implementation or stability. No private inventory files or raw response bytes are committed.

### Supplied-note SHA-256 provenance

- `89b15f91-f0ab-4de3-a31b-368a287a238e/october_fee_flip_verification.md`: `e83b2460a4f55c58da4cb1d9e7a8d4db7fdff6c208116128d97d63f8d60bb76b`.
- `69dc5579-4a3e-4fe5-bce6-f685a564ccaa/verification.md`: `e7202bca997a8970c4cab384a1ed3eb270ee1333035ee93aebde9864ea720dac`.
- `84b97587-d137-4bdd-90d3-c1e2aade4c52/verification.md`: `431455983f95fb0320b98bf6f8074a47de2857ffb31fac94d003d05fd60bec03`.

The latest receipt note includes the earlier receipt note verbatim and adds the bounded pregame follow-up. Its full text below preserves the request inventory and transaction hashes available in the supplied record. Private request/response checksums referenced there were not supplied as public inventory and are not fabricated here.

## Published policy and existing project identifiers

**VERIFIED as announced:** Polymarket's [20 October issuer post](https://x.com/Polymarket/status/2112611919593103689), timestamped 18:28:26 UTC, announced a waiver through 31 October for NBA, politics, economics, weather, finance, culture, mentions and tech. NHL was not named. The issuer did not state a timezone or condition-level activation/deactivation times. The third-party Eastern-time endpoint is a timing hypothesis, not verified rollout.

The [19 November project audit](2026-11-19-october-fee-holiday.md) preserves the announcement and archive provenance. The ledger has no exact October NBA/NHL event row: related IDs are **OTH-009** (fee holiday switches taker fee and fee-funded maker rebate off together), **MR-C-SPORTS** (candidate sports rebate schedules), and **TF-NFL-CFB-2026-10** (a separate NFL/NCAAF promotion, not an NHL assignment). Related registry IDs are **SRC-006** (maker-rebate/holiday rules), **SRC-008/SRC-013** (published sports schedules). No ledger rows or assignments are changed here.

**VERIFIED as published, not rollout:** The [21 October taker guide](https://web.archive.org/web/20261021174809/https://docs.polymarket.com/programs/taker-rebates) excludes zero-fee holiday trading from taker rebate credit and weighted volume. The [27 October maker guide](https://web.archive.org/web/20261027161234/https://docs.polymarket.com/programs/maker-rebates) removes fee-funded maker rebates while the charge is zero. This is a bundled fill-incentive change, not one incentive in isolation.

## Consolidated verdict

**SUPPORTED:** The four receipts establish one-sided post-start gross settlement observations before rebates, not a same-condition policy switch or a price curve. **UNKNOWN:** pre-waiver positive Bulls gross charges, in-waiver zero Celtics gross charges, exact activation times, both-outcome coverage, pregame exposure, NHL curves at interior prices and stable native/sponsored quote terms. In particular, the dated zero Celtics configuration and later positive receipt do not establish a zero-to-positive *debit* switch on that condition.

October does **not** qualify as a single-policy event for liquidity analysis on current evidence. It remains an institutional audit only, with PMData on hold and no fill-quality conclusions. Reconsideration would require dated same-condition gross charges and configurations on both sides, identified activation intervals, targeted pregame evidence, NHL curve checks including interior prices, complete dated native/sponsored reward terms and lifecycle records, and a design separating the bundled taker-fee, maker-rebate and taker-credit changes. These are evidence gaps, not permission for a broad crawl.

## Public-source verification note (supplied, 21 November)

The manuscript settlement table is generated offline by `scripts/render_october_settlement.py` from `data/manifests/october-settlement-input.json`. The derived input contains decoded summary fields only, transcribed from this audit: the logger's `receipt-summary.json` and `results.json` were not found locally. Attachment SHA-256s above supply provenance; raw RPC bytes and private inventories are not copied. `data/manifests/october-settlement-replay.json` records input, audit, script and table hashes, the generation base commit and limitations. Claim-evidence entries OCT-01 through OCT-04 map the observed fee rows; OCT-05 maps the Decimal candidate-charge calculation and comparison at p=0.999 only. The declared 0.00001 pUSD tolerance is a comparison threshold, not a verified rounding rule. This rendering does not independently verify the underlying receipts.

# October fee waiver: public-source verification and logger handoff

21 November 2026 UTC · Polymarket International · Gate 0 remains open.

**Decision: Hold PMData.** The public record supports a league-level waiver and a positive pre-waiver fee configuration on the exact Bulls–Raptors moneyline. It does not verify that this condition's gross taker debits fell to zero, that the Flyers–Sabres debits stayed on the same schedule, or that native and sponsored quote terms stayed stable. The conditions below are lookup keys, not assignments or a collection roster.

## Evidence by boundary

| Boundary | Condition | What the dated sources establish | What is missing |
|---|---|---|---|
| Start | Bulls–Raptors (NBA) | The [issuer page captured on Oct 16 at 04:47:25 UTC][bulls] shows the exact condition open, `sports_fees_v3`, coefficient 0.05, exponent 1, taker-only, and maker rebate pool share 0.15. Oct 15 at 00:51:19 UTC is its published opening time. | A condition-level in-waiver snapshot, gross settlement on each side, and the switch interval. The Oct 19 event-page capture did not contain the market object. |
| Start | Flyers–Sabres (NHL) | The [issuer ID lookup][flyers-id] identifies the same-start moneyline and reports an opening time of Sep 24 at 15:30:26 UTC. NHL is not named in the [issuer announcement][announcement]. The Oct 21 event-page capture did not contain the market object. | Dated schedule and gross debits on both sides. Published opening time does not establish continuous trading. Panthers–Senators is only a backup and has the same missing checks. |
| End | Celtics–Magic (NBA) | The [issuer page captured on Oct 31 at 17:18:17 UTC][magic] shows the exact condition open, `zero_fees`, coefficient 0 and rebate share 0, although `feesEnabled=true`. It reports an Oct 26 opening. | Post-waiver charged state on this exact condition and gross settlement on each side. The Nov 1 event-page capture did not contain the market object. |
| End | Wild–Capitals (NHL) | The [issuer page captured on Nov 1 at 19:47:36 UTC][wild] shows the exact condition open, `sports_fees_v3`, coefficient 0.05, exponent 1, and maker rebate pool share 0.15. It reports an Oct 5 opening. | A dated in-waiver state and gross debits on both sides. The Oct 31 event-page capture did not contain the market object. |

The issuer announced the holiday on Oct 20 at 18:28:26 UTC; the announcement did not specify condition-level activation. The [Oct 22 issuer fee page][fees] shows aggregate counts, not condition membership. [0xinsider][insider] reports 0.05 for NBA games on Oct 11, `zero_fees` by Oct 21 and 0.05 again by Nov 3. [CopyTradeInsider][cti] named Celtics–Pistons on an Oct 20 zero-fee schedule, not Bulls–Raptors. The [Oct 15 Celtics–Pistons capture][pistons] confirms a pre-waiver coefficient of 0.05 on that moneyline; the publisher does not supply a condition-bound receipt. That game was scheduled for 19:00 UTC, near the announcement. Do not substitute it for the next-day pregame match without first ruling out in-game observations.

All three usable captures for the proposed pairs report quote minimum size 50 and maximum spread 4.5. These thresholds on different conditions and dates do not establish stable schedules, budgets or sponsor terms. The issuer's [condition-specific raw rewards endpoint][rewards] returned empty results for all four resolved conditions, both with and without sponsored rewards. This is not evidence of no rewards in October. The [repo audit][audit] documents that a fee holiday also stops fee-funded maker rebates and excludes zero-fee trading from taker rebate credit. This is a bundled change even if quote rewards stayed stable.

## Lookup keys for verification only

The [issuer's market-by-slug endpoint][slug] returned these identities and outcome orders. Use mutable metadata only for the ID crosswalk and reported lifecycle fields, not historical exposure. Times are scheduled starts. The first start pair and its backup are Oct 21 at 23:30 UTC; the end pair is Nov 1 at 20:30 UTC.

| Market | Condition ID | First outcome token | Second outcome token |
|---|---|---|---|
| `nba-chi-tor-2026-10-21` | `0xa7b7af4f22cf97db51b80d4692222b26f6d7c60209abcb1c27ced6c87f52038a` | Bulls: `8478232975053021656102481848967329190182250864822625630950559616369952555004` | Raptors: `99964542458256567041071603202810954439068213855769986773400890577966753751107` |
| `nhl-phi-buf-2026-10-21` | `0x8c09841ceb9ee738e80bde8a456e6d97c1fe31dc5b16e4e779b55726ca56c01a` | Flyers: `27931492123723515904936894792099954551071108138035835518364062014443625648926` | Sabres: `97395659161386210368754628126439734793411523466915252222150588288597312596385` |
| `nhl-fla-ott-2026-10-21` | `0xc63a403473fb2708425e84cd59c8476eb41abe37ad80f669c0eae7b085743e72` | Panthers: `51577654098216909438598446353000359057088537083281122752275219430752362831666` | Senators: `48866081821578022736438008069486146542430511053729421808030028737699960320449` |
| `nba-bos-orl-2026-11-01` | `0x431da6b0a1c4f856599208732d7323118d7de244b26a360b42c84596653b24a6` | Celtics: `8754575571967859429040978385646425208315712633773387856639682916737458834071` | Magic: `95107782957156110510872304274928925895929668922429304485351808249788883294295` |
| `nhl-min-wsh-2026-11-01` | `0x4677ae95cebc3b2202e8738771e793a1c87a0ac29677b7334b1fa5b315a5a2fe` | Wild: `93478196589107898734024812343747936729544420499159747875139706497469075852575` | Capitals: `34810741403602298938322408326881836273644923307747571824936054710028821515750` |

## Release checks for the logger

1. **Verify each boundary before requesting books.** On the exact NBA condition, obtain dated issuer configuration or rollout records and gross pre-rebate taker settlement on each side: positive then zero for the start, zero then positive for the end. Get the same gross-fee evidence and schedule on both sides for the NHL condition. Compare charges at matched prices and sizes or test them against the candidate fee curve; raw dollar debits need not match when the trades differ. Bind records to both outcome IDs, UTC, and the verified taker role. Screen out zero fees consistent with rounding, maker orders, or netting against a refund. If the records only bound the flip, exclude the unresolved interval; do not use the announcement or the published end as an exact switch.
2. **Check quote terms and lifecycle.** Require a dated native and sponsored configuration or an issuer statement covering both sides: rate or budget, qualifying size and spread, eligibility, and each effective interval. Confirm both conditions accepted orders across the candidate interval. Keep only supported pregame windows, accounting for different listing ages, NBA opening-night news, and any suspension. A same-start NHL contract is a comparison candidate, not proof of parallel trends.
3. **Keep receipt access separate.** Start with published or otherwise authorized, condition-bound fee evidence. PMData [L2][l2] and [trade][trades] file schemas do not report realized gross fee debits or quote settings. PMData trade transaction hashes can be absent and are not a unique fill key. If direct Polygon receipt acquisition is needed, Poke should confirm separate source clearance and a bounded request scope first; the [repo's prior receipt check][receipts] treated this separately.
4. **Book pilot only after the evidence clears.** Use the smallest free UTC-day window that contains observations on both sides of the verified boundary. If the start fits Oct 20 UTC, request four L2 files (two outcome books in each market); Oct 19–21 would cost twelve if needed. The end check costs eight across Oct 31–Nov 1 once both dates age into the [free tier][pmdata]. Confirm the vendor's returned outcome mapping for team-labelled contracts; it documents the second L2 book via `outcome=No`. Preserve both clock fields and provenance; check starting snapshots, delta continuity against later checkpoints, and actual market status. Stop on missing files, a bad token mapping, or unresolved gaps. Use internal storage only; no raw redistribution. No causal or fill-quality finding follows from this pilot.

Only public pages, archive metadata and issuer market/reward metadata were checked. No trade histories, receipts or PMData files were pulled.

[bulls]: https://web.archive.org/web/20261016044725id_/https://polymarket.com/sports/nba/nba-chi-tor-2026-10-21
[flyers-id]: https://gamma-api.polymarket.com/markets/slug/nhl-phi-buf-2026-10-21
[announcement]: https://x.com/Polymarket/status/2112611919593103689
[magic]: https://web.archive.org/web/20261031171817id_/https://polymarket.com/sports/nba/nba-bos-orl-2026-11-01
[wild]: https://web.archive.org/web/20261101194736id_/https://polymarket.com/sports/nhl/nhl-min-wsh-2026-11-01
[fees]: https://web.archive.org/web/20261022025015/https://polymarket.com/fees
[insider]: https://0xinsider.com/learn/polymarket-fees-explained
[cti]: https://www.copytradeinsider.com/blog/polymarket-zero-fees-october-2026/
[pistons]: https://web.archive.org/web/20261015054551id_/https://polymarket.com/sports/nba/nba-bos-det-2026-10-20
[rewards]: https://docs.polymarket.com/api-reference/rewards/get-raw-rewards-for-a-specific-market
[audit]: https://github.com/diegourda/polymarket-liquidity-public/blob/ea5053a01/research/audits/2026-11-19-october-fee-holiday.md
[slug]: https://docs.polymarket.com/api-reference/markets/get-market-by-slug
[l2]: https://pmdata.dev/docs/schemas/polymarket/l2
[trades]: https://pmdata.dev/docs/schemas/polymarket/trades
[receipts]: https://github.com/diegourda/polymarket-liquidity-public/blob/ea5053a01/research/audits/2026-11-19-one-receipt-scope.md
[pmdata]: https://pmdata.dev/docs/api-reference


## Latest logger receipt verification and pregame follow-up (supplied, 21 November)

# October fee-flip verification — public, bounded, read-only

**Access:** 2026-11-21 UTC; market/trade requests **23:41:18–23:41:42**, Polygon **23:42:24–23:42:30**. **46 HTTP requests total:** Gamma 4, CLOB 20, Data API 12, Polygon RPC 9, rewards-schema documentation 1 (exact documentation-read time not captured). All returned 200. Serial ≥0.5s pacing per probe; no retries, keys, PMData downloads, book requests, git/data-branch writes or pilot accounting.
**V** = directly checked response/decoded receipt; **R** = supplied attachment's previously audited sources, not re-fetched; **U** = not established. Attachment: `october_fee_flip_verification.md` (f3758073-7213-4b32-8c22-1ef585e060c0). The start-pair contracts are scheduled **Oct 21**, not Oct 20; Oct 20 is the announcement/candidate waiver boundary, not a verified exact activation.

## Sources and coverage
- Gamma: `https://gamma-api.polymarket.com/markets/slug/<slug>`; CLOB: `https://clob.polymarket.com/markets/<condition>`, `/fee-rate?token_id=<token>` for both outcomes, `/rewards/markets/<condition>?sponsored=false|true`.
- Trades: `https://data-api.polymarket.com/v2/trades?condition=<condition>&limit=5`, three cursor pages/condition, **15 rows each / 60 total**, more advertised; no completeness/earliest-trade claim. No gross fee/refund or independently verified maker/taker role in these trade rows. Condition queries do not provide a usable historical fee-settings panel.
- Rewards schema: https://docs.polymarket.com/api-reference/rewards/get-raw-rewards-for-a-specific-market.md explicitly returns **“present and future rewards”**, not a historical archive.
- Polygon: `https://polygon-bor-rpc.publicnode.com`, one `eth_chainId` = 137, four `eth_getTransactionReceipt`, four `eth_getBlockByHash`, selecting the first returned trade per condition without fee-based selection. Receipt/transaction/block bindings checked; block times equal sampled trade times. Existing `scripts/decode_v2_match.py` at code SHA `8152d86` validates supported E111 emitter, event layouts, aggregate taker versus passive roles and fee-event agreement. One node only: no independent finality check.
- Exact conditions/tokens are those in the attachment and `results.json`; all four Gamma condition IDs match. Requests, parameters, access times, status, raw bytes and SHA-256 are in private `~/inventory/october/requests.jsonl` and `rpc-requests.json`; summaries in `results.json` and `receipt-summary.json`. Nothing placed in Git.

## 1. NBA gross taker charges on both sides — PARTIAL, not released
| Exact condition / sampled taker | Receipt UTC / transaction | Gross fee, raw pUSD units | What is verified |
|---|---|---:|---|
| Bulls–Raptors `0xa7b7af4f22cf97db51b80d4692222b26f6d7c60209abcb1c27ced6c87f52038a`; Raptors SELL | Oct 22 02:37:23 / `0xb1f4a9dcbd079c46017036d50e8741f3de112a7a6040a9674426399fa227ad46` | **0** | V: aggregate taker, 17.04 shares, gross proceeds 17.022960 pUSD; actual token payout equals gross; no fee event. One post-boundary observation only. |
| Celtics–Magic `0x431da6b0a1c4f856599208732d7323118d7de244b26a360b42c84596653b24a6`; Celtics SELL | Nov 1 23:18:42 / `0x622960202ad83b670b724d1e7625dc0f41003e48f9dd7a2c2387506ae7ec3a7a` | **53,940** | V: aggregate taker, 1,080 shares, gross 1,078.920000; payout 1,078.866060 and exchange-to-fee-receiver transfer 0.053940 pUSD. One post-boundary observation only. |
- Independent cash-log check uses pUSD `0xc011a7e12a19f7b1f670d46f03b03f3342e82dfb` Transfer events and the repository-audited six-decimal interpretation: charged samples pay gross minus the emitted fee; fee receiver gets that amount. No same-receipt compensating payout to the sampled taker was found. These are gross execution fees before later rebates, not maker fees/net rewards.
- Attempt to disprove the zero-fee interpretation: Bulls taker price is 0.999, so the candidate `0.05 × shares × p × (1−p)` predicts **0.000851148 pUSD**, well above one raw unit; zero is not explained by ordinary raw-unit rounding. Contract rounding rules were not newly audited. Both taker identity and full gross payout were checked, not inferred from Data API side alone.
- R: attachment gives a positive Oct 16 Bulls configuration and zero Oct 31 Celtics configuration. V: current Gamma returns rate **0** for Bulls, **0.05** for Celtics; these are mutable retrieval-time fields, not dated rollouts. All eight current CLOB token rates are `base_fee=1000`, including the zero-fee Bulls receipt; do not equate this legacy parameter with realized historical charges.
- **U:** pre-waiver positive gross charge on the exact Bulls condition, in-waiver zero gross charge on the exact Celtics condition, both outcome coverage and exact switches. Trade probes only span Bulls **Oct 22 01:49:02–02:37:23** and Celtics **Nov 1 23:06:39–23:18:42**, after scheduled starts; they do not certify pregame exposure. No positive→zero or zero→positive condition-level flip is verified.

## 2. Same NHL fee curve throughout — SAMPLE CONSISTENCY ONLY
- Flyers–Sabres `0x8c09841ceb9ee738e80bde8a456e6d97c1fe31dc5b16e4e779b55726ca56c01a`: **Oct 22 02:12:42**, tx `0x6d089f3521314dd4cd5c68ecff6828b89d4c0c992c06ebcdb87f00de9e29f3b4`, verified Flyers taker SELL of **23.25 shares**, gross **23.226750**, fee **0.001160**, payout **23.225590 pUSD**; matching fee-receiver transfer.
- Wild–Capitals `0x4677ae95cebc3b2202e8738771e793a1c87a0ac29677b7334b1fa5b315a5a2fe`: **Nov 1 23:23:25**, tx `0xf133f54e9f2efb2bea8c3cb3a7fb64623dda54bcb4cecb83f026d80c3649d5a6`, verified Wild taker SELL of **2.98 shares**, gross **2.977020**, fee **0.000140**, payout **2.976880 pUSD**; matching fee-receiver transfer.
- Both are at price **0.999**. Candidate coefficient 0.05/exponent 1 gives **0.0011613375 / 0.0001488510** pUSD respectively, within 0.00001 of observed fees; Celtic sample similarly predicts 0.053946 versus 0.053940. This is descriptive consistency at one price, not identification of the entire curve or a newly verified rounding rule.
- V: both current Gamma schedules return rate 0.05/exponent 1, rebateRate 0.15. U: dated same-condition curves/debits on both sides and stability **throughout** either interval. Probe bounds: Flyers **Oct 22 02:06:23–02:12:42**, Wild **Nov 1 23:03:15–23:23:25**; all post-start, limited pages, no stable pregame or continuous-trading proof.

## 3. Stable native/sponsored quote terms — UNKNOWN
- V: all four current Gamma/CLOB responses show minimum size **50**, maximum spread **4.5**; CLOB `rewards.rates=null`. All **eight** raw-rewards queries (native and sponsored-folded) return **count 0**. All four conditions are currently closed/not accepting orders.
- These are current/forward-looking interfaces on resolved contracts. Empty responses do **not** mean no historical rewards. R: the attachment's dated captures show the same thresholds at isolated dates, not complete budgets/rates, eligibility, sponsors, effective intervals or lifecycle continuity. Public responses checked here cannot establish stability of those terms over either window.

**Decision:** retain the hold on October books/identification. Four role- and cash-bound receipts provide useful one-sided settlement evidence, but neither NBA condition has both sides verified, NHL “throughout” and quote-term stability remain unverified, and all sampled fills are post-start. Further work needs specifically targeted dated pregame configuration and transaction evidence; no broad receipt/history crawl or PMData acquisition was performed.

## Bounded pregame follow-up — no cheap isolating source established
On **2026-11-21 at 23:56:51 UTC**, one HTTP 200 documentation/source request to the [pinned official V2 trading interface](https://github.com/Polymarket/ctf-exchange-v2/blob/ccc0596074f4dfd62c944fbca4de252893b82b4b/src/exchange/interfaces/ITrading.sol) confirmed that **tokenId is not indexed** in either `OrderFilled` or `OrdersMatched`; indexed fill fields are order hash, maker and taker. This agrees with the prior complete receipts from the supported E111 deployment: token ID is in event data, not a topic. Consequently the proposed tokenId-topic `eth_getLogs` query cannot isolate the Celtics–Magic or Wild–Capitals conditions; putting token ID in a topic would silently select the wrong thing or return false emptiness. No alternative cheap pregame-isolating source was established, and an exchange-wide scan would violate the no-broad-crawl constraint. Stopped before block searches/log/receipt requests: **1 follow-up request of ≤150, 0 RPC calls**, exact source bytes/time/SHA-256 saved in `followup-interface.json`; no PMData endpoint/key used. Same-condition zero→positive NBA charges and NHL curve agreement on both sides at prices 0.2–0.8 remain **unverified**; earlier one-sided results are unchanged.
