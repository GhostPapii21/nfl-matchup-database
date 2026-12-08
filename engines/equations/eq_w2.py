"""Equation W, round 2 (t560u Priorities 3-4). OPT-IN only (NFL_EQ_W2=1); nothing imports it by default.

P3a  T_team ~ NegBin(mu, r), mu = rate_team * exp(b0 + b_tot*(total-44)/10 + b_spr*spread/7 + b_opp*log(opp_rel))
     opp_rel = opponent defence's shrunk targets faced per game / league; spread sign unconstrained.
     def_allow_pos is SHARE-based (funnelling): (targets to pos + K*lg_share) / (targets faced + K) / lg_share.
P3b  nu_game ~ N(0, sigma_nu^2) shared per trial: logit(cr_g) = logit(cr_i) + nu; mean Y_c x exp(lambda*nu).
P4   logit(cr_prior_i) = logit(cr_pos) + alpha1*(aDOT_i - mean_aDOT_pos); cr_i shrunk to that prior (k=20);
     CV_i = max(0.3, CV_pos + alpha2*(aDOT_i - mean_aDOT_pos)); per-catch family Gamma or LogNormal.
Inputs are point-in-time (common.window).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import common as CM
from . import eq_w as W

K_CR, K_OWN = 20, 30


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _expit(z):
    return 1 / (1 + np.exp(-z))


class WeekStateW2:
    def __init__(self, tg_all: pd.DataFrame, season: int, week: int, prior_w: float = 0.5):
        self.base = W.WeekState(tg_all, season, week, prior_w)
        T = CM.window(tg_all, season, week, prior_w)
        # opponent targets faced per game (last 8, + 3 league pseudo-games)
        dg = T.groupby(["season", "week", "game_id", "defteam"]).size().rename("t").reset_index().sort_values(["season", "week"])
        l8 = dg.groupby("defteam").tail(8).groupby("defteam").t.agg(["mean", "size"])
        lg = dg.t.mean()
        self.opp_rel = (((l8["mean"] * l8["size"] + lg * 3) / (l8["size"] + 3)) / lg).to_dict()
        # share-based defence allowance by position (current season only, as round 1)
        cur = T[T.season == season]
        self.def_share = {}
        if len(cur):
            n_games = cur.groupby(["game_id", "defteam"]).ngroups
            K = 4 * len(cur) / max(n_games, 1)
            lgs = cur.pos.value_counts(normalize=True).to_dict()
            tot = cur.groupby("defteam").size()
            byp = cur.groupby(["defteam", "pos"]).size()
            for d, nt in tot.items():
                for p in ("WR", "TE", "RB"):
                    ls = lgs.get(p, 0.0)
                    if ls > 0:
                        self.def_share[(d, p)] = float(((byp.get((d, p), 0) + K * ls) / (nt + K)) / ls)
        # per-position league per-catch mean/CV and target-weighted aDOT
        C = T[T.rec == 1]
        self.cv_pos, self.adot_pos, self.cr_pos = {}, {}, {}
        for p in ("WR", "TE", "RB"):
            y = C[C.pos == p].yds.values.astype(float)
            self.cv_pos[p] = float(y.std() / y.mean())
            Tp = T[T.pos == p]
            self.adot_pos[p] = float(np.average(Tp.ay, weights=Tp.wt))
            self.cr_pos[p] = float(np.average(Tp.rec, weights=Tp.wt))

    def def_allow(self, opp, pos):
        return self.def_share.get((opp, pos), 1.0)


def fit_volume2(team_games: pd.DataFrame) -> dict:
    """Poisson log-link with offset log(rate): intercept, total, spread, log(opp_rel). NegBin size by moments."""
    y = team_games.t.values.astype(float)
    off = np.log(team_games.rate.values)
    X = np.column_stack([np.ones(len(y)), (team_games.total.values - 44) / 10, team_games.spread.values / 7,
                         np.log(team_games.opp_rel.values)])
    b = np.zeros(X.shape[1])
    for _ in range(100):
        mu = np.exp(off + X @ b)
        step = np.linalg.solve(X.T @ (X * mu[:, None]) + 1e-6 * np.eye(X.shape[1]), X.T @ (y - mu))
        b += step
        if np.abs(step).max() < 1e-9:
            break
    mu = np.exp(off + X @ b)
    r = float(np.sum(mu ** 2) / max(np.sum((y - mu) ** 2 - mu), 1e-6))
    return {"b0": float(b[0]), "b_total": float(b[1]), "b_spread": float(b[2]), "b_opp": float(b[3]), "nb_size": max(r, 1.0)}


def draw_targets2(rng, n, ws: WeekStateW2, pid, team, opp, total, spread, vol: dict, kappa: float, lam_def: float) -> np.ndarray:
    b = ws.base
    rate = b.team_t.get(team, b.lg_tt)
    z = vol["b0"]
    if total == total and spread == spread:
        z += vol["b_total"] * (total - 44) / 10 + vol["b_spread"] * spread / 7
    z += vol["b_opp"] * np.log(ws.opp_rel.get(opp, 1.0))
    mu = rate * np.exp(z)
    r = vol["nb_size"]
    TT = rng.poisson(rng.gamma(r, mu / r, n))
    d = b.player(pid)
    sh = b.share.get(pid, 0.03)
    adj = 1 + lam_def * (ws.def_allow(opp, d["pos"]) - 1)
    m = float(np.clip(sh * adj, 0.005, 0.6))
    p = rng.beta(m * kappa, (1 - m) * kappa, n)
    return rng.binomial(TT, p)


def player_cr(ws: WeekStateW2, pid, d, alpha1: float | None) -> float:
    if alpha1 is None:
        return d["cr"]
    p = d["pos"]
    prior = float(_expit(_logit(ws.cr_pos[p]) + alpha1 * (d["adot"] - ws.adot_pos[p])))
    P = ws.base.P
    if pid in P.index:
        r = P.loc[pid]
        return float((r.rec + K_CR * prior) / (r.n + K_CR))
    return prior


def catches_nu(rng, T, cr: float, nu: np.ndarray) -> np.ndarray:
    """Round-1 Beta(cr, sd .06) per trial, then shifted by the shared nu_game on the logit scale."""
    a = np.clip(cr, 0.05, 0.92)
    k = a * (1 - a) / 0.06 ** 2 - 1
    p = rng.beta(a * k, (1 - a) * k, len(T))
    p = _expit(_logit(p) + nu)
    return rng.binomial(np.maximum(T.astype(int), 0), p)


def per_catch_mean_var(ws: WeekStateW2, pid, d):
    """Round-1 shrunk per-catch mean and variance (k=30) from W.yards_gamma."""
    b = ws.base
    ys = b.own.get(pid, np.array([]))
    pool = b.pool[d["pos"]]
    lm, lv = pool.mean(), pool.var()
    k = len(ys)
    m = (ys.sum() + K_OWN * lm) / (k + K_OWN)
    v = ((ys.var() if k > 1 else lv) * k + lv * K_OWN) / (k + K_OWN)
    return float(m), float(v)


def yards_nu(rng, R, ws: WeekStateW2, pid, d, nu, lam: float, alpha2: float | None = None, family: str = "gamma") -> np.ndarray:
    m, v = per_catch_mean_var(ws, pid, d)
    if alpha2 is None:
        cv = np.sqrt(v) / m
    else:
        cv = max(0.3, ws.cv_pos[d["pos"]] + alpha2 * (d["adot"] - ws.adot_pos[d["pos"]]))
    mg = m * np.exp(lam * nu) if np.ndim(nu) else m * np.exp(lam * nu) * np.ones(len(R))
    out = np.zeros(len(R))
    pos = R > 0
    if family == "gamma":
        a = 1 / cv ** 2
        out[pos] = rng.gamma(R[pos] * a, mg[pos] * cv ** 2)
        return out
    s2 = np.log(1 + cv ** 2)
    mx = int(R.max()) if len(R) else 0
    if mx == 0:
        return out
    mu_ln = np.log(mg) - s2 / 2
    D = np.exp(mu_ln[:, None] + np.sqrt(s2) * rng.standard_normal((len(R), mx)))
    mask = np.arange(mx)[None, :] < R[:, None]
    return (D * mask).sum(1)
