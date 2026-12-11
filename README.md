# Long Tail Diligence Agent

A Solana token due-diligence agent built for the **CoinGecko × Superteam
"Long Tail" hackathon** (AI Agents track).

It does the first hour of Solana token research end-to-end, in four modes:

- **Single memo** — give it a token (CoinGecko id or mint) and get a
  sourced research memo: market snapshot with per-metric source
  endpoints, onchain liquidity depth, holder concentration, wallet-level
  intel, security flags with severities, a peer-derived fair-value range
  with implied price band, confidence grade, bull/bear cases, "what would
  change this grade", position-sizing note, and a derivation thesis.
- **Watchlist shortlist** — diligence a list of tokens and rank them by
  confidence- and liquidity-weighted upside to fair value, penalised by
  risk-flag severity. The formula is printed in every shortlist.
- **Head-to-head compare** — two tokens side by side with a verdict.
- **Discovery** — screen fresh Solana pools through CoinGecko's
  Analyst-only megafilter endpoint, then run full diligence on the top
  candidates and rank them. No human in the loop from screen to shortlist.

Output is Markdown plus standalone, print-friendly HTML reports you can
screenshot or share.

Long-tail tokens are where research is scarcest and variance is highest:
thousands of launches, thin books, concentrated holders, and marketing
where analysis should be. This agent does the first hour of diligence
automatically — and shows its working, so a human can disagree with it
intelligently.

## Quick start

No dependencies beyond Python 3.10+ (standard library only).

```bash
git clone https://github.com/edidiongnkanta/long-tail-diligence-agent
cd long-tail-diligence-agent

# Offline demo — recorded fixtures (6 fictional tokens), no key needed:
python3 agent.py --demo                                   # single memo
python3 agent.py --demo --watchlist --html shortlist.html # ranked shortlist
python3 agent.py --demo --compare solstice-fox velvet-whale
python3 agent.py --demo --discover 5                      # megafilter -> diligence

# Live mode:
cp .env.example .env        # then put your CoinGecko API key in .env
python3 agent.py --token popcat
python3 agent.py --mint <solana-mint-address> --html memo.html
python3 agent.py --watchlist examples/watchlist.txt --html shortlist.html
python3 agent.py --compare popcat bonk
python3 agent.py --discover 8 --html discovery.html
```

Watchlist files hold one entry per line: a CoinGecko coin id, or a
Solana mint prefixed with `mint:`. Per-token failures (unlisted mint,
missing onchain data) are reported in the shortlist, never fatal.

Run the tests (fully offline):

```bash
python3 -m unittest discover -s tests
```

## How CoinGecko API is used

CoinGecko is the agent's core data source, via the Pro API
(`https://pro-api.coingecko.com/api/v3`, key sent as the
`x-cg-pro-api-key` header, read from the `COINGECKO_API_KEY` environment
variable — never hardcoded, never committed):

| Endpoint | What it feeds |
|---|---|
| `GET /coins/solana/contract/{mint}` | Resolve a Solana mint to its CoinGecko record |
| `GET /coins/{id}` | Price, market cap, FDV, volume, ATH drawdown, categories, links, community size |
| `GET /coins/{id}/market_chart` | 30-day price series (memo chart + momentum context) |
| `GET /coins/markets?category=…` | Category peer comp set for the valuation multiples |
| `GET /onchain/networks/solana/tokens/{mint}` | Onchain liquidity reserve, FDV, 24h onchain volume |
| `GET /onchain/networks/solana/tokens/{mint}/info` | GT score, holder count + top-10 distribution, mint/freeze authority and honeypot signals |
| `GET /onchain/pools/megafilter` *(Analyst+)* | **Discovery screen**: Solana pools filtered by reserve depth and 24h volume, base token embedded — feeds `--discover` |
| `GET /onchain/networks/solana/tokens/{mint}/top_traders` *(Analyst+, beta)* | Top wallets by realised PnL — profitable-trader share feeds flags, grade and ranking |
| `GET /onchain/networks/solana/tokens/{mint}/top_holders` *(Analyst+, beta)* | Largest holder wallets — single-wallet concentration (top-1/top-5 share) beyond the top-10 aggregate |

