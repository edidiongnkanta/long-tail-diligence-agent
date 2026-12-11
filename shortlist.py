"""Watchlist ranking: turn a pile of memos into a decision.

Score = confidence-weighted upside to fair value, penalised by risk-flag
severity. The formula is deliberately simple and printed in every
shortlist memo, so a human can disagree with the weights intelligently:

    score = capped_upside_pct * confidence_weight * liquidity_weight
            - 18 * severe_flags - 7 * moderate_flags

Upside is capped to [-80, +150] so one micro-cap with a fantasy multiple
cannot outrank a clean, liquid, merely-cheap token, and it is scaled by
liquidity weight min(1, reserve / $250K): upside you cannot exit into is
not upside. Unmeasured reserve counts as 0.5. Confidence weights:
A=1.0, B=0.8, C=0.55, D=0.35. Tokens with no fair-value estimate score
on penalties only and sink to the bottom, labelled as such.
"""

from __future__ import annotations

from dataclasses import dataclass

from diligence import Memo

CONFIDENCE_WEIGHT = {"A": 1.0, "B": 0.8, "C": 0.55, "D": 0.35}
SEVERE_PENALTY = 18.0
MODERATE_PENALTY = 7.0
UPSIDE_CAP = (-80.0, 150.0)

FORMULA = (
    "score = capped upside to fair value (%) x confidence weight "
    "(A 1.0 / B 0.8 / C 0.55 / D 0.35) x liquidity weight "
    "min(1, reserve/$250K) - 18 per severe flag - 7 per moderate flag; "
    "upside capped to [-80%, +150%]"
)
LIQUIDITY_FULL_WEIGHT_USD = 250_000


@dataclass
class Ranked:
    memo: Memo
    score: float
    upside_component: float
    penalty: float
    severe_flags: int
    moderate_flags: int
    verdict: str


def _verdict(m: Memo, score: float, severe: int) -> str:
    if m.fair_value_mid is None:
        return "No fair-value estimate — insufficient data to rank on value."
    if severe >= 2:
        return "Avoid until structural flags clear, whatever the multiple says."
    if score >= 60 and severe == 0:
        return "Priority research candidate: screens cheap vs peers (a screen, not a forecast — see backtest), data-complete, clean flags."
    if score >= 15:
        return "Worth a deeper look; valuation support with manageable flags."
    if score >= -20:
        return "Fairly priced or flag-heavy — no edge at current levels."
    return "Screens expensive and/or risky versus peers."


def score_memo(m: Memo) -> Ranked:
    severe = sum(1 for s in m.risk_severities if s == "severe")
    moderate = sum(1 for s in m.risk_severities if s == "moderate")
    penalty = SEVERE_PENALTY * severe + MODERATE_PENALTY * moderate
    if m.upside_mid_pct is None:
        upside_component = 0.0
    else:
        capped = min(max(m.upside_mid_pct, UPSIDE_CAP[0]), UPSIDE_CAP[1])
        liq_w = (min(1.0, m.liquidity_reserve / LIQUIDITY_FULL_WEIGHT_USD)
                 if m.liquidity_reserve else 0.5)
        upside_component = (capped * CONFIDENCE_WEIGHT.get(m.confidence_grade, 0.35)
                            * liq_w)
    score = upside_component - penalty
    return Ranked(memo=m, score=score, upside_component=upside_component,
                  penalty=penalty, severe_flags=severe,
                  moderate_flags=moderate,
                  verdict=_verdict(m, score, severe))


def rank_memos(memos: list[Memo]) -> list[Ranked]:
    """Rank best-first. Ties break toward deeper liquidity (exit first)."""
    ranked = [score_memo(m) for m in memos]
    ranked.sort(key=lambda r: (r.score, r.memo.liquidity_reserve or 0),
                reverse=True)
    return ranked
