# Fair-Value Model Backtest

*Generated 2026-12-11 17:36 UTC · 19 tokens · weekly evaluation dates · production model (`diligence.analyse`) run as-of each evaluation date.*

## Results

| Horizon | Samples | Signals (\|upside\|≥10%) | Directional hit rate | Convergence to FV | Landed in FV range | MAE model | MAE persistence | MAE median-multiple |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 7d | 285 | 263 | 51.7% | 49.8% | 44.2% | 0.668 | 0.109 | 0.677 |
| 14d | 285 | 263 | 51.7% | 47.7% | 41.8% | 0.684 | 0.170 | 0.697 |
| 30d | 285 | 263 | 51.7% | 43.5% | 36.1% | 0.739 | 0.293 | 0.743 |

MAE is mean absolute error of the log price move (model-implied vs actual; lower is better; moves capped at 4x). Persistence predicts no move. Median-multiple is the naive peer model without winsorisation/shrinkage/size adjustment.

## How to read this (warts included)

- A directional hit rate near 50% means the range is a *screen* ("cheap/rich versus peers today"), not a forecast. That is the claim the memo makes; anything stronger must be earned in this table on live data.
- Convergence above 50% would mean price tends to drift toward peer-implied value; at or below 50% it does not, on this sample.
- If MAE model ≥ MAE persistence, the model adds no predictive information about future price, however good the memo reads.
- Peer set is today's category membership (survivorship bias flatters all multiple models); historical onchain reserve is unavailable, so the liquidity adjustment is disabled here and only the peer-multiple core is validated; overlapping windows make samples correlated — n is shown, significance is not claimed.

## Reproduce

```bash
python3 backtest.py --demo    # synthetic harness check (offline)
python3 backtest.py --live --category solana-meme-coins \
    --tokens popcat,bonk,cat-in-a-dogs-world --days 180
```

## Sources

- `GET /coins/markets`
- `GET /coins/popcat/market_chart`
- `GET /coins/bonk/market_chart`
- `GET /coins/cat-in-a-dogs-world/market_chart`
- `GET /coins/dogwifcoin/market_chart`
- `GET /coins/official-trump/market_chart`
- `GET /coins/pudgy-penguins/market_chart`
- `GET /coins/useless-3/market_chart`
- `GET /coins/dog-go-to-the-moon-rune/market_chart`
- `GET /coins/fartcoin/market_chart`
- `GET /coins/comedian/market_chart`
- `GET /coins/melania-meme/market_chart`
- `GET /coins/baby-doge-coin/market_chart`
- `GET /coins/book-of-meme/market_chart`
- `GET /coins/moo-deng/market_chart`
- `GET /coins/peanut-the-squirrel/market_chart`
- `GET /coins/zerebro/market_chart`
- `GET /coins/troll-2/market_chart`
- `GET /coins/neet/market_chart`
- `GET /coins/moonbirds/market_chart`

---
*Data: CoinGecko API. Analysis: Long Tail Diligence Agent. Not financial advice.*
