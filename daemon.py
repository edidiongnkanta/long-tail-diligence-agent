"""Autonomous mode: the agent runs itself and reports what changed.

A diligence memo is a snapshot; what a holder actually needs is
"what changed since yesterday, and does it matter?" This module is
that loop:

  scan_once()   discover (megafilter) or watchlist -> full diligence ->
                persist a memo snapshot to the state dir -> diff
                against the previous snapshot -> alert digest.
  run_daemon()  scan_once on an interval until interrupted (clean
                shutdown on Ctrl-C / SIGTERM), printing each digest.

Diff rules (thresholds are constants below, printed in every digest):
grade changes, risk flags added/removed (matched on severity +
digit-normalised text, so "$9K reserve" -> "$7K reserve" is the same
flag), reserve moves >= 20%, fair-value midpoint shifts >= 15%,
upside crossing the +/-25% lines, tokens entering/leaving the set.

Output is an alert digest in Markdown (for files/Pages) and plain
text sized for Telegram (no tables, < 3,500 chars) — the format a
holder would actually receive. Delivery itself (bot token, webhook)
is deliberately out of scope: the digest is the product, transport is
the operator's choice.

Demo mode demonstrates a real diff offline: generation 1 is the
recorded fixtures; generation 2 applies fixtures/demo_gen2_overlay.json
(a reserve crash, a concentration spike, a recovery...) on top of the
same fixtures, so `agent.py --demo --daemon --max-runs 2 --interval 0`
shows the full loop — scan, snapshot, diff, digest — with no key.
"""

from __future__ import annotations

import copy
import json
import re
import signal
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from coingecko import FIXTURE_DIR, CoinGeckoClient
from diligence import Memo, fmt_pct, fmt_usd
from shortlist import rank_memos

RESERVE_MOVE_PCT = 20.0
FV_SHIFT_PCT = 15.0
UPSIDE_LINES = (-25.0, 25.0)
DEFAULT_STATE_DIR = Path(".agent-state")


# ------------------------------------------------------- demo gen-2 overlay
class OverlayClient:
    """Wraps a demo client, patching fixture payloads per an overlay file.

    Overlay shape: {"tokens": {coin_id: {"detail": {dotted.path: value},
    "onchain": {...}, "info": {...}}}} — dotted paths are set into the
    deep-copied fixture JSON before the pipeline sees it. Generation 2
    of the demo world: same tokens, one scan interval later.
    """

    def __init__(self, inner: CoinGeckoClient, overlay: dict):
        self.inner = inner
        self.overlay = overlay.get("tokens", {})
        self.demo = inner.demo
        self.calls: list[str] = []

    # Endpoint methods route through self.get so patches apply. (Plain
    # __getattr__ delegation would call the inner client's get and
    # silently bypass the overlay.)
    def coin_by_solana_mint(self, mint):
        return self.get(f"/coins/solana/contract/{mint}")

    def coin_detail(self, coin_id):
        return self.get(f"/coins/{coin_id}", {
            "localization": "false", "tickers": "false",
            "market_data": "true", "community_data": "true",
            "developer_data": "false", "sparkline": "false"})

    def market_chart(self, coin_id, days=30):
        return self.get(f"/coins/{coin_id}/market_chart",
                        {"vs_currency": "usd", "days": str(days)})

    def category_peers(self, category_id, per_page=50):
        return self.get("/coins/markets", {
            "vs_currency": "usd", "category": category_id,
            "order": "market_cap_desc", "per_page": str(per_page),
            "page": "1", "sparkline": "false",
            "price_change_percentage": "24h,7d,30d"})

    def onchain_token(self, mint):
        return self.get(f"/onchain/networks/solana/tokens/{mint}")

    def onchain_token_info(self, mint):
        return self.get(f"/onchain/networks/solana/tokens/{mint}/info")

    def megafilter_pools(self, **kw):
        return self.inner.megafilter_pools(**kw)

    def top_traders(self, mint, traders=10):
        return self.get(f"/onchain/networks/solana/tokens/{mint}/top_traders",
                        {"traders": str(traders),
                         "sort": "realized_pnl_usd_desc"})

    def top_holders(self, mint, holders=10):
        return self.get(f"/onchain/networks/solana/tokens/{mint}/top_holders",
                        {"holders": str(min(holders, 40)),
                         "include_pnl_details": "true"})

    def get(self, path: str, params: dict | None = None):
        self.calls.append(path)
        payload = copy.deepcopy(self.inner.get(path, params))
        coin_id = self._coin_id_for(path)
        patch = self.overlay.get(coin_id or "", {})
        kind = ("detail" if path.startswith("/coins/") and "contract" not in path
                and not path.endswith("/market_chart")
                else "info" if path.endswith("/info")
                else "onchain" if "/onchain/" in path and "top_" not in path
                else None)
        if kind and kind in patch and isinstance(payload, dict):
            for dotted, value in patch[kind].items():
                node = payload
                keys = dotted.split(".")
                for key in keys[:-1]:
                    node = node.setdefault(key, {})
                node[keys[-1]] = value
        return payload

    def _coin_id_for(self, path: str) -> str | None:
        index = json.loads(
            (FIXTURE_DIR / "tokens" / "index.json").read_text(encoding="utf-8"))
        parts = [s for s in path.split("/") if s]
        if path.startswith("/coins/") and "contract" not in path:
            return parts[1] if len(parts) > 1 else None
        for mint, cid in index["mints"].items():
            if mint in path:
                return cid
        return None


