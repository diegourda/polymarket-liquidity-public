# Does paying for quotes or fills improve execution?

## A. What could a trader execute?

Diego, the published books now give us a direct answer for a 100-share purchase at one observation time. We can also price a named opportunity and verify one actual settlement. We still lack a comparison that attributes any improvement to paying for quotes or fills.

### Quantity and price at the same observation

On 11 November at 17:56 UTC, Vultax walked the offers on the first outcome of each market. All 180 eligible busy books displayed 100 shares. In the random group, 134 of 316 eligible books had all 100 at the best ask, 172 required walking to higher prices, and 10 could not supply the order. In the 306 books displaying enough asks for 100 shares, the median price of that order was 0.49 cents per share above the best ask before fees. [Published tables and selection rules](https://vultax.com/research/prediction-market-order-size-depth-audit)

Across the original 1,500 draws, between 195 and 743 markets could show 100 shares for both a buy and a sale. Of 316 screened books, 205 had bids for at least 1,000 and only 10 were short on asks. For the upper bound, 526 had no bid, 214 were empty, seven had no ask and those 10 were short. Even the most favorable case puts two-sided capacity below half. The read spanned 18 seconds.

The market on a 25-basis-point Fed rise in January 2027 displayed 243.11 YES shares at 0.54. Under the reported fee schedule, a 100-share buy at that offer would have cost 55.242 in collateral, including 1.242 in fees. One July buyer actually paid 26.3027 pUSD for 115.07 shares, including a 0.9873 fee. [July settlement example](https://arxiv.org/html/2610.06412v1)

### Does an incentive explain the difference?

In July sports, the scheduled taker fee on 100 shares at 0.50 rose from 0.75 to 1.25. If collected fees equal total allocation weights, a maker supplying that order accrues 0.1875 under either announced rule, even if competitors trade more. A conflicting 20% share gives 0.25 afterwards. Market-day fees, weights and credits would settle which rule operated. A study of 120 MLB games before and 167 after reports half-spread plus fee rising from 1.22 to 1.74 cents per share. It lacks full-size books and an unaffected comparison. [Published MLB study](https://mysports.ai/en/research/polymarket-fees-trading-cost/)

### What can timing tell us?

All 15 published Lula YES books in a 78-minute election-count window offered 100 shares within two cents of the best ask. At one or more reads the first 100 shares would have cost at most $56.31 before fees. An October 20 source names the election on a zero-fee schedule. Archive locators for the Lula market on October 19 and 25 narrow the check for a pre-existing exemption. Actual gross charges on both dates would establish its exposure. The election ended before the waiver did. [Coelho, section 4.6](https://arxiv.org/html/2611.00338v1#S4.SS6)

In a July study, none of 194 BTC books read about ten seconds before expiry could support 100 shares of the study’s favourite at a price of $0.98 or less per share. Earlier reads cannot establish how many 100-share orders were available. [Corrected results](https://github.com/houssem98/polymarket-btc-5m-research/blob/6185751e7ba91659326570b2137d6fb2ec67e693/FINDINGS.md#L908)

A February case reports replenishment within one to three minutes of sweeps. Its figures sum offers up to five cents or plot depth every ten minutes. A refill at a worse price would register there. Timing recovery at the original terms requires the matched sweep, the preceding best price, observed depletion and returning size at that price or better. [Published case](https://marketmeaning.com/reports/jesus_manipulation_report.pdf)

## B. What evidence would change the decision?

### Start the account trace with the payment

Among 523 paid accounts with no maker execution in Wang's 25 BTC contracts, at least 485 executed as makers in wider histories. Their earnings cover all markets. The records do not assign those fills to the market or period that earned an individual's credit. [Wang, supplementary Tables B2–B3](https://ars.els-cdn.com/content/image/1-s2.0-S0165176526004933-mmc1.pdf)

One participant reported first-day quote earnings and a fill during the session in each of five selected markets. For Databricks the participant reported $0.213 in earnings and a July 7 purchase of 50 NO at $0.72. The printed daily totals fall $0.23 short of the session total. The earning cutoff and receipt time are unknown. [Operator report](https://github.com/tlafargue/polymarket-research/blob/8a808e1e3b286d37f4709f726fe374a07d3ce671/studies/2026-07-09-rewards-pilot-live.md)

For one consenting account, select the earliest eligible credit from an ordered register before inspecting fills. Reconcile the whole credit against independently listed markets, days and adjustments. An earlier credit of uncertain eligibility keeps selection open. Check both outcome tokens and match routes for earning-period executions. After receipt, separate orders already resting from orders accepted later. The proposed pilot caps spending at $0 and intake at 25 earning rows and 8 MiB. The inquiry remains unsent.

### Preserve the November comparison

At review on 19 November the announced launch on 20 November at 23:59 UTC was still ahead. The protocol, candidate rule and three file references were fixed. A named roster and independent scores were still missing. Keep inactive pairs. Date a roster reconstructed after follow-up as retrospective. Near 200,000 maker points, verify independent scores, attributed gross fees and actual rebates on both sides. October's fee holiday overlaps the possible score window. The issuer excluded holiday trades from taker points. Its rule for seeding the opening maker score is unknown. Check concurrent taker terms and account and market support. [November announcement](https://docs.polymarket.com/programs/fee-and-rebate-changes-november-2026)

A published study of November 1–7 estimates maker rebates from trading in BTC markets. Those estimates cannot verify a wallet’s opening tier or how many separate accounts sat close to 200,000 points. A separate study of 51 active makers reports $1.66m in taker rebates and $1.26m in maker rebates for the same accounts. Verifying each account’s taker terms is part of the maker comparison. [BTC study](https://polbots.com/guides/who-wins-polymarket-btc-minute-markets) · [Payment study](https://polbots.com/guides/how-much-do-polymarket-market-makers-make)

### Decisions for Diego

Diego's decisions are whether 100 extra passive shares per wallet–market pair in 24 hours matter and whether to accept the Phase 1 corrections. The first decision belongs before follow-up. A later dated statement could still verify a financial rule.