The three Analyst endpoints are the point of the hackathon key: they turn
a market-data memo into wallet-level diligence and an autonomous
discovery loop. All three degrade gracefully (missing data lowers the
confidence grade and is named in "what would change this grade").

Every memo lists the exact endpoints it called, and carries CoinGecko
attribution wherever data is shown. During the hackathon the agent runs
on the complimentary Analyst-plan access; the same code works with any
CoinGecko API key.

**Demo mode:** `--demo` serves recorded JSON fixtures (in `fixtures/`,
shaped like the documented responses; six fictional tokens with
deliberately different risk profiles — clean mid-cap, thin-liquidity
micro-cap, concentrated whale, FDV overhang, fairly-valued large cap) so
every mode, including discovery and ranking, runs end-to-end offline
with no key. Demo output is banner-labelled as fixture data.

## How Solana is used

The agent is Solana-native by design:

- **Mint-first lookup** — paste any Solana mint address; the agent
  resolves it through CoinGecko's Solana contract endpoint.
- **Onchain liquidity, not just CEX volume** — fair value is adjusted by
  the token's actual DEX reserve depth on Solana (`total_reserve_in_usd`
  from the onchain endpoints), because exit liquidity is the binding
  constraint on long-tail Solana tokens.
- **Holder + authority risk** — top-10 holder concentration, holder
  count, mint/freeze authority status and honeypot signals come from
  Solana onchain token metadata and drive the risk flags.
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
   observed reserve, holder distribution, GT score, turnover health.

The output is a range with named inputs and explicit risk flags — a
research starting point, not financial advice.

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
[`demo-memo`](examples/demo-memo.md) ·
[`demo-shortlist`](examples/demo-shortlist.md) ·
[`demo-compare`](examples/demo-compare.md) ·
[`demo-discovery`](examples/demo-discovery.md). Excerpts:

> **Watchlist #1 — Solstice Fox (SFOX), score 40:** +40% upside to fair
> value, grade A, $720K reserve, zero flags. Bottom of the same list:
> Velvet Whale (score -91, top-10 holders 58.3%, largest wallet 34.7%)
> and Puddle Frog (score -62, $9K reserve, live mint authority).


> **Fair-value range:** $2.16M – $4.44M (midpoint $3.09M) ·
> **Implied price:** $0.002155 – $0.004437 · **Vs current mcap:** −26%
>
> ⚠️ Top-10 holders hold 31.4% — moderate concentration.

## Screenshots

Demo-mode reports (recorded fixtures; live-data screenshots replace
these once the Analyst key is wired in):

![Demo watchlist shortlist](screenshots/demo-shortlist.png)

![Demo diligence memo](screenshots/demo-memo.png)

![Demo head-to-head compare](screenshots/demo-compare.png)

## Project layout

```
agent.py        CLI modes: memo / watchlist / compare / discover, .env loading
coingecko.py    CoinGecko client (live + per-token fixture routing), stdlib only
diligence.py    valuation model, severitised flags, wallet intel, bull/bear
shortlist.py    ranking score (upside x confidence x liquidity - flag penalties)
report.py       Markdown + standalone print-friendly HTML (inline SVG chart)
fixtures/       recorded-shape demo responses (6 fictional tokens + megafilter)
examples/       generated demo reports (Markdown + HTML) + watchlist sample
screenshots/    rendered demo reports
tests/          offline unit tests (12)
```

## Roadmap

- Live-key validation against real Solana long-tail tokens (endpoint
  shapes, esp. beta wallet endpoints), then live-data screenshots
- Scheduled watchlist runs with flag diffs between runs
- Liquidity-pool breakdown (per-DEX reserve split) in the memo
- Optional second track entry: analytics dashboard over the same model

---

*Data: CoinGecko API. Built for the CoinGecko × Superteam Long Tail
hackathon. Not financial advice.*
