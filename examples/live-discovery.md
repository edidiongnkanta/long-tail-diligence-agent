# Discovery Shortlist — Solana Long Tail

*Generated 2026-12-11 17:39 UTC · Ranking formula: score = capped upside to fair value (%) x confidence weight (A 1.0 / B 0.8 / C 0.55 / D 0.35) x liquidity weight min(1, reserve/$250K) - 18 per severe flag - 7 per moderate flag; upside capped to [-80%, +150%].*

Discovery screen: CoinGecko megafilter (Analyst endpoint) over Solana pools (reserve/volume floors, 160 pools screened); 8 listed long-tail candidates passed the wrapped/major/unlisted/market-cap/reserve filters into full diligence. Rejected: 3 market cap outside long-tail band ($300K-$750M), 60 not listed on CoinGecko (no market history to diligence), 1 reserve outside credible band ($50K-$50M), 25 wrapped/major/stable/security base.

| # | Token | Score | Upside to FV | Grade | MCap | Reserve | Flags (sev/mod) | Verdict |
|---:|---|---:|---:|:---:|---:|---:|:---:|---|
| 1 | STONK (STONK) | 143 | +296% | A | $38.77M | $2.48M | 0/1 | Priority research candidate: screens cheap vs peers (a screen, not a forecast — see backtest), data-complete, clean flags. |
| 2 | パンチ (Punch) (PUNCH) | 118 | +4243% | A | $3.63M | $349.60K | 1/2 | Worth a deeper look; valuation support with manageable flags. |
| 3 | Etchy (ETCHY) | 71 | +1814% | A | $4.86M | $171.87K | 1/2 | Worth a deeper look; valuation support with manageable flags. |
| 4 | Jelly-My-Jelly (JELLYJELLY) | 38 | +81% | A | $51.34M | $2.15M | 2/1 | Avoid until structural flags clear, whatever the multiple says. |
| 5 | TwoStrangers (TWO) | 7 | +19909% | A | $818.76K | $53.97K | 1/1 | Fairly priced or flag-heavy — no edge at current levels. |
| 6 | Jupiter (JUP) | -11 | +46% | A | $632.18M | $3.06M | 2/3 | Avoid until structural flags clear, whatever the multiple says. |
| 7 | Raydium (RAY) | -39 | +22% | B | $308.61M | $6.56M | 2/3 | Avoid until structural flags clear, whatever the multiple says. |
| 8 | Kamino (KMNO) | -76 | -46% | B | $114.98M | $1.73M | 1/3 | Screens expensive and/or risky versus peers. |

## Why this order

1. **STONK (STONK)** — score 143 (upside component +150, flag penalty -7). Fair value $64.56M–$364.42M vs mcap $38.77M; grade A. First flag: Price is 87% below its all-time high — check whether the drawdown is capitulation or abandonment.
2. **パンチ (Punch) (PUNCH)** — score 118 (upside component +150, flag penalty -32). Fair value $69.77M–$355.26M vs mcap $3.63M; grade A. First flag: 24h volume is 4.5x market cap — turnover this extreme usually means wash/spike flow; fair value uses median daily volume instead of the 24h print.
3. **Etchy (ETCHY)** — score 71 (upside component +103, flag penalty -32). Fair value $39.12M–$220.85M vs mcap $4.86M; grade A. First flag: Peer-multiple signal saturates here (upside beyond +/-300%): the range says 'priced nothing like peers', not a literal target. Treat direction as the signal, magnitude as noise.
4. **Jelly-My-Jelly (JELLYJELLY)** — score 38 (upside component +81, flag penalty -43). Fair value $39.06M–$220.50M vs mcap $51.34M; grade A. First flag: Top-10 holders control 83.6% of supply — concentration / dump risk.
5. **TwoStrangers (TWO)** — score 7 (upside component +32, flag penalty -25). Fair value $68.95M–$389.24M vs mcap $818.76K; grade A. First flag: 24h volume is 2.8x market cap — turnover this extreme usually means wash/spike flow; fair value uses median daily volume instead of the 24h print.
6. **Jupiter (JUP)** — score -11 (upside component +46, flag penalty -57). Fair value $490.37M–$1.73B vs mcap $632.18M; grade A. First flag: Liquidity is only 0.5% of market cap — exit depth is limited relative to valuation.
7. **Raydium (RAY)** — score -39 (upside component +18, flag penalty -57). Fair value $200.89M–$708.00M vs mcap $308.61M; grade B. First flag: Liquidity is only 2.1% of market cap — exit depth is limited relative to valuation.
8. **Kamino (KMNO)** — score -76 (upside component -37, flag penalty -39). Fair value $33.93M–$113.28M vs mcap $114.98M; grade B. First flag: Liquidity is only 1.5% of market cap — exit depth is limited relative to valuation.

## Sources (endpoint templates; called per token)

- `GET /onchain/pools/megafilter`
- `GET /coins/{id}`
- `GET /coins/{id}/market_chart`
- `GET /onchain/networks/solana/tokens/{mint}`
- `GET /onchain/networks/solana/tokens/{mint}/info`
- `GET /onchain/networks/solana/tokens/{mint}/top_traders`
- `GET /onchain/networks/solana/tokens/{mint}/top_holders`

---
*Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent. Not financial advice.*
