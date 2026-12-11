# Watchlist Shortlist — Solana Long Tail

*Generated 2026-12-11 17:38 UTC · Ranking formula: score = capped upside to fair value (%) x confidence weight (A 1.0 / B 0.8 / C 0.55 / D 0.35) x liquidity weight min(1, reserve/$250K) - 18 per severe flag - 7 per moderate flag; upside capped to [-80%, +150%].*

| # | Token | Score | Upside to FV | Grade | MCap | Reserve | Flags (sev/mod) | Verdict |
|---:|---|---:|---:|:---:|---:|---:|:---:|---|
| 1 | dogwifhat (WIF) | 111 | +174% | A | $115.88M | $2.31M | 1/3 | Worth a deeper look; valuation support with manageable flags. |
| 2 | BOOK OF MEME (BOME) | 107 | +237% | A | $27.44M | $3.97M | 2/1 | Avoid until structural flags clear, whatever the multiple says. |
| 3 | Fartcoin (FARTCOIN) | 77 | +91% | A | $55.99M | $4.18M | 0/2 | Priority research candidate: screens cheap vs peers (a screen, not a forecast — see backtest), data-complete, clean flags. |
| 4 | Popcat (POPCAT) | 70 | +102% | A | $24.04M | $4.08M | 1/2 | Worth a deeper look; valuation support with manageable flags. |
| 5 | Bonk (BONK) | -37 | +2% | A | $165.10M | $1.30M | 1/3 | Screens expensive and/or risky versus peers. |
| 6 | cat in a dogs world (MEW) | -55 | -12% | A | $22.02M | $2.88M | 2/1 | Avoid until structural flags clear, whatever the multiple says. |

## Why this order

1. **dogwifhat (WIF)** — score 111 (upside component +150, flag penalty -39). Fair value $167.76M–$601.52M vs mcap $115.88M; grade A. First flag: Liquidity is only 2.0% of market cap — exit depth is limited relative to valuation.
2. **BOOK OF MEME (BOME)** — score 107 (upside component +150, flag penalty -43). Fair value $47.58M–$179.89M vs mcap $27.44M; grade A. First flag: Top-10 holders control 70.1% of supply — concentration / dump risk.
3. **Fartcoin (FARTCOIN)** — score 77 (upside component +91, flag penalty -14). Fair value $54.93M–$207.70M vs mcap $55.99M; grade A. First flag: Top-10 holders hold 32.0% — moderate concentration.
4. **Popcat (POPCAT)** — score 70 (upside component +102, flag penalty -32). Fair value $25.00M–$94.54M vs mcap $24.04M; grade A. First flag: Top-10 holders control 42.2% of supply — concentration / dump risk.
5. **Bonk (BONK)** — score -37 (upside component +2, flag penalty -39). Fair value $86.44M–$326.84M vs mcap $165.10M; grade A. First flag: Liquidity is only 0.8% of market cap — exit depth is limited relative to valuation.
6. **cat in a dogs world (MEW)** — score -55 (upside component -12, flag penalty -43). Fair value $10.01M–$37.74M vs mcap $22.02M; grade A. First flag: Top-10 holders control 77.4% of supply — concentration / dump risk.

## Sources (endpoint templates; called per token)

- `GET /coins/{id}`
- `GET /coins/{id}/market_chart`
- `GET /onchain/networks/solana/tokens/{mint}`
- `GET /onchain/networks/solana/tokens/{mint}/info`
- `GET /onchain/networks/solana/tokens/{mint}/top_traders`
- `GET /onchain/networks/solana/tokens/{mint}/top_holders`

---
*Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent. Not financial advice.*
