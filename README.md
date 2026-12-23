# Which blockchains are best for stablecoin payments between banks?

There is no single best chain: for stablecoin payments between banks, the realistic options in 2026 include Ethereum and Base (where J.P. Morgan's deposit token JPM Coin runs), Solana and Stellar, the stablecoin-gas chains Arc and Tempo, and bank-focused networks such as Canton and Rayls. In my one-day test on 16-17 December 2026 (UTC), all seven public chains I measured showed the sender, receiver and amount of every sampled payment; for confidential flows, the options among these are Canton, where each party sees only its own part, and Rayls, where, according to its docs, payments can run on a permissioned Private Network and Enygma shields them from the public, but not from the network operator, who can give an auditor access.

Speed and cost split the public chains. Solana, Arc, Tempo, the Rayls Public Chain and Stellar were final within seconds, Ethereum and Base took about 19 to 20 minutes for the oldest block in each batch to become final, and the median network fee ran from $0.0000023 on Stellar to $0.0117 on Ethereum.

What I did: 24 hourly read-only runs on seven mainnets (16 Dec 2026 10:44 UTC to 17 Dec 2026 10:04 UTC), plus 96 payments of my own on four testnets. The plan was written first and its hash was put on the Rayls testnet before the first run. Every raw file, the scripts and a checker that recomputes every number from my runs are in this repo.

Video walkthrough of this test: https://youtu.be/F3jNxVjv0TA

The same answer on Binance Square: https://www.binance.com/en/square/post/400504043788058

Short version on X: https://x.com/Smolder_AR/status/2134222702848397544

## Key findings

1. **Is the newest block already final?** On the Rayls Public Chain it was, in all 21,472 polls. On Tempo it was in 99.98% of 21,409 polls, and on Arc in 92.5% of 21,569 polls (never more than 5 blocks behind). Solana's finalized slot was a median of 1 slot (0.215 s) behind the newest. Stellar closed a ledger a median of every 5 seconds (4,306 ledgers), and a closed ledger is final.
2. **Ethereum and Base finalize blocks in batches.** The oldest block in each batch became final a median of 1,142 s (about 19 minutes) after its own timestamp on Ethereum and 1,208 s (about 20 minutes) on Base. Base's docs give "~20m" for L1 batch finality.
3. **My own payments, same script and same clock.** Submit to final took a median of 0.85 s on Arc testnet, 2.05 s on Rayls testnet, 965 s on Ethereum Sepolia and 1,150 s on Base Sepolia. All 96 payments were confirmed and finalized.
4. **Fees.** The median network fee per stablecoin transfer was $0.0000023 on Stellar, $0.000024 on Tempo, $0.00045 on Base, $0.00046 on Solana, $0.00063 on Arc, 0.001008 USDr on the Rayls Public Chain and $0.0117 on Ethereum (p95 $0.169).
5. **Visibility.** In all 2,370 sampled mainnet transfers, the sender, the receiver and the amount could be read from public data without any key.
6. **Issuer controls.** USDC on Ethereum, Base, Arc, Solana and Stellar, and every Tempo token I checked, carries an issuer-side control: blacklist and pause in USDC's code on Ethereum and Base, blacklister and pauser roles on Arc's USDC, pause and burn-blocked roles on Tempo's TIP-20 tokens, a freeze authority on Solana's USDC and revocable authorization on Stellar's USDC. On the Rayls Public Chain, USDr is the native gas token, built into the chain, so it has no USDC-style role functions to read; my read does not show whether USDr can be restricted in another way. On Rayls Private Networks, the operator can freeze a participant, and a token can be frozen per chain (docs).
7. **Enygma Public (testnet pilot).** My private send showed no USDr transfer, neither of my addresses and no amount on the explorer. My public control send showed all three.

## Comparison table

Measured columns come from my runs. Docs and news columns are linked in the Sources list with the date I read them.

| Chain | Fee paid in | Newest block final? (my watch) | Time to final, median | Median fee per transfer (transfers sampled) | Sender, receiver, amount public? | Issuer control (my read) | Bank use today (source) |
|---|---|---|---|---|---|---|---|
| Ethereum | ETH | No, finalized block a median of 79 blocks behind | Oldest block per batch 1,142 s after its time; my Sepolia payments 965 s | $0.0117 (420) | Yes, 420 of 420 | Blacklist and pause in USDC code | JPM Coin for institutional clients since Oct 2026 (The Block); Visa settlement pilot (Visa) |
| Base | ETH | No, finalized block a median of 5,115 blocks behind | Oldest block per batch 1,208 s after its time; my Base Sepolia payments 1,150 s | $0.00045 (480) | Yes, 480 of 480 | Blacklist and pause in USDC code | JPM Coin since Nov 2025, "24/7, near-instant settlement" (The Block); Visa pilot |
| Solana | SOL | 1 slot behind (median) | 0.215 s | $0.00046 (64) | Yes, 64 of 64 | Freeze authority set | Visa pilot |
| Stellar | XLM | A closed ledger is final | One ledger every 5 s (median) | $0.0000023 (480) | Yes, 480 of 480 | Authorization revocable, clawback off | Visa pilot |
| Arc | USDC | Yes, 92.5% of polls | My testnet payments 0.85 s | $0.00063 (445) | Yes, 445 of 445 | Blacklister and pauser roles | Visa pilot. Validators (not banks) include BlackRock, DTCC, ICE, Mastercard and Visa (The Block) |
| Tempo | USD stablecoins | Yes, 99.98% of polls | Not tested with my own payment | $0.000024 (480) | Yes, 480 of 480 | Pause, issuer and burn-blocked roles, transfer policy | Visa pilot; design partners include Standard Chartered, Visa and Mastercard (The Block) |
| Rayls Public Chain | USDr | Yes, 100% of polls | My testnet payments 2.05 s | 0.001008 USDr, the same in every payment I saw (1 sampled mainnet transfer, 24 testnet payments) | Yes, 1 of 1 | USDr is the native gas token, built into the chain; no USDC-style role functions to read | Mainnet since 30 Apr 2026 (Rayls docs) |
| Rayls Private Network and Sovereign (not measured) | Gasless (docs) | n/a | n/a | n/a | Private Network membership is permissioned; with Enygma on Sovereign, members see proofs, not contents; Enygma shields from the public, not from the network operator (docs) | The operator can freeze a participant; a token can be frozen per chain (docs) | See "Where Rayls fits" |
| Canton (not measured) | n/a | n/a | n/a | n/a | Each party sees only its own part of a transaction (Canton docs) | n/a | Visa pilot; HSBC simulated tokenised deposit pilot (FF News); Societe Generale EURCV and USDCV planned (Cointelegraph) |

The full numbers (p50, p95 and maximum per chain) are in [results/TABLE.md](results/TABLE.md) and [results/summary.json](results/summary.json).

## What banks use or pilot today

J.P. Morgan's deposit token JPM Coin (JPMD) went live on Base on 12 November 2025 for institutional clients and came to Ethereum on 19 October 2026 (The Block). Cointelegraph reported in January 2026 that it plans to launch natively on Canton during 2026; I found no source confirming that launch yet.

Visa's stablecoin settlement pilot, where issuers and acquirers settle with Visa, supports nine chains: Avalanche, Ethereum, Solana and Stellar, plus Arc, Base, Canton, Polygon and Tempo, added on 29 April 2026 (Visa).

Swift started a live pilot of its blockchain-based shared ledger for tokenised deposits with 17 banks on 9 July 2026. The article does not name the chain (The Block).

On Canton, HSBC completed a simulated tokenised deposit pilot (FF News, 12 April 2026), and Societe Generale announced plans to deploy its EURCV and USDCV stablecoins (Cointelegraph, 13 May 2026).

The Rayls docs list Núclea, which supports 150+ financial institutions in Brazil, and XP Inc.'s USDXP stablecoin among institutions in production.

Tron and the XRP Ledger also came up when I asked Google this question on 16 December 2026. I did not measure them, and they did not appear in the bank sources above.

## How to choose, by what the bank needs (my read)

If the payment must be final within seconds, Solana, Arc, Tempo, the Rayls Public Chain and Stellar all met that in my runs. On Ethereum and Base, my test payments took about 16 minutes on Sepolia and 19 on Base Sepolia to become final, and on mainnet the oldest block in each batch took 19 to 20 minutes, even though a payment shows up in a block much sooner.

If the treasury team wants fees in dollars rather than in a volatile token, Arc (USDC), Tempo (USD stablecoins) and the Rayls Public Chain (USDr) charge gas in a dollar token. On Ethereum, Base, Solana and Stellar, fees are paid in ETH, SOL or XLM.

If other banks must not see who paid whom and how much, none of the seven public chains does that by default: every sampled transfer was readable. Canton is private by design, Arc's opt-in privacy was still in development at its mainnet launch on 16 September 2026 (The Block), and Rayls offers permissioned Private Networks plus Enygma, which shields the sender, recipient and amount from the public, but not from the network operator, who can give an auditor access.

If the counterparty bank already holds JPM Coin, Ethereum and Base are where that token is today.

## Where Rayls fits

Rayls has a Public Chain, Sovereign chains and Private Networks, and Enygma for privacy.

The Rayls Public Chain is a public chain, live on mainnet since 30 April 2026, with gas paid in USDr, which the docs describe as "pegged 1:1 to the US dollar and backed by USDC bridged from Ethereum". In my runs its finalized block was the newest block in every one of 21,472 polls, and a simple transfer cost 0.001008 USDr (21,000 gas at 48 gwei) in the 1 mainnet transfer I sampled and in all 24 of my testnet payments. Like the other public chains, it shows sender, receiver and amount.

For flows that must stay confidential, Rayls has Sovereign chains and Private Networks. A Sovereign chain is "operated by a single institution", Private Network membership is permissioned with rules "set by the participating institutions", and both are gasless according to the docs. For Enygma on Rayls Sovereign, the docs say proofs are visible to members but "the contents are not". The operator of a Private Network can freeze a participant, which then "can't exchange messages, tokens or Enygma transfers with other participants".

Enygma is the privacy layer. The sender, the recipient and the amount are shielded from the public. On a Private Network, the docs say the network operator can see every transfer but can't move anyone's funds, and an auditor gets access through the operator. On Enygma Public, the docs say the auditor "can read but can't freeze or move funds"; Enygma Public is a testnet pilot on the Rayls testnet.

The Rayls docs list XP Inc.'s USDXP stablecoin and Núclea among institutions in production, and describe Núclea as supporting 150+ financial institutions. Núclea says on rayls.com: "We decided to build our private network with Rayls."

## My Enygma check: what a private payment shows

On 16 December 2026 I made two payments between my two test accounts on the Enygma Public testnet pilot and recorded them.

The private send ([tx](https://testnet-explorer.rayls.com/tx/0xe7b0523ef8294247014a36aec3c30036e3e6afc6481b81b1bd455acf5e46e85b), block 28,768,977, 08:59:05 UTC) showed no USDr transfer, neither of my addresses and no amount. The only token transfer in public data was the RLS fee from the relayer.

The public control send of 0.05 USDr ([tx](https://testnet-explorer.rayls.com/tx/0x03866f54d42acd2b718b93ae4505b4a3f0a1cb8b6676906d74babdb5475c9e9e), block 28,769,261, 09:01:41 UTC) showed my sender address, the receiver and the amount.

## What a year of payments would cost (estimate)

This is an estimate, not a quote. Take a bank that sends 10,000 stablecoin payments a day for a year (3,650,000 payments) and multiply by the median network fee I measured, before rounding (Base $0.0004536, Solana $0.0004616, Ethereum $0.011731, p95 $0.1693067; the others as listed above):

| Chain | Network fees per year at the measured median |
|---|---|
| Stellar | $8.40 |
| Tempo | $87.60 |
| Base | $1,655.64 |
| Solana | $1,684.84 |
| Arc | $2,299.50 |
| Rayls Public Chain | 3,679.20 USDr (1 sampled mainnet transfer and 24 testnet payments, same fee; USDr is pegged 1:1 to the US dollar, per the docs) |
| Ethereum | $42,818.15 (at the p95 fee: $617,969) |
| Rayls Private Network | Gasless (docs) |

These are network fees only. They leave out custody, compliance checks, integration, on- and off-ramps and node costs, and the ETH, SOL and XLM fees move with those tokens' prices.

## A checklist for a compliance officer

- When is a payment final, and is that time measured or only documented? Ask for the finalized block, not the block it first appears in.
- Who can see the sender, the receiver and the amount? On every public chain I measured, anyone could.
- Who can freeze, pause or block the stablecoin, and is that written in the token contract?
- Which token pays the fees, and does the bank have to hold a volatile asset for gas?
- Who runs the validators, and is the set permissioned?
- For a private network: who can read every payment (the operator, an auditor), and what can that party do beyond reading?
- The Basel Committee is still reviewing parts of its standard for banks' cryptoasset exposures, with an update due in the first quarter of 2027 (BIS, 3 December 2026).

## FAQ

### Is a stablecoin payment on Ethereum final when it lands in a block?

No. In my runs the oldest block in each finality batch became final a median of 1,142 s (about 19 minutes) after its timestamp. My own Sepolia test payments took a median of 965 s from submit to final.

### Which chains let a bank pay fees in dollars?

Arc (USDC), Tempo (USD stablecoins, no native token) and the Rayls Public Chain (USDr). Rayls Private Networks and Sovereign chains are gasless according to the Rayls docs.

### Can other banks see our payments on a public chain?

Yes. In all 2,370 transfers I sampled on seven public chains, the sender, the receiver and the amount were public. Canton, Rayls Private Networks and Rayls Enygma are designed to change that.

### Can the stablecoin issuer freeze a payment?

For USDC on Ethereum, Base, Arc, Solana and Stellar, and for every Tempo token I checked, the issuer has a control: blacklist and pause for USDC on Ethereum and Base, blacklister and pauser roles on Arc, a freeze authority on Solana, revocable authorization on Stellar, pause and burn-blocked roles on Tempo. On the Rayls Public Chain, USDr is the native gas token, built into the chain, so it has no USDC-style role functions to read, and my read does not show whether USDr can be restricted in another way; on a Rayls Private Network the operator can freeze a participant (docs). Whether and when anyone uses these controls is policy, which I did not test.

### Where does Rayls fit for bank-to-bank stablecoin payments?

Rayls fits when banks want confidential payments that the network operator or an auditor can still read: Private Networks for members, Sovereign chains for each institution and Enygma for privacy. Its Public Chain gives public settlement in USDr, with the same fee, 0.001008 USDr, in the 1 mainnet transfer I sampled and my 24 testnet payments, and a finalized block that was always the newest block in my runs.

## Glossary

- Finality: the point after which a payment cannot be reversed by the chain.
- Deterministic finality: a block is final as soon as it is produced, with no waiting period.
- Gas: the network fee, paid in the chain's fee token.
- Who can still read an Enygma payment: on a Private Network, the network operator, and an auditor gets access through it; on Enygma Public, the auditor, who the docs say can read but can't freeze or move funds.
- Private Network: a Rayls network whose members are permissioned institutions.
- Rayls Sovereign: an EVM chain run by a single institution.

## Method

Every hour a GitHub Actions run did the following, read-only on mainnet:

- Finality watch, 15 minutes per chain. On the EVM chains it read the newest and the finalized block every 1 to 3 seconds. On Solana it read the processed and finalized slots, and on Stellar the newest closed ledger, every second.
- Fees and visibility: up to 20 recent direct stablecoin transfers per chain from the newest blocks. The fee is what the sender paid; ETH, SOL and XLM fees were converted at the Coinbase spot price read in the same run.
- Issuer controls: read-only contract calls (paused, blacklister, pauser, roles, transfer policy), the Solana mint's authorities and the Stellar issuer's flags.

In the same run, one 0.01 payment went from my Bank A test wallet to my Bank B test wallet on the Rayls testnet (USDr), Arc testnet (USDC), Ethereum Sepolia (USDC) and Base Sepolia (USDC). Times come from the sender's own clock on a GitHub-hosted runner, so they include the network round trips.

EVM block timestamps have a resolution of one second. So for Arc, Tempo and Rayls I report whether the newest block was already final plus my own payment times, as the plan said. The second column of results/TABLE.md, time seen as final after the block's timestamp, is kept for every chain in the raw results.

### One change from the plan

The plan said one run per hour from a schedule at minute 17. That schedule did not fire when the test started on 16 December, so all 24 runs came in four blocks of six, each started by a commit to `config/BLOCK`, with the job itself keeping one hour between runs. The 24 runs started at 10:44 UTC on 16 December and ended with the last data commit at 10:04 UTC on 17 December. No run was dropped.

## Proof that the plan came first

[PLAN.md](PLAN.md) was written on 16 December 2026 before any run. Its SHA-256 is `7059a5bc5c0e5990bc8f1b3eadfc14763c6812c10e54523bf5277dd2baa4c13c`, written in the data field of [this Rayls testnet transaction](https://testnet-explorer.rayls.com/tx/0x96bbd53433b9d5db4fc2b5a88cd65a03a97a3260bd97b74decafee325418243b) (block 28,762,953, 08:04 UTC). The record is in [anchor/](anchor/).

## Reproduce the numbers

```
git clone https://github.com/smolderar/stablecoin-bank-payments-check
cd stablecoin-bank-payments-check
python scripts/check.py
git diff --stat
```

`check.py` needs no network. It rebuilds results/TABLE.md, results/summary.json and data/SHA256SUMS from the raw JSON in data/runs; no diff means you got the same numbers.

## Repo layout

- `PLAN.md`: the plan, hashed before the first run
- `anchor/`: the on-chain record of the plan hash
- `data/runs/<UTC time>/`: raw JSON of each run (watch, fees, sends, controls, prices, log)
- `data/SHA256SUMS`: hashes of every raw file
- `results/`: TABLE.md and summary.json, rebuilt by the checker
- `scripts/`: scanner, sender and checker

## Limits

- One day, 24 runs, from GitHub-hosted runners through public endpoints. Another day or another endpoint can give other numbers.
- My payments were on testnets. Mainnet fees and visibility come from other people's transfers.
- On the Rayls Public Chain one direct USDr transfer appeared in my sample windows. Its fee, 0.001008 USDr, matches the 21,000 gas at 48 gwei that all 24 of my Rayls testnet payments also paid.
- Solana gave 64 simple transfers in the windows and Arc 445; the other chains gave 420 to 480.
- Public endpoints failed 58 calls in total (Solana watch 34, Arc fees 20, Ethereum fees 3, Arc watch 1). They are kept in the data, and no run stopped.
- Canton and Rayls Private Networks and Sovereign chains cannot be watched from outside. They are described from their docs.
- The Enygma check was one private and one public send between one pair of test accounts, on the testnet pilot.
- Issuer controls show what the contracts answer. How an issuer uses them was not tested.

## Sources (read on 16 December 2026 unless noted)

Every source in one list: [SOURCES.md](SOURCES.md)

- Rayls architecture: https://docs.rayls.com/docs/rayls-high-level-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=smolderar
- How Enygma Public works: https://docs.rayls.com/docs/how-enygma-public-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=smolderar
- Rayls Enygma, who sees what (read 23 Dec 2026): https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=smolderar
- Rayls auditing (read 23 Dec 2026): https://docs.rayls.com/docs/auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=smolderar
- Rayls freezing participants: https://docs.rayls.com/docs/freezing-participants?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=smolderar
- Rayls freezing tokens: https://docs.rayls.com/docs/freezing-tokens?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=smolderar
- Rayls: https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=smolderar
- Arc chain docs: https://docs.arc.io/arc-chain.md
- Arc mainnet launch (The Block, 16 Sep 2026): https://www.theblock.co/news/ecosystems/2026-09-16-circle-launches-arc-mainnet-with-blackrock-and-visa-among-validators-mints-10-billion-arc-tokens-415250
- Arc opt-in privacy in development (American Banker): https://www.americanbanker.com/news/circle-publicly-releases-arc-blockchain-to-institutions
- Tempo fees: https://tempo.com/developers/docs/protocol/fees
- Tempo mainnet and design partners (The Block, 18 Mar 2026): https://www.theblock.co/news/ecosystems/2026-03-18-tempo-mainnet-goes-live-with-machine-payments-protocol-for-agents-394131
- Base transaction finality: https://docs.base.org/base-chain/network-information/transaction-finality
- Solana finality (read 18 Dec 2026): https://solana.com/developers/docs/defi/finality
- Stellar consensus (read 18 Dec 2026): https://stellar.org/learn/stellar-consensus-protocol
- Canton privacy model (read 18 Dec 2026): https://docs.canton.network/overview/learn/privacy-model
- JPM Coin on Base (The Block, 12 Nov 2025): https://www.theblock.co/news/business/2025-11-12-jpmorgan-deposit-token-jpm-coin-378493
- JPM Coin on Ethereum (The Block, 19 Oct 2026): https://theblock.co/news/business/2026-10-19-jpmorgan-jpm-coin-deposit-token-ethereum-418874
- JPM Coin to Canton (Cointelegraph, 7 Jan 2026): https://cointelegraph.com/news/jpm-coin-heads-to-canton-network
- Visa adds five blockchains for settlement (Visa, 29 Apr 2026; read 18 Dec 2026): https://investor.visa.com/news/news-details/2026/Visa-Accelerates-Stablecoin-Momentum-Adding-Five-Blockchains-for-Settlement/default.aspx
- Swift ledger pilot with 17 banks (The Block, 9 Jul 2026): https://www.theblock.co/news/ecosystems/2026-07-09-swift-launches-blockchain-ledger-for-tokenized-deposit-pilot-with-17-banks-407687
- HSBC tokenised deposit pilot on Canton (FF News, 12 Apr 2026): https://ffnews.com/newsarticle/paytech/hsbc-announces-successful-tokenised-deposit-pilot-on-the-canton-network-demonstrating-interoperability/
- Societe Generale on Canton (Cointelegraph, 13 May 2026): https://cointelegraph.com/news/societe-generale-expands-tokenized-collateral-and-stablecoin-push-on-canton-network
- Basel Committee review (BIS, 3 Dec 2026): https://www.bis.org/media-releases/20261203-basel-committee-review-prudential-standard-banks-cryptoasset-exposures
- My own payments, run 24 (17 Dec 2026, 09:43 UTC run): Arc testnet https://explorer.testnet.arc.io/tx/0xf2106880515e09965e5838ebe2de1bbbe6a3e09856ff6b469f78310de6acf6a1, Rayls testnet https://testnet-explorer.rayls.com/tx/0xd38b11f122d3afb141b30d0c6f49145564e094d680cf1c9500f402e39ccbb1df, Sepolia https://sepolia.etherscan.io/tx/0x5dc31a843878ebafa1678fc30d252ffcb0951c6880f7c8b85f5f9bc19f9f3b57, Base Sepolia https://sepolia.basescan.org/tx/0xf756f850430b56a7cc30fd908b9134534d6232c3ffd0c935904ace7ca39c988b

I'm part of The Rail, the Rayls community program, which rewards contributions.
