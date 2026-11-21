# November maker tiers | pre-cutover evidence amendment

19 November 2026, 01:03 UTC. Proposed feasibility checks for the [dated November protocol](2026-11-19-november-prospective-protocol.md), SHA-256 `03822f84ea0920d34f5443ad83ccdf385066d262af3015d52cc332b395d6256c`. The announced start, 20 November at 23:59 UTC, and the proposed follow-up were still in the future. The reviewer inspected published documentation only. Pre-period fills could already have been observed. No account record or outcome was opened in this review. The observation time, fixed roster and candidate outcome in version 1 retain their original definitions. This addendum proposes diagnostic checks for coauthor review.

## Can we assign the account before follow-up?

**VERIFIED as an announcement.** The maker score uses trailing 30-day maker weighted volume. The venue says Combos and fee-free trades earn no maker rebate. The announcement lists a taker fee coefficient for Combos, so a Combo can generate a taker fee while its maker earns zero on that execution. **UNKNOWN.** The text does not explicitly settle whether a fee-paying Combo maker fill adds to the score determining the rebate rate on subsequent eligible executions. This matters even for a study confined to one ordinary market because the score is account-wide. [November announcement](https://docs.polymarket.com/programs/fee-and-rebate-changes-november-2026.md)

**Synthetic cutoff check.** Suppose the fully covered account has 199,990 units from unambiguous fills. Consider one 100-share Combo maker fill at 0.50 inside the applicable window. Excluding it leaves 199,990. Including it with the announced ordinary weight gives 199,990 + 100 × 0.50 × 0.50 = 200,015. These two possible rules imply 0% and 3% on subsequent eligible ordinary fills. These are conditional scenarios. Do not treat them as exhaustive bounds if the Combo venue uses another size convention, multiplier or time window. Resolve with a versioned scoring specification giving product, maker role, eligible share unit, weight, effective clock and launch seeding, or with an authorized account-level score statement itemizing inclusion and expiry at the landmark. Preserve ambiguous and inactive accounts in the roster with explicit assignment and coverage status.

## Could a change in order capacity explain the contrast?

**VERIFIED as a documented rule.** The venue separately assigns order and cancel rate limits to a signer based on the maker wallet's cumulative 30-day trading volume. The guide describes a three-hour refresh. At 500,000 in that volume, the listed order rate rises from 200 to 400 tokens per second and the cancel rate from 400 to 800. The authenticated rate-limit response can identify that capacity tier and the volume window. Its schema allows manually assigned tiers. The published predictions notification schema documents an upgrade signal for the **taker** rebate tier. Its snapshot date and notification creation time are distinct. Neither source identifies the initial maker rebate tier. [Trading-rate schedule](https://docs.polymarket.com/api-reference/trading-rate-limits.md) · [Signer rate-limit response](https://docs.polymarket.com/api-reference/account/get-rate-limit-tier.md) · [Taker upgrade notifications](https://docs.polymarket.com/programs/taker-rebates.md)

**Synthetic joint crossing.** If the capacity calculation counts filled cash notional, 625,000 maker shares at 0.40 and 312,500 at 0.80 generate 250,000 + 250,000 in cash notional and 150,000 + 50,000 in maker weighted volume. Thus both published thresholds can be reached by the same trades. Whether capacity binds or changes at the proposed clock in the real population is unknown. Check the effective rate schedule, wallet-to-signer mapping, observed capacity tier, refresh time, overrides and pre-period request intensity across the cutoff where permitted. A capacity jump linked to initial maker assignment can change a wallet's ability to submit or cancel orders. If it cannot be separated, retain the financial reconciliation and describe subsequent activity without an isolated rebate-effect interpretation.

## What verifies accrual and what verifies payment?

The pre-change guide specifies a minimum accrued balance of 1 pUSD for a maker payout. The announcement does not establish the post-change payout minimum or disposition of prior accrued balances. A predicted accrual of 0.60 pUSD and no observed transfer can therefore be compatible with an above-cutoff maker. The date-indexed rebate response identifies maker, condition, asset and decimal amount. The wire response can be null for no rows. It contains no transaction identifier, exact earning interval, tier or score. Preserve the returned decimal and the asset contract to establish units. [Pre-change payment guide](https://docs.polymarket.com/programs/maker-rebates.md) · [Rebate response schema](https://docs.polymarket.com/api-reference/rebates/get-current-rebated-fees-for-a-maker.md)

First verify the pre-landmark tier or itemized score. Then reconcile eligible execution fees attributable to the maker with the reported rebate accrual. Verify cash receipt against the issuer's settlement statement and a transfer. The settlement bridge needs opening and closing accrued balances, signed adjustments, threshold and token. A null row, zero-fee trade or missing transfer leaves the account in the follow-up population. None alone verifies a below-cutoff assignment.

## Documentary provenance

Read-only HTTPS requests to the linked venue guides and published OpenAPI document returned the following SHA-256 digests over the response bodies on 19 November 2026 between 01:03:13 and 01:03:14 UTC. These are fingerprints of mutable documentation. Retention here is limited to fingerprints and findings. No live API method was called.

- November announcement — `6137cbcc6da0b11722d44e2cbcfe3c557aac96e89fd7d0a421377e6f2b02dc5f`
- Trading-rate schedule — `4ffd18d2fb860a894f56169e44217254c2f1ee75a3ade039295ce288d4206324`
- Signer rate-limit response — `17b56badada138a5ae67971f9c078df23a456cf02d4753306f5f7de8c9b40a3f`
- Maker payment guide — `74c8c200bc2cc7beb2d1aa8cbf3b8db0d4fec6fd2329f630cd152d85bfab0a6b`
- Taker rebate guide — `8cb85f7d377dc5997cf42f78dbd08207cd95856a64fddb983fab91715c2f9ddc`
- Maker rebate response — `bffed60d00b6448f61b8a3780d4a7d76e2981f6d4c15340ccfc35edb3596edde`
- CLOB API specification — `c4e520bcbdf41e9683701cec713d786b5785de40bf2b6badfdce71539e26ebfc`. [OpenAPI specification](https://docs.polymarket.com/api-spec/clob-openapi.yaml)