def load_gen2_overlay() -> dict:
    path = FIXTURE_DIR / "demo_gen2_overlay.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


# ---------------------------------------------------------------- snapshots
def memo_snapshot(m: Memo, score: float) -> dict:
    sevs = m.risk_severities or ["moderate"] * len(m.risk_flags)
    return {
        "coin_id": m.coin_id, "name": m.name, "symbol": m.symbol,
        "grade": m.confidence_grade, "score": round(score, 1),
        "price": m.price, "market_cap": m.market_cap,
        "reserve": m.liquidity_reserve,
        "fv_low": m.fair_value_low, "fv_mid": m.fair_value_mid,
        "fv_high": m.fair_value_high, "upside_pct": m.upside_mid_pct,
        "flags": [{"severity": s, "text": t} for s, t in zip(sevs, m.risk_flags)],
    }


def save_snapshot(state_dir: Path, memos: list[Memo], demo: bool,
                  generation: int | None = None) -> Path:
    state_dir.mkdir(parents=True, exist_ok=True)
    ranked = {r.memo.coin_id: r.score for r in rank_memos(memos)}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    suffix = f"-gen{generation}" if generation else ""
    path = state_dir / f"snapshot-{stamp}{suffix}.json"
    # Same-second reruns (demo) must not clobber the previous snapshot.
    counter = 1
    while path.exists():
        counter += 1
        path = state_dir / f"snapshot-{stamp}{suffix}-{counter}.json"
    path.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "demo": demo, "generation": generation,
        "tokens": [memo_snapshot(m, ranked.get(m.coin_id, 0.0)) for m in memos],
    }, indent=1), encoding="utf-8")
    return path


def load_latest_snapshot(state_dir: Path,
                         exclude: Path | None = None) -> dict | None:
    if not state_dir.exists():
        return None
    files = sorted(state_dir.glob("snapshot-*.json"))
    files = [f for f in files if exclude is None or f != exclude]
    if not files:
        return None
    return json.loads(files[-1].read_text(encoding="utf-8"))


# ------------------------------------------------------------------- diffing
def _flag_key(flag: dict) -> str:
    """Identity of a flag across scans: severity + digit-normalised text."""
    return flag["severity"] + "|" + re.sub(r"[\d,.]+", "#", flag["text"])


@dataclass
class TokenDiff:
    coin_id: str
    name: str
    symbol: str
    changes: list[str] = field(default_factory=list)
    severity: str = "info"      # worst change: alert | watch | info


