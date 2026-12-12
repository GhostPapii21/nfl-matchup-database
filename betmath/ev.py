"""Expected value and fractional Kelly staking. Never full Kelly by default."""
from __future__ import annotations

from .odds import american_to_decimal

DEFAULT_KELLY_FRACTION = 0.25
DEFAULT_MAX_STAKE = 0.02  # share of bankroll per bet


def _p(p: float, name: str = "p") -> float:
    p = float(p)
    if not 0 <= p <= 1:
        raise ValueError(f"{name} must be in [0, 1]: {p!r}")
    return p


def ev_per_dollar(p: float, american: float) -> float:
    """EV per $1 staked: p * (decimal - 1) - (1 - p)."""
    p = _p(p)
    return p * (american_to_decimal(american) - 1) - (1 - p)


def ev_with_push(p_win: float, p_push: float, american: float) -> float:
    """EV per $1 when a push refunds the stake: p_win * (decimal - 1) - p_lose."""
    pw, pp = _p(p_win, "p_win"), _p(p_push, "p_push")
    if pw + pp > 1 + 1e-12:
        raise ValueError("p_win + p_push > 1")
    return pw * (american_to_decimal(american) - 1) - (1 - pw - pp)


def kelly_fraction(p: float, american: float) -> float:
    """Full-Kelly share of bankroll: f = (b p - q) / b, b = decimal - 1. Negative means no bet."""
    p = _p(p)
    b = american_to_decimal(american) - 1
    return (b * p - (1 - p)) / b


def kelly_with_push(p_win: float, p_push: float, american: float) -> float:
    """Full Kelly when pushes refund: f = (b pw - pl) / (b (pw + pl))."""
    pw, pp = _p(p_win, "p_win"), _p(p_push, "p_push")
    pl = 1 - pw - pp
    b = american_to_decimal(american) - 1
    if pw + pl <= 0:
        return 0.0
    return (b * pw - pl) / (b * (pw + pl))


def stake(p: float, american: float, bankroll: float = 1.0, fraction: float = DEFAULT_KELLY_FRACTION,
          max_stake: float = DEFAULT_MAX_STAKE, p_push: float = 0.0) -> float:
    """Suggested stake: fraction x Kelly, capped at max_stake x bankroll, never below 0.
    p is the win probability (with p_push the push probability, if any)."""
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be in (0, 1]")
    if fraction == 1:
        raise ValueError("full Kelly is not allowed; use a fraction below 1")
    f = kelly_with_push(p, p_push, american) if p_push else kelly_fraction(p, american)
    return bankroll * min(max(f * fraction, 0.0), max_stake)
