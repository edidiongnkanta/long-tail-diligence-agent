"""Exit-reality simulator: what a position is actually worth on the way out.

Fair value is only half the question on a long-tail token. This module
answers the other half with three sourced, deliberately simple models:

  * Constant-product slippage — the subject pool's reserve is split
    roughly evenly between the quote side (SOL/USDC) and the token
    side, so one-sided depth is ~reserve/2. Selling tokens worth S at
    spot into a constant-product pool returns
        proceeds = depth * S / (depth + S),   depth = reserve / 2
    and moves the marginal price by a factor of (depth/(depth+S))**2.
    Real Solana pools are often concentrated-liquidity (Orca/Raydium
    CLMM), which is deeper near spot and thinner away from it; the
    constant-product estimate is the conservative, pool-agnostic
    approximation and is labelled as such wherever it is shown.

  * Days-to-exit — position size divided by a participation rate
    (default 10% of 24h volume per day). Above ~10% participation a
    seller *is* the tape; the number is a planning floor, not a promise.

  * Top-holder dump — the largest wallet (Analyst top_holders when
    available, else the top-10 aggregate as an upper bound) sells its
    whole stack at spot value into the same pool; report the resulting
    price impact. This is the scenario the concentration flag warns
    about, priced.

Everything is arithmetic on memo fields; no new data is fetched.
"""

from __future__ import annotations

from dataclasses import dataclass

from diligence import Memo, fmt_usd

DEFAULT_PARTICIPATION = 0.10  # share of daily volume a seller can be
STANDARD_SIZES_USD = (500.0, 2_500.0, 10_000.0)


def cp_proceeds(sell_usd: float, reserve_usd: float) -> float:
    """USD received selling `sell_usd` (spot value) into the pool."""
    depth = reserve_usd / 2.0
    if depth <= 0 or sell_usd <= 0:
        return 0.0
    return depth * sell_usd / (depth + sell_usd)


def cp_price_factor(sell_usd: float, reserve_usd: float) -> float:
    """Marginal price after the sell, as a multiple of the price before."""
    depth = reserve_usd / 2.0
    if depth <= 0 or sell_usd <= 0:
        return 1.0
    return (depth / (depth + sell_usd)) ** 2


@dataclass
class ExitEstimate:
    amount_usd: float                 # position size at spot value
    proceeds_usd: float | None        # after constant-product slippage
    slippage_pct: float | None        # 1 - proceeds/amount, in %
    price_impact_pct: float | None    # marginal price move caused, in %
    days_to_exit: float | None        # at DEFAULT_PARTICIPATION of volume
    verdict: str


@dataclass
class DumpScenario:
    seller_label: str                 # who is assumed to sell
    stack_usd: float | None           # spot value of the stack
    price_impact_pct: float | None    # marginal price move if dumped
    post_dump_price: float | None


def estimate_exit(m: Memo, amount_usd: float,
                  participation: float = DEFAULT_PARTICIPATION) -> ExitEstimate:
    reserve, volume = m.liquidity_reserve, m.volume_24h
    proceeds = slippage = impact = None
    if reserve:
        proceeds = cp_proceeds(amount_usd, reserve)
        slippage = (1 - proceeds / amount_usd) * 100 if amount_usd else None
        impact = (cp_price_factor(amount_usd, reserve) - 1) * 100
    days = (amount_usd / (participation * volume)
            if volume and participation > 0 else None)

    if reserve is None:
        verdict = ("Reserve depth unmeasured — exit cost unknown; treat "
                   "the position as illiquid until proven otherwise.")
    elif slippage is not None and slippage < 2:
        verdict = "Exits cleanly in one clip at this size."
    elif slippage is not None and slippage < 8:
        verdict = ("Workable, but tranche it: a single clip pays "
                   f"{slippage:.1f}% slippage.")
    elif slippage is not None and slippage < 25:
        verdict = ("Expensive exit: slippage eats a large share of any "
                   "gain; size down or accept a multi-day worked exit.")
    else:
        verdict = ("Trap-door liquidity at this size: the pool cannot "
                   "absorb the position anywhere near spot.")
    return ExitEstimate(amount_usd, proceeds, slippage, impact, days, verdict)


def dump_scenario(m: Memo) -> DumpScenario:
    """Largest identifiable wallet sells everything into the pool."""
    top1 = m.wallet_intel.get("top1_holder_pct")
    if top1 is not None and m.market_cap:
        label = f"Largest wallet ({top1:.1f}% of supply)"
        stack = top1 / 100.0 * m.market_cap
    elif m.top10_holder_pct is not None and m.market_cap:
        # No wallet-level data: top-10 aggregate is an upper bound, and
        # is labelled as one — ten wallets rarely dump in the same block.
        label = (f"Top-10 wallets combined ({m.top10_holder_pct:.1f}% of "
                 "supply; upper bound — wallet-level data unavailable)")
        stack = m.top10_holder_pct / 100.0 * m.market_cap
    else:
        return DumpScenario("Largest holder (unknown)", None, None, None)
    if not m.liquidity_reserve:
        return DumpScenario(label, stack, None, None)
    factor = cp_price_factor(stack, m.liquidity_reserve)
    return DumpScenario(
        label, stack, (factor - 1) * 100,
        m.price * factor if m.price else None)