def diff_snapshots(prev: dict | None, curr_tokens: list[dict]) -> list[TokenDiff]:
    if prev is None:
        return [TokenDiff(t["coin_id"], t["name"], t["symbol"],
                          ["first scan — baseline snapshot recorded"], "info")
                for t in curr_tokens]
    prev_by_id = {t["coin_id"]: t for t in prev.get("tokens", [])}
    diffs: list[TokenDiff] = []
    for cur in curr_tokens:
        old = prev_by_id.pop(cur["coin_id"], None)
        d = TokenDiff(cur["coin_id"], cur["name"], cur["symbol"])
        if old is None:
            d.changes.append("new to the monitored set")
            d.severity = "watch"
            diffs.append(d)
            continue
        if cur["grade"] != old["grade"]:
            worse = cur["grade"] > old["grade"]  # A<B<C<D lexicographically
            d.changes.append(f"confidence grade {old['grade']} → {cur['grade']}")
            d.severity = "alert" if worse else "watch"
        old_flags = {_flag_key(f): f for f in old["flags"]}
        cur_flags = {_flag_key(f): f for f in cur["flags"]}
        for key, f in cur_flags.items():
            if f["text"].startswith("No structural red flags"):
                continue  # absence-of-flags marker, not a change worth alerting
            if key not in old_flags:
                d.changes.append(f"new {f['severity']} flag: {f['text']}")
                d.severity = "alert" if f["severity"] == "severe" else (
                    "watch" if d.severity == "info" else d.severity)
        for key, f in old_flags.items():
            if f["text"].startswith("No structural red flags"):
                continue
            if key not in cur_flags:
                d.changes.append(f"flag cleared ({f['severity']}): {f['text']}")
                if d.severity == "info":
                    d.severity = "watch"
        if old["reserve"] and cur["reserve"]:
            move = (cur["reserve"] / old["reserve"] - 1) * 100
            if abs(move) >= RESERVE_MOVE_PCT:
                d.changes.append(
                    f"liquidity reserve {fmt_usd(old['reserve'])} → "
                    f"{fmt_usd(cur['reserve'])} ({move:+.0f}%)")
                if move < 0:
                    d.severity = "alert"
                elif d.severity == "info":
                    d.severity = "watch"
        if old["fv_mid"] and cur["fv_mid"]:
            shift = (cur["fv_mid"] / old["fv_mid"] - 1) * 100
            if abs(shift) >= FV_SHIFT_PCT:
                d.changes.append(
                    f"fair-value midpoint {fmt_usd(old['fv_mid'])} → "
                    f"{fmt_usd(cur['fv_mid'])} ({shift:+.0f}%)")
                if d.severity == "info":
                    d.severity = "watch"
        if old["upside_pct"] is not None and cur["upside_pct"] is not None:
            for line in UPSIDE_LINES:
                if (old["upside_pct"] - line) * (cur["upside_pct"] - line) < 0:
                    d.changes.append(
                        f"upside to fair value crossed {line:+.0f}% "
                        f"({old['upside_pct']:+.0f}% → {cur['upside_pct']:+.0f}%)")
                    if d.severity == "info":
                        d.severity = "watch"
        if d.changes:
            diffs.append(d)
    for old in prev_by_id.values():
        diffs.append(TokenDiff(old["coin_id"], old["name"], old["symbol"],
                               ["left the monitored set"], "watch"))
    order = {"alert": 0, "watch": 1, "info": 2}
    diffs.sort(key=lambda d: (order[d.severity], d.name))
    return diffs


# ------------------------------------------------------------------- digest
_THRESHOLDS = (f"Diff thresholds: grade change · flag added/cleared · "
               f"reserve move ≥{RESERVE_MOVE_PCT:.0f}% · fair-value shift "
               f"≥{FV_SHIFT_PCT:.0f}% · upside crossing ±25%.")


