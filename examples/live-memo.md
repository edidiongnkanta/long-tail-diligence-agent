# Popcat (POPCAT) — Token Due-Diligence Memo

*Generated 2026-12-11 17:38 UTC · Solana mint: `7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr` · Categories: Solana Ecosystem, Meme, Solana Meme, Cat-Themed, Murad Picks, Binance Alpha Spotlight*

## Snapshot

| Metric | Value | Source endpoint |
|---|---|---|
| Price | $0.0245 | `GET /coins/{id}` |
| Market cap | $24.04M | `GET /coins/{id}` |
| Fully diluted valuation | $24.04M | `GET /coins/{id}` |
| 24h volume | $3.58M | `GET /coins/{id}` |
| Onchain liquidity reserve | $4.09M | `GET /onchain/networks/solana/tokens/{mint}` |
| Change 24h / 7d / 30d | +1.6% / -11.0% / -27.9% | `GET /coins/{id}` |
| From all-time high | -98.8% | `GET /coins/{id}` |
| Holders | 137,103 | `GET /onchain/networks/solana/tokens/{mint}/info` |
| Top-10 holder share | 42.2% | `GET /onchain/networks/solana/tokens/{mint}/info` |
| GT score | 89/100 | `GET /onchain/networks/solana/tokens/{mint}/info` |

## Fair-value range (peer volume multiple)

- **Range:** $25.00M – $94.54M (midpoint $48.62M)
- **Implied price range:** $0.0255 – $0.0965
- **Vs current market cap:** +102% to midpoint
- Method: category peers' market-cap/24h-volume multiples, winsorised at p10/p90, geometric mean shrunk toward the median by peer count, then adjusted for onchain liquidity depth.

## Confidence grade: A

- 38 category peers in the comp set
- onchain liquidity reserve observed directly
- holder distribution observed
- GT score available (89/100)
- healthy volume/market-cap turnover
- wallet-level holder/trader data observed (Analyst endpoints)

## Risk flags

- 🛑 **severe** — Top-10 holders control 42.2% of supply — concentration / dump risk.
- ⚠️ **moderate** — Price is 99% below its all-time high — check whether the drawdown is capitulation or abandonment.
- ⚠️ **moderate** — Largest wallet holds 16.8% of supply.

## Thesis

On a winsorised peer volume multiple, Popcat (POPCAT) screens at a fair market cap near $48.62M (range $25.00M–$94.54M), above its current $24.04M — an implied +102% to the midpoint. Onchain reserve depth is $4.09M (17.0% of market cap), so position sizing must respect exit liquidity before any valuation view. Holder concentration is elevated with the top 10 wallets at 42.2% across 137,103 holders. Confidence grade A: 38 category peers in the comp set; onchain liquidity reserve observed directly; holder distribution observed; GT score available (89/100); healthy volume/market-cap turnover; wallet-level holder/trader data observed (Analyst endpoints). This memo is a research starting point, not financial advice.

## Bull / bear

- Bull case: peer-multiple fair value sits +102% above the current market cap, so the market is pricing in less volume durability than category peers command; reserve depth of 17.0% of market cap supports real position sizes without heroic slippage; a majority of the top traders by realised PnL are profitable, so skilled flow has been rewarded here; GT score 89/100 indicates comparatively clean onchain trust signals.
- Bear case: structural flags dominate the story: top-10 holders control 42.2% of supply — concentration / dump risk; the 99% drawdown from ATH may reflect abandonment rather than capitulation.

## Wallet intel (Analyst endpoints)

- Largest wallet 16.8% of supply; top 5 wallets 33.8% (`GET /onchain/networks/solana/tokens/{mint}/top_holders`).
- 100% of the 10 top traders by realised PnL are profitable; aggregate realised PnL $112.58M, best wallet $27.14M (`GET /onchain/networks/solana/tokens/{mint}/top_traders`).

## What would change this grade

- Grade rises if top-10 share falls under 25% (from 42.2%); falls sharply above 40%.

## Position sizing

Position sizing: onchain reserve is $4.09M. Keeping a single clip at or below ~1% of reserve ($40.89K) limits self-inflicted slippage; anything larger should be worked in tranches and sized as money that can go to zero. Exit liquidity, not the fair-value range, is the binding constraint.

## Exit reality

Onchain reserve $4.09M (`GET /onchain/networks/solana/tokens/{mint}`); slippage modelled as a constant-product pool with one-sided depth ≈ reserve/2 (conservative for concentrated-liquidity pools near spot, optimistic far from it). Days-to-exit assumes selling at 10% of 24h volume per day.

| Position (spot value) | Proceeds after slippage | Slippage | Your price impact | Days to exit |
|---:|---:|---:|---:|---:|
| $10.00K | $9.95K | 0.5% | -1.0% | <1 day |

- Exits cleanly in one clip at this size.
- **Dump scenario:** Largest wallet (16.8% of supply) — a $4.03M stack at spot. Sold into this pool in one clip it would move the marginal price -89% (to ~$0.002775). Concentration risk, priced.

