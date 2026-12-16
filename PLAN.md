# Plan: which blockchains are best for stablecoin payments between banks?

Written on 16 December 2026 (UTC), before the first measurement run.
The SHA-256 hash of this file is written to the Rayls testnet by the test wallet below (see `anchor/`), so anyone can check that the plan came before the data.

## The question

Which blockchains are best for stablecoin payments between banks?

## What a bank needs from one payment

1. Finality: when is the payment final, with no chance of it being reversed?
2. Cost: what does one stablecoin payment cost in network fees, in US dollars?
3. Visibility: who can see the sender, the receiver and the amount?
4. Issuer controls: can the stablecoin issuer freeze, block or pause a payment?
5. Who runs the network: validators and governance, taken from each chain's docs.
6. Bank use today: live or piloted bank use, from public sources with dates.

Points 1 to 4 are measured. Points 5 and 6 come from documents and news, each with a link and a read date.

## Layer 1: mainnet, read-only (no money moves)

| Chain | Stablecoin checked | Fee paid in | Public endpoint |
|---|---|---|---|
| Ethereum | USDC | ETH | ethereum-rpc.publicnode.com |
| Base | USDC | ETH | mainnet.base.org |
| Solana | USDC | SOL | api.mainnet-beta.solana.com |
| Stellar | USDC | XLM | horizon.stellar.org |
| Arc | USDC | USDC | rpc.mainnet.arc.io |
| Tempo | pathUSD and other TIP-20 USD tokens | a USD stablecoin | rpc.tempo.xyz |
| Rayls Public Chain | USDr and USDC.e | USDr | mainnet-rpc.rayls.com |

Each run does four things.

1. Finality watch, 15 minutes per chain.
   - EVM chains: every 1 to 3 seconds, read the newest block and the finalized block (Ethereum and Base also the "safe" block).
     The finality delay of a block = the moment this script first sees it as finalized minus the block's own timestamp.
     When one step finalizes many blocks, both the newest and the oldest block of the step are recorded.
   - Solana: every second, read the processed, confirmed and finalized slots, plus the block time of the finalized slot.
   - Stellar: every second, read the newest closed ledger. A closed ledger is final.
2. Fees: up to 20 recent successful direct stablecoin transfers per chain, taken from the newest blocks when the run starts.
   - Fee = what the sender paid: gas used x effective gas price (plus the L1 fee on Base), the fee field on Solana, fee_charged on Stellar.
   - ETH, SOL and XLM fees are converted to US dollars with the spot price from api.coinbase.com, read in the same run (Kraken as backup).
   - On Arc, Tempo and Rayls the fee is already paid in a US dollar token.
3. Visibility: for each sampled transfer, can the sender, the receiver and the amount be read from public data without any key?
4. Issuer controls: read-only contract calls and account flags.
   - USDC on Ethereum and Base: paused(), blacklister(), pauser(), masterMinter(), owner(), plus the blacklist and pause functions in the contract code.
   - Arc USDC, Tempo TIP-20 tokens, Rayls USDr and USDC.e: the same calls where they answer, and transferPolicyId() on Tempo.
   - Solana USDC mint: freeze authority and mint authority.
   - Stellar USDC issuer: the authorization flags (required, revocable, clawback).

Schedule: 24 runs, one per hour (GitHub Actions, minute 17). They start with the first scheduled run after this plan is anchored and a dry run passes.
Results: median (p50), p95 and maximum per chain over all 24 runs. No run is dropped. Failed calls stay in the data and are counted.

## Layer 2: our own payments end to end, testnet only

Bank A (sender): 0xec37113Ab9d56267CD2Eca1A0b3929CBb012fB83
Bank B (receiver): 0x8aC95C63a29E62d101d3dd117A3a603fCFc9db84

Each run sends one payment per chain, with free faucet tokens:

| Testnet | Chain ID | Payment |
|---|---|---|
| Rayls testnet | 7295799 | 0.01 USDr (native) |
| Arc testnet | 5042002 | 0.01 USDC (native) |
| Ethereum Sepolia | 11155111 | 0.01 USDC (ERC-20) |
| Base Sepolia | 84532 | 0.01 USDC (ERC-20) |

Times come from the sender's own clock: submit, receipt seen, block seen as finalized. The fee comes from the receipt.
A chain is skipped in a run if the wallet cannot pay its gas, and the skip is recorded.
Separately, on the Rayls Enygma Public testnet pilot, one private send and one public send are made by hand and recorded on screen, to show what each one makes public.

Safety: the code signs only for chain IDs 7295799, 5042002, 11155111 and 84532, and checks the endpoint's chain ID before signing. The key sits in a GitHub Actions secret. No mainnet transaction is made.

## What this does not measure

- Canton and Rayls Sovereign networks are private by design and cannot be watched from outside. They are described from their docs, not measured.
- A bank's own token is added only if its contract address is published by the issuer, and only as totals.
- Testnet numbers are never presented as mainnet numbers.
- EVM block timestamps have a 1-second resolution, so sub-second finality is shown by the testnet payments, not by the watch.
- Public endpoints can be slow or rate-limited; such errors are kept and counted, not hidden.

## What will be published, whatever the result

All raw JSON from every run, the scripts, a checker that recomputes every number from the raw files, and a SHA-256 manifest of the data.