def render_digest_markdown(diffs: list[TokenDiff], n_tokens: int,
                           demo: bool, failures: list[str] | None = None) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = ["# Long Tail Agent — Alert Digest", ""]
    if demo:
        lines += ["> **DEMO MODE** — recorded fixture data, not live market data.", ""]
    lines += [f"*Scan {stamp} · {n_tokens} tokens monitored · {_THRESHOLDS}*", ""]
    alerts = [d for d in diffs if d.severity == "alert"]
    watch = [d for d in diffs if d.severity == "watch"]
    info = [d for d in diffs if d.severity == "info"]
    if not diffs:
        lines.append("No material changes since the previous scan.")
    for title, group in (("🛑 Alerts", alerts), ("👀 Watch", watch),
                         ("ℹ️ Baseline / info", info)):
        if not group:
            continue
        lines += [f"## {title}", ""]
        for d in group:
            lines.append(f"### {d.name} ({d.symbol})")
            lines += [f"- {c}" for c in d.changes]
            lines.append("")
    if failures:
        lines += ["## Data gaps", "",
                  *[f"- {f}" for f in failures], ""]
    lines += ["---",
              "*Data: CoinGecko API (market + onchain). Analysis: Long Tail "
              "Diligence Agent. Not financial advice.*", ""]
    return "\n".join(lines)


def render_digest_telegram(diffs: list[TokenDiff], n_tokens: int,
                           demo: bool) -> str:
    """Plain-text digest sized for a Telegram message (< 3,500 chars)."""
    stamp = datetime.now(timezone.utc).strftime("%d %b %H:%M UTC")
    head = f"🌊 Long Tail Agent digest — {stamp}\n{n_tokens} tokens monitored"
    if demo:
        head += " · DEMO DATA"
    lines = [head, ""]
    if not diffs:
        lines.append("✅ No material changes since the previous scan.")
    icon = {"alert": "🛑", "watch": "👀", "info": "ℹ️"}
    for d in diffs:
        lines.append(f"{icon[d.severity]} {d.name} ({d.symbol})")
        lines += [f"  • {c}" for c in d.changes]
    lines += ["", "Data: CoinGecko API · Not financial advice"]
    text = "\n".join(lines)
    if len(text) > 3500:  # Telegram hard limit is 4096; keep headroom
        text = text[:3450].rsplit("\n", 1)[0] + "\n… (truncated; full digest in Markdown)"
    return text


