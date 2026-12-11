"""Render a diligence Memo as Markdown and as a standalone HTML report.

Both formats carry CoinGecko attribution wherever data is shown, per the
CoinGecko API terms. The HTML is a single self-contained file (inline CSS
and an inline SVG price sparkline) so it can be screenshotted or shared
as-is for the demo.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timezone

from diligence import Memo, fmt_pct, fmt_usd
from exit_sim import STANDARD_SIZES_USD, exit_html, exit_markdown
from shortlist import FORMULA, Ranked

ATTRIBUTION = "Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent."


def _price(v: float | None) -> str:
    if v is None:
        return "n/a"
    return f"${v:,.6f}" if v < 0.01 else f"${v:,.4f}" if v < 1 else f"${v:,.2f}"


def _generated() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


_SEV_ICON = {"severe": "🛑", "moderate": "⚠️", "info": "ℹ️"}


def _flag_lines(m: Memo) -> list[str]:
    sevs = m.risk_severities or ["moderate"] * len(m.risk_flags)
    return [f"- {_SEV_ICON.get(sev, '⚠️')} **{sev}** — {text}"
            for text, sev in zip(m.risk_flags, sevs)]


def _wallet_md(m: Memo) -> list[str]:
    w = m.wallet_intel
    if not w:
        return []
    lines = ["## Wallet intel (Analyst endpoints)", ""]
    if "top1_holder_pct" in w:
        lines.append(
            f"- Largest wallet {w['top1_holder_pct']:.1f}% of supply; "
            f"top 5 wallets {w['top5_holder_pct']:.1f}% "
            f"(`GET /onchain/networks/solana/tokens/{{mint}}/top_holders`).")
    if "profitable_trader_share" in w:
        lines.append(
            f"- {w['profitable_trader_share'] * 100:.0f}% of the "
            f"{w['traders_observed']} top traders by realised PnL are "
            f"profitable; aggregate realised PnL "
            f"{fmt_usd(w['top_traders_realized_pnl_usd'])}, best wallet "
            f"{fmt_usd(w['best_trader_pnl_usd'])} "
            f"(`GET /onchain/networks/solana/tokens/{{mint}}/top_traders`).")
    lines.append("")
    return lines


def render_markdown(m: Memo,
                    exit_sizes: tuple[float, ...] = STANDARD_SIZES_USD) -> str:
    demo = "\n> **DEMO MODE** — recorded fixture data, not live market data.\n" if m.demo else ""
    lines = [
        f"# {m.name} ({m.symbol}) — Token Due-Diligence Memo",
        demo,
        f"*Generated {_generated()} · Solana mint: `{m.mint or 'unknown'}` · "
        f"Categories: {', '.join(m.categories) or 'n/a'}*",
        "",
        "## Snapshot",
        "",
        "| Metric | Value | Source endpoint |",
        "|---|---|---|",
        f"| Price | {_price(m.price)} | `GET /coins/{{id}}` |",
        f"| Market cap | {fmt_usd(m.market_cap)} | `GET /coins/{{id}}` |",
        f"| Fully diluted valuation | {fmt_usd(m.fdv)} | `GET /coins/{{id}}` |",
        f"| 24h volume | {fmt_usd(m.volume_24h)} | `GET /coins/{{id}}` |",
        f"| Onchain liquidity reserve | {fmt_usd(m.liquidity_reserve)} | `GET /onchain/networks/solana/tokens/{{mint}}` |",
        f"| Change 24h / 7d / 30d | {fmt_pct(m.change_24h)} / {fmt_pct(m.change_7d)} / {fmt_pct(m.change_30d)} | `GET /coins/{{id}}` |",
        f"| From all-time high | {fmt_pct(m.ath_change_pct)} | `GET /coins/{{id}}` |",
        f"| Holders | {f'{m.holders:,}' if m.holders else 'n/a'} | `GET /onchain/networks/solana/tokens/{{mint}}/info` |",
        f"| Top-10 holder share | {f'{m.top10_holder_pct:.1f}%' if m.top10_holder_pct is not None else 'n/a'} | `GET /onchain/networks/solana/tokens/{{mint}}/info` |",
        f"| GT score | {f'{m.gt_score:.0f}/100' if m.gt_score is not None else 'n/a'} | `GET /onchain/networks/solana/tokens/{{mint}}/info` |",
        "",
        "## Fair-value range (peer volume multiple)",
        "",
    ]
    if m.fair_value_mid:
        lines += [
            f"- **Range:** {fmt_usd(m.fair_value_low)} – {fmt_usd(m.fair_value_high)} "
            f"(midpoint {fmt_usd(m.fair_value_mid)})",
            f"- **Implied price range:** {_price(m.implied_price_low)} – {_price(m.implied_price_high)}",
            f"- **Vs current market cap:** {fmt_pct(m.upside_mid_pct, 0)} to midpoint",
            "- Method: category peers' market-cap/24h-volume multiples, winsorised "
            "at p10/p90, geometric mean shrunk toward the median by peer count, "
            "then adjusted for onchain liquidity depth.",
        ]
    else:
        lines.append("- Insufficient peer/volume data to derive a range.")
    lines += [
        "",
        f"## Confidence grade: {m.confidence_grade}",
        "",
        *[f"- {r}" for r in m.confidence_reasons],
        "",
        "## Risk flags",
        "",
        *_flag_lines(m),
        "",
        "## Thesis",
        "",
        m.thesis,
        "",
        "## Bull / bear",
        "",
        f"- {m.bull_case}",
        f"- {m.bear_case}",
        "",
        *_wallet_md(m),
        "## What would change this grade",
        "",
        *[f"- {t}" for t in m.grade_triggers],
        "",
        "## Position sizing",
        "",
        m.position_note,
        "",
        *exit_markdown(m, exit_sizes),
        "## Category peers",
        "",
        "| Token | Market cap | 24h volume | MCap/Vol | FDV/MCap | 7d |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in m.peer_rows:
        lines.append(
            f"| {r['name']} ({r['symbol']}) | {fmt_usd(r['market_cap'])} | "
            f"{fmt_usd(r['volume_24h'])} | "
            f"{r['mcap_to_volume']:.1f}x |" if r["mcap_to_volume"] else
            f"| {r['name']} ({r['symbol']}) | {fmt_usd(r['market_cap'])} | "
            f"{fmt_usd(r['volume_24h'])} | n/a |"
        )
        if r["mcap_to_volume"]:
            lines[-1] += (
                f" {r['fdv_to_mcap']:.2f}x |" if r["fdv_to_mcap"] else " n/a |"
            ) + f" {fmt_pct(r['change_7d'])} |"
    lines += [
        "",
        "## Sources",
        "",
        *[f"- `GET {s}`" for s in m.sources],
        "",
        f"---\n*{ATTRIBUTION} Not financial advice.*",
        "",
    ]
    return "\n".join(lines)


def _sparkline(series: list[tuple[int, float]], w: int = 720, h: int = 160) -> str:
    if len(series) < 2:
        return ""
    prices = [p for _, p in series]
    lo, hi = min(prices), max(prices)
    span = (hi - lo) or 1.0
    pts = " ".join(
        f"{i / (len(prices) - 1) * w:.1f},{h - 8 - (p - lo) / span * (h - 16):.1f}"
        for i, p in enumerate(prices)
    )
    up = prices[-1] >= prices[0]
    color = "#34d399" if up else "#f87171"
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" '
        f'preserveAspectRatio="none" role="img" aria-label="30-day price chart">'
        f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>'
        f"</svg>"
    )


def render_html(m: Memo,
                exit_sizes: tuple[float, ...] = STANDARD_SIZES_USD) -> str:
    e = html.escape
    demo_banner = (
        '<div class="demo">DEMO MODE — recorded fixture data, not live market data</div>'
        if m.demo else ""
    )
    cards = [
        ("Price", _price(m.price)),
        ("Market cap", fmt_usd(m.market_cap)),
        ("FDV", fmt_usd(m.fdv)),
        ("24h volume", fmt_usd(m.volume_24h)),
        ("Liquidity reserve", fmt_usd(m.liquidity_reserve)),
        ("24h / 7d / 30d", f"{fmt_pct(m.change_24h)} / {fmt_pct(m.change_7d)} / {fmt_pct(m.change_30d)}"),
        ("From ATH", fmt_pct(m.ath_change_pct)),
        ("Holders", f"{m.holders:,}" if m.holders else "n/a"),
        ("Top-10 holders", f"{m.top10_holder_pct:.1f}%" if m.top10_holder_pct is not None else "n/a"),
        ("GT score", f"{m.gt_score:.0f}/100" if m.gt_score is not None else "n/a"),
    ]
    card_html = "".join(
        f'<div class="card"><div class="k">{e(k)}</div><div class="v">{e(v)}</div></div>'
        for k, v in cards
    )
    if m.fair_value_mid:
        fv_html = f"""
        <div class="fv">
          <div><span class="k">Fair-value range</span>
            <span class="big">{fmt_usd(m.fair_value_low)} – {fmt_usd(m.fair_value_high)}</span></div>
          <div><span class="k">Midpoint</span><span class="big">{fmt_usd(m.fair_value_mid)}</span></div>
          <div><span class="k">Implied price</span>
            <span class="big">{_price(m.implied_price_low)} – {_price(m.implied_price_high)}</span></div>
          <div><span class="k">Vs current mcap</span><span class="big">{fmt_pct(m.upside_mid_pct, 0)}</span></div>
        </div>
        <p class="method">Method: category peers' market-cap/24h-volume multiples,
        winsorised at p10/p90, geometric mean shrunk toward the median by peer count,
        size-adjusted via a log-log regression on peer market cap, then adjusted
        for onchain liquidity depth.</p>"""
    else:
        fv_html = "<p>Insufficient peer/volume data to derive a range.</p>"

    peer_rows = ""
    for r in m.peer_rows:
        peer_rows += (
            "<tr>"
            f"<td>{e(str(r['name']))} ({e(r['symbol'])})</td>"
            f"<td class='n'>{fmt_usd(r['market_cap'])}</td>"
            f"<td class='n'>{fmt_usd(r['volume_24h'])}</td>"
            f"<td class='n'>{f'{r['mcap_to_volume']:.1f}x' if r['mcap_to_volume'] else 'n/a'}</td>"
            f"<td class='n'>{f'{r['fdv_to_mcap']:.2f}x' if r['fdv_to_mcap'] else 'n/a'}</td>"
            f"<td class='n'>{fmt_pct(r['change_7d'])}</td>"
            "</tr>"
        )
    sevs = m.risk_severities or ["moderate"] * len(m.risk_flags)
    flags = "".join(
        f'<li>{_SEV_ICON.get(sev, "⚠️")} <strong>{e(sev)}</strong> — {e(f)}</li>'
        for f, sev in zip(m.risk_flags, sevs))
    wallet_html = ""
    if m.wallet_intel:
        items = "".join(f"<li>{e(line[2:])}</li>"
                        for line in _wallet_md(m) if line.startswith("- "))
        wallet_html = f"<h2>Wallet intel (Analyst endpoints)</h2><ul>{items}</ul>"
    triggers = "".join(f"<li>{e(t)}</li>" for t in m.grade_triggers)
    reasons = "".join(f"<li>{e(r)}</li>" for r in m.confidence_reasons)
    sources = "".join(f"<li><code>GET {e(s)}</code></li>" for s in m.sources)

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(m.name)} ({e(m.symbol)}) — Due-Diligence Memo</title>
<style>
  body{{margin:0;background:#0b1020;color:#e5e9f0;font:16px/1.55 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}}
  .wrap{{max-width:880px;margin:0 auto;padding:32px 20px 48px}}
  h1{{font-size:28px;margin:0 0 4px}} h2{{font-size:19px;margin:30px 0 10px;color:#9fd8ff}}
  .sub{{color:#8b94a7;font-size:14px}} .demo{{background:#7c2d12;color:#fed7aa;
    padding:8px 12px;border-radius:8px;margin:14px 0;font-weight:600}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:16px}}
  .card{{background:#131a30;border:1px solid #22304f;border-radius:10px;padding:12px}}
  .k{{color:#8b94a7;font-size:12px;text-transform:uppercase;letter-spacing:.06em}}
  .v{{font-size:19px;font-weight:650;margin-top:2px}}
  .fv{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;
    background:#10251c;border:1px solid #1e4d38;border-radius:10px;padding:14px}}
  .fv .big{{display:block;font-size:20px;font-weight:700;color:#6ee7b7}}
  .method{{color:#8b94a7;font-size:13px}}
  table{{width:100%;border-collapse:collapse;font-size:14px}}
  th,td{{padding:7px 8px;border-bottom:1px solid #22304f;text-align:left}}
  td.n,th.n{{text-align:right}} th{{color:#8b94a7}}
  .grade{{display:inline-block;background:#1e3a5f;color:#9fd8ff;border-radius:8px;
    padding:2px 12px;font-weight:800;font-size:20px}}
  footer{{margin-top:36px;color:#8b94a7;font-size:13px;border-top:1px solid #22304f;padding-top:14px}}
  code{{color:#9fd8ff}}
  @media print{{
    body{{background:#fff;color:#111}}
    .card,.fv{{background:#f4f6fa;border-color:#ccd}}
    h2{{color:#14507a}} .sub,.k,.method,footer,th{{color:#555}}
    .fv .big{{color:#0a6b3c}} .grade{{background:#dbeafe;color:#14507a}}
    th,td{{border-bottom-color:#ccd}} code{{color:#14507a}}
  }}
</style></head><body><div class="wrap">
{demo_banner}
<h1>{e(m.name)} ({e(m.symbol)}) — Token Due-Diligence Memo</h1>
<div class="sub">Generated {_generated()} · Solana mint <code>{e(m.mint or 'unknown')}</code>
· Categories: {e(', '.join(m.categories) or 'n/a')}</div>

<h2>Snapshot</h2>
<div class="grid">{card_html}</div>
<h2>Price — last 30 days</h2>
{_sparkline(m.price_series)}
<h2>Fair-value range (peer volume multiple)</h2>
{fv_html}
<h2>Confidence grade <span class="grade">{e(m.confidence_grade)}</span></h2>
<ul>{reasons}</ul>
<h2>Risk flags</h2>
<ul>{flags}</ul>
<h2>Thesis</h2>
<p>{e(m.thesis)}</p>
<h2>Bull / bear</h2>
<ul><li>{e(m.bull_case)}</li><li>{e(m.bear_case)}</li></ul>
{wallet_html}
<h2>What would change this grade</h2>
<ul>{triggers}</ul>
<h2>Position sizing</h2>
<p>{e(m.position_note)}</p>
{exit_html(m, exit_sizes)}
<h2>Category peers</h2>
<table><tr><th>Token</th><th class="n">Market cap</th><th class="n">24h volume</th>
<th class="n">MCap/Vol</th><th class="n">FDV/MCap</th><th class="n">7d</th></tr>
{peer_rows}</table>
<h2>Sources</h2>
<ul>{sources}</ul>
<footer>{ATTRIBUTION} Not financial advice.</footer>
</div></body></html>
"""


