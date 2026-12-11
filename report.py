"""Render a diligence Memo as Markdown and as a standalone HTML report.

Both formats carry CoinGecko attribution wherever data is shown, per the
CoinGecko API terms. The HTML is a single self-contained file (inline CSS
and an inline SVG price sparkline) so it can be screenshotted or shared
as-is for the demo.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone

from diligence import Memo, fmt_pct, fmt_usd

ATTRIBUTION = "Data: CoinGecko API (market + onchain). Analysis: Long Tail Diligence Agent."


def _price(v: float | None) -> str:
    if v is None:
        return "n/a"
    return f"${v:,.6f}" if v < 0.01 else f"${v:,.4f}" if v < 1 else f"${v:,.2f}"


def _generated() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def render_markdown(m: Memo) -> str:
    demo = "\n> **DEMO MODE** — recorded fixture data, not live market data.\n" if m.demo else ""
    lines = [
        f"# {m.name} ({m.symbol}) — Token Due-Diligence Memo",
        demo,
        f"*Generated {_generated()} · Solana mint: `{m.mint or 'unknown'}` · "
        f"Categories: {', '.join(m.categories) or 'n/a'}*",
        "",
        "## Snapshot",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Price | {_price(m.price)} |",
        f"| Market cap | {fmt_usd(m.market_cap)} |",
        f"| Fully diluted valuation | {fmt_usd(m.fdv)} |",
        f"| 24h volume | {fmt_usd(m.volume_24h)} |",
        f"| Onchain liquidity reserve | {fmt_usd(m.liquidity_reserve)} |",
        f"| Change 24h / 7d / 30d | {fmt_pct(m.change_24h)} / {fmt_pct(m.change_7d)} / {fmt_pct(m.change_30d)} |",
        f"| From all-time high | {fmt_pct(m.ath_change_pct)} |",
        f"| Holders | {f'{m.holders:,}' if m.holders else 'n/a'} |",
        f"| Top-10 holder share | {f'{m.top10_holder_pct:.1f}%' if m.top10_holder_pct is not None else 'n/a'} |",
        f"| GT score | {f'{m.gt_score:.0f}/100' if m.gt_score is not None else 'n/a'} |",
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
        *[f"- ⚠️ {f}" for f in m.risk_flags],
        "",
        "## Thesis",
        "",
        m.thesis,
        "",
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


def render_html(m: Memo) -> str:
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
    flags = "".join(f"<li>⚠️ {e(f)}</li>" for f in m.risk_flags)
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
<h2>Category peers</h2>
<table><tr><th>Token</th><th class="n">Market cap</th><th class="n">24h volume</th>
<th class="n">MCap/Vol</th><th class="n">FDV/MCap</th><th class="n">7d</th></tr>
{peer_rows}</table>
<h2>Sources</h2>
<ul>{sources}</ul>
<footer>{ATTRIBUTION} Not financial advice.</footer>
</div></body></html>
"""
