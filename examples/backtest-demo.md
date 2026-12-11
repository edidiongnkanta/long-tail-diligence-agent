# Fair-Value Model Backtest

> **SYNTHETIC DEMO DATA** — fictional tokens, seeded random walks with no mean-reversion toward fair value. This run proves the harness works and reports honestly; it is **not** model performance. Real results require `--live` with a CoinGecko API key.

*Generated 2026-12-11 17:31 UTC · 14 tokens · weekly evaluation dates · production model (`diligence.analyse`) run as-of each evaluation date.*

## Results

| Horizon | Samples | Signals (\|upside\|≥10%) | Directional hit rate | Convergence to FV | Landed in FV range | MAE model | MAE persistence | MAE median-multiple |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 7d | 280 | 236 | 48.3% | 45.7% | 41.4% | 0.462 | 0.081 | 0.448 |
| 14d | 280 | 236 | 49.2% | 46.1% | 37.5% | 0.471 | 0.117 | 0.454 |
| 30d | 280 | 236 | 46.2% | 39.3% | 34.3% | 0.501 | 0.184 | 0.475 |

MAE is mean absolute error of the log price move (model-implied vs actual; lower is better; moves capped at 4x). Persistence predicts no move. Median-multiple is the naive peer model without winsorisation/shrinkage/size adjustment.

## How to read this (warts included)

- A directional hit rate near 50% means the range is a *screen* ("cheap/rich versus peers today"), not a forecast. That is the claim the memo makes; anything stronger must be earned in this table on live data.
- Convergence above 50% would mean price tends to drift toward peer-implied value; at or below 50% it does not, on this sample.
- If MAE model ≥ MAE persistence, the model adds no predictive information about future price, however good the memo reads.
- Peer set is today's category membership (survivorship bias flatters all multiple models); historical onchain reserve is unavailable, so the liquidity adjustment is disabled here and only the peer-multiple core is validated; overlapping windows make samples correlated — n is shown, significance is not claimed.

## Reproduce

```bash
python3 backtest.py --demo    # synthetic harness check (offline)
python3 backtest.py --live --category meme-token \
    --tokens popcat,bonk,cat-in-a-dogs-world --days 180
```

---
*Data: CoinGecko API. Analysis: Long Tail Diligence Agent. Not financial advice.*
