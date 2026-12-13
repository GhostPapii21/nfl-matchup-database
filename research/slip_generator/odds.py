"""Odds math: American/decimal/implied conversion and no-vig (fair) probabilities."""
from __future__ import annotations

import math


def implied(american) -> float:
    a = float(american)
    if a == 0:
        raise ValueError("american odds cannot be 0")
    return 100.0 / (a + 100.0) if a > 0 else -a / (-a + 100.0)


def to_decimal(american) -> float:
    a = float(american)
    return 1 + a / 100.0 if a > 0 else 1 + 100.0 / -a


def american_from_p(p: float) -> int:
    if not 0 < p < 1:
        raise ValueError("p must be in (0,1)")
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)


def american_from_decimal(d: float) -> int:
    return american_from_p(1 / d)


def no_vig(prices, method: str = "multiplicative") -> dict:
    """Fair probabilities for a complete market (all sides) from American prices.
    multiplicative: q_i / sum(q)   (proportional; the default)
    power:          q_i ** k with k solved so the sum is 1 (shades longshots more)
    additive:       q_i - (sum(q) - 1) / n
    """
    q = [implied(a) for a in prices]
    s = sum(q)
    if method == "multiplicative":
        p = [x / s for x in q]
    elif method == "additive":
        p = [x - (s - 1) / len(q) for x in q]
    elif method == "power":
        lo, hi = 0.01, 20.0
        for _ in range(200):
            k = (lo + hi) / 2
            if sum(x ** k for x in q) > 1:
                lo = k
            else:
                hi = k
        p = [x ** ((lo + hi) / 2) for x in q]
        t = sum(p)
        p = [x / t for x in p]
    else:
        raise ValueError(method)
    return {"method": method, "implied": [round(x, 5) for x in q], "overround": round(s - 1, 5),
            "fair_p": [round(x, 5) for x in p],
            "fair_american": [american_from_p(x) if 0 < x < 1 else None for x in p]}


def ev(p: float, american) -> float:
    return p * to_decimal(american) - 1


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return None
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]
