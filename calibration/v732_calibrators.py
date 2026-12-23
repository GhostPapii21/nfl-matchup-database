"""Probability and spread calibrators for sim_v7.3.2 player and game markets. Research only.

Every family is fitted on development games only (2025, and 2026 Weeks 1-9). `fit` refuses any later row.
Sportsbook prices are never an input. A saved artifact is bound to one engine version and refuses any other,
because a calibrator describes the errors of the engine it was fitted on. Nothing here sets a readiness flag.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ENGINE = "sim_v7.3.2-joint-td-capacity"
DEV_LAST = (2026, 9)
EPS = 1e-3
LEVELS = (np.arange(100) + 0.5) / 100      # quantile levels carried for every forecast distribution
INTEGER_MARKETS = ("receptions",)
ISO_SHRINK = 500.0                         # effective rows at which isotonic gets half weight


class LeakError(RuntimeError):
    """A row from the evaluation weeks reached a fit."""


class EngineMismatch(RuntimeError):
    """The artifact was fitted on a different engine."""


def assert_dev(season, week) -> None:
    season, week = np.asarray(season, int), np.asarray(week, int)
    if len(season) == 0:
        raise ValueError("no rows to fit")
    late = (season > DEV_LAST[0]) | ((season == DEV_LAST[0]) & (week > DEV_LAST[1]))
    if late.any():
        raise LeakError(f"{int(late.sum())} rows after {DEV_LAST[0]} Week {DEV_LAST[1]} reached a fit")


def _clip(p):
    p = np.asarray(p, float)
    if not np.isfinite(p).all() or (p < 0).any() or (p > 1).any():
        raise ValueError("probabilities must be finite and within [0, 1]")
    return np.clip(p, EPS, 1 - EPS)


def logit(p):
    p = _clip(p)
    return np.log(p / (1 - p))


def expit(z):
    return 1 / (1 + np.exp(-np.asarray(z, float)))


def _nll(z, y, w):
    return float(np.sum(w * (np.logaddexp(0, z) - y * z)) / np.sum(w))


def pav(y, w):
    """Weighted pool-adjacent-violators, non-decreasing."""
    out = []
    for yi, wi in zip(np.asarray(y, float), np.asarray(w, float)):
        out.append([yi, wi, 1])
        while len(out) > 1 and out[-2][0] >= out[-1][0]:
            b, a = out.pop(), out.pop()
            t = a[1] + b[1]
            out.append([(a[0] * a[1] + b[0] * b[1]) / t, t, a[2] + b[2]])
    return np.repeat([v for v, _, _ in out], [n for _, _, n in out])


class ProbabilityCalibrator:
    """family: raw | temperature | platt | beta | isotonic. All are monotone non-decreasing."""
    FAMILIES = ("raw", "temperature", "platt", "beta", "isotonic")

    def __init__(self, family: str, params: dict | None = None):
        if family not in self.FAMILIES:
            raise ValueError(f"unknown family {family!r}")
        self.family, self.params = family, params

    def fit(self, p, y, season, week, weight=None):
        assert_dev(season, week)
        p, y = _clip(p), np.asarray(y, float)
        w = np.ones(len(p)) if weight is None else np.asarray(weight, float)
        if not np.isin(y, (0, 1)).all():
            raise ValueError("outcomes must be 0 or 1 (drop pushes first)")
        z, lp, lq = logit(p), np.log(p), -np.log(1 - p)
        if self.family == "raw":
            self.params = {}
        elif self.family == "temperature":
            r = minimize(lambda t: _nll(z * np.exp(t[0]), y, w), [0.0], method="Nelder-Mead",
                         options={"xatol": 1e-5, "fatol": 1e-8, "initial_simplex": [[0.0], [-0.5]]})
            self.params = {"slope": float(np.exp(r.x[0]))}
        elif self.family == "platt":
            r = minimize(lambda t: _nll(t[0] + t[1] * z, y, w), [0.0, 1.0], bounds=[(-3, 3), (0, 5)], method="L-BFGS-B")
            self.params = {"intercept": float(r.x[0]), "slope": float(r.x[1])}
        elif self.family == "beta":
            r = minimize(lambda t: _nll(t[0] * lp + t[1] * lq + t[2], y, w), [1.0, 1.0, 0.0],
                         bounds=[(0, 5), (0, 5), (-3, 3)], method="L-BFGS-B")
            self.params = dict(zip("abc", map(float, r.x)))
        else:
            x, inv = np.unique(p, return_inverse=True)
            wx = np.bincount(inv, w)
            f = pav(np.bincount(inv, w * y) / wx, wx)
            base, k = float(np.sum(w * y) / np.sum(w)), float(np.sum(w))
            f = base + (f - base) * k / (k + ISO_SHRINK)
            keep = np.r_[True, np.diff(f) > 0] | np.r_[np.diff(f) > 0, True]
            self.params = {"x": x[keep].tolist(), "f": f[keep].tolist()}
        return self

    def predict(self, p):
        if self.params is None:
            raise RuntimeError("not fitted")
        p, q = _clip(p), self.params
        if self.family == "raw":
            return p
        if self.family == "temperature":
            return expit(q["slope"] * logit(p))
        if self.family == "platt":
            return expit(q["intercept"] + q["slope"] * logit(p))
        if self.family == "beta":
            return expit(q["a"] * np.log(p) - q["b"] * np.log(1 - p) + q["c"])
        return np.clip(np.interp(p, q["x"], q["f"]), EPS, 1 - EPS)


def crps_quantiles(q, y):
    """CRPS from equally spaced mid-level quantiles (twice the mean pinball loss)."""
    q, y = np.atleast_2d(np.asarray(q, float)), np.asarray(y, float)[:, None]
    lv = (np.arange(q.shape[1]) + 0.5) / q.shape[1]
    d = y - q
    return 2 * np.mean(np.maximum(lv * d, (lv - 1) * d), axis=1)


class SpreadCalibrator:
    """x -> max(0, location * median + spread * (x - median)), fitted by CRPS on dev player-games."""

    def __init__(self, market: str, params: dict | None = None):
        self.market, self.params = market, params

    @staticmethod
    def _apply(q, med, loc, spread):
        med = np.asarray(med, float)[:, None]
        return np.maximum(0.0, loc * med + spread * (np.asarray(q, float) - med))

    def fit(self, q, med, y, season, week):
        assert_dev(season, week)
        r = minimize(lambda t: float(crps_quantiles(self._apply(q, med, np.exp(t[0]), np.exp(t[1])), y).mean()),
                     [0.0, 0.0], method="Nelder-Mead",
                     options={"xatol": 1e-4, "fatol": 1e-6, "initial_simplex": [[0, 0], [.15, 0], [0, .15]]})
        self.params = {"location": float(np.exp(r.x[0])), "spread": float(np.exp(r.x[1]))}
        return self

    def quantiles(self, q, med):
        return self._apply(q, med, self.params["location"], self.params["spread"])

    def median(self, med):
        return self.params["location"] * np.asarray(med, float)

    def p_over(self, q, med, line):
        """P(X > line | no push). Integer stats are spread evenly over +/- 0.5 so a rescaled threshold is smooth."""
        out = []
        loc, spread = self.params["location"], self.params["spread"]
        for row, m, ln in zip(np.asarray(q, float), np.asarray(med, float), np.asarray(line, float)):
            t = m + (ln - loc * m) / spread
            if self.market in INTEGER_MARKETS:
                edges = np.arange(-0.5, row.max() + 1.0)
                out.append(1 - np.interp(t, edges, [(row <= e).mean() for e in edges]))
            else:
                out.append(1 - np.interp(t, row, LEVELS, left=LEVELS[0], right=LEVELS[-1]))
        return np.clip(out, EPS, 1 - EPS)


def save(path, calibrators: dict, **meta) -> None:
    """calibrators: {"market|family": calibrator}."""
    body = {"schema": "v732-calibrators/1", "engine": ENGINE, "research_only": True, "projection_ready": False,
            "fit_through": f"{DEV_LAST[0]} Week {DEV_LAST[1]}", **meta,
            "calibrators": {k: c.params for k, c in sorted(calibrators.items())}}
    Path(path).write_text(json.dumps(body, indent=1, sort_keys=True) + "\n")


def load(path, engine_version: str) -> dict:
    body = json.loads(Path(path).read_text())
    if body["engine"] != engine_version:
        raise EngineMismatch(f"calibrators are for {body['engine']}, not {engine_version}")
    out = {}
    for k, params in body["calibrators"].items():
        market, family = k.split("|")
        out[k] = SpreadCalibrator(market, params) if family == "spread" else ProbabilityCalibrator(family, params)
    return out
