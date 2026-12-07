"""Shared helpers for the rung-disagreement study (2026-12-07)."""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

LEGS = "/mnt/project-files/parlay-reads-2026-12-05/legs_scored.csv"   # wk8-12 FD alt rungs + walk-forward engine chances
FEED = "/mnt/project-files/parlay-reads-2026-12-05/sunday_w13/engine_feed"  # wk13 engine feed built 12-05 (before games)


def norm(n):
    if not isinstance(n, str):
        return None
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[.'`-]", "", n)
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()


def dec(a):
    a = np.asarray(a, float)
    return np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))


def be(a):
    return 1 / dec(a)


def logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1 - p))


def expit(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def cluster_boot(df, fn, key="game_id", n=1000, seed=7):
    """95% range of fn(df) resampling whole games (rungs of one game are not independent)."""
    rng = np.random.default_rng(seed)
    groups = [g for _, g in df.groupby(key)]
    if len(groups) < 3:
        return (np.nan, np.nan)
    vals = []
    for _ in range(n):
        idx = rng.integers(0, len(groups), len(groups))
        vals.append(fn(pd.concat([groups[i] for i in idx])))
    return tuple(np.nanpercentile(vals, [2.5, 97.5]))


def ll(p, y):
    p = np.clip(np.asarray(p, float), 0.01, 0.99)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def p_exceed(qpts: dict, ex: dict | None, x: float) -> float:
    """P(X > x) from an engine's quantiles {cdf: value} plus exceedance points {threshold: P(X >= threshold)}."""
    pts = [(v, c) for c, v in qpts.items()]
    for t, e in (ex or {}).items():
        pts.append((float(t), 1 - float(e)))
    pts = sorted(set(pts))
    xs = np.array([p[0] for p in pts])
    cs = np.maximum.accumulate(np.array([p[1] for p in pts]))
    if x < xs[0]:
        return float(1 - cs[0] * max(0.0, 1 - (xs[0] - x) / max(abs(xs[0]), 5)))
    if x >= xs[-1]:
        tail = 1 - cs[-1]
        span = max(xs[-1] - xs[0], 1)
        return float(tail * np.exp(-(x - xs[-1]) / (0.25 * span)))
    return float(1 - np.interp(x, xs, cs))
