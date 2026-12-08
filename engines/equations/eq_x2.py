"""Equation X, round 2 (t560u Priorities 1-2). OPT-IN only (NFL_EQ_X2=1); nothing imports it by default.

P1a  logit P(run_k) = b0 + a_team + b1*m_k + b2*m_k*tau_k^2 + b3*tau_k
     (b0..b3 fitted once on the fit block and frozen; a_team point-in-time, ridge toward 0, slopes held as an offset)
P1b  logit(share_k) = logit(p0) + gamma_role*m_k*tau_k - delta_blowout*I(m_k > 2.5, tau_k > 0.75, role == lead),
     p0 ~ Beta(m_shrunk*kappa, (1-m_shrunk)*kappa) per trial, carries_k ~ Binomial(runs_k, share_k)
P2a  Y_c ~ (1-p_exp_i) * Empirical_short(<=12) + p_exp_i * Empirical_explosive(>12), p_exp_i shrunk k=80 (no additive shift)
P2b  logit(p_exp_ig) = logit(p_exp_i) + eta_game + beta_vol * (C - E[C]) / SD(C),  eta_game ~ N(0, sigma_eta^2)

Every input is point-in-time (common.window). The realized final margin is never an input.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import common as CM
from . import eq_x as X

SEG = 8
EXPL_RUN = 12          # explosive carry: > 12 yards
K_PEXP = 80
ROLES = ("lead", "passing_down", "backup")
PD_RATIO = 0.35        # targets / (targets + carries) for a passing-down back


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _expit(z):
    return 1 / (1 + np.exp(-z))


def run_design(m, tau, form: str) -> np.ndarray:
    inter = m * tau ** 2 if form == "tau2" else m * tau
    return np.column_stack([np.ones_like(m), m, inter, tau])


def fit_run_slopes(RP: pd.DataFrame, form: str = "tau2", ridge_a: float = 20.0) -> dict:
    """Global b0..b3 with team intercepts (ridge) on a fixed set of plays (the fit block)."""
    teams = sorted(set(RP.posteam.dropna()))
    tix = {t: i for i, t in enumerate(teams)}
    ti = RP.posteam.map(tix).values
    D = run_design(RP.m.values, RP.tau.values, form)
    nT = len(teams)
    Xd = np.zeros((len(RP), 4 + nT))
    Xd[:, :4] = D
    Xd[np.arange(len(RP)), 4 + ti] = 1
    y = RP.run.values.astype(float)
    w = RP.wt.values if "wt" in RP else np.ones(len(RP))
    pen = np.r_[np.zeros(4), np.full(nT, ridge_a)]
    b = np.zeros(4 + nT)
    b[0] = _logit(y.mean())
    for _ in range(80):
        mu = _expit(Xd @ b)
        H = Xd.T @ (Xd * (w * mu * (1 - mu) + 1e-9)[:, None]) + np.diag(pen) + 1e-8 * np.eye(len(b))
        step = np.linalg.solve(H, Xd.T @ (w * (y - mu)) - pen * b)
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return {"form": form, "b0": float(b[0]), "b1": float(b[1]), "b2": float(b[2]), "b3": float(b[3]),
            "a_fit": {t: float(b[4 + i]) for t, i in tix.items()}}


def fit_team_intercepts(RP: pd.DataFrame, slopes: dict, ridge_a: float = 20.0) -> dict:
    """Point-in-time team intercepts with frozen slopes as an offset (one Newton solve per team, independent)."""
    off = run_design(RP.m.values, RP.tau.values, slopes["form"]) @ np.array([slopes[k] for k in ("b0", "b1", "b2", "b3")])
    out = {}
    for t, idx in RP.groupby("posteam").indices.items():
        y, o, w = RP.run.values[idx].astype(float), off[idx], RP.wt.values[idx]
        a = 0.0
        for _ in range(50):
            mu = _expit(o + a)
            g = np.sum(w * (y - mu)) - ridge_a * a
            h = np.sum(w * mu * (1 - mu)) + ridge_a
            a += g / h
            if abs(g / h) < 1e-9:
                break
        out[t] = float(a)
    return out


class WeekState2:
    """Round-2 point-in-time state. Reuses round-1 X.WeekState for plays, shares, pools; adds roles, p_exp, frozen slopes."""

    def __init__(self, pbp: pd.DataFrame, season: int, week: int, slopes: dict | None, prior_w: float = 0.5):
        self.base = X.WeekState(pbp, season, week, None, prior_w)
        P = CM.window(pbp, season, week, prior_w)
        self.slopes = slopes
        if slopes is not None:
            self.a = fit_team_intercepts(X.run_plays(P), slopes)
        C = X.carries_frame(P)
        nonqb = C[C.pos != "QB"]
        lg = float(np.average(nonqb.yards_gained > EXPL_RUN, weights=nonqb.wt))
        self.lg_pexp = lg
        st = nonqb.assign(e=(nonqb.yards_gained > EXPL_RUN) * nonqb.wt).groupby("rusher_player_id").agg(n=("wt", "sum"), e=("e", "sum"))
        self.pexp = ((st.e + K_PEXP * lg) / (st.n + K_PEXP)).to_dict()
        y = nonqb.yards_gained.values.astype(float)
        self.short_pool, self.expl_pool = y[y <= EXPL_RUN], y[y > EXPL_RUN]
        # roles: backs whose latest window carry was for team T; lead = max last-8 share; passing_down by touch mix
        pos = CM.positions()
        backs = C[C.pos.isin(["RB", "FB"])].sort_values(["season", "week"])
        last_team = backs.groupby("rusher_player_id").posteam.last()
        tg = P[(P.pass_attempt == 1) & P.receiver_player_id.notna() & (P.sack != 1)]
        tg = tg[tg.receiver_player_id.map(pos).isin(["RB", "FB"])]
        # last 8 games the back appeared in (carry or target)
        touches = pd.concat([backs[["season", "week", "game_id", "rusher_player_id"]].rename(columns={"rusher_player_id": "pid"}).assign(c=1, t=0),
                             tg[["season", "week", "game_id", "receiver_player_id"]].rename(columns={"receiver_player_id": "pid"}).assign(c=0, t=1)])
        pg = touches.groupby(["season", "week", "game_id", "pid"])[["c", "t"]].sum().reset_index().sort_values(["season", "week"])
        l8 = pg.groupby("pid").tail(8).groupby("pid")[["c", "t"]].sum()
        self.role = {}
        for team, pids in last_team.groupby(last_team).groups.items():
            pids = list(pids)
            sh = {p: self.base.share.get(p, 0.0) for p in pids}
            lead = max(sh, key=sh.get) if sh else None
            for p in pids:
                if p == lead:
                    self.role[(team, p)] = "lead"
                else:
                    c, t = (l8.loc[p, "c"], l8.loc[p, "t"]) if p in l8.index else (0, 0)
                    self.role[(team, p)] = "passing_down" if (c + t) > 0 and t / (c + t) >= PD_RATIO else "backup"

    def role_of(self, team, pid) -> str:
        return self.role.get((team, pid), "backup")

    def p_run(self, team, m, tau):
        if self.slopes is None:
            return self.base.p_run(team, m, tau)
        s = self.slopes
        inter = m * tau ** 2 if s["form"] == "tau2" else m * tau
        return _expit(s["b0"] + self.a.get(team, 0.0) + s["b1"] * m + s["b2"] * inter + s["b3"] * tau)


def simulate_script_segments(rng, n, ws: WeekState2, team, spread, total, sigma: float, plays_b_total: float) -> dict:
    """Same path as round-1 simulate_script, but keeps per-segment runs, margin state and tau."""
    spread = 0.0 if spread != spread else spread
    plays = ws.base.plays.get(team, ws.base.lg_plays)
    if total == total:
        plays = plays * np.exp(plays_b_total * (total - 44) / 10)
    pace = rng.lognormal(0, 0.06, n)
    margin = np.zeros(n)
    runs, ms, taus = [], [], []
    inc_sd = sigma / np.sqrt(SEG)
    for k in range(SEG):
        tau = (k + 0.5) / SEG
        m = np.clip(margin / 7.0, -3, 3)
        npl = rng.poisson(plays / SEG * pace)
        runs.append(rng.binomial(npl, ws.p_run(team, m, tau)))
        ms.append(m)
        taus.append(tau)
        margin = margin + rng.normal(spread / SEG, inc_sd, n)
    return {"runs": np.array(runs), "m": np.array(ms), "tau": np.array(taus), "final_margin_sim": margin}


def carries_role(rng, sc: dict, ws: WeekState2, team, pid, kappa: float, gamma: dict | None, delta: float) -> np.ndarray:
    m0 = float(np.clip(ws.base.share.get(pid, 0.05), 0.005, 0.9))
    p0 = rng.beta(m0 * kappa, (1 - m0) * kappa, sc["runs"].shape[1])
    if gamma is None:
        return rng.binomial(sc["runs"].sum(0).astype(int), p0)
    role = ws.role_of(team, pid)
    z0 = _logit(p0)
    C = np.zeros(sc["runs"].shape[1], dtype=int)
    for k in range(SEG):
        m, tau = sc["m"][k], sc["tau"][k]
        z = z0 + gamma[role] * m * tau - (delta * ((m > 2.5) & (tau > 0.75)) if role == "lead" else 0.0)
        C += rng.binomial(sc["runs"][k].astype(int), _expit(z))
    return C


def rush_yards_mix(rng, C: np.ndarray, ws: WeekState2, pid, sigma_eta: float = 0.0, beta_vol: float = 0.0) -> np.ndarray:
    n = len(C)
    mx = int(C.max()) if n else 0
    if mx == 0:
        return np.zeros(n)
    z = _logit(ws.pexp.get(pid, ws.lg_pexp)) + np.zeros(n)
    if sigma_eta > 0:
        z = z + rng.normal(0, sigma_eta, n)
    if beta_vol != 0:
        sd = C.std()
        if sd > 0:
            z = z + beta_vol * (C - C.mean()) / sd
    p = _expit(z)[:, None]
    S = ws.short_pool[rng.integers(0, len(ws.short_pool), (n, mx))]
    E = ws.expl_pool[rng.integers(0, len(ws.expl_pool), (n, mx))]
    D = np.where(rng.random((n, mx)) < p, E, S)
    mask = np.arange(mx)[None, :] < C[:, None]
    return (D * mask).sum(1)
