# Source registry

Baseline access date for this source review: 2026-11-15 UTC. SRC-009 through SRC-012 live pages were re-opened on 2026-11-16; their entries note printed dates and retained archive capture times. We used the Internet Archive CDX index to find capture times. A capture/publication time is not a policy effective date.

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
