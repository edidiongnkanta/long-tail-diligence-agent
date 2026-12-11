# Solstice Fox (SFOX) vs Velvet Whale (VWHL) — Head-to-Head Diligence

> **DEMO MODE** — recorded fixture data, not live market data.

*Generated 2026-12-11 17:31 UTC*

| Metric | Solstice Fox (SFOX) | Velvet Whale (VWHL) |
|---|---|---|
| Price | $0.006000 | $0.009500 |
| Market cap | $6.00M | $9.50M |
| FDV / mcap | 1.10x | 1.16x |
| 24h volume | $1.50M | $800.00K |
| Liquidity reserve | $720.00K (12.0% of mcap) | $500.00K (5.3% of mcap) |
| Fair-value range | $5.84M – $12.02M | $2.95M – $6.07M |
| Upside to FV midpoint | +40% | -55% |
| Confidence grade | A | A |
| Holders | 38,200 | 6,210 |
| Top-10 holder share | 14.1% | 58.3% |
| Largest wallet | 4.8% | 34.7% |
| Profitable top traders | 70% | 30% |
| GT score | 78/100 | 55/100 |
| Severe / moderate flags | 0/0 | 2/0 |

## Verdict: Solstice Fox (SFOX) screens better — score 40 vs -91 under the shortlist formula (score = capped upside to fair value (%) x confidence weight (A 1.0 / B 0.8 / C 0.55 / D 0.35) x liquidity weight min(1, reserve/$250K) - 18 per severe flag - 7 per moderate flag; upside capped to [-80%, +300%]). The gap is driven by valuation support; read both flag lists before acting on either.

### Solstice Fox — bull / bear
- Bull case: peer-multiple fair value sits +40% above the current market cap, so the market is pricing in less volume durability than category peers command; reserve depth of 12.0% of market cap supports real position sizes without heroic slippage; holder base is dispersed (top 10 at 14.1%, 38,200 holders); a majority of the top traders by realised PnL are profitable, so skilled flow has been rewarded here; GT score 78/100 indicates comparatively clean onchain trust signals.
- Bear case: the main risk is generic long-tail variance — thin books and reflexive flows can overwhelm a sound multiple.

### Velvet Whale — bull / bear
- Bull case: no strong quantitative support in the available data — any long thesis here is narrative, not numbers.
- Bear case: fair value screens -55% versus market cap — the token already prices in more than peer multiples justify; structural flags dominate the story: top-10 holders control 58.3% of supply — concentration / dump risk; single largest wallet holds 34.7% of supply — one seller can reprice the token.

## Sources

- `GET /coins/solstice-fox`
- `GET /coins/solstice-fox/market_chart`
- `GET /onchain/networks/solana/tokens/SFOXdemoMint2222222222222222222222222222222`
- `GET /onchain/networks/solana/tokens/SFOXdemoMint2222222222222222222222222222222/info`
- `GET /onchain/networks/solana/tokens/SFOXdemoMint2222222222222222222222222222222/top_traders`
- `GET /onchain/networks/solana/tokens/SFOXdemoMint2222222222222222222222222222222/top_holders`
- `GET /coins/markets`
- `GET /coins/velvet-whale`
- `GET /coins/velvet-whale/market_chart`
- `GET /onchain/networks/solana/tokens/VWHLdemoMint4444444444444444444444444444444`
- `GET /onchain/networks/solana/tokens/VWHLdemoMint4444444444444444444444444444444/info`
- `GET /onchain/networks/solana/tokens/VWHLdemoMint4444444444444444444444444444444/top_traders`
- `GET /onchain/networks/solana/tokens/VWHLdemoMint4444444444444444444444444444444/top_holders`

---
*Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent. Not financial advice.*
