# Long Tail Diligence Agent

An **autonomous research agent** for Solana's long tail, built during the
**CoinGecko × Superteam "Long Tail" hackathon window (1–15 Dec 2026)** for
the **AI Agents track**. Everything in this repo was built in that window.

**Who it's for:** the Solana trader/researcher who holds or screens
long-tail tokens and cannot watch dozens of pools, holder distributions and
liquidity reserves by hand. The agent does the first hour of diligence —
then keeps doing it on a schedule, reporting only what changed.

**Live demo:** https://edidiongnkanta.github.io/long-tail-diligence-agent/
(sample reports on labelled demo fixture data until live Analyst-key
snapshots replace them)

## Why this entry is different: autonomy + evidence

Most diligence tools print a number when asked. This agent **acts on its
own and checks its own work**:

- **It discovers** candidates itself through CoinGecko's Analyst-only
  megafilter endpoint, diligences and ranks them — screen to shortlist,
  no human in the loop.
- **It monitors**: `--daemon` re-scans on an interval, snapshots every
  memo, and diffs scan-over-scan into an alert digest — confidence-grade
  changes, new severe flags (mint authority reappearing, GT-score
  collapse), liquidity-reserve crashes, fair-value shifts. Unchanged
  tokens stay silent. Digest ships as Markdown, HTML and a
  Telegram-ready plain-text format.
- **It prices the exit, not just the entry**: every memo carries an
  exit-reality table (constant-product slippage at standard position
  sizes, days-to-exit at 10% of daily volume) and a top-holder dump
  scenario. "Cheap versus peers" is worthless if the pool can't absorb
  your sell.
