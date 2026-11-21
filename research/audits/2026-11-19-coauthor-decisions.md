# Liquidity incentives on Polymarket International

## Which study should get the next observation?

Diego, our recommendation is to use the next data request to trace one payment for posting quotes. In parallel, keep the November maker rebate protocol ready to test against actual credits. The first study asks who earned the money and where they supplied liquidity. The second asks whether a change in incentives altered maker behavior.

### A. Trace a quote reward to its earning market | First priority

What share of the money paid for quoting went to accounts with a passive execution in the same market and earning period? Select the first eligible credit under a rule written before inspecting trades. Reconcile the transfer to the beneficiary, the entitled trading account and the complete statement of earnings by market. Then check both outcome tokens for passive executions. A recipient with no executions belongs in the sample. Establishing that zero requires complete coverage.

The proposed pilot covers one account, one condition, one earning day and one settlement at zero cost. If a positive amount can be attributed and trading activity classified, repeat on a different date. If only totals are available, report the range consistent with them. A range from 0% to 100% would leave the population share undetermined. Assigning rewards in proportion to executed volume would build our outcome into the allocation. [Earnings data fields](https://docs.polymarket.com/api-reference/rewards/get-earnings-for-user-by-date) · [Wang’s related study](https://www.guangzhe-wang.com/assets/papers/twap-settlement-manipulation.pdf)

### B. Isolate the maker rebate | Preserve the November design

Polymarket announced that at 23:59 UTC on 20 November the first maker tier would pay 3% of eligible taker fees generated once an account reaches 200,000 units of trailing 30-day maker weighted volume. Taker terms also change. First establish whether the credited rebate jumps at the cutoff and whether each account’s score is observable before its follow-up trades. The 20 November daily total would span both regimes under the announced schedule. [Official announcement](https://docs.polymarket.com/programs/fee-and-rebate-changes-november-2026)

With verified assignments, compare subsequent passive activity for makers near the threshold in the same market. Retain accounts with verified zero activity. Strategic sorting, changes in the accounts’ own taker costs, or too few independent accounts would limit the study to a description of the observed payments. A within-market comparison of wallets cannot by itself establish that market-wide execution costs improved.

### What the July transaction already shows

The taker bought 115.07 shares at 0.22 pUSD, paying 25.3154 in principal and 0.9873 in fees. The cash debit was 26.3027 pUSD, or 0.22858 per share, against the paper’s reported midpoint of 0.23. Two resting buy orders acquired 15.07 and 100 shares of the complementary token. The receipt reconciles all three cash flows. Whether either maker later received an incentive payment remains unknown. [Published case, section 5.3](https://arxiv.org/html/2610.06412v1)

## Review choices and fallback evidence

### C. Measure the service available to a trader | Conditional extension

An unfilled quote could have offered a good price for minutes or disappeared as soon as demand arrived. At fixed times, measure how much of a 100-share order the displayed book could fill and at what cost, including fees. After an execution consumes the best price, measure whether liquidity returns within 60 seconds. Order size and horizon are candidates for review before inspecting books.

Consider a 0.20 bid, a 0.24 ask and a 0.01 tick. A band within one tick of the midpoint starts empty. Calling a return to zero “recovery” would reward an empty book. We recommend measuring how many shares return at the old best price or better on the depleted side. Report gaps, closures and sweeps without an observed recovery. Anonymous books can support a market-level measure even when individual quotes cannot be linked to paid accounts.

### What counts as activity after payment?

Keep the earning period separate from the moment cash reached the recipient. A post-payment execution can come from an order resting for hours. An earlier partial fill of the same verified order establishes that the order already existed. Dating a fresh order requires evidence of its first acceptance. Where acceptance is unknown, report time to the next confirmed passive fill and gaps in observation. This describes subsequent activity without assuming a behavioral response to the payment.

### Phase 1 sign-off

The ledger distinguishes taker charges, maker rebates and quote rewards. February sources disagree about early fee coverage. Sports sources disagree on rebate rates. Matching weekdays in the January comparison leaves one weekend per rule. The April migration changed several market features at once. We recommend accepting the documented corrections as a Phase 1 handoff and keeping institutional validation open for the affected markets and dates.

### Decisions for Diego

For Phase 1, accept the proposed corrections with the listed uncertainties or identify a correction. For A, prioritize the one-payment pilot or put B first. For B, retain the prospective protocol or revise the cutoff comparison. For C, keep the book study conditional on validated data or defer it. A short response naming each choice and any decisive objection is sufficient.

The team has drafted the availability inquiry. The missing input is one real payment linked to its earning components, with documented usage rights and coverage. Scientific agreement on the design and permission to obtain the records are separate decisions.
