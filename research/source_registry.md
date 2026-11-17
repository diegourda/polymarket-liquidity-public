# Source registry

Baseline access date for this source review: 2026-11-15 UTC. SRC-016 to SRC-018 and the additional captures at the end were added on 2026-11-17. SRC-009 through SRC-012 live pages were re-opened on 2026-11-16; their entries note printed dates and retained archive capture times. We used the Internet Archive CDX index to find capture times. A capture/publication time is not a policy effective date.

## SRC-001 — Liquidity Mining & Trading Rewards

- Publisher: Polymarket.
- URL: [Legacy Polymarket documentation](https://legacy-docs.polymarket.com/liquidity-mining-and-trading-rewards).
- Archived URL: [2024-03-15 07:58:50 UTC](https://web.archive.org/web/20240315075850/https://legacy-docs.polymarket.com/liquidity-mining-and-trading-rewards).
- Type: Primary.
- Supports: An early experiment with per-block rewards for liquidity in selected markets. It also describes a separate trader fee-reward pool and community bounties. The page says the first seven-day epoch had about 50,000 USDC and 10,000 UMA. It omits the year for “Feb 17th.”
- Evidence excerpt: “Liquidity rewards are calculated per block.”

## SRC-002 — Liquidity Rewards

- Publisher: Polymarket Documentation.
- URL: [Current documentation](https://docs.polymarket.com/programs/liquidity-rewards).
- Archived URLs: [2026-02-23 08:50:00 UTC](https://web.archive.org/web/20260223085000/https://docs.polymarket.com/market-makers/liquidity-rewards); [2026-06-13 09:40:21 UTC](https://web.archive.org/web/20260613094021/https://docs.polymarket.com/market-makers/liquidity-rewards).
- Type: Primary.
- Supports: Current scoring rules. Each market has a reward rate, minimum order size, maximum spread, and allocation dates. The score gives more weight to larger and tighter orders. The book is sampled once per minute at a random offset. Near the price limits, both sides must qualify. The page also records temporary World Cup and crypto TWAP reward pools.
- Evidence excerpt: “Each market configures a max spread and min size cutoff.”

## SRC-003 — Liquidity Rewards Help Center article

- Publisher: Polymarket Help Center.
- URL: [Liquidity Rewards](https://help.polymarket.com/en/articles/13364466-liquidity-rewards).
- Archived URL: [2026-02-22 17:27:53 UTC](https://web.archive.org/web/20260222172753/https://help.polymarket.com/en/articles/13364466-liquidity-rewards).
- Type: Primary.
- Supports: Resting limit orders can earn quote rewards. The minimum payout is $1 per day. The maximum spread and minimum size vary by market. The article says rewards are paid near midnight UTC.
- Evidence excerpt: “The total rewards, max spread, and minimum shares required vary by market.”

## SRC-004 — Fees

- Publisher: Polymarket Documentation.
- URL: [Current fee documentation](https://docs.polymarket.com/trading/fees).
- Archived URLs: [2026-02-20 17:45:09 UTC](https://web.archive.org/web/20260220174509/https://docs.polymarket.com/trading/fees); [2026-04-22 23:25:54 UTC](https://web.archive.org/web/20260422232554/https://docs.polymarket.com/trading/fees); [2026-05-15 17:22:52 UTC](https://web.archive.org/web/20260515172252/https://docs.polymarket.com/trading/fees); [2026-08-07 18:31:28 UTC](https://web.archive.org/web/20260807183128/https://docs.polymarket.com/trading/fees).
- Type: Primary.
- Supports: Fee markets changed over time. The February capture lists five-minute and 15-minute crypto markets. It lists new NCAAB and Serie A markets from February 18, 2026. That capture shows rate 0.25 and exponent 2 for crypto, and rate 0.0175 and exponent 1 for the listed sports markets. Later captures show a broader category schedule and a different fee formula. The fee page says fees go to the taker side only.
- Evidence excerpt: “NCAAB and Serie A markets (starting February 18, 2026 for new markets).”

## SRC-005 — Maker Rebates Program Help Center article

- Publisher: Polymarket Help Center.
- URL: [Maker Rebates Program](https://help.polymarket.com/en/articles/13364471-maker-rebates-program).
- Archived URLs: [2026-02-26 04:30:00 UTC](https://web.archive.org/web/20260226043000/https://help.polymarket.com/en/articles/13364471-maker-rebates-program); [2026-06-05 17:55:34 UTC](https://web.archive.org/web/20260605175534/https://help.polymarket.com/en/articles/13364471-maker-rebates-program).
- Type: Primary.
- Supports: The February snapshot says only 15-minute crypto markets had taker fees. It records a 100% maker rebate for January 9–11, 2026, then 20% for January 12–18. It says only filled maker orders qualify. The June snapshot shows category-level rebates. The current page, dated July 21, says payouts are in USDC and lists a 20% Sports rebate. It also says fees apply only to markets deployed on or after their activation date.
- Evidence excerpt: “Maker Rebates are funded by taker fees collected in 15-minute crypto markets.”

## SRC-006 — Maker Rebates Program

- Publisher: Polymarket Documentation.
- URL: [Maker Rebates Program](https://docs.polymarket.com/programs/maker-rebates).
- Archived URL: [2026-08-07 18:31:44 UTC](https://web.archive.org/web/20260807183144/https://docs.polymarket.com/programs/maker-rebates).
- Type: Primary.
- Supports: Filled resting orders qualify. Taker fees fund maker rebates. The current page gives the fee-curve weighting rule, per-market calculations, a $1 daily minimum payout, and a category rebate table. It says fee-free markets earn no maker rebate. It describes daily payouts in pUSD, but its API examples call the returned amount `rebatedFeesUsdc` and describe it as USDC.
- Evidence excerpt: “Maker rebates are funded by taker fees.”

## SRC-007 — Trading Fees Help Center article

- Publisher: Polymarket Help Center.
- URL: [Trading Fees](https://help.polymarket.com/en/articles/13364478-trading-fees).
- Archived URLs: [2026-02-26 15:02:07 UTC](https://web.archive.org/web/20260226150207/https://help.polymarket.com/en/articles/13364478-trading-fees); [2026-11-08 18:50:05 UTC](https://web.archive.org/web/20261108185005/https://help.polymarket.com/en/articles/13364478-trading-fees).
- Type: Primary.
- Supports: The February snapshot says only 15-minute crypto markets had fees. The current article gives category rates and says only takers pay. Its table lists a 15% Sports maker rebate.
- Evidence excerpt: “Only 15-minute crypto markets have taker fees enabled.”

## SRC-008 — Market Details

- Publisher: Polymarket Documentation.
- URL: [Market Details](https://docs.polymarket.com/market-data/market-details).
- Archived URL: No archived copy was used. We opened the current page on 2026-11-15 UTC.
- Type: Primary.
- Supports: Fees and rewards have separate market-level fields. A market can expose `feesEnabled` and a fee schedule with rate, exponent, taker-only status, and rebate rate. Reward fields include minimum size, maximum spread, and dated allocations.
- Evidence excerpt: “The fee schedule determines how fees vary with price, which side pays them, and what share is returned to makers.”

## SRC-009 — Polymarket Exchange Upgrade: April 28, 2026

- Publisher: Polymarket Help Center.
- URL: [Exchange upgrade article](https://help.polymarket.com/en/articles/14762452-polymarket-exchange-upgrade-april-28-2026).
- Published date shown on the live article: 2026-07-17. Live page re-opened: 2026-11-16. Archived capture: [2026-04-28 11:13:46 UTC](https://web.archive.org/web/20260428111346/https://help.polymarket.com/en/articles/14762452-polymarket-exchange-upgrade-april-28-2026).
- Type: Primary.
- Supports: The article states a planned April 28, 2026 cutover at about 11:00 UTC, a roughly one-hour pause and order-book clearing, new contracts and order-book architecture, pUSD collateral, API migration, and fee calculation at match time. It says fees are charged in USDC rather than shares. The cited archive was captured after the stated cutover began; this source alone does not verify actual completion or reopen time.
- Evidence excerpt: “On April 28, 2026 at ~11:00 UTC” (planned start); “All existing order books will be cleared during the maintenance window.”

## SRC-010 — Sponsor Market Rewards

- Publisher: Polymarket Help Center.
- URL: [Sponsor Market Rewards](https://help.polymarket.com/en/articles/13755867-sponsor-market-rewards).
- Archived URLs: [2026-02-18 15:03:00 UTC](https://web.archive.org/web/20260218150300/https://help.polymarket.com/en/articles/13755867-sponsor-market-rewards); [2026-11-07 21:22:10 UTC](https://web.archive.org/web/20261107212210/https://help.polymarket.com/en/articles/13755867-sponsor-market-rewards).
- Type: Primary.
- Supports: A sponsor deposits USDC to fund quote rewards for a chosen market. The live article is printed March 12, 2026 and was re-opened 2026-11-16; the February 18 capture predates that printed date. Current terms include a $0.10 per-day minimum and next-00:00-UTC cancellation/refund boundary. The February archive says funds were locked until the end or resolution. Neither the printed date nor earliest capture establishes the first sponsorship or effective start of the program.
- Evidence excerpt: “Your USDC is deposited into the Rewards smart contract.”

## SRC-011 — Holding Rewards

- Publisher: Polymarket Help Center.
- URL: [Holding Rewards](https://help.polymarket.com/en/articles/13364459-holding-rewards).
- Archived URLs: [2026-02-21 20:55:59 UTC](https://web.archive.org/web/20260221205559/https://help.polymarket.com/en/articles/13364459-holding-rewards); [2026-06-13 09:02:37 UTC](https://web.archive.org/web/20260613090237/https://help.polymarket.com/en/articles/13364459-holding-rewards).
- Type: Primary.
- Live article printed date: 2026-06-01; re-opened 2026-11-16. The February archive states `4.00%` annualized; the June archive/live text states `3.25%`. Eligible positions are randomly sampled once each hour and paid daily. The source names the Polymarket Treasury as the funding source. The effective date/time and timezone of the change from `4.00%` to `3.25%` are UNKNOWN; no position or payment was checked.
- Evidence excerpt: “This iteration of rewards is funded through the Polymarket Treasury.”

## SRC-012 — Taker Rebate Program

- Publisher: Polymarket Documentation.
- URL: [Taker Rebate Program](https://docs.polymarket.com/programs/taker-rebates).
- Archived URL: [2026-08-07 18:31:39 UTC](https://web.archive.org/web/20260807183139/https://docs.polymarket.com/programs/taker-rebates).
- Type: Primary.
- Live page re-opened: 2026-11-16. Supports: The program page states “goes live on Thursday, May 28, 2026.” Only taker trades earn weighted volume under the listed program rules. It lists category weights, tier thresholds, rebate percentages from `3%` through `50%`, and one-time tier bonuses. The page does not state the launch time/timezone or provide evidence of the first actual payout. Funding source is not stated.
- Evidence excerpt: “The Taker Rebate Program goes live on Thursday, May 28, 2026.”

## SRC-013 — Fees page

- Publisher: Polymarket.
- URL: [Current Fees page](https://polymarket.com/fees).
- Archived URLs: [2026-03-27 13:52:00 UTC](https://web.archive.org/web/20260327135200/https://polymarket.com/fees); [2026-05-12 14:15:32 UTC](https://web.archive.org/web/20260512141532/https://polymarket.com/fees); [2026-10-22 02:50:15 UTC](https://web.archive.org/web/20261022025015/https://polymarket.com/fees).
- Type: Primary.
- Supports: The current page shows several fee schedule versions, including sports versions 2 and 3. It lists an NFL and NCAAF fee value of 0.03 for October 2026. It also says Polymarket International and Polymarket US are separate entities.
- Evidence excerpt: “Polymarket operates globally through separate legal entities.”

## SRC-014 — Polymarket fees on 15-minute crypto markets

- Publisher: The Block.
- URL: [The Block report](https://www.theblock.co/news/business/2026-01-06-polymarket-adds-taker-fees-to-15-minute-crypto-markets-to-fund-liquidity-rebates-384461).
- Archived URL: No archived copy was used.
- Type: Secondary.
- Supports: This report was published on January 6, 2026. It reports a taker fee for 15-minute crypto markets and says the fee funded maker rebates. It is a lead only. It does not prove the effective date or an official announcement date.
- Evidence excerpt: “Polymarket has added a taker-only fee on its 15-minute crypto markets.”

## SRC-015 — Terms of Use

- Publisher: Polymarket.
- URL: [Terms of Use](https://polymarket.com/tos).
- Effective date shown: 2026-08-11. Live page re-opened: 2026-11-17 UTC.
- Type: Primary.
- Supports: The Terms list automated scraping or removal with data-mining tools, robots, crawlers, or similar tools among prohibited conduct for the Site, other Interfaces, or Features. A separate clause restricts access to Data directly or through an API for Capital Market Clients and market-data distributors unless Polymarket agrees in writing. The project has no written clarification for this proposed research use. These clauses are recorded as a data-rights blocker; this entry does not make a legal determination about how Polymarket classifies this project or endpoint.
- 2026-11-17 re-read (section on prohibited conduct): "Features" includes the smart-contract Protocol. The "Data" definition explicitly includes data obtained "on-chain, whether in raw, derived, aggregated, or anonymized form". The Data-access restriction applies to (i) Capital Market Clients, defined as non-retail professional entities in capital-markets activity (examples include market making, proprietary trading, hedge funds, financial technology companies, and their affiliates), and (ii) market-data distributors. A separate clause prohibits redistribution of Data to those parties. Another clause prohibits "any manual process to monitor or copy any of the material" without prior written consent "for any other unauthorized purpose". Whether a project member's affiliation makes the project a Capital Market Client affiliate is a fact only the user can supply. No legal determination is made here.

## SRC-016 — Predictions Changelog

- Publisher: Polymarket Documentation.
- URL: [Current changelog](https://docs.polymarket.com/changelog) (redirects to `/changelog/predictions`).
- Archived URLs (CDX digest in brackets): [2026-02-20 04:59:29 UTC](https://web.archive.org/web/20260220045929/https://docs.polymarket.com/changelog) [V7CMOQHOZZKF3665S4W4U4EB3QPA5NHI]; [2026-05-15 17:22:52 UTC](https://web.archive.org/web/20260515172252/https://docs.polymarket.com/changelog) [RIEM4FACOI4BIGWG3ZVGD3R72OCUR2SK]; [2026-11-17 11:21:46 UTC](https://web.archive.org/web/20261117112146/https://docs.polymarket.com/changelog/predictions) (capture requested by this project).
- Type: Primary. Dated developer-facing release notes.
- Supports, with the first capture that contains each entry:
  - 2026-01-05: taker fees enabled on 15-minute crypto markets; maker rebates in USDC funded by taker fees (2026-02-20 capture).
  - 2026-02-11: taker fees "to be enabled on NCAAB ... and Serie A markets on February 18, 2026"; per-market rebate calculation (2026-02-20 capture).
  - 2026-02-12: 5-minute crypto markets "launched with taker fees enabled" (2026-02-20 capture).
  - 2026-03-01: from March 6, 2026, fees and maker rebates extend to all crypto markets; "Only new markets created after March 6 are affected" (2026-05-15 capture).
  - 2026-03-17: March Madness quote-reward pool above $2M; orders must rest at least 3.5 seconds to be eligible (2026-05-15 capture).
  - 2026-03-30: "Fee Structure V2": fees apply to ten listed categories; geopolitical and world events stay fee-free (2026-05-15 capture).
  - 2026-03-31: fees should be calculated from the market `feeSchedule` object (2026-05-15 capture).
  - 2026-04-17: CLOB V2 cutover planned for 2026-04-28 at about 11:00 UTC; new exchange contracts; pUSD replaces USDC.e as collateral; fees set at match time (2026-05-15 capture).
  - 2026-04-28: "CLOB V2 is live on production"; resting orders from before the cutover did not migrate (2026-05-15 capture).
  - 2026-07-02: World Cup markets moved to a 0.0025 tick (2026-11-17 capture only).
  - 2026-07-10: Sports taker fee rate 0.03 to 0.05 "at midnight UTC"; Sports maker rebate 25% to 15% (2026-11-17 capture only; corroborated by the SRC-007 2026-07-14 capture).
  - 2026-07-24 04:00 UTC: matching-latency change (2026-11-17 capture only).
  - 2026-08-07 and 2026-08-14 00:00 UTC: crypto up/down markets resolve on Chainlink TWAP; 5-minute window changed from 30 to 60 seconds (2026-11-17 capture only).
  - 2026-08-17 11:00 UTC: crypto taker delay 250 ms to 50 ms; 2026-09-04 14:00 UTC: 50 ms to 150 ms (2026-11-17 capture only).
- Limits: A changelog date is a publication or stated effective date. It is not proof of first market-level activation. No capture exists between 2026-06-18 and 2026-11-17, so entries dated in that period were first archived by this project and could have been edited after publication.
- Evidence excerpt: "Only new markets created after March 6 are affected."

## SRC-017 — Migrate to Polymarket Protocol V2

- Publisher: Polymarket Documentation.
- URL: [Protocol V2 overview](https://docs.polymarket.com/migrate/polymarket-v2/overview).
- Archived URL: [2026-11-17 11:22:04 UTC](https://web.archive.org/web/20261117112204/https://docs.polymarket.com/migrate/polymarket-v2/overview) (capture requested by this project).
- Type: Primary.
- Supports: New markets move to a new position system (PositionManager) and exchange (ExchangeV3) in three planned phases: 2026-11-23 08:30 ET (crypto up/down for six assets and three weather markets), 2026-11-24 (BTC and ETH up/down, other crypto, weather, commodities, finance, minor sports), and 2026-12-01 (major sports and others). Existing CTF markets keep their contracts. Later phases depend on "correct reward scoring" and liquidity in earlier phases.
- Limits: Planned dates for a future event. A secondary source (polynode documentation) reports test markets from 2026-10-05 to 2026-10-30; this is not verified from a primary source.
- Evidence excerpt: "Existing CTF markets keep their current contracts for trading, settlement, and redemption."

## SRC-018 — Contract addresses

- Publisher: Polymarket Documentation.
- URLs: [Pre-upgrade Contract Addresses page](https://docs.polymarket.com/resources/contract-addresses); [current Contracts page](https://docs.polymarket.com/resources/contracts).
- Archived URLs: [2026-03-29 23:36:02 UTC](https://web.archive.org/web/20260329233602/https://docs.polymarket.com/resources/contract-addresses) [UCYP2WNA3DFSLVE7HMEGDASRBI66O2DC]; [2026-11-17 11:24:53 UTC](https://web.archive.org/web/20261117112453/https://docs.polymarket.com/resources/contracts).
- Type: Primary.
- Supports: Pre-upgrade CTF Exchange `0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E`, Neg Risk CTF Exchange `0xC5d563A36AE78145C45a50134d48A1215220f80a`, collateral USDC.e `0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174`. Current CTF Exchange (V2) `0xE111180000d2663C0091e4f400237545B87B996B`, Neg Risk CTF Exchange (V2) `0xe2222d279d744050d28e00520010520000310F59`, pUSD `0xC011a7E12a19f7B1f670d46F03B03f3342E82DFB`, Protocol V2 ExchangeV3 `0xe3333700cA9d93003F00f0F71f8515005F6c00Aa`. Conditional Tokens `0x4D97DCd97eC945f40cF65F87097ACe5EA0476045` is unchanged.
- Limits: Documentation addresses are not proof of the emitter of a specific fill. Deployment blocks and ABIs are not verified here.

## Additional captures for existing entries (added 2026-11-17)

- SRC-005: [2026-07-14 20:39:27 UTC](https://web.archive.org/web/20260714203927/https://help.polymarket.com/en/articles/13364471-maker-rebates-program) shows Sports 25% rebate with a 0.03 fee rate ("Updated over 2 weeks ago"); [2026-11-17 11:24:38 UTC](https://web.archive.org/web/20261117112438/https://help.polymarket.com/en/articles/13364471-maker-rebates-program) is dated July 21, 2026 and shows Sports 20% rebate with a 0.05 fee rate, payout in USDC.
- SRC-006: [2026-11-17 11:23:20 UTC](https://web.archive.org/web/20261117112320/https://docs.polymarket.com/programs/maker-rebates) shows Sports 15%, payout in pUSD, a fee-holiday rule (0% fee means no rebate), and a public `GET /rebates/current` read that returns `date`, `condition_id`, `asset_address`, `maker_address`, and `rebated_fees_usdc`.
- SRC-007: [2026-06-10 16:58:40 UTC](https://web.archive.org/web/20260610165840/https://help.polymarket.com/en/articles/13364478-trading-fees) shows Sports fee rate 0.03 for Sports markets created on or after March 30, 2026, and says other categories are future expansions; [2026-07-14 20:39:27 UTC](https://web.archive.org/web/20260714203927/https://help.polymarket.com/en/articles/13364478-trading-fees) shows all ten categories, Sports 0.05 fee rate and 15% rebate.
