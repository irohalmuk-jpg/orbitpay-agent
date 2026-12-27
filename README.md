# OrbitPay Agent — pay-per-call APIs settled on Stellar

**Stellar Hacks: Full Orbit submission.** An AI agent that buys API calls the way
agents should: no accounts, no API keys, no subscriptions — it discovers a price
over HTTP 402, checks its own spending policy, pays in XLM on Stellar testnet,
and gets the data. Settlement in ~5 seconds for a fraction of a cent.

## Why this matters

x402 / MPP-style agent payments are the 2026 Stellar frontier, but most demos skip
the two parts that make agent money safe:

1. **Spending policy before payment** — per-call cap, daily budget, destination
   allowlist. An agent wallet without guardrails is a leak with an API.
2. **Server-side verification that cannot be replayed** — the server checks the
   transaction on Horizon (destination, amount, memo nonce, success) and burns
   each tx hash after one redemption.

OrbitPay implements both, end to end, in one readable file.

## How it works

```
Agent                     OrbitPay API                  Stellar testnet
  |  GET /api/market-brief   |                                |
  |------------------------->|                                |
  |  402 {amount, pay_to,    |                                |
  |       memo nonce}        |                                |
  |<-------------------------|                                |
  | policy.approve() ?       |                                |
  |  payment op + memo       |                                |
  |---------------------------------------------------------->|
  |  GET + X-Payment-Tx      |   verify tx on Horizon         |
  |------------------------->|------------------------------->|
  |  200 {data, receipt}     |                                |
  |<-------------------------|                                |
```

## Run it (one command)

```bash
pip install -r requirements.txt
python3 orbitpay.py
```

It funds two fresh testnet accounts via friendbot, starts the API on
`127.0.0.1:8402`, then the agent autonomously buys both premium endpoints
(0.5 XLM each) and prints receipts with stellar.expert explorer links.
Keys are generated locally into `.state.json` (mode 600, gitignored) —
testnet only, never use for mainnet funds.

## Verified on testnet

Real payment transactions from the demo run are listed in `PROOF.md`
(tx hashes + explorer links, server/agent public keys, balances before/after).

## Roadmap

- Soroban escrow for pay-on-delivery (release on data hash match)
- USDC asset support + path payments (pay in any asset, settle in XLM)
- Streaming micropayments for per-token LLM billing
- Policy as a Soroban smart account: caps enforced on-chain, not just in the agent

## License

MIT
