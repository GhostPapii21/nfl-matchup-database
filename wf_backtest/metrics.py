"""Evaluation metrics for every model and strategy (deliverable 5). numpy/pandas only."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from betmath import american_to_decimal, kelly_with_push

SMALL_SAMPLE = 1000
EPS = 1e-12


def log_loss(p, y) -> float:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(p) else float("nan")


def brier(p, y) -> float:
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(p) else float("nan")


def calibration_table(p, y, bins=(0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0)) -> pd.DataFrame:
    """Predicted vs actual win rate per probability bucket, with a 95% interval on the actual rate."""
    d = pd.DataFrame({"p": np.asarray(p, float), "y": np.asarray(y, float)})
    d["bucket"] = pd.cut(d.p, list(bins), include_lowest=True)
    t = d.groupby("bucket", observed=True).agg(n=("y", "size"), predicted=("p", "mean"), actual=("y", "mean")).reset_index()
    se = np.sqrt(np.clip(t.actual * (1 - t.actual), 1e-9, None) / t.n)
    t["lo"], t["hi"] = (t.actual - 1.96 * se).clip(0, 1), (t.actual + 1.96 * se).clip(0, 1)
    t["bucket"] = t.bucket.astype(str)
    return t


def profit_per_unit(result: str | None, american: float) -> float | None:
    if result is None or (isinstance(result, float) and math.isnan(result)):
        return None
    return american_to_decimal(american) - 1 if result == "win" else 0.0 if result == "push" else -1.0


def roi_ci(profits, clusters=None, n_boot: int = 4000, seed: int = 7) -> dict:
    """Flat-stake ROI with a 95% interval. With clusters (game ids) the bootstrap resamples whole games, because bets
    on the same game or player are correlated and an independent CI would be too narrow."""
    x = np.asarray(profits, float)
    n = len(x)
    if n == 0:
        return {"n": 0, "roi": float("nan"), "lo": float("nan"), "hi": float("nan"), "clusters": 0}
    rng = np.random.default_rng(seed)
    if clusters is None:
        idx = rng.integers(0, n, size=(n_boot, n))
        boots = x[idx].mean(axis=1)
        k = n
    else:
        c = pd.Series(x).groupby(np.asarray(clusters)).agg(["sum", "size"])
        s, m = c["sum"].to_numpy(), c["size"].to_numpy()
        k = len(c)
        idx = rng.integers(0, k, size=(n_boot, k))
        boots = s[idx].sum(axis=1) / m[idx].sum(axis=1)
    return {"n": n, "roi": float(x.mean()), "lo": float(np.percentile(boots, 2.5)), "hi": float(np.percentile(boots, 97.5)),
            "clusters": int(k)}


def max_drawdown(path) -> dict:
    """Largest peak-to-trough fall of a bankroll path, as a share of the peak."""
    b = np.asarray(path, float)
    if len(b) == 0:
        return {"max_drawdown": 0.0, "peak_index": None, "trough_index": None}
    peaks = np.maximum.accumulate(b)
    dd = (peaks - b) / peaks
    t = int(np.argmax(dd))
    p = int(np.argmax(b[: t + 1])) if t else 0
    return {"max_drawdown": float(dd[t]), "peak_index": p, "trough_index": t}


def kelly_path(bets: pd.DataFrame, start: float = 100.0, fraction: float = 0.25, cap: float = 0.02,
               slot_cap: float | None = None) -> pd.DataFrame:
    """Bankroll path under fractional Kelly. Bets that kick off at the same time are staked from the bankroll at the
    start of that slot (you cannot reinvest winnings from a game that has not finished). Needs columns
    kickoff_utc, p_model (win prob), p_push (optional), american, result.
    slot_cap: max total share of bankroll at risk in one kickoff slot; stakes are scaled down pro rata to fit
    (a 1 PM Sunday slot can hold 90+ correlated prop bets, which at 1% each is most of the bankroll)."""
    b = bets.dropna(subset=["result"]).sort_values(["kickoff_utc"]).copy()
    if "p_push" not in b:
        b["p_push"] = 0.0
    bank, rows = start, []
    for ko, slot in b.groupby("kickoff_utc", sort=True):
        base = bank
        fr = [min(max(kelly_with_push(r.p_model, r.p_push or 0.0, r.american) * fraction, 0.0), cap) for r in slot.itertuples()]
        tot = sum(fr)
        scale = slot_cap / tot if slot_cap is not None and tot > slot_cap else 1.0
        pnl = sum(base * f * scale * profit_per_unit(r.result, r.american) for f, r in zip(fr, slot.itertuples()))
        bank = base + pnl
        rows.append({"kickoff_utc": ko, "bets": len(slot), "exposure": tot * scale, "bankroll": bank})
    return pd.DataFrame(rows)


def sample_note(n: int) -> str:
    if n < 100:
        return f"n={n}: far too small to conclude anything."
    if n < SMALL_SAMPLE:
        return f"n={n}: under ~1,000 bets; results alone prove very little. Lean on CLV and probability scores."
    return f"n={n}: large enough for results to start meaning something (still check CLV)."
