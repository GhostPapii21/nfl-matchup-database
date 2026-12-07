"""Calibrated confidence that a player clears a rung: P(actual > line + k).

    logit P = a_k + b_k * logit(FanDuel no-vig P(over main line)) + d_k * log(line) + c * gap
    gap = (engine median - line) / max(line, 10), capped at +/-1

a, b, d per market and rung come from coef.json (fitted on 2024-25 FanDuel main lines, checked on 2026; see
research/breakout_triggers_2026-12-07/sweetspot_fit.py). c = 0.468 is the engine weight already fitted and tested in the
parlay-reads work (read_model.json); it is the same for every engine, so any engine's median can be passed in.
Without a FanDuel price the main line is taken as a coin flip (p_over_main = 0.5).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ENGINE_C = 0.4677392672260271
RUNGS = {"rec_yds": (-15, -10, 0, 10, 15), "rush_yds": (-15, -10, 0, 10, 15), "combined_yds": (-15, -10, 0, 10, 15),
         "receptions": (-2, -1, 0, 1, 2)}
PROVISIONAL = {"combined_yds"}  # no FanDuel combined-yards history before 2026: borrows rec_yds coefficients
BANDS = ((0.80, "80%+"), (0.70, "70-80%"), (0.60, "60-70% SWEET SPOT"), (0.0, "below 60%"))
_COEF = None


def _coef() -> dict:
    global _COEF
    if _COEF is None:
        _COEF = json.loads((Path(__file__).parent / "coef.json").read_text())["markets"]
    return _COEF


def gap(engine_median, line):
    e = np.asarray(engine_median, float)
    ln = np.asarray(line, float)
    return np.clip((e - ln) / np.maximum(ln, 10.0), -1.0, 1.0)


def confidence(market: str, line, k, p_over_main=None, engine_median=None):
    """P(actual > line + k). Arrays or scalars. market in RUNGS. k must be one of RUNGS[market]."""
    if market not in RUNGS:
        raise ValueError(f"unknown market {market!r}")
    if k not in RUNGS[market]:
        raise ValueError(f"rung {k} not in {RUNGS[market]} for {market}")
    c = _coef()["rec_yds" if market == "combined_yds" else market][str(int(k))]
    ln = np.asarray(line, float)
    p = np.full(ln.shape, 0.5) if p_over_main is None else np.asarray(p_over_main, float)
    p = np.where(np.isnan(p), 0.5, p)
    p = np.clip(p, 0.02, 0.98)
    z = c["a"] + c["b"] * np.log(p / (1 - p)) + c["d"] * np.log(np.maximum(ln, 0.5))
    if engine_median is not None:
        g = gap(engine_median, ln)
        z = z + ENGINE_C * np.where(np.isnan(g), 0.0, g)
    out = 1 / (1 + np.exp(-z))
    return float(out) if out.ndim == 0 else out


def band(conf: float) -> str:
    for lo, name in BANDS:
        if conf >= lo:
            return name
    return BANDS[-1][1]


def break_even(american: float) -> float:
    a = float(american)
    return 100 / (a + 100) if a > 0 else -a / (-a + 100)
