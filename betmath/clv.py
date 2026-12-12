"""Closing line value against a de-vigged (sharp) close.

Two numbers per bet:
  prob_points: fair closing probability of our side minus the break-even probability of the price we took.
               Positive = we paid less than the market's final estimate.
  pct:         expected return per $1 if the fair close is the truth: p_close * decimal_bet - 1.
When the bet line differs from the closing line (spreads, totals), pass p_close for our side at OUR line
(for example from keynumbers.reprice), not the probability at the closing line.
"""
from __future__ import annotations

from .odds import american_to_decimal, devig, implied_prob


def clv(bet_american: float, p_close: float, p_close_push: float = 0.0) -> dict:
    """CLV of one bet given the fair closing probability of our side (and push probability, if any)."""
    if not 0 < p_close < 1:
        raise ValueError("p_close must be in (0, 1)")
    be = implied_prob(bet_american)
    dec = american_to_decimal(bet_american)
    p_lose = 1 - p_close - p_close_push
    # break-even for a push-able bet excludes pushes: compare to p_win / (p_win + p_lose)
    p_dec = p_close / (p_close + p_lose) if p_close_push else p_close
    return {"bet_break_even": be, "p_close": p_close, "prob_points": p_dec - be,
            "pct": p_close * (dec - 1) - p_lose, "beat_close": p_dec > be}


def clv_two_way(bet_american: float, close_ours: float, close_theirs: float, method: str = "multiplicative") -> dict:
    """CLV when the bet and the close are on the same line: de-vig the two closing prices, then score."""
    p_ours, _ = devig([close_ours, close_theirs], method)
    out = clv(bet_american, p_ours)
    out["method"] = method
    return out
