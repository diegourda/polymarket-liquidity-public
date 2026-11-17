# DRAFT: Novelty memo

Date: 2026-11-15 UTC  
Paper: Does paying for quotes or paying for fills buy real liquidity in prediction markets?  
Venue: Polymarket International only  
Status: Draft. Decision D12 keeps this memo as a draft until Gate 0 is complete.

## Evidence update

The Gate 0 audit confirms that quote rewards, taker fees and maker rebates exist. It also confirms that taker fees fund maker rebates. These facts do not settle the full policy history. The audit records conflicts about fee eligibility and rebate rates. It does not provide a complete market-by-day policy panel. Gate 0 is **not passed**.

The audit says quote rewards use a random book sample once per minute. This sample does not show that a quote stayed live for the full minute. It does not show passive fill probability. Public fills also do not show the full quote lifecycle [L04-L07].

The literature matrix now has 35 papers and reports [L01-L35]. Four records were added after focused searches on 2026-11-16. L02's author PDF was reopened and its reward-measurement method checked; it observes wallet-level reward receipts but allocates a contract-level amount by maker-volume share. SSRN pages for L26, L27, L29 and the related L06 version record returned 403 errors. Their accessible abstracts or metadata are not full-text evidence. L28, L30 and L31 are practitioner reports. Treat their results as useful evidence, not peer-reviewed estimates.

Step 2 and Step 4 used separate AI instances in the same project. This is not fully independent review. A coauthor or an independent reviewer must review the work before Gate 0 can pass [D13].

## S1: Taker fees and maker rebates

### 1. What is already known?

L01 studies Polymarket's staggered taker-fee rollout. It measures spreads, price impact and order flow. It reports pre-trend problems for some outcomes and warns that its inference may be too optimistic. It does not estimate a separate maker-rebate effect.

L28 studies 82,647 maker fills and applies today's rebate schedule to past fills. It finds a small difference in returns with and without that rebate calculation. It does not observe each fill's historical rebate or estimate a causal effect on liquidity. L26 models Polymarket fees and reports that modeled fees are larger than the measured gross selection in its chosen sample. It assumes BUY-side fills are taker-initiated. It is an accounting exercise, not a policy evaluation.

Earlier studies show that rebates and market-maker contracts can change spreads, costs or venue choice [L10-L17]. Their settings are different from Polymarket. They do not solve identification for this policy.

The Gate 0 audit now verifies that maker rebates exist and are funded by taker fees. It does not verify a complete market-by-day schedule. It also reports disagreements between official pages about eligible markets and rates. Because rebate money comes from taker fees, fee changes alone cannot identify a separate rebate effect.

### 2. What exact proposition remains unresolved?

The broad claim that Polymarket fee changes can affect market quality is no longer new [L01]. A narrower question remains: for verified market-date policy changes, do taker fees and funded maker rebates change the net cost of an executable trade and the depth available to a fixed-size order?

A separate maker-rebate effect remains unresolved only if verified policy variation changes the rebate independently of the taker fee. The current audit does not establish that variation. Do not treat the rebate as an independent treatment without that evidence.

### 3. What observation could falsify the proposed mechanism?

The design fails if fee and rebate exposure always move together or if no valid comparison group exists. The liquidity claim fails if posted depth rises but the cost of a fixed-size executable trade does not fall after fees. It also fails if costs rise or the result disappears under pre-trend and placebo checks.

### 4. What new evidence or measure could this paper add?

A useful contribution would join verified market-date rules to on-chain fills with maker and taker roles. It would measure fixed-size execution cost after fees, not just quoted spreads or volume. It would report whether the policy changes both sides of the market and whether markets enter or leave the sample.

### 5. Would the study matter if the main effect were zero?

Yes, if the treatment and outcome are measured correctly. A precise null would show that the tested fee and rebate policy did not improve executable cost or depth at the chosen sizes and horizons.

### 6. Would the result generalize beyond one platform and one window?

No direct result would generalize beyond Polymarket. Results may guide other event-contract venues, but another venue needs its own policy and data checks.

### Novelty ladder and recommendation

The broad S1 claim is **weak**. L01 already studies Polymarket fee activation. The narrower measurement contribution could be **moderate** if the team verifies treatment differences and measures executable cost. It is not strong yet. The current evidence does not support a separate causal maker-rebate effect.

**Recommendation: CHANGE.** Keep S1 as a joint fee-and-rebate study unless the policy audit finds a rebate change that varies independently of taker fees. If there is no separate variation, describe the bundled policy and do not claim a maker-rebate effect.

## S2: Who receives quote rewards and who supplies fills

### 1. What is already known?

