"""Model-validation backtest: does the fair-value range mean anything?

Every due-diligence tool in this hackathon prints a number. Almost none
check whether their number was right. This harness does:

  * At each evaluation date t0 it runs the *production* valuation model
    (diligence.analyse, same code path as a live memo) on the subject
    token and its category peers as they stood at t0.
  * It then measures what price actually did over the next 7/14/30 days:
      - directional hit rate   (when the model said >=10% cheap/rich,
                                did price move that way?)
      - convergence rate       (did price end closer to fair value
                                than it started?)
      - in-range rate          (did price land inside the FV range?)
      - log-price MAE          (model-implied move vs actual move)
  * Against two naive baselines on the identical samples:
      - persistence            ("price stays where it is")
      - category-median        (fair value = volume x raw median peer
        multiple                  multiple; no winsorisation, shrinkage,
                                  size or liquidity adjustment)
    If the full model cannot beat those, the extra machinery is
    decoration and the README says so.

Data honesty rules (hackathon listing: fabricated results are a
disqualification offence, and rightly so):

  * `--live` pulls real history from CoinGecko `market_chart`
    (prices / market_caps / total_volumes) for the subject tokens and
    their category peers. That is the only mode whose numbers may be
    quoted as results.
  * `--demo` runs the identical harness on a synthetic fixture
    (fixtures/backtest_history.json, fictional tokens, seeded random
    walks with NO mean-reversion toward fair value baked in). It proves
    the harness runs and reports warts; its numbers are labelled
    synthetic everywhere and must never be quoted as performance.

Known limitations, stated rather than hidden:
  * Peer set is today's category membership (survivorship bias: dead
    peers are missing, which flatters every multiple-based model).
  * Historical onchain reserve is not in market_chart, so the
    liquidity adjustment is disabled in backtest (neutral 1.0); the
    live memo model includes it. The backtest therefore validates the
    peer-multiple core, not the liquidity overlay.
  * Overlapping evaluation windows (weekly t0, 30d horizon) mean
    samples are correlated; n is reported, significance is not claimed.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from coingecko import FIXTURE_DIR, CoinGeckoClient, CoinGeckoError
from diligence import analyse, fmt_usd

HORIZONS = (7, 14, 30)
SIGNAL_THRESHOLD_PCT = 10.0     # |upside| needed to count as a signal
LOG_CAP = math.log(4.0)         # cap implied/actual log moves at 4x


# ------------------------------------------------------------------ model
def _detail_from_snapshot(tok: dict, snap: dict) -> dict:
    """Shape a snapshot row like a CoinGecko /coins/{id} response."""
    return {
        "id": tok["id"], "name": tok["name"], "symbol": tok["symbol"],
        "categories": tok.get("categories", []),
        "platforms": {"solana": tok.get("mint")},
        "links": {"homepage": ["https://example.invalid"]},
        "market_data": {
            "current_price": {"usd": snap["price"]},
            "market_cap": {"usd": snap["market_cap"]},
            "fully_diluted_valuation": {"usd": snap.get("fdv")},
            "total_volume": {"usd": snap["volume"]},
            "circulating_supply": snap.get("circulating_supply"),
            "ath_change_percentage": {"usd": None},
            "price_change_percentage_24h": None,
            "price_change_percentage_7d": None,
            "price_change_percentage_30d": None,
        },
    }


def _peers_from_snapshot(peers: list[dict], snap_by_id: dict) -> list[dict]:
    rows = []
    for p in peers:
        s = snap_by_id.get(p["id"])
        if not s:
            continue
        rows.append({
            "id": p["id"], "name": p["name"], "symbol": p["symbol"],
            "market_cap": s["market_cap"], "total_volume": s["volume"],
            "fully_diluted_valuation": s.get("fdv"),
            "price_change_percentage_7d_in_currency": None,
        })
    return rows


def model_fair_value(subject: dict, snap: dict, peers: list[dict],
                     snap_by_id: dict) -> dict | None:
    """Run the production model at t0. Returns FV mcap range + baselines."""
    peer_rows = _peers_from_snapshot(
        [p for p in peers if p["id"] != subject["id"]], snap_by_id)
    if len(peer_rows) < 5 or not snap.get("volume"):
        return None
    memo = analyse(_detail_from_snapshot(subject, snap), {"prices": []},
                   None, None, peer_rows, sources=[], demo=False)
    if not memo.fair_value_mid:
        return None
    # Same tradeable-peer filter as the production model, so the naive
    # baseline is naive about statistics, not about zombie peers.
    multiples = [r["market_cap"] / r["total_volume"] for r in peer_rows
                  if r["total_volume"] and r["total_volume"] >= 25_000
                  and 0.003 <= r["total_volume"] / r["market_cap"] <= 1.5]
    median_fv = snap["volume"] * statistics.median(multiples) if multiples else None
    return {
        "fv_low": memo.fair_value_low, "fv_mid": memo.fair_value_mid,
        "fv_high": memo.fair_value_high, "upside_pct": memo.upside_mid_pct,
        "grade": memo.confidence_grade, "median_baseline_fv": median_fv,
    }


# -------------------------------------------------------------- evaluation
@dataclass
class Sample:
    token_id: str
    t0_index: int
    price0: float
    mcap0: float
    fv: dict
    future_prices: dict[int, float]   # horizon days -> price


def collect_samples(history: dict, eval_every: int = 7,
                    min_history: int = 45) -> list[Sample]:
    """history: {tokens: [...], series: {id: [daily snapshot rows]}}.

    Snapshot rows are date-aligned across tokens (same index = same day).
    """
    tokens = history["tokens"]
    series = history["series"]
    n_days = min(len(series[t["id"]]) for t in tokens)
    samples: list[Sample] = []
    for t0 in range(min_history, n_days - max(HORIZONS), eval_every):
        snap_by_id = {t["id"]: series[t["id"]][t0] for t in tokens}
        for tok in tokens:
            snap = snap_by_id[tok["id"]]
            if not snap.get("price") or not snap.get("market_cap"):
                continue
            fv = model_fair_value(tok, snap, tokens, snap_by_id)
            if not fv:
                continue
            future = {h: series[tok["id"]][t0 + h]["price"]
                      for h in HORIZONS
                      if series[tok["id"]][t0 + h].get("price")}
            if len(future) == len(HORIZONS):
                samples.append(Sample(tok["id"], t0, snap["price"],
                                      snap["market_cap"], fv, future))
    return samples


def _capped_log_ratio(num: float, den: float) -> float:
    return max(-LOG_CAP, min(LOG_CAP, math.log(num / den)))


def evaluate(samples: list[Sample]) -> dict:
    """Aggregate metrics per horizon. Pure function of the samples."""
    out: dict[int, dict] = {}
    for h in HORIZONS:
        rows = []
        for s in samples:
            p_t = s.future_prices[h]
            actual_log = _capped_log_ratio(p_t, s.price0)
            model_log = _capped_log_ratio(s.fv["fv_mid"], s.mcap0)
            median_log = (_capped_log_ratio(s.fv["median_baseline_fv"], s.mcap0)
                          if s.fv["median_baseline_fv"] else None)
            fv_price_mid = s.price0 * s.fv["fv_mid"] / s.mcap0
            fv_price_low = s.price0 * s.fv["fv_low"] / s.mcap0
            fv_price_high = s.price0 * s.fv["fv_high"] / s.mcap0
            rows.append({
                "actual_log": actual_log, "model_log": model_log,
                "median_log": median_log, "upside_pct": s.fv["upside_pct"],
                "converged": abs(math.log(p_t / fv_price_mid))
                             < abs(math.log(s.price0 / fv_price_mid)),
                "in_range": fv_price_low <= p_t <= fv_price_high,
            })
        if not rows:
            continue
        signals = [r for r in rows
                   if r["upside_pct"] is not None
                   and abs(r["upside_pct"]) >= SIGNAL_THRESHOLD_PCT]
        hits = [r for r in signals
                if (r["actual_log"] > 0) == (r["upside_pct"] > 0)
                and r["actual_log"] != 0]
        out[h] = {
            "n": len(rows),
            "n_signals": len(signals),
            "directional_hit_rate": (len(hits) / len(signals)
                                     if signals else None),
            "convergence_rate": statistics.fmean(r["converged"] for r in rows),
            "in_range_rate": statistics.fmean(r["in_range"] for r in rows),
            "mae_model": statistics.fmean(
                abs(r["actual_log"] - r["model_log"]) for r in rows),
            "mae_persistence": statistics.fmean(
                abs(r["actual_log"]) for r in rows),
            "mae_median_baseline": statistics.fmean(
                abs(r["actual_log"] - r["median_log"])
                for r in rows if r["median_log"] is not None),
        }
    return out


# ------------------------------------------------------- synthetic fixture
def make_synthetic_history(seed: int = 20261211, days: int = 210) -> dict:
    """Fictional tokens, seeded random walks, NO mean reversion to FV.

    The data-generating process deliberately contains no signal the
    model could exploit: log prices are category-factor + idiosyncratic
    random walks; turnover is mean-reverting noise that spikes with
    |returns|. If the harness reports an edge on this data, the harness
    is broken — that is the point of the fixture.
    """
    rng = random.Random(seed)
    specs = [
        ("synth-alpha", "Synth Alpha", "SALP", 8_000_000, 0.030),
        ("synth-bravo", "Synth Bravo", "SBRV", 25_000_000, 0.026),
        ("synth-charlie", "Synth Charlie", "SCHA", 3_500_000, 0.042),
        ("synth-delta", "Synth Delta", "SDEL", 60_000_000, 0.022),
        ("synth-echo", "Synth Echo", "SECH", 1_800_000, 0.050),
        ("synth-foxtrot", "Synth Foxtrot", "SFOX2", 12_000_000, 0.033),
        ("synth-golf", "Synth Golf", "SGOL", 45_000_000, 0.024),
        ("synth-hotel", "Synth Hotel", "SHOT", 5_500_000, 0.038),
        ("synth-india", "Synth India", "SIND", 90_000_000, 0.020),
        ("synth-juliett", "Synth Juliett", "SJUL", 2_600_000, 0.046),
        ("synth-kilo", "Synth Kilo", "SKIL", 18_000_000, 0.029),
        ("synth-lima", "Synth Lima", "SLIM", 7_200_000, 0.036),
        ("synth-mike", "Synth Mike", "SMIK", 33_000_000, 0.025),
        ("synth-november", "Synth November", "SNOV", 4_400_000, 0.040),
    ]
    tokens, series = [], {}
    factor = [0.0]
    for _ in range(days - 1):
        factor.append(factor[-1] + rng.gauss(0, 0.018))
    for tid, name, sym, mcap0, vol in specs:
        supply = 1_000_000_000.0
        price = mcap0 / supply
        beta = rng.uniform(0.5, 1.3)
        turnover = rng.uniform(0.04, 0.16)     # volume / mcap
        rows = []
        logp = math.log(price)
        for d in range(days):
            if d:
                shock = (beta * (factor[d] - factor[d - 1])
                         + rng.gauss(0, vol))
                logp += shock
                turnover += 0.08 * (0.09 - turnover) + rng.gauss(0, 0.02) \
                    + 0.6 * abs(shock) * turnover
                turnover = min(max(turnover, 0.008), 0.60)
            price = math.exp(logp)
            mcap = price * supply
            rows.append({
                "day": d, "price": round(price, 10),
                "market_cap": round(mcap, 2),
                "fdv": round(mcap * rng.uniform(1.0, 1.6), 2),
                "volume": round(mcap * turnover, 2),
                "circulating_supply": supply,
            })
        tokens.append({"id": tid, "name": name, "symbol": sym,
                       "categories": ["Meme", "Solana Ecosystem"],
                       "mint": None})
        series[tid] = rows
    return {
        "_note": ("SYNTHETIC methodology fixture — fictional tokens, seeded "
                  "random walks, no mean-reversion toward fair value. "
                  "Numbers from this data prove the harness runs; they are "
                  "NOT model performance and must never be quoted as such."),
        "tokens": tokens, "series": series,
    }


def load_demo_history() -> dict:
    path = FIXTURE_DIR / "backtest_history.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return make_synthetic_history()


# ------------------------------------------------------------------- live
def fetch_live_history(client: CoinGeckoClient, coin_ids: list[str],
                       category_id: str, days: int = 180,
                       max_peers: int = 15) -> dict:
    """Real history from market_chart for subjects + category peers.

    One market_chart call per token (subjects + up to max_peers peers).
    Series are resampled to daily closes and aligned on the shortest.
    """
    peers = client.category_peers(category_id, per_page=50)
    if isinstance(peers, dict):
        peers = peers.get("data") or []
    peer_ids = [p["id"] for p in peers if p["id"] not in coin_ids][:max_peers]
    all_ids = list(dict.fromkeys(coin_ids + peer_ids))
    meta = {p["id"]: p for p in peers}
    tokens, series = [], {}
    for cid in all_ids:
        chart = client.market_chart(cid, days=days)
        prices = chart.get("prices") or []
        mcaps = chart.get("market_caps") or []
        vols = chart.get("total_volumes") or []
        by_day: dict[int, dict] = {}
        for i, (ts, price) in enumerate(prices):
            day = int(ts) // 86_400_000
            by_day[day] = {  # last observation of the day wins
                "price": price,
                "market_cap": mcaps[i][1] if i < len(mcaps) else None,
                "volume": vols[i][1] if i < len(vols) else None,
                "fdv": None,
                "circulating_supply": (mcaps[i][1] / price
                                       if i < len(mcaps) and price else None),
            }
        rows = [{**by_day[d], "day": d} for d in sorted(by_day)
                if by_day[d]["market_cap"] and by_day[d]["volume"]]
        if len(rows) < 90:
            continue
        m = meta.get(cid, {})
        tokens.append({"id": cid, "name": m.get("name", cid),
                       "symbol": (m.get("symbol") or cid).upper(),
                       "categories": [], "mint": None})
        series[cid] = rows
    if len(tokens) < 6:
        raise CoinGeckoError(
            f"Only {len(tokens)} tokens returned usable history; "
            "backtest needs >=6 (subjects + peers).")
    # Align on calendar days present for every token (a token that
    # launched later must not silently shift the whole panel).
    common = set.intersection(
        *[{r["day"] for r in series[t["id"]]} for t in tokens])
    days_sorted = sorted(common)
    if len(days_sorted) < 90:
        raise CoinGeckoError(
            f"Only {len(days_sorted)} common history days across "
            f"{len(tokens)} tokens; backtest needs >=90.")
    for t in tokens:
        by_day = {r["day"]: r for r in series[t["id"]]}
        series[t["id"]] = [by_day[d] for d in days_sorted]
    return {"tokens": tokens, "series": series}


# ----------------------------------------------------------------- report
def _pct(v: float | None) -> str:
    return "n/a" if v is None else f"{v * 100:.1f}%"


def render_backtest_markdown(metrics: dict, n_tokens: int, demo: bool,
                             sources: list[str] | None = None) -> str:
    lines = ["# Fair-Value Model Backtest", ""]
    if demo:
        lines += [
            "> **SYNTHETIC DEMO DATA** — fictional tokens, seeded random "
            "walks with no mean-reversion toward fair value. This run "
            "proves the harness works and reports honestly; it is **not** "
            "model performance. Real results require `--live` with a "
            "CoinGecko API key.",
            "",
        ]
    lines += [
        f"*Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} "
        f"· {n_tokens} tokens · weekly evaluation dates · production model "
        "(`diligence.analyse`) run as-of each evaluation date.*",
        "",
        "## Results",
        "",
        "| Horizon | Samples | Signals (\\|upside\\|≥10%) | Directional "
        "hit rate | Convergence to FV | Landed in FV range | MAE model | "
        "MAE persistence | MAE median-multiple |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for h in HORIZONS:
        m = metrics.get(h)
        if not m:
            continue
        lines.append(
            f"| {h}d | {m['n']} | {m['n_signals']} | "
            f"{_pct(m['directional_hit_rate'])} | "
            f"{_pct(m['convergence_rate'])} | {_pct(m['in_range_rate'])} | "
            f"{m['mae_model']:.3f} | {m['mae_persistence']:.3f} | "
            f"{m['mae_median_baseline']:.3f} |")
    lines += [
        "",
        "MAE is mean absolute error of the log price move (model-implied "
        "vs actual; lower is better; moves capped at 4x). Persistence "
        "predicts no move. Median-multiple is the naive peer model "
        "without winsorisation/shrinkage/size adjustment.",
        "",
        "## How to read this (warts included)",
        "",
        "- A directional hit rate near 50% means the range is a "
        "*screen* (\"cheap/rich versus peers today\"), not a forecast. "
        "That is the claim the memo makes; anything stronger must be "
        "earned in this table on live data.",
        "- Convergence above 50% would mean price tends to drift toward "
        "peer-implied value; at or below 50% it does not, on this sample.",
        "- If MAE model ≥ MAE persistence, the model adds no predictive "
        "information about future price, however good the memo reads.",
        "- Peer set is today's category membership (survivorship bias "
        "flatters all multiple models); historical onchain reserve is "
        "unavailable, so the liquidity adjustment is disabled here and "
        "only the peer-multiple core is validated; overlapping windows "
        "make samples correlated — n is shown, significance is not claimed.",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python3 backtest.py --demo    # synthetic harness check (offline)",
        "python3 backtest.py --live --category solana-meme-coins \\",
        "    --tokens popcat,bonk,cat-in-a-dogs-world --days 180",
        "```",
    ]
    if sources:
        lines += ["", "## Sources", "",
                  *[f"- `GET {s}`" for s in dict.fromkeys(sources)]]
    lines += ["", "---\n*Data: CoinGecko API. Analysis: Long Tail "
              "Diligence Agent. Not financial advice.*", ""]
    return "\n".join(lines)


def render_backtest_html(metrics: dict, n_tokens: int, demo: bool,
                         sources: list[str] | None = None) -> str:
    import html as _html
    e = _html.escape
    md = render_backtest_markdown(metrics, n_tokens, demo, sources)
    # Minimal, honest rendering: reuse the markdown in a styled <pre> is
    # ugly; build the table properly and keep the caveats as paragraphs.
    banner = ('<div class="demo">SYNTHETIC DEMO DATA — fictional tokens, '
              'seeded random walks, no mean-reversion toward fair value. '
              'Harness check only; not model performance.</div>'
              if demo else "")
    rows = ""
    for h in HORIZONS:
        m = metrics.get(h)
        if not m:
            continue
        rows += (
            f"<tr><td class='n'>{h}d</td><td class='n'>{m['n']}</td>"
            f"<td class='n'>{m['n_signals']}</td>"
            f"<td class='n'>{_pct(m['directional_hit_rate'])}</td>"
            f"<td class='n'>{_pct(m['convergence_rate'])}</td>"
            f"<td class='n'>{_pct(m['in_range_rate'])}</td>"
            f"<td class='n'>{m['mae_model']:.3f}</td>"
            f"<td class='n'>{m['mae_persistence']:.3f}</td>"
            f"<td class='n'>{m['mae_median_baseline']:.3f}</td></tr>")
    caveats = "".join(
        f"<li>{e(line[2:])}</li>" for line in md.splitlines()
        if line.startswith("- A directional") or line.startswith("- Convergence")
        or line.startswith("- If MAE") or line.startswith("- Peer set"))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fair-Value Model Backtest</title>
<style>
  body{{margin:0;background:#0b1020;color:#e5e9f0;font:16px/1.55 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}}
  .wrap{{max-width:1020px;margin:0 auto;padding:32px 20px 48px}}
  h1{{font-size:28px;margin:0 0 4px}} h2{{font-size:19px;margin:30px 0 10px;color:#9fd8ff}}
  .sub{{color:#8b94a7;font-size:14px}} .demo{{background:#7c2d12;color:#fed7aa;
    padding:8px 12px;border-radius:8px;margin:14px 0;font-weight:600}}
  table{{width:100%;border-collapse:collapse;font-size:14px}}
  th,td{{padding:7px 8px;border-bottom:1px solid #22304f;text-align:left}}
  td.n,th.n{{text-align:right}} th{{color:#8b94a7}}
  footer{{margin-top:36px;color:#8b94a7;font-size:13px;border-top:1px solid #22304f;padding-top:14px}}
  code{{color:#9fd8ff}}
  @media print{{body{{background:#fff;color:#111}} h2{{color:#14507a}}
    .sub,footer,th{{color:#555}} th,td{{border-bottom-color:#ccd}}}}
</style></head><body><div class="wrap">
{banner}
<h1>Fair-Value Model Backtest</h1>
<div class="sub">{n_tokens} tokens · weekly evaluation dates · production
model run as-of each date · baselines on identical samples</div>
<h2>Results</h2>
<table><tr><th class="n">Horizon</th><th class="n">Samples</th>
<th class="n">Signals</th><th class="n">Directional hit</th>
<th class="n">Convergence</th><th class="n">In FV range</th>
<th class="n">MAE model</th><th class="n">MAE persistence</th>
<th class="n">MAE median-mult</th></tr>
{rows}</table>
<p>MAE = mean absolute error of the log price move (lower is better).
Persistence predicts no move; median-multiple is the naive peer model.</p>
<h2>How to read this (warts included)</h2>
<ul>{caveats}</ul>
<h2>Reproduce</h2>
<p><code>python3 backtest.py --demo</code> (synthetic harness check) ·
<code>python3 backtest.py --live --category solana-meme-coins
--tokens popcat,bonk,cat-in-a-dogs-world,dogwifcoin --days 180</code> (real history, needs API key)</p>
<footer>Data: CoinGecko API. Analysis: Long Tail Diligence Agent.
Not financial advice.</footer>
</div></body></html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--demo", action="store_true",
                    help="synthetic fixture harness check (offline)")
    ap.add_argument("--live", action="store_true",
                    help="real CoinGecko history (needs COINGECKO_API_KEY)")
    ap.add_argument("--tokens", default="popcat,bonk,cat-in-a-dogs-world",
                    help="comma-separated subject coin ids (live mode)")
    ap.add_argument("--category", default="meme-token",
                    help="peer category id (live mode)")
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--md", metavar="PATH")
    ap.add_argument("--html", metavar="PATH")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if args.demo == args.live:
        ap.error("give exactly one of --demo or --live")

    from agent import load_dotenv  # local import: agent imports report etc.
    load_dotenv()
    sources: list[str] = []
    try:
        if args.demo:
            history = load_demo_history()
        else:
            client = CoinGeckoClient(demo=False)
            history = fetch_live_history(
                client, [t.strip() for t in args.tokens.split(",") if t.strip()],
                args.category, days=args.days)
            sources = list(client.calls)
    except CoinGeckoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    samples = collect_samples(history)
    if not samples:
        print("error: no backtest samples could be formed", file=sys.stderr)
        return 1
    metrics = evaluate(samples)
    md = render_backtest_markdown(metrics, len(history["tokens"]),
                                  demo=args.demo, sources=sources)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
        print(f"wrote {args.md}", file=sys.stderr)
    if args.html:
        Path(args.html).write_text(
            render_backtest_html(metrics, len(history["tokens"]),
                                 demo=args.demo, sources=sources),
            encoding="utf-8")
        print(f"wrote {args.html}", file=sys.stderr)
    if not args.quiet:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
