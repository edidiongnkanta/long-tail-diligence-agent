"""Due-diligence analysis core.

Method (adapted from the Token Radar valuation model):
  * Peer multiples (market cap / 24h volume, FDV / market cap) are
    winsorised at the 10th/90th percentile so one outlier peer cannot
    drag the fair-value estimate.
  * The winsorised geometric mean is shrunk toward the category median
    with weight n/(n+k) -- small peer sets earn less trust.
  * The subject token's own liquidity depth (onchain reserve vs market
    cap) adjusts the range: thin books get a haircut, deep books a lift.
  * Every output number is derived from named inputs; the memo shows
    its working, a confidence grade, and explicit risk flags.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field


# --------------------------------------------------------------------- utils
def _f(value) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt_usd(v: float | None) -> str:
    if v is None:
        return "n/a"
    sign = "-" if v < 0 else ""
    v = abs(v)
    for suffix, scale in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if v >= scale:
            return f"{sign}${v / scale:,.2f}{suffix}"
    return f"{sign}${v:,.2f}"


def fmt_pct(v: float | None, digits: int = 1) -> str:
    return "n/a" if v is None else f"{v:+.{digits}f}%"


def _percentile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return float("nan")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def winsorised_geo_mean(values: list[float], shrink_k: float = 8.0) -> dict | None:
    """Winsorise at p10/p90, geometric-mean, shrink toward the median."""
    vals = sorted(v for v in values if v and v > 0 and math.isfinite(v))
    if len(vals) < 3:
        return None
    lo, hi = _percentile(vals, 0.10), _percentile(vals, 0.90)
    clipped = [min(max(v, lo), hi) for v in vals]
    geo = math.exp(statistics.fmean(math.log(v) for v in clipped))
    median = statistics.median(vals)
    w = len(vals) / (len(vals) + shrink_k)
    shrunk = math.exp(w * math.log(geo) + (1 - w) * math.log(median))
    return {
        "n": len(vals),
        "median": median,
        "p25": _percentile(vals, 0.25),
        "p75": _percentile(vals, 0.75),
        "winsorised_geo_mean": geo,
        "shrunk_estimate": shrunk,
        "shrink_weight": w,
    }


# --------------------------------------------------------------------- model
@dataclass
class Memo:
    name: str
    symbol: str
    coin_id: str
    mint: str | None
    categories: list[str]
    price: float | None
    market_cap: float | None
    fdv: float | None
    volume_24h: float | None
    liquidity_reserve: float | None
    change_24h: float | None
    change_7d: float | None
    change_30d: float | None
    ath_change_pct: float | None
    holders: int | None
    top10_holder_pct: float | None
    gt_score: float | None
    fair_value_low: float | None
    fair_value_mid: float | None
    fair_value_high: float | None
    implied_price_low: float | None
    implied_price_high: float | None
    upside_mid_pct: float | None
    confidence_grade: str
    confidence_reasons: list[str]
    risk_flags: list[str]
    thesis: str
    peer_rows: list[dict]
    peer_stats: dict
    price_series: list[tuple[int, float]]
    sources: list[str]
    demo: bool = False
    # severity per risk flag, parallel to risk_flags: "severe"|"moderate"|"info"
    risk_severities: list[str] = field(default_factory=list)
    bull_case: str = ""
    bear_case: str = ""
    grade_triggers: list[str] = field(default_factory=list)
    position_note: str = ""
    wallet_intel: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)


def analyse(detail: dict, chart: dict, onchain: dict | None,
            info: dict | None, peers: list[dict], sources: list[str],
            demo: bool = False, top_traders: dict | None = None,
            top_holders: dict | None = None) -> Memo:
    md = detail.get("market_data") or {}
    mint = (detail.get("platforms") or {}).get("solana")
    price = _f((md.get("current_price") or {}).get("usd"))
    mcap = _f((md.get("market_cap") or {}).get("usd"))
    fdv = _f((md.get("fully_diluted_valuation") or {}).get("usd"))
    volume = _f((md.get("total_volume") or {}).get("usd"))
    circ = _f(md.get("circulating_supply"))

    oc_attrs = ((onchain or {}).get("data") or {}).get("attributes") or {}
    reserve = _f(oc_attrs.get("total_reserve_in_usd"))
    if volume is None:
        volume = _f((oc_attrs.get("volume_usd") or {}).get("h24"))

    info_attrs = ((info or {}).get("data") or {}).get("attributes") or {}
    gt_score = _f(info_attrs.get("gt_score"))
    holders_block = info_attrs.get("holders") or {}
    holders = holders_block.get("count")
    top10 = _f((holders_block.get("distribution_percentage") or {}).get("top_10"))

    # ---------------------------------------------------------- peer model
    # Tradeable-peer filter: live category sets include zombie tokens
    # (near-zero volume -> multiples in the thousands) and hyperactive
    # wash tokens. A peer only counts if it actually trades: turnover
    # 0.3%-150% of market cap and >=$25K daily volume. Without this the
    # model calls everything cheap (verified on live data, Dec 2026).
    peer_rows, vol_multiples, fdv_multiples = [], [], []
    peers_excluded = 0
    for p in peers:
        pm, pv, pf = _f(p.get("market_cap")), _f(p.get("total_volume")), _f(
            p.get("fully_diluted_valuation"))
        if not pm or pm <= 0:
            continue
        if not pv or pv < 25_000 or not (0.003 <= pv / pm <= 1.5):
            peers_excluded += 1
            continue
        vm = pm / pv if pv and pv > 0 else None
        fm = pf / pm if pf and pf > 0 else None
        if vm:
            vol_multiples.append(vm)
        if fm:
            fdv_multiples.append(fm)
        peer_rows.append({
            "name": p.get("name"), "symbol": (p.get("symbol") or "").upper(),
            "market_cap": pm, "volume_24h": pv,
            "mcap_to_volume": vm, "fdv_to_mcap": fm,
            "change_7d": _f(p.get("price_change_percentage_7d_in_currency")),
        })
    peer_rows.sort(key=lambda r: r["market_cap"] or 0, reverse=True)

    vol_stats = winsorised_geo_mean(vol_multiples)
    fdv_stats = winsorised_geo_mean(fdv_multiples)

    # Size adjustment: mcap/volume multiples rise with market cap (small
    # tokens turn over faster). A log-log regression of peer multiple on
    # peer market cap predicts the multiple *at the subject's size*, which
    # is blended 50/50 (in log space) with the shrunk category estimate.
    size_adj_multiple = None
    size_points = [
        (math.log(r["market_cap"]), math.log(r["mcap_to_volume"]))
        for r in peer_rows if r["mcap_to_volume"] and r["market_cap"]
    ]
    if vol_stats and mcap and len(size_points) >= 6:
        xs = [p[0] for p in size_points]
        ys = [p[1] for p in size_points]
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        denom = sum((x - mx) ** 2 for x in xs)
        if denom > 0:
            slope = sum((x - mx) * (y - my) for x, y in size_points) / denom
            slope = min(max(slope, -0.5), 1.0)  # clamp wild fits
            predicted = math.exp(my + slope * (math.log(mcap) - mx))
            size_adj_multiple = math.exp(
                0.5 * math.log(predicted) + 0.5 * math.log(vol_stats["shrunk_estimate"])
            )
            vol_stats = {**vol_stats, "size_adjusted_multiple": size_adj_multiple,
                         "size_slope": slope}

    # Fair-value range from the volume multiple, liquidity-adjusted.
    fv_low = fv_mid = fv_high = None
    liq_ratio = (reserve / mcap) if (reserve and mcap) else None
    liq_adj = 1.0
    if liq_ratio is not None:
        # 2% reserve/mcap -> 0.85x haircut; 9% (deep) -> ~1.0x; cap the lift.
        liq_adj = min(1.05, max(0.80, 0.85 + (liq_ratio - 0.02) * 2.2))
    # Subject volume: a single 24h print is spike/wash-prone on the long
    # tail, so fair value uses the median daily volume over the chart
    # window when available (peers remain 24h prints -- stated limit).
    chart_vols = [float(v) for _, v in (chart.get("total_volumes") or [])
                  if v]
    # Live market_chart at 30d is hourly with rolling-24h volume prints,
    # so the median of the last ~14 days approximates a typical day.
    # Only trust it when granularity is dense and it is within 0.25x-4x
    # of the 24h print; otherwise fall back to the print itself.
    typical_volume = volume
    if len(chart_vols) >= 200 and volume:
        med = statistics.median(chart_vols[-24 * 14:])
        if 0.25 * volume <= med <= 4.0 * volume:
            typical_volume = med
    if vol_stats and typical_volume:
        mid_multiple = size_adj_multiple or vol_stats["shrunk_estimate"]
        spread = math.sqrt(vol_stats["p75"] / vol_stats["p25"]) if vol_stats["p25"] else 1.5
        fv_mid = typical_volume * mid_multiple * liq_adj
        fv_low = fv_mid / spread
        fv_high = fv_mid * spread

    def implied_price(fv: float | None) -> float | None:
        if fv and circ and circ > 0:
            return fv / circ
        if fv and price and mcap:
            return price * fv / mcap
        return None

    upside = ((fv_mid / mcap - 1) * 100) if (fv_mid and mcap) else None

    # ------------------------------------------------------------- flags
    flags: list[str] = []
    severities: list[str] = []

    def flag(text: str, severity: str = "moderate") -> None:
        flags.append(text)
        severities.append(severity)

    if reserve is not None and reserve < 50_000:
        flag(f"Thin onchain liquidity: {fmt_usd(reserve)} reserve — "
             "modest sells can move price violently.", "severe")
    elif liq_ratio is not None and liq_ratio < 0.03:
        flag(f"Liquidity is only {liq_ratio * 100:.1f}% of market cap — "
             "exit depth is limited relative to valuation.")
    if mcap and volume and volume / mcap < 0.02:
        flag("24h volume under 2% of market cap — weak price discovery.")
    if mcap and volume and volume / mcap > 1.0:
        flag(f"24h volume is {volume / mcap:.1f}x market cap — turnover "
             "this extreme usually means wash/spike flow; fair value uses "
             "median daily volume instead of the 24h print.", "severe")
    if upside is not None and abs(upside) > 300:
        flag("Peer-multiple signal saturates here (upside beyond "
             "+/-300%): the "
             "range says 'priced nothing like peers', not a literal "
             "target. Treat direction as the signal, magnitude as noise.")
    if fdv and mcap and fdv / mcap > 2.0:
        sev = "severe" if fdv / mcap > 4.0 else "moderate"
        flag(f"FDV is {fdv / mcap:.1f}x market cap — large locked/"
             "unissued supply overhang.", sev)
    if top10 is not None and top10 > 40:
        flag(f"Top-10 holders control {top10:.1f}% of supply — "
             "concentration / dump risk.", "severe")
    elif top10 is not None and top10 > 25:
        flag(f"Top-10 holders hold {top10:.1f}% — moderate concentration.")
    ath_chg = _f((md.get("ath_change_percentage") or {}).get("usd"))
    if ath_chg is not None and ath_chg < -75:
        flag(f"Price is {abs(ath_chg):.0f}% below its all-time high — "
             "check whether the drawdown is capitulation or abandonment.")
    if gt_score is not None and gt_score < 40:
        flag(f"GT score {gt_score:.0f}/100 — weak onchain trust signals.", "severe")
    # Live shape (verified Dec 2026): these are "yes"/"no"/"unknown"
    # strings, not booleans -- truthiness would flag every token.
    def _yes(v) -> bool:
        # "yes"/"true", or an authority address string; not "no"/"unknown".
        if v is True:
            return True
        return (isinstance(v, str) and bool(v.strip())
                and v.strip().lower() not in ("no", "false", "unknown",
                                              "none", "null"))
    if _yes(info_attrs.get("mint_authority")):
        flag("Mint authority is still active — supply can be inflated.", "severe")
    if _yes(info_attrs.get("freeze_authority")):
        flag("Freeze authority is still active — wallets can be frozen.", "severe")
    if _yes(info_attrs.get("is_honeypot")):
        flag("Flagged as a possible honeypot — sells may be blocked.", "severe")
    links = detail.get("links") or {}
    if not any(links.get("homepage") or []):
        flag("No official website listed on CoinGecko.", "info")

    # ------------------------------------------- wallet intel (Analyst+)
    wallet: dict = {}
    holder_rows = ((top_holders or {}).get("data") or {}).get("attributes", {}).get("holders") or []
    if holder_rows:
        pcts = [v for v in (_f(h.get("percentage")) for h in holder_rows) if v is not None]
        if pcts:
            wallet["top1_holder_pct"] = pcts[0]
            wallet["top5_holder_pct"] = sum(pcts[:5])
            wallet["holders_observed"] = len(pcts)
            if pcts[0] > 20:
                flag(f"Single largest wallet holds {pcts[0]:.1f}% of supply — "
                     "one seller can reprice the token.", "severe")
            elif pcts[0] > 10:
                flag(f"Largest wallet holds {pcts[0]:.1f}% of supply.")
    trader_rows = ((top_traders or {}).get("data") or {}).get("attributes", {}).get("traders") or []
    if trader_rows:
        pnls = [v for v in (_f(t.get("realized_pnl_usd")) for t in trader_rows)
                if v is not None]
        if pnls:
            wallet["traders_observed"] = len(pnls)
            wallet["profitable_trader_share"] = sum(1 for v in pnls if v > 0) / len(pnls)
            wallet["top_traders_realized_pnl_usd"] = sum(pnls)
            wallet["best_trader_pnl_usd"] = max(pnls)
            if wallet["profitable_trader_share"] <= 0.2 and len(pnls) >= 5:
                flag("Almost no top trader has made money here "
                     f"({wallet['profitable_trader_share'] * 100:.0f}% profitable) — "
                     "the tape has punished size.", "info")
    if not flags:
        flag("No structural red flags detected in the available data — "
             "this is not the same as 'safe'; long-tail tokens remain "
             "high-variance.", "info")

    # -------------------------------------------------------- confidence
    score, reasons = 0, []
    if len(peer_rows) >= 10:
        score += 2; reasons.append(f"{len(peer_rows)} category peers in the comp set")
    elif len(peer_rows) >= 5:
        score += 1; reasons.append(f"only {len(peer_rows)} peers in the comp set")
    else:
        reasons.append("peer comp set too small for a robust multiple")
    if reserve is not None:
        score += 1; reasons.append("onchain liquidity reserve observed directly")
    else:
        reasons.append("no onchain reserve data — liquidity unmeasured")
    if top10 is not None:
        score += 1; reasons.append("holder distribution observed")
    if gt_score is not None:
        score += 1; reasons.append(f"GT score available ({gt_score:.0f}/100)")
    if volume and mcap and volume / mcap >= 0.05:
        score += 1; reasons.append("healthy volume/market-cap turnover")
    if wallet:
        score += 1; reasons.append("wallet-level holder/trader data observed (Analyst endpoints)")
    grade = "A" if score >= 7 else "B" if score >= 5 else "C" if score >= 3 else "D"

    # ------------------------------------------------------------- thesis
    name, sym = detail.get("name", "?"), (detail.get("symbol") or "?").upper()
    bits = []
    if fv_mid and mcap:
        direction = "above" if upside and upside > 10 else "below" if upside and upside < -10 else "in line with"
        bits.append(
            f"On a winsorised peer volume multiple, {name} ({sym}) screens at a "
            f"fair market cap near {fmt_usd(fv_mid)} (range {fmt_usd(fv_low)}–"
            f"{fmt_usd(fv_high)}), {direction} its current {fmt_usd(mcap)}"
            + (f" — an implied {upside:+.0f}% to the midpoint." if upside is not None else "."))
    if liq_ratio is not None:
        bits.append(
            f"Onchain reserve depth is {fmt_usd(reserve)} "
            f"({liq_ratio * 100:.1f}% of market cap), so position sizing must "
            f"respect exit liquidity before any valuation view.")
    if top10 is not None:
        bits.append(
            f"Holder concentration is {'elevated' if top10 > 25 else 'contained'} "
            f"with the top 10 wallets at {top10:.1f}%"
            + (f" across {holders:,} holders." if holders else "."))
    bits.append(
        f"Confidence grade {grade}: " + "; ".join(reasons) +
        ". This memo is a research starting point, not financial advice.")

    # -------------------------------------- bull / bear / grade triggers
    bull_bits, bear_bits = [], []
    if upside is not None and upside > 25:
        bull_bits.append(f"peer-multiple fair value sits {upside:+.0f}% above the "
                         "current market cap, so the market is pricing in less "
                         "volume durability than category peers command")
    if liq_ratio is not None and liq_ratio >= 0.08:
        bull_bits.append(f"reserve depth of {liq_ratio * 100:.1f}% of market cap "
                         "supports real position sizes without heroic slippage")
    if top10 is not None and top10 <= 20:
        bull_bits.append(f"holder base is dispersed (top 10 at {top10:.1f}%"
                         + (f", {holders:,} holders)" if holders else ")"))
    if wallet.get("profitable_trader_share", 0) >= 0.5:
        bull_bits.append("a majority of the top traders by realised PnL are "
                         "profitable, so skilled flow has been rewarded here")
    if gt_score is not None and gt_score >= 70:
        bull_bits.append(f"GT score {gt_score:.0f}/100 indicates comparatively "
                         "clean onchain trust signals")
    if upside is not None and upside < -25:
        bear_bits.append(f"fair value screens {upside:+.0f}% versus market cap — "
                         "the token already prices in more than peer multiples justify")
    severe = [f for f, sev in zip(flags, severities) if sev == "severe"]
    if severe:
        bear_bits.append("structural flags dominate the story: " +
                         "; ".join(f.rstrip(".") for f in severe[:2]).lower())
    if fdv and mcap and fdv / mcap > 2.0:
        bear_bits.append(f"FDV at {fdv / mcap:.1f}x market cap means future unlocks/"
                         "emissions can dilute today's buyers even if price holds")
    if ath_chg is not None and ath_chg < -60:
        bear_bits.append(f"the {abs(ath_chg):.0f}% drawdown from ATH may reflect "
                         "abandonment rather than capitulation")
    bull_case = ("Bull case: " + "; ".join(bull_bits) + ".") if bull_bits else \
        "Bull case: no strong quantitative support in the available data — " \
        "any long thesis here is narrative, not numbers."
    bear_case = ("Bear case: " + "; ".join(bear_bits) + ".") if bear_bits else \
        "Bear case: the main risk is generic long-tail variance — thin books " \
        "and reflexive flows can overwhelm a sound multiple."

    triggers: list[str] = []
    if reserve is None:
        triggers.append("Grade rises if onchain reserve data becomes available "
                        "(liquidity is currently unmeasured).")
    elif liq_ratio is not None and liq_ratio < 0.03:
        triggers.append(f"Grade rises if reserve depth reaches ~8% of market cap "
                        f"(from {liq_ratio * 100:.1f}% today); falls if reserve "
                        "drops below $50K.")
    if top10 is None:
        triggers.append("Grade rises once holder distribution is observable.")
    elif top10 > 25:
        triggers.append(f"Grade rises if top-10 share falls under 25% "
                        f"(from {top10:.1f}%); falls sharply above 40%.")
    if len(peer_rows) < 10:
        triggers.append("Grade rises with a larger peer comp set "
                        f"({len(peer_rows)} peers today).")
    if not wallet:
        triggers.append("Grade rises when Analyst wallet endpoints "
                        "(top holders / top traders) return data for this mint.")
    if gt_score is not None and gt_score < 40:
        triggers.append(f"Grade rises if GT score recovers above 40 (from {gt_score:.0f}).")
    if not triggers:
        triggers.append("Grade is data-complete; it falls only if liquidity, "
                        "holder dispersion or turnover deteriorate materially.")

    if reserve:
        clip = reserve * 0.01
        position_note = (
            f"Position sizing: onchain reserve is {fmt_usd(reserve)}. Keeping a "
            f"single clip at or below ~1% of reserve ({fmt_usd(clip)}) limits "
            "self-inflicted slippage; anything larger should be worked in "
            "tranches and sized as money that can go to zero. Exit liquidity, "
            "not the fair-value range, is the binding constraint.")
    else:
        position_note = (
            "Position sizing: reserve depth is unmeasured, so treat any "
            "position as illiquid until proven otherwise and size accordingly.")

    series = [(int(ts), float(p)) for ts, p in (chart.get("prices") or [])]

    return Memo(
        name=name, symbol=sym, coin_id=detail.get("id", "?"), mint=mint,
        categories=detail.get("categories") or [],
        price=price, market_cap=mcap, fdv=fdv, volume_24h=volume,
        liquidity_reserve=reserve,
        change_24h=_f(md.get("price_change_percentage_24h")),
        change_7d=_f(md.get("price_change_percentage_7d")),
        change_30d=_f(md.get("price_change_percentage_30d")),
        ath_change_pct=ath_chg, holders=holders, top10_holder_pct=top10,
        gt_score=gt_score, fair_value_low=fv_low, fair_value_mid=fv_mid,
        fair_value_high=fv_high, implied_price_low=implied_price(fv_low),
        implied_price_high=implied_price(fv_high), upside_mid_pct=upside,
        confidence_grade=grade, confidence_reasons=reasons,
        risk_flags=flags, thesis=" ".join(bits), peer_rows=peer_rows,
        peer_stats={"mcap_to_volume": vol_stats, "fdv_to_mcap": fdv_stats,
                    "liquidity_adjustment": liq_adj,
                    "peers_excluded_untradeable": peers_excluded,
                    "typical_daily_volume": typical_volume},
        price_series=series, sources=sources, demo=demo,
        risk_severities=severities, bull_case=bull_case, bear_case=bear_case,
        grade_triggers=triggers, position_note=position_note,
        wallet_intel=wallet,
    )
