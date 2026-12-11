# Aurora Cat (ACAT) — Token Due-Diligence Memo

> **DEMO MODE** — recorded fixture data, not live market data.

*Generated 2026-12-11 17:31 UTC · Solana mint: `ACATdemoMint1111111111111111111111111111111` · Categories: Meme, Solana Ecosystem*

## Snapshot

| Metric | Value | Source endpoint |
|---|---|---|
| Price | $0.004200 | `GET /coins/{id}` |
| Market cap | $4.20M | `GET /coins/{id}` |
| Fully diluted valuation | $8.40M | `GET /coins/{id}` |
| 24h volume | $612.00K | `GET /coins/{id}` |
| Onchain liquidity reserve | $384.50K | `GET /onchain/networks/solana/tokens/{mint}` |
| Change 24h / 7d / 30d | +6.4% / +18.2% / -12.5% | `GET /coins/{id}` |
| From all-time high | -61.8% | `GET /coins/{id}` |
| Holders | 12,480 | `GET /onchain/networks/solana/tokens/{mint}/info` |
| Top-10 holder share | 31.4% | `GET /onchain/networks/solana/tokens/{mint}/info` |
| GT score | 62/100 | `GET /onchain/networks/solana/tokens/{mint}/info` |

## Fair-value range (peer volume multiple)

- **Range:** $2.16M – $4.44M (midpoint $3.09M)
- **Implied price range:** $0.002155 – $0.004437
- **Vs current market cap:** -26% to midpoint
- Method: category peers' market-cap/24h-volume multiples, winsorised at p10/p90, geometric mean shrunk toward the median by peer count, then adjusted for onchain liquidity depth.

## Confidence grade: A

- 12 category peers in the comp set
- onchain liquidity reserve observed directly
- holder distribution observed
- GT score available (62/100)
- healthy volume/market-cap turnover
- wallet-level holder/trader data observed (Analyst endpoints)

## Risk flags

- ⚠️ **moderate** — Top-10 holders hold 31.4% — moderate concentration.
- ⚠️ **moderate** — Largest wallet holds 11.2% of supply.

## Thesis

On a winsorised peer volume multiple, Aurora Cat (ACAT) screens at a fair market cap near $3.09M (range $2.16M–$4.44M), below its current $4.20M — an implied -26% to the midpoint. Onchain reserve depth is $384.50K (9.2% of market cap), so position sizing must respect exit liquidity before any valuation view. Holder concentration is elevated with the top 10 wallets at 31.4% across 12,480 holders. Confidence grade A: 12 category peers in the comp set; onchain liquidity reserve observed directly; holder distribution observed; GT score available (62/100); healthy volume/market-cap turnover; wallet-level holder/trader data observed (Analyst endpoints). This memo is a research starting point, not financial advice.

## Bull / bear

- Bull case: reserve depth of 9.2% of market cap supports real position sizes without heroic slippage.
- Bear case: fair value screens -26% versus market cap — the token already prices in more than peer multiples justify; the 62% drawdown from ATH may reflect abandonment rather than capitulation.

## Wallet intel (Analyst endpoints)

- Largest wallet 11.2% of supply; top 5 wallets 23.2% (`GET /onchain/networks/solana/tokens/{mint}/top_holders`).
- 40% of the 10 top traders by realised PnL are profitable; aggregate realised PnL $518.63K, best wallet $368.89K (`GET /onchain/networks/solana/tokens/{mint}/top_traders`).

## What would change this grade

- Grade rises if top-10 share falls under 25% (from 31.4%); falls sharply above 40%.

## Position sizing

Position sizing: onchain reserve is $384.50K. Keeping a single clip at or below ~1% of reserve ($3.85K) limits self-inflicted slippage; anything larger should be worked in tranches and sized as money that can go to zero. Exit liquidity, not the fair-value range, is the binding constraint.

## Exit reality

Onchain reserve $384.50K (`GET /onchain/networks/solana/tokens/{mint}`); slippage modelled as a constant-product pool with one-sided depth ≈ reserve/2 (conservative for concentrated-liquidity pools near spot, optimistic far from it). Days-to-exit assumes selling at 10% of 24h volume per day.

| Position (spot value) | Proceeds after slippage | Slippage | Your price impact | Days to exit |
|---:|---:|---:|---:|---:|
| $500.00 | $498.70 | 0.3% | -0.5% | <1 day |
| $2.50K | $2.47K | 1.3% | -2.6% | <1 day |
| $10.00K | $9.51K | 4.9% | -9.6% | <1 day |

- Workable, but tranche it: a single clip pays 4.9% slippage.
- **Dump scenario:** Largest wallet (11.2% of supply) — a $470.40K stack at spot. Sold into this pool in one clip it would move the marginal price -92% (to ~$0.000354). Concentration risk, priced.

## Category peers

| Token | Market cap | 24h volume | MCap/Vol | FDV/MCap | 7d |
|---|---:|---:|---:|---:|---:|
| Popcat (POPCAT) | $612.00M | $27.94M | 21.9x | 1.05x | +10.6% |
| cat in a dogs world (MEW) | $298.00M | $24.56M | 12.1x | 1.04x | -19.1% |
| Mog Coin (MOG) | $244.00M | $16.38M | 14.9x | 1.07x | -18.5% |
| Turbo (TURBO) | $188.00M | $18.10M | 10.4x | 1.09x | -15.8% |
| Neiro (NEIRO) | $141.00M | $16.95M | 8.3x | 1.06x | +6.9% |
| Ponke (PONKE) | $96.00M | $15.52M | 6.2x | 1.08x | +20.9% |
| Slerf (SLERF) | $61.00M | $7.30M | 8.4x | 1.08x | -6.6% |
| Retardio (RETARDIO) | $44.00M | $5.90M | 7.5x | 1.07x | +9.9% |
| Fwog (FWOG) | $28.50M | $5.26M | 5.4x | 1.09x | -19.0% |
| michi (MICHI) | $19.20M | $4.14M | 4.6x | 1.09x | -6.3% |
| Gigachad (GIGA) | $12.80M | $2.67M | 4.8x | 1.05x | +17.7% |
| Hammy (HAMMY) | $6.40M | $1.34M | 4.8x | 1.53x | +4.3% |

## Sources

- `GET /coins/aurora-cat`
- `GET /coins/aurora-cat/market_chart`
- `GET /onchain/networks/solana/tokens/ACATdemoMint1111111111111111111111111111111`
- `GET /onchain/networks/solana/tokens/ACATdemoMint1111111111111111111111111111111/info`
- `GET /onchain/networks/solana/tokens/ACATdemoMint1111111111111111111111111111111/top_traders`
- `GET /onchain/networks/solana/tokens/ACATdemoMint1111111111111111111111111111111/top_holders`
- `GET /coins/markets`

---
*Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent. Not financial advice.*