def _days(v: float | None) -> str:
    if v is None:
        return "n/a"
    return "<1 day" if v < 1 else f"{v:.1f} days"


def exit_markdown(m: Memo, sizes: tuple[float, ...] = STANDARD_SIZES_USD) -> list[str]:
    """Memo section: standard-size exit table + dump scenario."""
    lines = ["## Exit reality", ""]
    if m.liquidity_reserve:
        lines += [
            f"Onchain reserve {fmt_usd(m.liquidity_reserve)} "
            f"(`GET /onchain/networks/solana/tokens/{{mint}}`); slippage "
            "modelled as a constant-product pool with one-sided depth "
            "≈ reserve/2 (conservative for concentrated-liquidity pools "
            "near spot, optimistic far from it). Days-to-exit assumes "
            f"selling at {DEFAULT_PARTICIPATION:.0%} of 24h volume per day.",
            "",
            "| Position (spot value) | Proceeds after slippage | Slippage | "
            "Your price impact | Days to exit |",
            "|---:|---:|---:|---:|---:|",
        ]
        for size in sizes:
            est = estimate_exit(m, size)
            lines.append(
                f"| {fmt_usd(size)} | {fmt_usd(est.proceeds_usd)} | "
                f"{est.slippage_pct:.1f}% | {est.price_impact_pct:.1f}% | "
                f"{_days(est.days_to_exit)} |"
                if est.slippage_pct is not None else
                f"| {fmt_usd(size)} | n/a | n/a | n/a | {_days(est.days_to_exit)} |")
        lines.append("")
        # Verdict for the largest standard size: the binding constraint.
        lines.append(f"- {estimate_exit(m, sizes[-1]).verdict}")
    else:
        lines.append(
            "- Reserve depth is unmeasured for this token, so exit cost "
            "cannot be estimated. That absence is itself the finding: do "
            "not size a position whose exit you cannot price.")
    dump = dump_scenario(m)
    if dump.stack_usd is not None:
        if dump.price_impact_pct is not None:
            lines.append(
                f"- **Dump scenario:** {dump.seller_label} — a "
                f"{fmt_usd(dump.stack_usd)} stack at spot. Sold into this "
                f"pool in one clip it would move the marginal price "
                f"{dump.price_impact_pct:.0f}%"
                + (f" (to ~${dump.post_dump_price:,.6f})"
                   if dump.post_dump_price else "")
                + ". Concentration risk, priced.")
        else:
            lines.append(
                f"- **Dump scenario:** {dump.seller_label} — a "
                f"{fmt_usd(dump.stack_usd)} stack at spot, against "
                "unmeasured reserve depth.")
    lines.append("")
    return lines


def exit_html(m: Memo, sizes: tuple[float, ...] = STANDARD_SIZES_USD) -> str:
    import html as _html
    e = _html.escape
    if not m.liquidity_reserve:
        body = ("<p>Reserve depth is unmeasured for this token, so exit "
                "cost cannot be estimated. That absence is itself the "
                "finding: do not size a position whose exit you cannot "
                "price.</p>")
    else:
        rows = ""
        for size in sizes:
            est = estimate_exit(m, size)
            rows += (
                "<tr>"
                f"<td class='n'>{fmt_usd(size)}</td>"
                f"<td class='n'>{fmt_usd(est.proceeds_usd)}</td>"
                f"<td class='n'>{est.slippage_pct:.1f}%</td>"
                f"<td class='n'>{est.price_impact_pct:.1f}%</td>"
                f"<td class='n'>{_days(est.days_to_exit)}</td></tr>"
                if est.slippage_pct is not None else
                f"<tr><td class='n'>{fmt_usd(size)}</td><td class='n'>n/a</td>"
                f"<td class='n'>n/a</td><td class='n'>n/a</td>"
                f"<td class='n'>{_days(est.days_to_exit)}</td></tr>")
        body = (
            f"<p>Onchain reserve {fmt_usd(m.liquidity_reserve)}; slippage "
            "modelled as a constant-product pool with one-sided depth "
            "≈ reserve/2. Days-to-exit assumes selling at "
            f"{DEFAULT_PARTICIPATION:.0%} of 24h volume per day.</p>"
            "<table><tr><th class='n'>Position (spot)</th>"
            "<th class='n'>Proceeds</th><th class='n'>Slippage</th>"
            "<th class='n'>Your price impact</th>"
            "<th class='n'>Days to exit</th></tr>"
            f"{rows}</table>"
            f"<p>{e(estimate_exit(m, sizes[-1]).verdict)}</p>")
    dump = dump_scenario(m)
    if dump.stack_usd is not None and dump.price_impact_pct is not None:
        body += (
            f"<p><strong>Dump scenario:</strong> {e(dump.seller_label)} — "
            f"a {fmt_usd(dump.stack_usd)} stack at spot, sold into this "
            f"pool in one clip, moves the marginal price "
            f"{dump.price_impact_pct:.0f}%. Concentration risk, priced.</p>")
    elif dump.stack_usd is not None:
        body += (
            f"<p><strong>Dump scenario:</strong> {e(dump.seller_label)} — "
            f"a {fmt_usd(dump.stack_usd)} stack at spot, against "
            "unmeasured reserve depth.</p>")
    return f"<h2>Exit reality</h2>{body}"
