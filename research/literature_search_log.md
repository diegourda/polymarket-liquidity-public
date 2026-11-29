# Literature search log

Date: 2026-11-15 UTC (initial pass)
Last updated: 2026-11-19 UTC
Task: Step 4 literature review  
Status: Draft research record

**19 November, executable depth and post-trade recovery.** Searched for historical book slippage, large orders, sweeps and liquidity incentives on Polymarket. Read Dubach [L05], Figure 6, Table 12 and the released aggregation code. Replayed the public hour-level figure inputs and paired depth result. Schneider, *Large Orders, Liquidity, and Price Adjustment in Prediction Markets* (27 September 2026), reports in its abstract that strict episode isolation weakens the relation between relative order size and quote changes. The direct full-text request returned 403. The abstract supports a prior-art comparison on book-implied execution cost. A licensed replication file or incentive effect from Schneider remains unverified. [Primary abstract](https://doi.org/10.2139/ssrn.7531498) · [Dubach replay and attribution](audits/2026-11-19-april-spread-coverage.md)

## Search scope and method

I searched recent Polymarket and prediction-market work first. I then searched DeFi reward programs, maker-taker fees, designated market-maker programs, quote duration and bunching methods.

I used web search, then opened author, publisher, arXiv, Dune, Edge or Myth, POLBOTS and Chaos Labs pages. I also checked Crossref and RePEc records. I did not cite papers from memory.

The earlier search pass screened about 300 displayed result records across ten batches. This continuation used four focused query batches and screened about 70 more displayed records. These counts include duplicates and irrelevant cards. They are not counts of unique papers. The search service did not give stable hit totals for each query.

## Queries used

### Earlier search pass

The first pass searched these groups:

1. Polymarket rewards, rebates, fees, market makers, wallets, wash trading and prediction-market liquidity from 2023 to 2026.
2. The *Polymarket-v1 Database*, staggered taker fees and market quality.
3. Wallet reward receipts, maker volume and five-minute BTC markets.
4. Polymarket book data, quote and fill measurement, price discovery and settlement risk.
5. Maker-taker fees, liquidity rebates and designated market-maker contracts.
6. DeFi liquidity mining, dYdX reward design, AMM fees and address-level reward measurement.
7. Fleeting orders, cancellations, quote stuffing and data resolution.
8. Bunching methods and incentive thresholds.
9. Exact-title and author checks for Akey, Yang, Black, Bessembinder and related work.
10. DOI, journal, working-paper and publisher checks for fee, DMM and microstructure studies.

### Continuation search pass

I ran four more focused query batches:

1. `site:papers.ssrn.com/sol3/papers.cfm 6396698 Yang Skilled Liquidity Provision Prediction Markets`; the exact title with `150 Million Trades`; and SSRN 6191618 / *Who Profits from Prediction Markets?*.
2. Exact searches for *The Friction Ledger* and for Edge or Myth's report on 82,647 Polymarket maker fills.
3. Exact SSRN 7453738 searches for *The Friction Ledger* and its author.
4. Exact searches for Dune's *Who Actually Trades Polymarket?*, arXiv 2307.03935 and Bellia et al.'s DMM paper. I opened the Dune page, arXiv page and INFORMS publisher page.

I also opened the Edge or Myth report and two POLBOTS reports: *Polymarket Rebates and Rewards: Who Gets Paid and How Much* and *How Much Do Polymarket Market Makers Make? 51 Bots Measured*.

## Sources searched and coverage

| Source group | Result |
|---|---|
| arXiv | Opened abstract pages for recent Polymarket and DeFi order-book work. The arXiv record corrected L21's title and author to Colin Chan. |
| SSRN | Search records exposed abstracts and metadata for recent Polymarket work. Direct fetches of SSRN pages for L26, L27 and L29 returned 403 errors. I read the abstracts shown in the indexed SSRN records. I did not read their full papers. |
| NBER | Site-limited queries surfaced the adjacent HFT/execution-algorithm model L35, but no directly relevant Polymarket or liquidity-incentive study. The NBER page returned 403 on open; indexed official metadata and abstract were available. |
| Journals and publisher pages | Opened publisher or RePEc pages for fee, rebate, DMM, fleeting-quote and bunching studies. The INFORMS page confirmed L16's online date, issue, pages and DOI. |
| Dune | Opened the report page for L09. It confirms the title, date, author Filippo Armani and permanent article URL. |
| Edge or Myth | Opened the full 13 Nov 2026 maker-fill report. |
| POLBOTS | Opened two address-level practitioner reports. They describe public Data API payouts and wallet-role rules. |
| Chaos Labs | Opened the dYdX maker-reward distribution report. |

## Matrix status

The matrix now contains 35 papers and reports: 30 academic or working-paper records and 5 practitioner reports. All entries have an abstract or report page, or an indexed abstract, that was read. The `verification_status` field distinguishes `abstract_read`, `substantial_text_read`, and `full_text_read`. Direct SSRN page access failed for L26, L27 and L29; their citation details and abstracts were visible in SSRN search records. Full-text review is still needed before relying on details that appear only in the body of those papers.

I read substantial sections for L01, L02, L04, L05, L06, L21, L22 and L23. I read the full accessible report/article text for L09, L28, L30 and L31. `substantial_text_read` means key methods/results sections were reviewed but the complete work was not read; it is not a synonym for full-text review.

## Citation checks and corrections

- L02: the author PDF was reopened and methods/results checked on 2026-11-16. Wallet-level reward receipts are observed, but the $160,000 contract amount is allocated using maker-volume share; see the Phase 1 L02 evidence check below.
- L07 and L08: the Polymarket SSRN papers were found and their abstracts and author records checked. The accented spelling is restored in the matrix.
- L09: the Dune report page confirms its title, date, author Filippo Armani and permanent URL.
- L16: the INFORMS publisher page confirms that the paper appeared online on 29 Mar 2024 and in *Management Science* 71(1), 184-201, January 2025.
- L21: the arXiv page confirms the title *dYdX: Liquidity Providers' Incentive Programme Review* and author Colin Chan. The earlier matrix used a descriptive title and pseudonym; both are corrected.
- L26: the SSRN search record exposed Ailin Sun's title, date and abstract. The direct SSRN fetch returned 403.
- L27: the SSRN search record exposed Joshua Della Vedova's title, date and abstract. The direct SSRN fetch returned 403.
- L28: the full Edge or Myth page reports the sample, rebate comparison, uncertainty and exclusions.
- L29: the SSRN search record exposed Hsiang-Chieh (Alex) Yang's title, author and abstract. The direct SSRN fetch returned 403.
- L30 and L31: the POLBOTS pages describe their samples, payout fields, role rules and limits. Both are practitioner reports, not peer-reviewed papers.

## Initial-pass verification leads

- L26, L27 and L29: open a direct SSRN version or author-hosted full text before using findings that are not in the abstract. The SSRN fetches returned 403 during this search.
- Broader search completeness: SSRN, arXiv and NBER results do not cover every conference paper, new working paper or industry report. No absence claim proves novelty.

No retained entry comes from memory alone. Search coverage remains broad but not exhaustive.

## Phase 1 L02 evidence check

**Original work and access.** L02 is Guangzhe Wang, “Does a time-weighted average price deter settlement manipulation? Evidence from Polymarket's five-minute bitcoin markets,” *Economics Letters* 269 (2026), article 113297, DOI [10.1016/j.econlet.2026.113297](https://doi.org/10.1016/j.econlet.2026.113297). The publisher page reports online publication on 2026-10-16. The author's PDF was reopened on 2026-11-16. The paper states that supplementary material is available on request; that material was not obtained.

**Fields and method.** The paper identifies a set of 16,128 wallets that traded Polymarket's five-minute BTC contract from 7 through 31 August 2026. It reads reward receipts from each wallet's public activity record. Those receipts sum to $324,000 across all Polymarket markets. The paper then allocates $160,000 to the BTC contract according to each wallet's share of maker volume in that contract. It reports that 71% of rewards went to wallets classified as makers. The paper says Polymarket does not publish payouts by market.

**What can be linked.** A wallet identity can connect an observed all-market reward receipt to that wallet's BTC-contract maker activity over the study period. The period-level maker-volume share supports an allocation to the BTC contract. The paper states that payouts are not published by market and does not report a BTC-specific earning-period field. The allocated $160,000 is therefore not a direct same-wallet, same-market, same-period payment-to-fill match. The paper evaluates a settlement-rule change with no untreated market; liquidity rewards began at the same time, so their separate effect is not identified.

**Reading-status reconciliation.** The earlier matrix labeled L02 `abstract_read`, while the earlier search log grouped it among papers with “full text or substantial sections” read. The author PDF was reopened and its data, methods, reward measurement, and identification discussion reviewed. The matrix now records `substantial_text_read`; the supplementary material and every page of the full paper were not independently checked in this pass.

**Comparison result.** L02 preempts the broad claim that public wallet reward receipts can be compared with maker activity or allocated using maker volume. It does not establish a direct market-tagged reward payment, or a causal quote-reward effect on liquidity. Direct market-date payment-to-fill attribution remains an open data question, not an established novelty claim.

## Phase 1 focused search update

Searches were run on 2026-11-16 UTC across arXiv, SSRN, NBER, a conference-proceedings query, and original practitioner sources. The search service did not return stable result totals, so no search-hit count is reported.

### Exact queries

| Date (UTC) | Query |
|---|---|
| 2026-11-16 | `"Does a time-weighted average price deter settlement manipulation" Polymarket 7445139` |
| 2026-11-16 | `Polymarket quote rewards maker fills wallet market rewards empirical paper payout market id 2026` |
| 2026-11-16 | `DeFi liquidity mining order book maker rebates incentive liquidity provider fills empirical paper` |
| 2026-11-16 | `prediction markets liquidity incentives maker rebates quote rewards market quality research` |
| 2026-11-16 | `Polymarket five-minute Bitcoin reward records 16,128 maker-volume share reward allocation 324000 Wang pdf` |
| 2026-11-16 | `site:arxiv.org Polymarket liquidity market maker rewards rebate maker fills 2026` |
| 2026-11-16 | `site:ssrn.com Polymarket maker rebate reward liquidity payment fills 2025 2026 working paper` |
| 2026-11-16 | `site:nber.org liquidity rebates maker taker fees order book market quality empirical` |
| 2026-11-16 | `site:arxiv.org Polymarket market making liquidity provision incentive order book 2026` |
| 2026-11-16 | `site:papers.ssrn.com Polymarket quote rewards maker fills liquidity incentives market quality 2026` |
| 2026-11-16 | `site:nber.org maker rebate liquidity incentive market quality liquidity provider response` |
| 2026-11-16 | `prediction market liquidity provision maker incentives conference proceedings CLOB market making` |
| 2026-11-16 | `"Market Attention and Information Quality in On-Chain Prediction Markets" findings attention quality Polymarket` |
| 2026-11-16 | `"Market Attention and Information Quality" 7540819 abstract` |
| 2026-11-16 | `NBER Working Paper 25972 "Who Provides Liquidity, and When" authors` |
| 2026-11-16 | `NBER w25972 Who Provides Liquidity, and When working paper authors year` |

### Search results and coverage

- Added L32-L35 after screening recent prediction-market market-making theory, a Polymarket order-book simulation, a Polymarket attention study, and a general liquidity-provider model. They add context on quoting risk, internal agent reward shaping, contract popularity, and competition between liquidity providers. None tests a Polymarket quote-reward payment against maker fills or estimates a separate quote-reward effect.
- L34 was also listed in the BRAINS 2026 program and an institutional repository record as an accepted/in-press conference paper. The accessible arXiv version supports the recorded abstract and methods. It finds that high-attention/low-information contracts are a limited but concentrated portion of its top-volume sample; this is relevant to market selection, not an incentive effect.
- The DeFi search was checked against L21-L25, including the arXiv preprint L25 on Uniswap v3 protocol-fee changes. That study estimates an LP-side response in an AMM setting and reports no large short-run response at its design's resolution. It is adjacent evidence, not a Polymarket CLOB estimate.
- The maker-taker and liquidity-incentive searches were compared with L10-L20 and L22-L24. The NBER result L35 is a theoretical model of HFT and slower execution-algorithm liquidity supply, not a subsidy evaluation. The NBER page itself returned 403 during this pass; the indexed official record exposed the abstract and published-version details.
- A current SSRN record by Maksym Nechepurenko, SSRN 6751284, surfaced with a different title but the same author and sample as L06. Its direct PDF returned 403. It is retained as an unresolved version lead in L06 rather than counted as a second unique paper. The SSRN PDF for the L34 paper also returned 403; its abstract was available from the matching arXiv record and its conference status from the institutional repository.
- No focused search result established a direct market-tagged Polymarket quote-reward payment joined to maker fills in the same market and earning period. This is a search result and open lead, not proof of novelty or proof that the link cannot exist.

## To verify after Phase 1

**Follow-up, 18 November 2026 UTC (19 November in Madrid).** Searched by Wang's title, DOI and “Online Appendix B” for an independently inspectable reward data deposit, and by Polymarket, maker concentration, liquidity rewards and market making for comparable studies. The journal record and author article establish the trading-based sample and the maker-volume allocation. The publisher supplement candidate and author-site homepage returned HTTP 403 on direct requests. Crossref listed no relation for the paper's DOI, and the DataCite related-identifier search returned zero records. These checks do not establish that a supplement is unavailable. Appendix B and the underlying wallet data were not independently audited. No wallet records were downloaded. [Article DOI](https://doi.org/10.1016/j.econlet.2026.113297) · [Crossref metadata](https://api.crossref.org/works/10.1016/j.econlet.2026.113297)

L36 records Singh's original thesis, specifically the distributor sample in section 4.3.2 and the recipient ranking in appendix A.4. L37 records the participant's five-market pilot as a practitioner source. Its account-level selection and missing public evidence for the batch-to-earnings link limit what it establishes. The November update to the novelty memo compares their denominators with L02. Previous notes below describe the outstanding checks and earlier review dates.

- L26, L27, L29, and the related SSRN 6751284 record: open an author-hosted full text or a direct SSRN version before relying on findings outside indexed abstracts. SSRN fetches returned 403 in this pass.
- L02: obtain or reproduce the supplementary wallet/payment data and confirm whether any payout field contains a market ID or earning-period field; the article's stated market-level allocation is not a substitute.
- Broader search completeness: conference proceedings, SSRN, arXiv, and practitioner reports do not cover every new work. Search absence does not establish novelty.

**19 November 2026 UTC, L38.** A targeted search for published account-level quote-payment statements, condition-day earnings, and public replication releases located ClydeScan's dated operator study and a pinned PolyNode credit-event specification. The [source audit](audits/2026-11-19-published-payout-registers.md) records units, sample, competing explanations, deliberate omissions and public-use limits. Neither source's live data routes were queried.

**19 November 2026 UTC, L01 fee-activation check.** Qin and Yang's Table 7 dates activation by category and month. Equation 4 uses condition and month fixed effects. For a fee that applies only to newly created conditions and then stays fixed, a condition has no within-condition change in actual eligibility. Subtracting each condition's mean removes the entire indicator. This matters for the documented March 6 crypto expansion. A surviving exempt market can cross a calendar threshold without incurring the fee. A newly fee-paying market has no untreated observations of its own. Other cohorts can still contribute if their actual rules change within condition. The 30 March changelog leaves geopolitical events exempt, while the paper's category appendix groups Geopolitics under Politics. The published market-month coefficient therefore needs an auditable condition-level assignment and an exempt-market placebo. The authors' typesetting archive contains the coefficient table and event-study figures. It supplies no estimation script or treatment crosswalk establishing how they handled exemptions or partial months. The March label alone cannot show which trades entered a treated observation. [Paper, Tables 7–8 and category appendix](https://arxiv.org/html/2606.04217v2) · [Official chronology](https://docs.polymarket.com/changelog/predictions) · [Offline source and arithmetic checks](../data/manifests/fee-month-identification-20261119T033113Z.json)

Table 8 reports an increase of 0.00805 in the Gibbs coefficient, estimated from trade-price changes and changes in signed direction. That observation does not establish a fee-inclusive price for 100 shares, available quantity at a scheduled time, or post-sweep recovery. The [prior institutional review](audits/2026-11-17-d13-independent-review.md) records conflicting March coverage for categories beyond Sports. A separate calculation by Vultax using the same source tape also warns that the release's USDC fee field can differ materially from the net taker debit after refunds. Its checks against seven settlement windows do not verify which conditions entered Qin and Yang's estimates. Compare independently reconciled charged and exempt conditions before interpreting this as evidence on an incentive. [Vultax, method and limits](https://vultax.com/research/how-does-polymarket-make-money#method) · [Time Seventeen field definitions](https://huggingface.co/datasets/TimeSeventeen/Polymarket-v1/blob/6aee7f317e0edc524386ae97a4882c9272509e15/README.md)

**19 November 2026 UTC, L43.** A September International rewards census found wider quoted spreads in low-volume sports with listed rewards. Its reported medians were 28.4 and 2.0 cents in the funded and other groups. A listed daily rate measures an offer. A start date on a current setting may also be a renewal. The cross section supplies neither the prior exposure of its 10,509 same-day settings nor a pre-change book. This makes it unsuitable for treating these settings as 10,509 independent adoptions. The study withdrew its underlying files. [Original methods and data notice](https://vultax.com/research/polymarket-kalshi-liquidity-rewards) · [Retained edition](../data/manifests/published-quote-list-20261119T034143Z-01a2314b.json)

## Manuscript introduction and related work (29 November 2026)

- Telonex sponsored-reward case study located by web search ("Polymarket sponsored liquidity rewards case study", "Telonex Polymarket rewards") and read in full at the original page; added as L48. One market, no comparison market.
- Standard staggered and stacked DiD method papers added as L49-L52 after checking Crossref (L49, L51, L52), OpenAlex abstracts (L51, L52) and the NBER working-paper page (L50). Callaway and Sant'Anna (10.1016/j.jeconom.2020.12.001), Sun and Abraham (10.1016/j.jeconom.2020.09.006) and Goodman-Bacon (10.1016/j.jeconom.2021.03.014) were verified on Crossref metadata only (no abstract returned) and are not cited.
- No new study was found that compares many detected Polymarket reward-rate changes with stable-terms rewarded comparators on fixed-size executable cost (claim LIT-13); this is a search gap, not novelty.
