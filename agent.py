#!/usr/bin/env python3
"""Long Tail Diligence Agent — an agent that does Solana token research.

Modes:
  python3 agent.py --demo                        # one memo, offline fixtures
  python3 agent.py --token popcat                # one memo, live by CoinGecko id
  python3 agent.py --mint <solana-mint>          # one memo, live by mint
  python3 agent.py --watchlist watchlist.txt     # diligence + rank a list
  python3 agent.py --demo --watchlist            # rank the 6 demo tokens
  python3 agent.py --compare popcat bonk         # head-to-head memo
  python3 agent.py --discover 5                  # megafilter -> diligence top 5
  python3 agent.py --demo --discover 5           # same, on fixtures
  python3 agent.py --demo --exit 5000            # memo + $5K exit-reality check
  python3 agent.py --demo --daemon --max-runs 2 --interval 0
                                                 # autonomous scan loop + diffs
  python3 agent.py --scan --watchlist watchlist.txt   # one autonomous pass
  python3 agent.py --backtest --demo             # model validation harness
  python3 agent.py --backtest --live             # ...on real CoinGecko history

Add --html out.html / --md out.md to any mode. Live mode needs
COINGECKO_API_KEY in the environment (or a local .env — see
.env.example). The key is never printed or written to output.

Watchlist file format: one entry per line — a CoinGecko coin id
(e.g. `popcat`) or a Solana mint prefixed with `mint:`; blank lines
and `#` comments are ignored.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from coingecko import CoinGeckoClient, CoinGeckoError, FIXTURE_DIR
from diligence import Memo, analyse
from report import (render_compare_html, render_compare_markdown, render_html,
                    render_markdown, render_shortlist_html,
                    render_shortlist_markdown)
from shortlist import rank_memos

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


def _optional(fn, *args):
    """Analyst/beta endpoints degrade gracefully; the grade reflects gaps."""
    try:
        return fn(*args)
    except CoinGeckoError:
        return None


def run(client: CoinGeckoClient, token: str | None = None,
        mint: str | None = None) -> Memo:
    """Full diligence pipeline for one token."""
    if mint:
        detail = client.coin_by_solana_mint(mint)
        coin_id = detail.get("id")
    else:
        coin_id = token
        detail = client.coin_detail(coin_id)
    mint = mint or (detail.get("platforms") or {}).get("solana")

    chart = client.market_chart(coin_id, days=30)
    onchain = info = traders = holders = None
    if mint:
        onchain = _optional(client.onchain_token, mint)
        info = _optional(client.onchain_token_info, mint)
        # Analyst-plan wallet endpoints (beta): profitable-trader share and
        # single-wallet concentration feed flags, grade and ranking.
        traders = _optional(client.top_traders, mint)
        holders = _optional(client.top_holders, mint)
    peers = client.category_peers(pick_category(detail.get("categories") or []))
    if isinstance(peers, dict):  # defensive: unexpected shape
        peers = peers.get("data") or []
    peers = [p for p in peers if p.get("id") != coin_id]

    return analyse(detail, chart, onchain, info, peers,
                   sources=list(client.calls), demo=client.demo,
                   top_traders=traders, top_holders=holders)


def parse_entry(entry: str) -> tuple[str | None, str | None]:
    """Watchlist/compare entry -> (token_id, mint). `mint:` prefix = mint."""
    entry = entry.strip()
    if entry.lower().startswith("mint:"):
        return None, entry[5:].strip()
    return entry, None


def demo_watchlist() -> list[str]:
    index = json.loads((FIXTURE_DIR / "tokens" / "index.json").read_text())
    return list(index["tokens"])


def run_watchlist(client: CoinGeckoClient,
                  entries: list[str]) -> tuple[list[Memo], list[str]]:
    """Diligence every entry; failures are reported, never fatal."""
    memos, failures = [], []
    for entry in entries:
        token, mint = parse_entry(entry)
        try:
            memos.append(run(client, token, mint))
        except CoinGeckoError as exc:
            failures.append(f"{entry}: {exc}")
    return memos, failures


def discover_candidates(client: CoinGeckoClient,
                        limit: int) -> tuple[list[str], list[str]]:
    """Megafilter screen -> candidate mints + human-readable screen notes.

    Pools are pre-screened on reserve depth and 24h volume (the two
    numbers that decide whether a long-tail token is tradeable at all),
    deduped by base token, then handed to the full diligence pipeline.
    """
    payload = client.megafilter_pools()
    pools = payload.get("data") or []
    included = {item.get("id"): item for item in payload.get("included") or []}
    seen: set[str] = set()
    mints: list[str] = []
    notes = [
        f"Discovery screen: CoinGecko megafilter (Analyst endpoint) over "
        f"Solana pools, reserve and 24h volume floors applied; "
        f"{len(pools)} pools returned, top {limit} distinct base tokens "
        f"taken into full diligence."
    ]
    for pool in pools:
        rel = ((pool.get("relationships") or {}).get("base_token") or {}).get("data") or {}
        token_item = included.get(rel.get("id")) or {}
        attrs = token_item.get("attributes") or {}
        mint = attrs.get("address")
        if not mint:
            # fall back to parsing "solana_<mint>" relationship ids
            rel_id = rel.get("id") or ""
            mint = rel_id.split("_", 1)[1] if rel_id.startswith("solana_") else None
        if not mint or mint in seen:
            continue
        seen.add(mint)
        mints.append(mint)
        if len(mints) >= limit:
            break
    return mints, notes


def _run_autonomous(args) -> int:
    """--scan / --daemon: the agent monitors and reports changes itself."""
    from daemon import (DEFAULT_STATE_DIR, OverlayClient, load_gen2_overlay,
                        run_daemon, scan_once)
    load_dotenv()
    state_dir = Path(args.state_dir)
    if args.watchlist and args.watchlist != "__demo__":
        entries = [ln.strip() for ln in Path(args.watchlist).read_text().splitlines()
                   if ln.strip() and not ln.strip().startswith("#")]
    elif args.demo:
        entries = demo_watchlist()
    elif args.discover is None:
        print("error: --scan/--daemon need --watchlist FILE, --discover N, "
              "or --demo", file=sys.stderr)
        return 1
    else:
        entries = None

    def make_client(generation: int):
        client = CoinGeckoClient(demo=args.demo)
        if args.demo and generation >= 2:
            # Demo world, one scan later: patched fixtures so the diff
            # digest has something real to report.
            return OverlayClient(client, load_gen2_overlay())
        return client

    try:
        if args.scan:
            md, tg, _diffs = scan_once(make_client(1), entries,
                                       args.discover, state_dir,
                                       demo=args.demo)
            if args.md:
                Path(args.md).write_text(md, encoding="utf-8")
                print(f"wrote {args.md}", file=sys.stderr)
            if not args.quiet:
                print(md)
                print("--- Telegram format ---")
                print(tg)
            return 0
        run_daemon(make_client, entries, args.discover, state_dir,
                   demo=args.demo, interval_secs=args.interval,
                   max_runs=args.max_runs, digest_dir=state_dir)
        return 0
    except (CoinGeckoError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _emit(md: str, html_text: str, args) -> None:
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
        print(f"wrote {args.md}", file=sys.stderr)
    if args.html:
        Path(args.html).write_text(html_text, encoding="utf-8")
        print(f"wrote {args.html}", file=sys.stderr)
    if not args.quiet:
        print(md)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--demo", action="store_true",
                    help="offline mode using recorded fixtures (no API key needed)")
    ap.add_argument("--token", help="CoinGecko coin id, e.g. popcat")
    ap.add_argument("--mint", help="Solana mint address")
    ap.add_argument("--watchlist", nargs="?", const="__demo__", metavar="FILE",
                    help="rank a watchlist file (one id or mint: entry per "
                         "line); with --demo and no file, ranks the demo tokens")
    ap.add_argument("--compare", nargs=2, metavar=("A", "B"),
                    help="head-to-head memo for two ids (or mint: entries)")
    ap.add_argument("--discover", nargs="?", const=5, type=int, metavar="N",
                    help="discover candidates via megafilter, diligence top N")
    ap.add_argument("--exit", type=float, metavar="USD",
                    help="single-token mode: add exit-reality estimate "
                         "for this position size (USD at spot)")
    ap.add_argument("--scan", action="store_true",
                    help="one autonomous pass: diligence the watchlist/"
                         "discovery set, snapshot, diff vs previous scan, "
                         "print alert digest")
    ap.add_argument("--daemon", action="store_true",
                    help="autonomous loop: scan on an interval, diff, digest")
    ap.add_argument("--interval", type=float, default=3600.0, metavar="SECS",
                    help="daemon scan interval seconds (default 3600)")
    ap.add_argument("--max-runs", type=int, default=None,
                    help="daemon: stop after N scans (default: run until Ctrl-C)")
    ap.add_argument("--state-dir", default=".agent-state", metavar="DIR",
                    help="snapshot/digest state directory (default .agent-state)")
    ap.add_argument("--backtest", action="store_true",
                    help="model-validation backtest (with --demo or --live)")
    ap.add_argument("--live", action="store_true",
                    help="backtest on real CoinGecko history (needs key)")
    ap.add_argument("--html", metavar="PATH", help="also write standalone HTML report")
    ap.add_argument("--md", metavar="PATH", help="also write Markdown memo")
    ap.add_argument("--quiet", action="store_true", help="don't print the memo")
    args = ap.parse_args(argv)

    if args.backtest:
        import backtest
        bt_argv = (["--demo"] if args.demo else ["--live"] if args.live else [])
        if not bt_argv:
            ap.error("--backtest needs --demo (synthetic) or --live (real history)")
        if args.md:
            bt_argv += ["--md", args.md]
        if args.html:
            bt_argv += ["--html", args.html]
        if args.quiet:
            bt_argv.append("--quiet")
        return backtest.main(bt_argv)

    modes = sum(bool(x) for x in (args.token or args.mint, args.watchlist,
                                  args.compare, args.discover is not None))
    if args.scan or args.daemon:
        if args.compare or args.token or args.mint:
            ap.error("--scan/--daemon take --watchlist or --discover, "
                     "not --token/--mint/--compare")
        return _run_autonomous(args)
    if modes == 0 and not args.demo:
        ap.error("give --demo, --token, --mint, --watchlist, --compare or --discover")
    if modes > 1:
        ap.error("pick one mode: single token, --watchlist, --compare or --discover")

    load_dotenv()
    client = CoinGeckoClient(demo=args.demo)
    try:
        if args.compare:
            memos = [run(client, *parse_entry(e)) for e in args.compare]
            _emit(render_compare_markdown(*memos),
                  render_compare_html(*memos), args)
        elif args.watchlist or args.discover is not None:
            notes: list[str] = []
            if args.discover is not None:
                mints, notes = discover_candidates(client, args.discover)
                entries = [f"mint:{m}" for m in mints]
                title = "Discovery Shortlist — Solana Long Tail"
            else:
                if args.watchlist == "__demo__":
                    if not args.demo:
                        ap.error("--watchlist needs a file (or --demo for the demo set)")
                    entries = demo_watchlist()
                else:
                    entries = [ln.strip() for ln in
                               Path(args.watchlist).read_text().splitlines()
                               if ln.strip() and not ln.strip().startswith("#")]
                title = "Watchlist Shortlist — Solana Long Tail"
            memos, failures = run_watchlist(client, entries)
            if failures:
                notes.append("Skipped (data unavailable): " + "; ".join(failures))
            if not memos:
                print("error: no tokens could be diligenced", file=sys.stderr)
                return 1
            ranked = rank_memos(memos)
            sources = list(dict.fromkeys(client.calls))
            _emit(render_shortlist_markdown(ranked, title, demo=args.demo,
                                            notes=notes, sources=sources),
                  render_shortlist_html(ranked, title, demo=args.demo,
                                        notes=notes, sources=sources),
                  args)
        else:
            token = args.token or ("aurora-cat" if args.demo else None)
            memo = run(client, token, args.mint)
            from exit_sim import STANDARD_SIZES_USD
            sizes = ((args.exit,) if args.exit else STANDARD_SIZES_USD)
            _emit(render_markdown(memo, sizes), render_html(memo, sizes), args)
    except CoinGeckoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
