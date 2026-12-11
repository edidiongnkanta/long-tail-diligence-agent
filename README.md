# Long Tail Diligence Agent

A Solana token due-diligence agent built for the **CoinGecko × Superteam
"Long Tail" hackathon** (AI Agents track).

Give it a Solana token — by CoinGecko id or by mint address — and it
produces a sourced research memo in minutes: market snapshot, onchain
liquidity depth, holder concentration, security flags, a peer-derived
fair-value range with an implied price band, a confidence grade, explicit
risk flags, and a short derivation thesis. Output is Markdown plus a
standalone HTML report you can screenshot or share.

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

# Offline demo — recorded fixtures, no API key needed:
python3 agent.py --demo
python3 agent.py --demo --html memo.html --md memo.md

# Live mode:
cp .env.example .env        # then put your CoinGecko API key in .env
python3 agent.py --token popcat
python3 agent.py --mint <solana-mint-address> --html memo.html
```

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

Every memo lists the exact endpoints it called, and carries CoinGecko
attribution wherever data is shown. During the hackathon the agent runs
on the complimentary Analyst-plan access; the same code works with any
CoinGecko API key.

**Demo mode:** `--demo` serves recorded JSON fixtures (in `fixtures/`,
shaped like the real responses, fictional token) so the full pipeline —
client, analysis, Markdown + HTML rendering — runs end-to-end offline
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

## Example output

See [`examples/demo-memo.md`](examples/demo-memo.md) and
[`examples/demo-memo.html`](examples/demo-memo.html) (generated from the
offline fixtures). Excerpt:

> **Fair-value range:** $2.16M – $4.44M (midpoint $3.09M) ·
> **Implied price:** $0.002155 – $0.004437 · **Vs current mcap:** −26%
>
> ⚠️ Top-10 holders hold 31.4% — moderate concentration.

## Screenshots

Demo-mode memo (recorded fixtures; live-data screenshots replace this
once the Analyst key is wired in):

![Demo diligence memo](screenshots/demo-memo.png)

## Project layout

```
agent.py        CLI: --demo / --token / --mint, .env loading
coingecko.py    CoinGecko client (live + fixture modes), stdlib only
diligence.py    valuation model, risk flags, confidence grade, thesis
report.py       Markdown + standalone HTML rendering (inline SVG chart)
fixtures/       recorded-shape demo responses (fictional token)
examples/       generated demo memo (Markdown + HTML)
tests/          offline unit tests
```

## Roadmap

- Live-key validation against real Solana long-tail tokens
- Watchlist mode: re-run memos on a schedule, diff the flags
- Liquidity-pool breakdown (per-DEX reserve split) in the memo
- Optional second track entry: analytics dashboard over the same model

---

*Data: CoinGecko API. Built for the CoinGecko × Superteam Long Tail
hackathon. Not financial advice.*