- **It validates its own model**: `backtest.py` runs the production
  fair-value model as-of historical dates and scores it against naive
  baselines (persistence; raw category-median multiple) — directional
  hit rate, convergence, in-range rate, MAE, warts included. See
  [Model validation](#model-validation-backtest).

## Modes

- **Autonomous monitor** — `--daemon` / `--scan`: scheduled discovery or
  watchlist scans, memo snapshots, diff digests (Markdown + HTML +
  Telegram text). Clean shutdown, survives individual API failures.
- **Discovery shortlist** — megafilter screen → full diligence → ranked
  shortlist.
- **Watchlist shortlist** — diligence a list, rank by confidence- and
  liquidity-weighted upside to fair value, penalised by flag severity.
  The formula is printed in every shortlist.
- **Single memo** — sourced research memo per token: snapshot with
  per-metric source endpoints, onchain liquidity depth, holder
  concentration, wallet-level intel, severitised security flags,
  peer-derived fair-value range with implied price band, confidence
  grade, bull/bear cases, "what would change this grade", position
  sizing, **exit-reality table + dump scenario**, derivation thesis.
- **Head-to-head compare** — two tokens side by side with a verdict.
- **Model backtest** — validation harness (below).

Output is Markdown plus standalone, print-friendly HTML reports.

## Quick start

No dependencies beyond Python 3.10+ (standard library only).

```bash
git clone https://github.com/edidiongnkanta/long-tail-diligence-agent
cd long-tail-diligence-agent

# Offline demo — recorded fixtures (6 fictional tokens), no key needed:
python3 agent.py --demo --daemon --max-runs 2 --interval 0   # autonomous loop + diff digest
python3 agent.py --demo                                      # single memo
python3 agent.py --demo --watchlist --html shortlist.html    # ranked shortlist
python3 agent.py --demo --compare solstice-fox velvet-whale
python3 agent.py --demo --discover 5                         # megafilter -> diligence
python3 agent.py --demo --token puddle-frog --exit 5000      # exit-reality check
python3 backtest.py --demo                                   # validation harness check

# Live mode:
cp .env.example .env        # then put your CoinGecko API key in .env
python3 agent.py --discover 8 --html discovery.html
python3 agent.py --daemon --watchlist examples/watchlist.txt --interval 3600
python3 agent.py --token popcat --exit 10000 --html memo.html
python3 agent.py --mint <solana-mint-address>
python3 backtest.py --live --category meme-token \
    --tokens popcat,bonk,cat-in-a-dogs-world --days 180
```

Watchlist files hold one entry per line: a CoinGecko coin id, or a Solana
mint prefixed with `mint:`. Per-token failures (unlisted mint, missing
onchain data) are reported in the shortlist/digest, never fatal. Daemon
snapshots and digests land in `.agent-state/` (gitignored).

Run the tests (fully offline):

```bash
python3 -m unittest discover -s tests   # 24 tests
```

## Model validation (backtest)

`backtest.py` exists because a fair-value range nobody has checked is
marketing. Methodology:

- At each weekly evaluation date it runs the **production model**
  (`diligence.analyse`, identical code path to a live memo) on each
  subject token and its category peers **as they stood that day**
  (CoinGecko `market_chart`: prices / market caps / 24h volumes).
- It scores 7/14/30-day outcomes: directional hit rate when the model
  signalled ≥10% cheap/rich, convergence toward fair value, share
  landing inside the FV range, and log-price MAE.
- Baselines on identical samples: **persistence** (price doesn't move)
  and **category-median multiple** (the naive peer model without
  winsorisation, shrinkage or size adjustment). If the full model can't
  beat those, the machinery is decoration.
- Stated limitations: peer set is today's category membership
  (survivorship bias flatters all multiple models); historical onchain
  reserve isn't in `market_chart`, so the liquidity adjustment is
  disabled in backtest — only the peer-multiple core is validated;
  overlapping windows make samples correlated (n reported, significance
  not claimed).

**Results status: pending live data.** The hackathon Analyst key is
being wired in; the live run is one command (above) and its table will
replace this paragraph before submission. What exists today is the
harness plus a synthetic-data check (`backtest.py --demo`,
[`examples/backtest-demo.md`](examples/backtest-demo.md)): fictional
tokens on seeded random walks with **no mean-reversion toward fair value
baked in** — the harness correctly reports ~coin-flip direction and MAE
worse than persistence on signal-free data, which is how we know it
doesn't flatter the model. Those synthetic numbers are labelled
everywhere and are **not** model performance.

The claim the memo makes is deliberately modest: the range *screens* a
token versus its peers today, with named inputs and explicit flags.
Anything stronger has to be earned in the live backtest table.

## How CoinGecko API is used

CoinGecko is the agent's core data source, via the Pro API
(`https://pro-api.coingecko.com/api/v3`, key sent as the
`x-cg-pro-api-key` header, read from the `COINGECKO_API_KEY` environment
variable — never hardcoded, never committed):

| Endpoint | What it feeds |
|---|---|
| `GET /coins/solana/contract/{mint}` | Resolve a Solana mint to its CoinGecko record |
| `GET /coins/{id}` | Price, market cap, FDV, volume, ATH drawdown, categories, links, community size |
| `GET /coins/{id}/market_chart` | 30-day price series (memo chart); 180-day history for the backtest |
| `GET /coins/markets?category=…` | Category peer comp set for the valuation multiples |
| `GET /onchain/networks/solana/tokens/{mint}` | Onchain liquidity reserve (exit-reality model), FDV, 24h onchain volume |
| `GET /onchain/networks/solana/tokens/{mint}/info` | GT score, holder count + top-10 distribution, mint/freeze authority and honeypot signals |
| `GET /onchain/pools/megafilter` *(Analyst+)* | **Discovery screen**: Solana pools filtered by reserve depth and 24h volume, base token embedded — feeds `--discover` and autonomous scans |
| `GET /onchain/networks/solana/tokens/{mint}/top_traders` *(Analyst+, beta)* | Top wallets by realised PnL — profitable-trader share feeds flags, grade and ranking |
| `GET /onchain/networks/solana/tokens/{mint}/top_holders` *(Analyst+, beta)* | Largest holder wallets — single-wallet concentration and the dump scenario |

The three Analyst endpoints are the point of the hackathon key: they turn
a market-data memo into wallet-level diligence and an autonomous
discovery/monitoring loop. All three degrade gracefully (missing data
lowers the confidence grade and is named in "what would change this
grade").

Every memo and digest lists the exact endpoints it called, and carries
CoinGecko attribution wherever data is shown. During the hackathon the
agent runs on the complimentary Analyst-plan access; the same code works
with any CoinGecko API key.

**Demo mode:** `--demo` serves recorded JSON fixtures (in `fixtures/`,
shaped like the documented responses; six fictional tokens with
deliberately different risk profiles — clean mid-cap, thin-liquidity
micro-cap, concentrated whale, FDV overhang, fairly-valued large cap —
plus a generation-2 overlay so the daemon diff has a real story to
report) so every mode runs end-to-end offline with no key. Demo output
is banner-labelled as fixture data.

## How Solana is used

The agent is Solana-native by design:

- **Mint-first lookup** — paste any Solana mint address; the agent
  resolves it through CoinGecko's Solana contract endpoint.
- **Onchain liquidity, not just CEX volume** — fair value is adjusted by
  the token's actual DEX reserve depth on Solana
  (`total_reserve_in_usd`), and the exit simulator prices slippage
  against that reserve, because exit liquidity is the binding
  constraint on long-tail Solana tokens.
- **Holder + authority risk** — top-10 holder concentration, holder
  count, mint/freeze authority status and honeypot signals come from
  Solana onchain token metadata and drive the risk flags and alerts.
- **Category peers** default to the token's own category (meme,
  cat-themed, …) with the Solana ecosystem as fallback comp set.
- **Discovery is DEX-native** — megafilter screens Solana pools by
  reserve/volume, so candidates come from where long-tail tokens
  actually trade, not from a CEX listing page.

## Valuation method

Adapted from a peer-multiple model built for token-launch research:

1. **Peer multiples** — market-cap/24h-volume (and FDV/market-cap) for
   the category comp set.
2. **Winsorisation** at the 10th/90th percentile so one outlier peer
   can't drag the estimate.
3. **Geometric shrinkage** — the winsorised geometric mean is shrunk
   toward the category median with weight `n/(n+8)`; small comp sets
   earn less trust.
4. **Size adjustment** — multiples rise with market cap (small tokens
   turn over faster), so a log-log regression of peer multiple on peer
   market cap predicts the multiple *at the subject token's size*,
   blended 50/50 with the category estimate.
5. **Liquidity adjustment** — thin onchain reserve relative to market
   cap haircuts the range; deep books lift it slightly.
6. **Confidence grade (A–D)** from data completeness: peer count,
   observed reserve, holder distribution, GT score, turnover health,
   wallet-level data.

The output is a range with named inputs and explicit risk flags — a
research starting point, not financial advice.

## Exit-reality model

- **Slippage**: constant-product pool with one-sided depth ≈ reserve/2;
  selling S at spot returns `depth·S/(depth+S)`. Conservative for
  concentrated-liquidity pools near spot, optimistic far from it —
  labelled as an approximation wherever shown.
- **Days-to-exit**: position ÷ (10% of 24h volume per day).
- **Dump scenario**: largest wallet (Analyst `top_holders`, else top-10
  aggregate as a labelled upper bound) sells its whole stack into the
  pool; marginal price impact reported.

## Ranking formula (watchlist / discovery)

```
score = capped upside to fair value (%) x confidence weight
        (A 1.0 / B 0.8 / C 0.55 / D 0.35)
        x liquidity weight min(1, reserve / $250K)
        - 18 per severe flag - 7 per moderate flag
```

Upside is capped to [-80%, +300%] so one micro-cap with a fantasy
multiple cannot outrank a clean, liquid, merely-cheap token; the
liquidity weight encodes that upside you cannot exit into is not upside.
Every shortlist prints the formula and each token's score decomposition.

## Example output

Generated from the offline fixtures:
[`alert-digest`](examples/alert-digest.md) ·
[`demo-shortlist`](examples/demo-shortlist.md) ·
[`demo-memo`](examples/demo-memo.md) ·
[`demo-compare`](examples/demo-compare.md) ·
[`demo-discovery`](examples/demo-discovery.md) ·
[`backtest-demo`](examples/backtest-demo.md) (synthetic, labelled).
Excerpts:

> 🛑 **Puddle Frog (PFROG)** — liquidity reserve $9.00K → $4.20K (−53%);
> fair-value midpoint $275.84K → $107.00K (−61%). 🛑 **Basalt Bear** —
> new severe flag: mint authority is still active. 👀 **Aurora Cat** —
> flag cleared: top-10 concentration dispersed. Orbit Owl unchanged —
> correctly absent from the digest.

> **Exit reality (Puddle Frog, $5,000 position):** proceeds $2.37K after
> slippage (52.6%); largest wallet's $36.48K stack dumped into this pool
> moves marginal price −99%. Trap-door liquidity, priced.

> **Watchlist #1 — Solstice Fox (SFOX), score 40:** +40% upside to fair
> value, grade A, $720K reserve, zero flags. Bottom of the same list:
> Velvet Whale (score -91, top-10 holders 58.3%, largest wallet 34.7%)
> and Puddle Frog (score -62, $9K reserve, live mint authority).

## Screenshots

Demo-mode reports (recorded fixtures; live-data screenshots replace
these once the Analyst key is wired in):

![Autonomous alert digest](screenshots/alert-digest.png)

![Demo watchlist shortlist](screenshots/demo-shortlist.png)

![Demo diligence memo](screenshots/demo-memo.png)

![Demo head-to-head compare](screenshots/demo-compare.png)

## Project layout

```
agent.py        CLI modes: memo / watchlist / compare / discover /
                scan / daemon / backtest, .env loading
daemon.py       autonomous loop, memo snapshots, diffing, alert digests
                (Markdown / HTML / Telegram), demo gen-2 overlay client
backtest.py     model-validation harness (live history + synthetic check)
exit_sim.py     exit-reality simulator (slippage, days-to-exit, dump)
coingecko.py    CoinGecko client (live + per-token fixture routing)
diligence.py    valuation model, severitised flags, wallet intel, bull/bear
shortlist.py    ranking score (upside x confidence x liquidity - penalties)
report.py       Markdown + standalone print-friendly HTML (inline SVG chart)
fixtures/       recorded-shape demo responses (6 fictional tokens,
                megafilter, gen-2 overlay, synthetic backtest history)
examples/       generated demo reports + watchlist sample
docs/           GitHub Pages live demo (sample reports, demo-labelled)
screenshots/    rendered demo reports
tests/          offline unit tests (24)
```

## Roadmap

- Live-key validation against real Solana long-tail tokens (endpoint
  shapes, esp. beta wallet endpoints), live backtest table, live-data
  screenshots and Pages snapshots
- Digest delivery transports (Telegram bot / webhook) on top of the
  existing digest formats
- Liquidity-pool breakdown (per-DEX reserve split) in the memo
- Historical reserve series in the backtest (onchain OHLCV) so the
  liquidity adjustment is validated too

---

*Data: CoinGecko API. Built during the CoinGecko × Superteam Long Tail
hackathon (1–15 Dec 2026), AI Agents track. Not financial advice.*
