"""Price conversion and de-vig.

American odds: negative = risk |odds| to win 100; positive = risk 100 to win odds. Values in (-100, 100)
are not valid American prices and raise ValueError (+100 and -100 both mean even money).
"""
from __future__ import annotations

import math
from typing import Sequence


def _check_american(odds: float) -> float:
    o = float(odds)
    if not math.isfinite(o) or -100 < o < 100:
        raise ValueError(f"not a valid American price: {odds!r}")
    return o


def american_to_decimal(odds: float) -> float:
    o = _check_american(odds)
    return 1 + (o / 100 if o > 0 else 100 / -o)


def decimal_to_american(dec: float) -> float:
    d = float(dec)
    if not math.isfinite(d) or d <= 1:
        raise ValueError(f"decimal odds must be > 1: {dec!r}")
    return (d - 1) * 100 if d >= 2 else -100 / (d - 1)


def implied_prob(odds: float) -> float:
    """Break-even probability of an American price, vig included.
    negative: |odds| / (|odds| + 100); positive: 100 / (odds + 100)."""
    o = _check_american(odds)
    return -o / (-o + 100) if o < 0 else 100 / (o + 100)


def prob_to_american(p: float) -> float:
    """Fair American price for probability p (0 < p < 1)."""
    if not 0 < p < 1:
        raise ValueError(f"probability must be in (0, 1): {p!r}")
    return decimal_to_american(1 / p)


def overround(implied: Sequence[float]) -> float:
    """Sum of implied probabilities minus 1 (the book's margin, e.g. 0.0476 for -110/-110)."""
    return sum(implied) - 1


def _validate(implied: Sequence[float]) -> list[float]:
    q = [float(x) for x in implied]
    if len(q) < 2 or any(not (0 < x < 1) for x in q):
        raise ValueError(f"need >= 2 implied probabilities in (0, 1): {implied!r}")
    return q


def devig_multiplicative(implied: Sequence[float]) -> list[float]:
    """Normalize implied probabilities to sum to 1 (the default method)."""
    q = _validate(implied)
    s = sum(q)
    return [x / s for x in q]


def devig_additive(implied: Sequence[float]) -> list[float]:
    """Subtract an equal share of the overround from each outcome (can go negative on longshots; clipped)."""
    q = _validate(implied)
    cut = (sum(q) - 1) / len(q)
    p = [max(x - cut, 1e-9) for x in q]
    s = sum(p)
    return [x / s for x in p]


def _bisect(f, lo: float, hi: float, tol: float = 1e-12, it: int = 200) -> float:
    flo = f(lo)
    for _ in range(it):
        mid = (lo + hi) / 2
        fm = f(mid)
        if abs(fm) < tol or hi - lo < tol:
            return mid
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def devig_power(implied: Sequence[float]) -> list[float]:
    """Find k with sum(q_i ** k) = 1; fair p_i = q_i ** k. Takes more margin off longshots than favorites."""
    q = _validate(implied)
    s = sum(q)
    if abs(s - 1) < 1e-12:
        return q
    # sum(q^k) is decreasing in k; k > 1 when overround > 0, k < 1 when under-round.
    lo, hi = (1.0, 50.0) if s > 1 else (1e-6, 1.0)
    k = _bisect(lambda k: sum(x ** k for x in q) - 1, lo, hi)
    p = [x ** k for x in q]
    t = sum(p)
    return [x / t for x in p]


def devig_shin(implied: Sequence[float]) -> list[float]:
    """Shin (1993) method: margin comes from a share z of insider money.
    p_i = (sqrt(z^2 + 4 (1 - z) q_i^2 / S) - z) / (2 (1 - z)), S = sum q, z solved so sum p_i = 1."""
    q = _validate(implied)
    s = sum(q)
    if s <= 1 + 1e-12:  # no margin to remove; Shin is undefined for an under-round book
        return [x / s for x in q]

    def fair(z):
        return [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]

    z = _bisect(lambda z: sum(fair(z)) - 1, 0.0, 0.999)
    p = fair(z)
    t = sum(p)
    return [x / t for x in p]


METHODS = {"multiplicative": devig_multiplicative, "additive": devig_additive,
           "power": devig_power, "shin": devig_shin}


def devig(prices: Sequence[float], method: str = "multiplicative") -> list[float]:
    """Fair probabilities from American prices of every outcome of one market (2-way or n-way)."""
    if method not in METHODS:
        raise ValueError(f"unknown de-vig method {method!r}; choose from {sorted(METHODS)}")
    return METHODS[method]([implied_prob(o) for o in prices])
