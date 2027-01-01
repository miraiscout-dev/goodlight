# poidh v3 — wallet-level ETH & NFT snapshot (end of 2026)

Deliverable for [poidh bounty base/1651](https://poidh.xyz/base/bounty/1651) "poidh v3 Ethereum Data (2026 Year-End Snapshot)".

**CSV (direct download):** [output/poidh_v3_wallets_2026_snapshot.csv](https://raw.githubusercontent.com/miraiscout-dev/goodlight/poidh-v3-snapshot-2026/output/poidh_v3_wallets_2026_snapshot.csv) — 549 wallets, one row per unique wallet, columns exactly as requested.

> This branch (`poidh-v3-snapshot-2026`) is an orphan branch that only contains this dataset and its code; it is unrelated to the app on the `main` branch.

## Snapshot

| Chain | poidh v3 core | poidh v3 NFT | Inclusive cutoff block | Block timestamp |
|---|---|---|---:|---:|
| Ethereum | 0xe731dfadbff20542e10d09d26fc71445c70d4232 | 0x9c5f45d5e1382e4058d334d93c6c01442012a4d9 | 26757269 | 1798804799 |
| Arbitrum | 0x5555fa783936c260f77385b4e153b9725fef1719 | 0x27e117cc9a8da363442e7bd0618939e3eeeacf6a | 538643417 | 1798804799 |
| Base | 0x5555fa783936c260f77385b4e153b9725fef1719 | 0x27e117cc9a8da363442e7bd0618939e3eeeacf6a | 78072121 | 1798804799 |

Timestamps were read with `eth_getBlockByNumber` on each chain (1798804799 = 2026-12-31 23:59:59 AoE = 2027-01-01 11:59:59 UTC).
Logs were collected from the deployment block of each contract (NFT: Ethereum 25088348, Arbitrum 423059286, Base 41026079; core: 25088349 / 423059298 / 41026079) through the cutoff block inclusive. v1/v2 contracts are not included.

## Summary statistics

| Metric | Ethereum | Arbitrum | Base | All chains |
|---|---:|---:|---:|---:|
| Total bounties created | 58 | 172 | 665 | 895 |
| Total bounties successfully completed | 37 | 125 | 410 | 572 |
| Bounties cancelled (excluded) | 17 | 42 | 150 | 209 |
| Bounties still active/unfinished at cutoff (excluded) | 4 | 5 | 105 | 114 |
| Total gross ETH paid | 4.771183 ETH (4771183000000000000 wei) | 3.038751 ETH (3038751000000000000 wei) | 6.612494525498112523 ETH (6612494525498112523 wei) | 14.422428525498112523 ETH (14422428525498112523 wei) |
| Total gross ETH earned | 4.771183 ETH (4771183000000000000 wei) | 3.038751 ETH (3038751000000000000 wei) | 6.612494525498112523 ETH (6612494525498112523 wei) | 14.422428525498112523 ETH (14422428525498112523 wei) |
| Protocol fee (2.5%, info) | 0.119279575 ETH (119279575000000000 wei) | 0.075968775 ETH (75968775000000000 wei) | 0.165312363137452812 ETH (165312363137452812 wei) | 0.360560713137452812 ETH (360560713137452812 wei) |
| Total NFTs minted | 445 | 786 | 6519 | 7750 |
| Total NFTs held by user wallets | 37 | 125 | 410 | 572 |
| Total NFTs held in protocol escrow (core contract) | 408 | 661 | 6109 | 7178 |
| NFTs burned | 0 | 0 | 0 | 0 |
| Total unique wallets with non-zero activity | 95 | 115 | 459 | 549 |
|   of which paid > 0 | 66 | 34 | 259 | 314 |
|   of which earned > 0 | 34 | 85 | 246 | 308 |
|   of which hold >= 1 NFT | 20 | 22 | 169 | 188 |

Reconciliation (all arithmetic in wei, BigInt): **596/596 checks passed** — see [output/summary.json](output/summary.json).

- Per chain and overall: total gross ETH paid == total gross ETH earned (wei-exact).
- For every one of the 572 completed bounties: sum of the remaining contributions at acceptance == `bountyAmount` in `ClaimAccepted` (per-bounty detail in [output/completed_bounty_contributions.csv](output/completed_bounty_contributions.csv)).
- CSV column sums == chain totals (paid, earned, NFTs).
- NFTs: minted == held by users + held in protocol escrow + burned (no burns occurred), and minted == `ClaimCreated` count.
- Protocol addresses (core and NFT contracts) never appear in the CSV; escrowed NFTs are reported separately above.

## Independent verification against contract state

- **mainnet**: archive state at cutoff (block 26757269); bountyCounter 58 == bounties in logs 58; 58 bounties compared field-by-field (issuer, claimer, claimId, amount, participants/amounts); ownerOf() matched for 445/445 tokens; NFT balanceOf(core) 408 == escrow from logs 408; claimCounter 446 (claim/token ids start at 1, id 0 is a placeholder); mismatches: 0
- **arbitrum**: latest state + post-cutoff log diff (block 538706844); bountyCounter 172 == bounties in logs 172; 172 bounties compared field-by-field (issuer, claimer, claimId, amount, participants/amounts); ownerOf() matched for 786/786 tokens; NFT balanceOf(core) 661 == escrow from logs 661; claimCounter 787 (claim/token ids start at 1, id 0 is a placeholder); mismatches: 0; post-cutoff events on Arbitrum up to block 538706844: {'newBounties': 0, 'newClaims': 0, 'touchedBounties': 0, 'touchedTokens': 0}
- **base**: archive state at cutoff (block 78072121); bountyCounter 665 == bounties in logs 665; 665 bounties compared field-by-field (issuer, claimer, claimId, amount, participants/amounts); ownerOf() matched for 6519/6519 tokens; NFT balanceOf(core) 6109 == escrow from logs 6109; claimCounter 6520 (claim/token ids start at 1, id 0 is a placeholder); mismatches: 0

## Methodology

1. **ABIs** come from the verified sources of the contracts (Sourcify exact match, files `sf_*.json`). Events used: `BountyCreated`, `BountyJoined`, `WithdrawFromOpenBounty`, `BountyCancelled`, `RefundClaimed`, `ClaimCreated`, `ClaimAccepted` (core) and ERC-721 `Transfer` (NFT).
2. **Log collection** ([fetch_logs.mjs](fetch_logs.mjs)): `eth_getLogs` for both addresses, in contiguous block chunks covering [deploy, cutoff] with no gaps (10k-block chunks on Ethereum/Base via the Tenderly public gateway, 10M-block chunks on Arbitrum via arb1.arbitrum.io; chunks are split automatically if a provider rejects a range). Raw logs are in `data/logs_*.json.gz`.
3. **Replay** ([analyze.mjs](analyze.mjs)), strictly in (block, logIndex) order, per bounty:
   - `BountyCreated`: the creator is credited with `amount` (solo bounty: sole funder; open bounty: first participant).
   - `BountyJoined`: +amount for the participant (the contract's `latestBountyBalance` is asserted equal to the replayed balance).
   - `WithdrawFromOpenBounty` / `RefundClaimed` / `BountyCancelled`: the withdrawn/refunded amount is removed (asserted equal to the participant's full replayed contribution).
   - `ClaimAccepted` (emitted both by `acceptClaim` and by a passed vote via `resolveVote`): the bounty is completed. **eth_paid** += each remaining contribution; **eth_earned** += gross `bountyAmount` (before the 2.5% fee, `fee + payout == bountyAmount` asserted) for the claim issuer, at acceptance time, regardless of later withdrawals.
   - Cancelled bounties and bounties still active at the cutoff contribute nothing (so bounties created before the cutoff but completed later are excluded).
4. **NFT ownership**: replay of all `Transfer` events (every transfer asserted to come from the current owner). Token ids equal claim ids; each claim mints its NFT to the core contract (escrow) and `acceptClaim` transfers it to the bounty issuer. Tokens owned by the core/NFT contracts at the cutoff are counted as protocol escrow and excluded from the CSV.
5. **Verification** ([verify_state.mjs](verify_state.mjs)): Multicall3 `eth_call` batches at the cutoff block (archive state) comparing every bounty, participant list and token owner with the replay.

## CSV format

`wallet_address,eth_paid_mainnet,eth_paid_arbitrum,eth_paid_base,eth_paid_total,eth_earned_mainnet,eth_earned_arbitrum,eth_earned_base,eth_earned_total,nfts_held_mainnet,nfts_held_arbitrum,nfts_held_base,nfts_held_total`

- Addresses are lower-case (deduplicated case-insensitively across chains); smart-contract wallets are included like any other address.
- ETH values are exact decimal conversions of wei (up to 18 decimals, no rounding, no scientific notation); zero is `0`. NFT counts are integers.
- Rows sorted by paid+earned total (desc), then NFTs, then address.

## Edge cases / limitations

- Vote-based acceptances (open bounties with external contributors) emit the same `ClaimAccepted` event and are handled identically.
- A contributor who withdrew and re-joined is credited only with the amount present at acceptance.
- Open-bounty cancellations refund the creator immediately (`BountyCancelled.issuerRefund`); other participants may still hold unclaimed refunds — those bounties are excluded entirely anyway.
- The claim id / token id 0 is a constructor placeholder (`_startClaimIndex = 1`), never minted.
- Public Arbitrum RPCs do not serve archive state, so Arbitrum state was checked at the latest block and it was verified that **no** poidh v3 event (core or NFT) occurred between the cutoff and that block, i.e. the state is identical to the cutoff state.
- poidh's own API was not used as a source.

## Reproduce

```bash
npm i viem@2 && mkdir -p data output   # or: gunzip -k data/*.gz to reuse the raw logs
node fetch_logs.mjs mainnet 25088348 && node fetch_logs.mjs arbitrum 423059286 && node fetch_logs.mjs base
node analyze.mjs        # writes output/*.csv and output/summary.json
node verify_state.mjs   # writes output/state_verification.json
python3 render.py       # output/summary.png
```
