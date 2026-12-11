#!/usr/bin/env python3
"""Long Tail Diligence Agent — Solana token due-diligence memos.

Usage:
  python3 agent.py --demo                      # offline, recorded fixtures
  python3 agent.py --token popcat              # live, by CoinGecko id
  python3 agent.py --mint <solana-mint>        # live, by mint address
  python3 agent.py --demo --html memo.html --md memo.md

Live mode needs COINGECKO_API_KEY in the environment (or a local .env
file — see .env.example). The key is never printed or written to output.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from coingecko import CoinGeckoClient, CoinGeckoError
from diligence import analyse
from report import render_html, render_markdown

# CoinGecko category display name -> category id (for the peer comp set).
CATEGORY_IDS = {
    "Meme": "meme-token",
    "Cat-Themed": "cat-themed",
    "Dog-Themed": "dog-themed",
    "Solana Ecosystem": "solana-ecosystem",
    "Artificial Intelligence (AI)": "artificial-intelligence",
    "Gaming (GameFi)": "gaming",
    "Decentralized Finance (DeFi)": "decentralized-finance-defi",
    "Real World Assets (RWA)": "real-world-assets-rwa",
}


def load_dotenv(path: Path = Path(".env")) -> None:
    """Tiny .env loader (KEY=VALUE lines); existing env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def pick_category(categories: list[str]) -> str:
    for cat in categories:
        if cat in CATEGORY_IDS:
            return CATEGORY_IDS[cat]
    if categories:  # slugify fallback
        return categories[0].lower().replace(" ", "-").replace("(", "").replace(")", "")
    return "solana-ecosystem"


def run(client: CoinGeckoClient, token: str | None, mint: str | None):
    if mint:
        detail = client.coin_by_solana_mint(mint)
        coin_id = detail.get("id")
    else:
        coin_id = token
        detail = client.coin_detail(coin_id)
    mint = mint or (detail.get("platforms") or {}).get("solana")

    chart = client.market_chart(coin_id, days=30)
    onchain = info = None
    if mint:
        try:
            onchain = client.onchain_token(mint)
        except CoinGeckoError:
            onchain = None  # degrade gracefully; confidence grade reflects it
        try:
            info = client.onchain_token_info(mint)
        except CoinGeckoError:
            info = None
    peers = client.category_peers(pick_category(detail.get("categories") or []))
    if isinstance(peers, dict):  # defensive: unexpected shape
        peers = peers.get("data") or []
    peers = [p for p in peers if p.get("id") != coin_id]

    return analyse(detail, chart, onchain, info, peers,
                   sources=client.calls, demo=client.demo)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--demo", action="store_true",
                    help="offline mode using recorded fixtures (no API key needed)")
    ap.add_argument("--token", help="CoinGecko coin id, e.g. popcat")
    ap.add_argument("--mint", help="Solana mint address")
    ap.add_argument("--html", metavar="PATH", help="also write standalone HTML report")
    ap.add_argument("--md", metavar="PATH", help="also write Markdown memo")
    ap.add_argument("--quiet", action="store_true", help="don't print the memo")
    args = ap.parse_args(argv)

    if not args.demo and not args.token and not args.mint:
        ap.error("give --demo, --token <id>, or --mint <address>")
    if args.demo and not args.token and not args.mint:
        args.token = "aurora-cat"  # the recorded fixture token

    load_dotenv()
    client = CoinGeckoClient(demo=args.demo)
    try:
        memo = run(client, args.token, args.mint)
    except CoinGeckoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    md = render_markdown(memo)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
        print(f"wrote {args.md}", file=sys.stderr)
    if args.html:
        Path(args.html).write_text(render_html(memo), encoding="utf-8")
        print(f"wrote {args.html}", file=sys.stderr)
    if not args.quiet:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
