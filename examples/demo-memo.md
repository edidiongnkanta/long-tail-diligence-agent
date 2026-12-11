# Aurora Cat (ACAT) — Token Due-Diligence Memo

> **DEMO MODE** — recorded fixture data, not live market data.

*Generated 2026-12-11 17:22 UTC · Solana mint: `ACATdemoMint1111111111111111111111111111111` · Categories: Meme, Cat-Themed, Solana Ecosystem*

## Snapshot

| Metric | Value |
|---|---|
| Price | $0.004200 |
| Market cap | $4.20M |
| Fully diluted valuation | $8.40M |
| 24h volume | $612.00K |
| Onchain liquidity reserve | $384.50K |
| Change 24h / 7d / 30d | +6.4% / +18.2% / -12.5% |
| From all-time high | -61.8% |
| Holders | 12,480 |
| Top-10 holder share | 31.4% |
| GT score | 62/100 |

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

## Risk flags

- ⚠️ Top-10 holders hold 31.4% — moderate concentration.

## Thesis

On a winsorised peer volume multiple, Aurora Cat (ACAT) screens at a fair market cap near $3.09M (range $2.16M–$4.44M), below its current $4.20M — an implied -26% to the midpoint. Onchain reserve depth is $384.50K (9.2% of market cap), so position sizing must respect exit liquidity before any valuation view. Holder concentration is elevated with the top 10 wallets at 31.4% across 12,480 holders. Confidence grade A: 12 category peers in the comp set; onchain liquidity reserve observed directly; holder distribution observed; GT score available (62/100); healthy volume/market-cap turnover. This memo is a research starting point, not financial advice.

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
- `GET /coins/markets`

---
*Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent. Not financial advice.*