## Category peers

| Token | Market cap | 24h volume | MCap/Vol | FDV/MCap | 7d |
|---|---:|---:|---:|---:|---:|
| Official Trump (TRUMP) | $245.37M | $60.11M | 4.1x | 3.09x | -5.8% |
| Pudgy Penguins (PENGU) | $206.11M | $46.24M | 4.5x | 1.22x | -14.6% |
| Bonk (BONK) | $165.10M | $12.82M | 12.9x | 1.00x | -6.5% |
| dogwifhat (WIF) | $115.88M | $26.64M | 4.3x | 1.00x | -15.5% |
| Useless Coin (USELESS) | $72.41M | $5.26M | 13.8x | 1.00x | -7.4% |
| Dog (Bitcoin) (DOG) | $60.49M | $408.67K | 148.0x | 1.00x | -3.0% |
| Fartcoin (FARTCOIN) | $55.99M | $7.40M | 7.6x | 1.00x | -26.8% |
| Comedian (BAN) | $50.21M | $1.32M | 37.9x | 1.00x | +4.3% |
| Melania Meme (MELANIA) | $44.75M | $4.33M | 10.3x | 1.00x | -1.7% |
| Baby Doge Coin (BABYDOGE) | $39.22M | $1.23M | 31.9x | 2.28x | -7.7% |
| BOOK OF MEME (BOME) | $27.47M | $4.28M | 6.4x | 1.00x | -16.4% |
| Moo Deng (MOODENG) | $25.22M | $3.77M | 6.7x | 1.00x | -3.9% |
| Peanut the Squirrel (PNUT) | $23.10M | $7.77M | 3.0x | 1.00x | -16.1% |
| cat in a dogs world (MEW) | $22.02M | $1.23M | 17.8x | 1.00x | -11.6% |
| Zerebro (ZEREBRO) | $21.64M | $4.59M | 4.7x | 1.00x | +6.9% |
| TROLL (TROLL) | $19.87M | $1.13M | 17.6x | 1.00x | -1.2% |
| Not in Employment, Education, or Training (NEET) | $18.68M | $702.62K | 26.6x | 1.00x | -5.0% |
| Moonbirds (BIRB) | $16.13M | $3.06M | 5.3x | 3.51x | +8.4% |
| Super Inu (SI) | $15.78M | $3.17M | 5.0x | 1.00x | +4.7% |
| Anonymous Cat (ZCAT) | $15.34M | $784.79K | 19.5x | 1.00x | -15.2% |
| Act I The AI Prophecy (ACT) | $11.61M | $11.71M | 1.0x | 1.00x | +61.8% |
| SPCX69 (SPCX69) | $11.53M | $49.09K | 235.0x | 1.00x | -3.9% |
| Gigachad (GIGA) | $11.21M | $1.42M | 7.9x | 1.00x | -1.1% |
| pippin (PIPPIN) | $9.87M | $1.79M | 5.5x | 1.00x | -15.4% |
| Goatseus Maximus (GOAT) | $9.72M | $1.10M | 8.9x | 1.00x | -11.6% |
| PONKE (PONKE) | $9.63M | $3.86M | 2.5x | 1.00x | +53.5% |
| Fartboy ($FARTBOY) | $9.27M | $126.87K | 73.1x | 1.00x | -17.1% |
| JOBCOIN (JOBCOIN) | $8.86M | $38.33K | 231.1x | 1.00x | -12.8% |
| The Black Bull (ANSEM) | $8.05M | $1.18M | 6.8x | 2.23x | -0.5% |
| Just a chill guy (CHILLGUY) | $7.26M | $3.41M | 2.1x | 1.00x | -1.5% |
| Bertram The Pomeranian (BERT) | $7.24M | $533.49K | 13.6x | 1.00x | -3.5% |
| Vine (VINE) | $6.86M | $3.73M | 1.8x | 1.00x | -13.5% |
| PepeCoin (PEPECOIN) | $6.86M | $68.72K | 99.8x | 1.06x | +6.9% |
| Buttcoin (BUTTCOIN) | $4.47M | $516.02K | 8.7x | 1.00x | +7.1% |
| GeorgePlaysClashRoyale (CLASH) | $4.03M | $315.47K | 12.8x | 1.00x | +2.0% |
| Wen (WEN) | $3.36M | $84.89K | 39.5x | 1.00x | +22.1% |
| Bobo (BOBO) | $3.23M | $395.01K | 8.2x | 1.00x | -6.3% |
| aura (AURA) | $3.14M | $287.58K | 10.9x | 1.00x | -15.0% |

## Sources

- `GET /coins/popcat`
- `GET /coins/popcat/market_chart`
- `GET /onchain/networks/solana/tokens/7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr`
- `GET /onchain/networks/solana/tokens/7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr/info`
- `GET /onchain/networks/solana/tokens/7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr/top_traders`
- `GET /onchain/networks/solana/tokens/7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr/top_holders`
- `GET /coins/markets`

---
*Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent. Not financial advice.*