def _source_templates(sources: list[str]) -> list[str]:
    """Collapse per-token endpoint paths into templates for list reports."""
    out: list[str] = []
    for src in sources:
        t = re.sub(r"/onchain/networks/solana/tokens/[^/]+",
                   "/onchain/networks/solana/tokens/{mint}", src)
        t = re.sub(r"^/coins/solana/contract/[^/]+$",
                   "/coins/solana/contract/{mint}", t)
        t = re.sub(r"^/coins/[^/]+(/market_chart)?$",
                   lambda m: "/coins/{id}" + (m.group(1) or ""), t)
        if t not in out:
            out.append(t)
    return out


# ------------------------------------------------------------- shortlist
def _shortlist_intro(title: str, demo: bool, notes: list[str] | None) -> list[str]:
    lines = [f"# {title}", ""]
    if demo:
        lines += ["> **DEMO MODE** — recorded fixture data, not live market data.", ""]
    lines += [
        f"*Generated {_generated()} · Ranking formula: {FORMULA}.*",
        "",
    ]
    for note in notes or []:
        lines += [note, ""]
    return lines


def render_shortlist_markdown(ranked: list[Ranked], title: str,
                              demo: bool = False,
                              notes: list[str] | None = None,
                              sources: list[str] | None = None) -> str:
    lines = _shortlist_intro(title, demo, notes)
    lines += [
        "| # | Token | Score | Upside to FV | Grade | MCap | Reserve | Flags (sev/mod) | Verdict |",
        "|---:|---|---:|---:|:---:|---:|---:|:---:|---|",
    ]
    for i, r in enumerate(ranked, 1):
        m = r.memo
        lines.append(
            f"| {i} | {m.name} ({m.symbol}) | {r.score:.0f} | "
            f"{fmt_pct(m.upside_mid_pct, 0)} | {m.confidence_grade} | "
            f"{fmt_usd(m.market_cap)} | {fmt_usd(m.liquidity_reserve)} | "
            f"{r.severe_flags}/{r.moderate_flags} | {r.verdict} |")
    lines += ["", "## Why this order", ""]
    for i, r in enumerate(ranked, 1):
        m = r.memo
        top_flag = m.risk_flags[0] if m.risk_flags else "no flags"
        lines.append(
            f"{i}. **{m.name} ({m.symbol})** — score {r.score:.0f} "
            f"(upside component {r.upside_component:+.0f}, flag penalty "
            f"-{r.penalty:.0f}). Fair value {fmt_usd(m.fair_value_low)}–"
            f"{fmt_usd(m.fair_value_high)} vs mcap {fmt_usd(m.market_cap)}; "
            f"grade {m.confidence_grade}. First flag: {top_flag}")
    if sources:
        lines += ["", "## Sources (endpoint templates; called per token)", "",
                  *[f"- `GET {s}`" for s in _source_templates(sources)]]
    lines += ["", f"---\n*{ATTRIBUTION} Not financial advice.*", ""]
    return "\n".join(lines)