def render_digest_html(diffs: list[TokenDiff], n_tokens: int,
                       demo: bool, failures: list[str] | None = None) -> str:
    import html as _html
    e = _html.escape
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    banner = ('<div class="demo">DEMO MODE — recorded fixture data, '
              'not live market data</div>') if demo else ""
    icon = {"alert": "🛑", "watch": "👀", "info": "ℹ️"}
    blocks = ""
    if not diffs:
        blocks = "<p>✅ No material changes since the previous scan.</p>"
    for d in diffs:
        items = "".join(f"<li>{e(c)}</li>" for c in d.changes)
        blocks += (f"<div class='tok {d.severity}'><h3>{icon[d.severity]} "
                   f"{e(d.name)} ({e(d.symbol)})</h3><ul>{items}</ul></div>")
    gaps = ""
    if failures:
        gaps = ("<h2>Data gaps</h2><ul>"
                + "".join(f"<li>{e(f)}</li>" for f in failures) + "</ul>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Long Tail Agent — Alert Digest</title>
<style>
  body{{margin:0;background:#0b1020;color:#e5e9f0;font:16px/1.55 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}}
  .wrap{{max-width:880px;margin:0 auto;padding:32px 20px 48px}}
  h1{{font-size:28px;margin:0 0 4px}} h2{{font-size:19px;margin:30px 0 10px;color:#9fd8ff}}
  h3{{margin:0 0 6px;font-size:17px}}
  .sub{{color:#8b94a7;font-size:14px}} .demo{{background:#7c2d12;color:#fed7aa;
    padding:8px 12px;border-radius:8px;margin:14px 0;font-weight:600}}
  .tok{{background:#131a30;border:1px solid #22304f;border-left:4px solid #64748b;
    border-radius:10px;padding:14px 16px;margin:12px 0}}
  .tok.alert{{border-left-color:#f87171}} .tok.watch{{border-left-color:#fbbf24}}
  .tok ul{{margin:4px 0;padding-left:20px}}
  footer{{margin-top:36px;color:#8b94a7;font-size:13px;border-top:1px solid #22304f;padding-top:14px}}
  @media print{{body{{background:#fff;color:#111}} .tok{{background:#f4f6fa}}
    .sub,footer{{color:#555}} h2{{color:#14507a}}}}
</style></head><body><div class="wrap">
{banner}
<h1>Long Tail Agent — Alert Digest</h1>
<div class="sub">Scan {stamp} · {n_tokens} tokens monitored · {e(_THRESHOLDS)}</div>
{blocks}
{gaps}
<footer>Data: CoinGecko API (market + onchain). Analysis: Long Tail
Diligence Agent. Not financial advice.</footer>
</div></body></html>
"""


# --------------------------------------------------------------------- loop
def scan_once(client, entries: list[str] | None, discover_n: int | None,
              state_dir: Path, demo: bool,
              generation: int | None = None) -> tuple[str, str, list[TokenDiff]]:
    """One autonomous pass. Returns (markdown digest, telegram digest, diffs)."""
    from agent import discover_candidates, run_watchlist  # avoid cycle
    failures: list[str] = []
    if discover_n:
        entries, _notes = discover_candidates(client, discover_n)
    memos, failures = run_watchlist(client, entries or [])
    if not memos:
        raise RuntimeError("scan produced no memos: " + "; ".join(failures))
    prev = load_latest_snapshot(state_dir)
    path = save_snapshot(state_dir, memos, demo=demo, generation=generation)
    curr = json.loads(path.read_text(encoding="utf-8"))["tokens"]
    diffs = diff_snapshots(prev, curr)
    return (render_digest_markdown(diffs, len(memos), demo, failures),
            render_digest_telegram(diffs, len(memos), demo), diffs)


def run_daemon(make_client, entries: list[str] | None,
               discover_n: int | None, state_dir: Path, demo: bool,
               interval_secs: float = 3600.0, max_runs: int | None = None,
               digest_dir: Path | None = None, log=print) -> int:
    """Scan on an interval until interrupted or max_runs reached.

    `make_client(generation)` returns a fresh client per run (demo mode
    uses it to advance fixture generations). Clean shutdown on
    Ctrl-C/SIGTERM; a failed scan is logged and the loop continues —
    an agent that dies on one bad API response is not autonomous.
    """
    stop = {"flag": False}

    def _handle(signum, frame):  # noqa: ARG001
        stop["flag"] = True

    old_int = signal.signal(signal.SIGINT, _handle)
    old_term = signal.signal(signal.SIGTERM, _handle)
    runs = 0
    try:
        while not stop["flag"]:
            runs += 1
            try:
                md, tg, diffs = scan_once(
                    make_client(runs), entries, discover_n, state_dir,
                    demo=demo, generation=runs if demo else None)
                log(tg)
                if digest_dir:
                    digest_dir.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
                    base = digest_dir / f"digest-{stamp}-run{runs}"
                    base.with_suffix(".md").write_text(md, encoding="utf-8")
                    base.with_suffix(".txt").write_text(tg, encoding="utf-8")
                    base.with_suffix(".html").write_text(
                        render_digest_html(
                            diffs, len(entries or []) or (discover_n or 0),
                            demo), encoding="utf-8")
            except Exception as exc:  # keep the loop alive, say what broke
                log(f"[daemon] scan {runs} failed: {exc}")
            if max_runs and runs >= max_runs:
                break
            slept = 0.0
            while slept < interval_secs and not stop["flag"]:
                time.sleep(min(1.0, interval_secs - slept))
                slept += 1.0
    finally:
        signal.signal(signal.SIGINT, old_int)
        signal.signal(signal.SIGTERM, old_term)
    log(f"[daemon] stopped after {runs} scan(s); state in {state_dir}")
    return runs
