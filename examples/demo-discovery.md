# Discovery Shortlist — Solana Long Tail

> **DEMO MODE** — recorded fixture data, not live market data.

*Generated 2026-12-11 17:27 UTC · Ranking formula: score = capped upside to fair value (%) x confidence weight (A 1.0 / B 0.8 / C 0.55 / D 0.35) x liquidity weight min(1, reserve/$250K) - 18 per severe flag - 7 per moderate flag; upside capped to [-80%, +300%].*

Discovery screen: CoinGecko megafilter (Analyst endpoint) over Solana pools, reserve and 24h volume floors applied; 6 pools returned, top 6 distinct base tokens taken into full diligence.

| # | Token | Score | Upside to FV | Grade | MCap | Reserve | Flags (sev/mod) | Verdict |
|---:|---|---:|---:|:---:|---:|---:|:---:|---|
| 1 | Solstice Fox (SFOX) | 40 | +40% | A | $6.00M | $720.00K | 0/0 | Worth a deeper look; valuation support with manageable flags. |
| 2 | Orbit Owl (OOWL) | -25 | -9% | A | $2.80M | $210.00K | 1/0 | Screens expensive and/or risky versus peers. |
| 3 | Aurora Cat (ACAT) | -40 | -26% | A | $4.20M | $384.50K | 0/2 | Screens expensive and/or risky versus peers. |
| 4 | Basalt Bear (BBEAR) | -45 | -45% | A | $12.00M | $1.10M | 0/0 | Screens expensive and/or risky versus peers. |
| 5 | Puddle Frog (PFROG) | -62 | -27% | A | $380.00K | $9.00K | 3/1 | Avoid until structural flags clear, whatever the multiple says. |
| 6 | Velvet Whale (VWHL) | -91 | -55% | A | $9.50M | $500.00K | 2/0 | Avoid until structural flags clear, whatever the multiple says. |

## Why this order

1. **Solstice Fox (SFOX)** — score 40 (upside component +40, flag penalty -0). Fair value $5.84M–$12.02M vs mcap $6.00M; grade A. First flag: No structural red flags detected in the available data — this is not the same as 'safe'; long-tail tokens remain high-variance.
2. **Orbit Owl (OOWL)** — score -25 (upside component -7, flag penalty -18). Fair value $1.78M–$3.66M vs mcap $2.80M; grade A. First flag: FDV is 6.0x market cap — large locked/unissued supply overhang.
3. **Aurora Cat (ACAT)** — score -40 (upside component -26, flag penalty -14). Fair value $2.16M–$4.44M vs mcap $4.20M; grade A. First flag: Top-10 holders hold 31.4% — moderate concentration.
4. **Basalt Bear (BBEAR)** — score -45 (upside component -45, flag penalty -0). Fair value $4.60M–$9.47M vs mcap $12.00M; grade A. First flag: No structural red flags detected in the available data — this is not the same as 'safe'; long-tail tokens remain high-variance.
5. **Puddle Frog (PFROG)** — score -62 (upside component -1, flag penalty -61). Fair value $192.26K–$395.76K vs mcap $380.00K; grade A. First flag: Thin onchain liquidity: $9.00K reserve — modest sells can move price violently.
6. **Velvet Whale (VWHL)** — score -91 (upside component -55, flag penalty -36). Fair value $2.95M–$6.07M vs mcap $9.50M; grade A. First flag: Top-10 holders control 58.3% of supply — concentration / dump risk.

## Sources (endpoint templates; called per token)

- `GET /onchain/pools/megafilter`
- `GET /coins/solana/contract/{mint}`
- `GET /coins/{id}/market_chart`
- `GET /onchain/networks/solana/tokens/{mint}`
- `GET /onchain/networks/solana/tokens/{mint}/info`
- `GET /onchain/networks/solana/tokens/{mint}/top_traders`
- `GET /onchain/networks/solana/tokens/{mint}/top_holders`
- `GET /coins/{id}`

---
*Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent. Not financial advice.*