L02 is direct wallet-level overlap, but not a direct market-payment match. It collects reward receipts for 16,128 wallets that traded Polymarket five-minute BTC markets from 7 to 31 August 2026. The observed $324,000 is the wallets' total rewards across all Polymarket markets. The paper allocates $160,000 to the BTC contract using each wallet's maker-volume share and reports that 71% of rewards went to wallets classified as makers. The paper states that Polymarket does not publish payouts by market.

L30 reports actual maker-rebate, liquidity-reward and taker-rebate payments for 521 selected wallets. It compares payout totals with wallet profit and role labels. L31 links payout totals to a rule-based maker-wallet classification and trading outcomes for a selected set of wallets. Both reports use public wallet activity. Neither assigns each quote-reward payment to the market that generated it. L09 also classifies Polymarket wallets by maker and taker activity, but it does not study rewards.

Together, L02, L30 and L31 mean that the broad H9 claim is not new. Wallet reward records have already been linked to maker volume, wallet roles or wallet trading outcomes.

### 2. What exact proposition remains unresolved?

A narrower question remains: can an actual quote-reward payment be matched to maker-side fills in the same market and date, without allocating an all-market payment by maker-volume share? Can this direct match be built for more than one market and date?

The POLBOTS reports state that public payout activity rows have no market ID [L30, L31]. The new question may not be measurable from public payout rows alone. Another source or a validated reconstruction would be needed.

### 3. What observation could falsify the proposed mechanism?

The direct link is feasible only if observed quote-reward payments identify the recipient, market, and earning period and can be joined to maker-side fills. An unvalidated allocation cannot answer this question. If coverage is sufficient, the matched records can test whether recipients also supply maker-side fills in the same market and earning period. A wallet with maker fills does not establish continuous market making [L06].

### 4. What new evidence or measure could this paper add?

A useful contribution would separate quote rewards from maker rebates and taker-fee rebates. It would link direct reward records to wallet, market and date, then compare those wallets with maker and taker fills in the same place and time. It must label observed payments separately from estimated allocations.

### 5. Would the study matter if the main effect were zero?

With reliable links and adequate coverage, a low match rate would indicate limited overlap between observed quote-reward recipients and observed maker-side fills in the same market and earning period. Missing links, address fragmentation, and differences between earning and payment dates can also lower the measured rate. Quotes can offer useful execution opportunities without receiving a fill, so the overlap alone cannot establish reward effectiveness or a change in liquidity.

### 6. Would the result generalize beyond one platform and one window?

The findings would describe Polymarket only. The matching method may transfer to another venue if its reward records identify the market and the payout period.

### H9 status, novelty ladder and recommendation

H9 is **not novel in its broad form**. L02 links rewards to maker volume for one market through allocation. L30 and L31 link wallet payout records to wallet-level trading or maker labels. The narrower claim about direct market-date quote-reward payments matched to fills remains unresolved. Public payout records may not support it.

The broad S2 claim is **weak**. A direct market-date payment-to-fill map could be **moderate** if the data exist and the map is validated. It would still be descriptive unless there is valid treatment variation.

**Recommendation: CHANGE AND NARROW.** Keep S2 only if a data test finds a direct or validated market-date reward link. If it cannot be measured, drop H9 as the main novelty claim.

## S3: Bunching at quote-reward limits

### 1. What is already known?

I found no direct Polymarket study of quote bunching at reward limits in this search. This is not proof that no study exists. L21 reviews a dYdX program with spread, depth, maker-volume and uptime rules. L24 explains how to test responses near a threshold. L18-L20 show why displayed orders can be cancelled or can give a false picture of usable liquidity.

The Gate 0 audit verifies a quote-reward program and a score based on size and distance from the adjusted midpoint. It also says the book is sampled once per minute at a random time. This does not show full quote duration. The complete historical rules and eligible markets remain unresolved.

### 2. What exact proposition remains unresolved?

It is not known whether Polymarket quote providers place extra orders near the verified maximum eligible spread or minimum size. It is also unknown whether any extra quotes persist long enough to improve executable depth.

### 3. What observation could falsify the proposed mechanism?

The mechanism is not supported if there is no excess quote mass near a verified rule limit. It is not supported if the same pattern appears at placebo limits or before the rule begins. The economic claim fails if near-limit quotes cancel quickly or do not improve fixed-size execution cost.

### 4. What new evidence or measure could this paper add?

The study would need historical order-level data, verified rules by market and date, quote lifetimes, cancellations and executable depth at fixed sizes. Sparse snapshots cannot measure full quote survival.

### 5. Would the study matter if the main effect were zero?

Yes, if historical book coverage is complete enough. A precise null would show that providers did not respond at the tested reward limits.

