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
    extra: dict = field(default_factory=dict)


def analyse(detail: dict, chart: dict, onchain: dict | None,
            info: dict | None, peers: list[dict], sources: list[str],
            demo: bool = False) -> Memo:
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
    peer_rows, vol_multiples, fdv_multiples = [], [], []
    for p in peers:
        pm, pv, pf = _f(p.get("market_cap")), _f(p.get("total_volume")), _f(
            p.get("fully_diluted_valuation"))
        if not pm or pm <= 0:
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
    if vol_stats and volume:
        mid_multiple = size_adj_multiple or vol_stats["shrunk_estimate"]
        spread = math.sqrt(vol_stats["p75"] / vol_stats["p25"]) if vol_stats["p25"] else 1.5
        fv_mid = volume * mid_multiple * liq_adj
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
    if reserve is not None and reserve < 50_000:
        flags.append(f"Thin onchain liquidity: {fmt_usd(reserve)} reserve — "
                     "modest sells can move price violently.")
    elif liq_ratio is not None and liq_ratio < 0.03:
        flags.append(f"Liquidity is only {liq_ratio * 100:.1f}% of market cap — "
                     "exit depth is limited relative to valuation.")
    if mcap and volume and volume / mcap < 0.02:
        flags.append("24h volume under 2% of market cap — weak price discovery.")
    if fdv and mcap and fdv / mcap > 2.0:
        flags.append(f"FDV is {fdv / mcap:.1f}x market cap — large locked/"
                     "unissued supply overhang.")
    if top10 is not None and top10 > 40:
        flags.append(f"Top-10 holders control {top10:.1f}% of supply — "
                     "concentration / dump risk.")
    elif top10 is not None and top10 > 25:
        flags.append(f"Top-10 holders hold {top10:.1f}% — moderate concentration.")
    ath_chg = _f((md.get("ath_change_percentage") or {}).get("usd"))
    if ath_chg is not None and ath_chg < -75:
        flags.append(f"Price is {abs(ath_chg):.0f}% below its all-time high — "
                     "check whether the drawdown is capitulation or abandonment.")
    if gt_score is not None and gt_score < 40:
        flags.append(f"GT score {gt_score:.0f}/100 — weak onchain trust signals.")
    if info_attrs.get("mint_authority"):
        flags.append("Mint authority is still active — supply can be inflated.")
    if info_attrs.get("freeze_authority"):
        flags.append("Freeze authority is still active — wallets can be frozen.")
    if info_attrs.get("is_honeypot"):
        flags.append("Flagged as a possible honeypot — sells may be blocked.")
    links = detail.get("links") or {}
    if not any(links.get("homepage") or []):
        flags.append("No official website listed on CoinGecko.")
    if not flags:
        flags.append("No structural red flags detected in the available data — "
                     "this is not the same as 'safe'; long-tail tokens remain "
                     "high-variance.")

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
    grade = "A" if score >= 6 else "B" if score >= 4 else "C" if score >= 2 else "D"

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
                    "liquidity_adjustment": liq_adj},
        price_series=series, sources=sources, demo=demo,
    )