def render_shortlist_html(ranked: list[Ranked], title: str,
                          demo: bool = False,
                          notes: list[str] | None = None,
                          sources: list[str] | None = None) -> str:
    e = html.escape
    demo_banner = ('<div class="demo">DEMO MODE — recorded fixture data, '
                   'not live market data</div>') if demo else ""
    notes_html = "".join(f"<p>{e(n)}</p>" for n in notes or [])
    rows = ""
    for i, r in enumerate(ranked, 1):
        m = r.memo
        rows += (
            "<tr>"
            f"<td class='n'>{i}</td>"
            f"<td><strong>{e(m.name)}</strong> ({e(m.symbol)})</td>"
            f"<td class='n'><strong>{r.score:.0f}</strong></td>"
            f"<td class='n'>{fmt_pct(m.upside_mid_pct, 0)}</td>"
            f"<td class='n'>{e(m.confidence_grade)}</td>"
            f"<td class='n'>{fmt_usd(m.market_cap)}</td>"
            f"<td class='n'>{fmt_usd(m.liquidity_reserve)}</td>"
            f"<td class='n'>{r.severe_flags}/{r.moderate_flags}</td>"
            f"<td>{e(r.verdict)}</td></tr>")
    why = "".join(
        f"<li><strong>{e(r.memo.name)} ({e(r.memo.symbol)})</strong> — score "
        f"{r.score:.0f} (upside {r.upside_component:+.0f}, penalty "
        f"-{r.penalty:.0f}). FV {fmt_usd(r.memo.fair_value_low)}–"
        f"{fmt_usd(r.memo.fair_value_high)} vs mcap "
        f"{fmt_usd(r.memo.market_cap)}; grade {e(r.memo.confidence_grade)}. "
        f"First flag: {e(r.memo.risk_flags[0] if r.memo.risk_flags else 'none')}</li>"
        for r in ranked)
    src = "".join(f"<li><code>GET {e(s)}</code></li>"
                  for s in _source_templates(sources or []))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<style>
  body{{margin:0;background:#0b1020;color:#e5e9f0;font:16px/1.55 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}}
  .wrap{{max-width:1020px;margin:0 auto;padding:32px 20px 48px}}
  h1{{font-size:28px;margin:0 0 4px}} h2{{font-size:19px;margin:30px 0 10px;color:#9fd8ff}}
  .sub{{color:#8b94a7;font-size:14px}} .demo{{background:#7c2d12;color:#fed7aa;
    padding:8px 12px;border-radius:8px;margin:14px 0;font-weight:600}}
  table{{width:100%;border-collapse:collapse;font-size:14px}}
  th,td{{padding:7px 8px;border-bottom:1px solid #22304f;text-align:left;vertical-align:top}}
  td.n,th.n{{text-align:right}} th{{color:#8b94a7}}
  footer{{margin-top:36px;color:#8b94a7;font-size:13px;border-top:1px solid #22304f;padding-top:14px}}
  code{{color:#9fd8ff}}
  @media print{{
    body{{background:#fff;color:#111}} h2{{color:#14507a}}
    .sub,footer,th{{color:#555}} th,td{{border-bottom-color:#ccd}}
    code{{color:#14507a}}
  }}
</style></head><body><div class="wrap">
{demo_banner}
<h1>{e(title)}</h1>
<div class="sub">Generated {_generated()} · Ranking formula: {e(FORMULA)}.</div>
{notes_html}
<table><tr><th class="n">#</th><th>Token</th><th class="n">Score</th>
<th class="n">Upside to FV</th><th class="n">Grade</th><th class="n">MCap</th>
<th class="n">Reserve</th><th class="n">Flags sev/mod</th><th>Verdict</th></tr>
{rows}</table>
<h2>Why this order</h2>
<ol>{why}</ol>
<h2>Sources</h2>
<ul>{src}</ul>
<footer>{ATTRIBUTION} Not financial advice.</footer>
</div></body></html>
"""


# --------------------------------------------------------------- compare
def _compare_rows(a: Memo, b: Memo) -> list[tuple[str, str, str]]:
    def liq(m: Memo) -> str:
        if m.liquidity_reserve and m.market_cap:
            return (f"{fmt_usd(m.liquidity_reserve)} "
                    f"({m.liquidity_reserve / m.market_cap * 100:.1f}% of mcap)")
        return fmt_usd(m.liquidity_reserve)

    def top1(m: Memo) -> str:
        v = m.wallet_intel.get("top1_holder_pct")
        return f"{v:.1f}%" if v is not None else "n/a"

    def prof(m: Memo) -> str:
        v = m.wallet_intel.get("profitable_trader_share")
        return f"{v * 100:.0f}%" if v is not None else "n/a"

    return [
        ("Price", _price(a.price), _price(b.price)),
        ("Market cap", fmt_usd(a.market_cap), fmt_usd(b.market_cap)),
        ("FDV / mcap", f"{a.fdv / a.market_cap:.2f}x" if a.fdv and a.market_cap else "n/a",
         f"{b.fdv / b.market_cap:.2f}x" if b.fdv and b.market_cap else "n/a"),
        ("24h volume", fmt_usd(a.volume_24h), fmt_usd(b.volume_24h)),
        ("Liquidity reserve", liq(a), liq(b)),
        ("Fair-value range",
         f"{fmt_usd(a.fair_value_low)} – {fmt_usd(a.fair_value_high)}",
         f"{fmt_usd(b.fair_value_low)} – {fmt_usd(b.fair_value_high)}"),
        ("Upside to FV midpoint", fmt_pct(a.upside_mid_pct, 0), fmt_pct(b.upside_mid_pct, 0)),
        ("Confidence grade", a.confidence_grade, b.confidence_grade),
        ("Holders", f"{a.holders:,}" if a.holders else "n/a",
         f"{b.holders:,}" if b.holders else "n/a"),
        ("Top-10 holder share",
         f"{a.top10_holder_pct:.1f}%" if a.top10_holder_pct is not None else "n/a",
         f"{b.top10_holder_pct:.1f}%" if b.top10_holder_pct is not None else "n/a"),
        ("Largest wallet", top1(a), top1(b)),
        ("Profitable top traders", prof(a), prof(b)),
        ("GT score", f"{a.gt_score:.0f}/100" if a.gt_score is not None else "n/a",
         f"{b.gt_score:.0f}/100" if b.gt_score is not None else "n/a"),
        ("Severe / moderate flags",
         f"{sum(1 for s in a.risk_severities if s == 'severe')}/"
         f"{sum(1 for s in a.risk_severities if s == 'moderate')}",
         f"{sum(1 for s in b.risk_severities if s == 'severe')}/"
         f"{sum(1 for s in b.risk_severities if s == 'moderate')}"),
    ]


def _compare_verdict(a: Memo, b: Memo) -> str:
    from shortlist import score_memo
    ra, rb = score_memo(a), score_memo(b)
    winner, loser = (ra, rb) if ra.score >= rb.score else (rb, ra)
    return (
        f"Verdict: {winner.memo.name} ({winner.memo.symbol}) screens better — "
        f"score {winner.score:.0f} vs {loser.score:.0f} under the shortlist "
        f"formula ({FORMULA}). The gap is driven by "
        + ("valuation support" if abs(winner.upside_component - loser.upside_component)
           >= abs(winner.penalty - loser.penalty) else "risk flags")
        + "; read both flag lists before acting on either.")


def render_compare_markdown(a: Memo, b: Memo) -> str:
    demo = "\n> **DEMO MODE** — recorded fixture data, not live market data.\n" if a.demo or b.demo else ""
    lines = [
        f"# {a.name} ({a.symbol}) vs {b.name} ({b.symbol}) — Head-to-Head Diligence",
        demo,
        f"*Generated {_generated()}*",
        "",
        f"| Metric | {a.name} ({a.symbol}) | {b.name} ({b.symbol}) |",
        "|---|---|---|",
        *[f"| {k} | {va} | {vb} |" for k, va, vb in _compare_rows(a, b)],
        "",
        f"## {_compare_verdict(a, b)}",
        "",
        f"### {a.name} — bull / bear",
        f"- {a.bull_case}",
        f"- {a.bear_case}",
        "",
        f"### {b.name} — bull / bear",
        f"- {b.bull_case}",
        f"- {b.bear_case}",
        "",
        "## Sources",
        "",
        *[f"- `GET {s}`" for s in dict.fromkeys(a.sources + b.sources)],
        "",
        f"---\n*{ATTRIBUTION} Not financial advice.*",
        "",
    ]
    return "\n".join(lines)


def render_compare_html(a: Memo, b: Memo) -> str:
    e = html.escape
    demo_banner = ('<div class="demo">DEMO MODE — recorded fixture data, '
                   'not live market data</div>') if a.demo or b.demo else ""
    rows = "".join(
        f"<tr><td>{e(k)}</td><td class='n'>{e(va)}</td><td class='n'>{e(vb)}</td></tr>"
        for k, va, vb in _compare_rows(a, b))
    src = "".join(f"<li><code>GET {e(s)}</code></li>"
                  for s in dict.fromkeys(a.sources + b.sources))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(a.name)} vs {e(b.name)} — Head-to-Head Diligence</title>
<style>
  body{{margin:0;background:#0b1020;color:#e5e9f0;font:16px/1.55 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif}}
  .wrap{{max-width:920px;margin:0 auto;padding:32px 20px 48px}}
  h1{{font-size:27px;margin:0 0 4px}} h2{{font-size:19px;margin:30px 0 10px;color:#9fd8ff}}
  .sub{{color:#8b94a7;font-size:14px}} .demo{{background:#7c2d12;color:#fed7aa;
    padding:8px 12px;border-radius:8px;margin:14px 0;font-weight:600}}
  table{{width:100%;border-collapse:collapse;font-size:15px}}
  th,td{{padding:8px;border-bottom:1px solid #22304f;text-align:left}}
  td.n,th.n{{text-align:right}} th{{color:#8b94a7}}
  .verdict{{background:#10251c;border:1px solid #1e4d38;border-radius:10px;padding:14px}}
  footer{{margin-top:36px;color:#8b94a7;font-size:13px;border-top:1px solid #22304f;padding-top:14px}}
  code{{color:#9fd8ff}}
  @media print{{
    body{{background:#fff;color:#111}} h2{{color:#14507a}}
    .sub,footer,th{{color:#555}} th,td{{border-bottom-color:#ccd}}
    .verdict{{background:#eef7f1;border-color:#9fc}} code{{color:#14507a}}
  }}
</style></head><body><div class="wrap">
{demo_banner}
<h1>{e(a.name)} ({e(a.symbol)}) vs {e(b.name)} ({e(b.symbol)})</h1>
<div class="sub">Head-to-head diligence · Generated {_generated()}</div>
<table><tr><th>Metric</th><th class="n">{e(a.name)} ({e(a.symbol)})</th>
<th class="n">{e(b.name)} ({e(b.symbol)})</th></tr>
{rows}</table>
<h2>Verdict</h2>
<div class="verdict">{e(_compare_verdict(a, b))}</div>
<h2>{e(a.name)} — bull / bear</h2>
<ul><li>{e(a.bull_case)}</li><li>{e(a.bear_case)}</li></ul>
<h2>{e(b.name)} — bull / bear</h2>
<ul><li>{e(b.bull_case)}</li><li>{e(b.bear_case)}</li></ul>
<h2>Sources</h2>
<ul>{src}</ul>
<footer>{ATTRIBUTION} Not financial advice.</footer>
</div></body></html>
"""