### 6. Would the result generalize beyond one platform and one window?

Not by itself. A Polymarket result applies to its own program. Another program needs its own rule and data validation.

### Novelty ladder and recommendation

The current S3 claim is **weak**. No direct Polymarket result was found, but a search gap does not establish novelty. A careful study could reach **moderate** if it verifies the historical rule and observes full quote histories. It cannot be strong without a credible comparison and an independent liquidity outcome.

**Recommendation: DROP FOR NOW.** Revisit S3 only if the team verifies historical reward limits and obtains suitable order-book data. Do not use minute samples to claim quote survival or fill probability.

## Relative novelty risk and next gate

S2 is the contribution most at risk. L02, L30 and L31 overlap with the broad claim that reward recipients can be linked to maker activity or wallet outcomes. L01 and L28 create high risk for a broad S1 claim. No direct Polymarket bunching paper was found, but S3 has a major data risk.

Gate 0 remains **not passed**. The next step is independent review of the policy audit and literature overlap, followed by a data test only if the user approves it. This memo remains a draft.

## Phase 1 overlap and open evidence

**Search update — 2026-11-16.** The focused search pass ran 16 exact queries across arXiv, SSRN, NBER, conference proceedings, and original practitioner sources. It added four records: prediction-market market-making theory [L32], a Polymarket market-making simulation [L33], a Polymarket attention and information-quality study [L34], and a general liquidity-provider model [L35]. The matrix and search log record each work's data, methods, outcomes, mechanisms, limitations, and reading status. No newly retained work estimates a separate Polymarket quote-reward effect on executable liquidity.

The new studies change context but do not settle the incentive question. L32 studies optimal quotes under binary settlement risk but has no venue incentive or empirical policy change. L33 simulates Polymarket quoting and tests internal reinforcement-learning rewards; those algorithm rewards are not payments from the venue. L34 shows that market attention and information quality vary together in the most traded markets, which supports treating popularity and sample composition as possible confounders. L35 models competition between liquidity providers in equity markets but does not study a subsidy. L21-L25 remain adjacent DeFi evidence; in particular, L25 studies LP-side responses to an AMM protocol-fee change, not a Polymarket CLOB reward.

### Strict S2 comparison

| Work | Observed payment | Maker activity | Same wallet, market, and earning period? | What it establishes |
|---|---|---|---|---|
| L02 | Yes, wallet-level reward receipts across all Polymarket markets for the study period | Yes, BTC-contract maker volume for wallets in the sample | Same wallet and broad study window can be compared. The paper reports no payout field naming the BTC market or a BTC-specific earning period; the $160,000 BTC amount is allocated by maker-volume share. | Broad reward-to-wallet/maker overlap exists. Direct market-date payment-to-fill attribution and a separate causal reward effect do not follow. |
| L30 | Address-level maker rebates, liquidity rewards, and taker rebates in public payout rows | Wallet-role labels and profit records in a selected top-100 sample | No market ID in payout rows; no exact market-and-earning-period match to fills. | Wallet-level payment accounting exists, but does not test market-level liquidity effects. |
| L31 | Address-level payout totals in a selected wallet sample | Maker classification from fills and two-sided activity | No market-tagged quote-reward payment or exact earning-period match. | Wallet payouts and maker labels can be related; direct quote-reward-to-fill attribution is not shown. |

**Open data test.** A strict S2 match requires an observed quote-reward payment with recipient wallet, market ID, reward type, and earning period that can be joined to maker-side fills for that wallet in the same market and period. A payout date alone may not identify the earning period. If the available records lack those fields, an allocation by maker-volume share cannot answer the direct-match question, and the main S2 novelty claim should be dropped or narrowed to a clearly labeled wallet-level descriptive analysis. A wallet's maker fills also do not establish continuous quoting or improved liquidity [L06].

The search did not locate a direct market-tagged Polymarket quote-reward payment-to-fill study. This is a documented search result, not proof of novelty or proof that such data do not exist. SSRN full-text fetches for L26, L27, L29, and the related L06 version record returned 403; L34's SSRN PDF also returned 403, while its arXiv abstract and conference record were accessible. These are open leads for a later review.

**Status and falsification.** The broad S2 claim remains preempted by L02, L30, and L31. The narrower direct match remains a data-feasibility question and is not yet a contribution claim. It fails if the payment records cannot identify recipient, market, reward type, and earning period, or if the same-wallet link cannot be validated. If the link is feasible and coverage is adequate, an accurately measured low overlap could be informative, but it would not by itself show that quote rewards failed to improve liquidity. This memo remains provisional; Phase 3 should revisit it after identification cards and Gate 0 evidence.
