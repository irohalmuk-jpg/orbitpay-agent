# Testnet proof — demo run 27 Dec 2026

Network: Stellar testnet (Horizon https://horizon-testnet.stellar.org)

- Server account: `GB7NPTI7RFTPOJ76G3MFQX75Z7ENNKB3DPXSQADELHBKMBBNESTC2X26`
- Agent account: `GCB6YMTTYH3N3OYXM7JBGHDKTMHO35D5NEVJPRC4P2QLYHEJQAYSOJGW`
- Balances before: 10,000 XLM each (friendbot)
- Balances after: agent 9,998.99998 XLM, server 10,001 XLM (2 x 0.5 XLM + fees)

## Payment transactions (0.5 XLM each, memo nonce, verified server-side on Horizon)

1. `GET /api/market-brief` — tx `3c9404d94ced67364be2740c34529086db1f0d51ebfa09bdd78899be0394804a`
   https://stellar.expert/explorer/testnet/tx/3c9404d94ced67364be2740c34529086db1f0d51ebfa09bdd78899be0394804a
2. `GET /api/risk-score` — tx `4802de434cf9011ec3e350a98d1815aefa37bb69593f5022cd9aefcdae18b28e`
   https://stellar.expert/explorer/testnet/tx/4802de434cf9011ec3e350a98d1815aefa37bb69593f5022cd9aefcdae18b28e

Policy guardrail demo: a 99 XLM charge was refused pre-payment
(`amount 99.0 > per-call cap 1.0`) — no transaction was created.
