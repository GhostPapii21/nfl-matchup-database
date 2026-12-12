"""Equation W, round 3: tier-conditioned receiving (PREREGISTRATION_R3.md). OPT-IN (NFL_EQ_W3=1); OFF by default.

W1  T_team ~ NegBin(mu, r=42.1); log mu = log rate + b0 + b_tot (total-44)/10 + b_spr spread/7 + b_opp log opp_rel
    + b_scr script_exp   (spread sign free; script_exp from the X1 run model over the simulated margin path)
W2  joint allocation: g_i ~ Gamma(kappa_i m_i, 1/kappa_i) for every candidate and OTHER, shares = g / sum g,
    targets ~ Multinomial(T_team, shares)  -> sum of player targets <= team targets, always.
    m_i = share_i x (1 + omega_tier (def_allow_pos - 1))
W3  shared team-game shock nu ~ N(0, sigma_nu) (all receivers of the team, same trial); logit cr = logit cr_i(aDOT) + nu;
    per-catch yards: with prob pi0_pos an empirical <= 0 draw (zero/negative gains kept), else a positive continuous law
    (gamma | lognormal) with mean m_i+ exp(lambda_tier nu) and CV = CV_pos+ + alpha2 (aDOT - aDOT_pos), floor 0.3.
    No extra explosive component: the tail is the continuous law's own (no double count).
"""
from __future__ import annotations

import numpy as np

from . import eq_w as W
from . import eq_w2 as W2

NB_R = 42.1
K_POS = 30


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _expit(z):
    return 1 / (1 + np.exp(-z))


class CatchLaw:
    """Point-in-time per-position zero/negative mass and positive-part moments (from WeekStateW2.base pools)."""

    def __init__(self, ww: W2.WeekStateW2):
        b = ww.base
        self.neg_pool, self.pi0, self.pos_mean, self.pos_cv = {}, {}, {}, {}
        for p in ("WR", "TE", "RB"):
            y = b.pool[p]
            neg = y[y <= 0]
            pos = y[y > 0]
            self.neg_pool[p] = neg if len(neg) else np.array([0.0])
            self.pi0[p] = float(len(neg) / len(y))
            self.pos_mean[p] = float(pos.mean())
            self.pos_cv[p] = float(pos.std() / pos.mean())
        self.own = b.own
        self.adot_pos = ww.adot_pos

    def player_pos_mean(self, pid, pos) -> float:
        ys = self.own.get(pid, np.array([]))
        ys = ys[ys > 0]
        return float((ys.sum() + K_POS * self.pos_mean[pos]) / (len(ys) + K_POS))

    def draw(self, rng, R, pid, pos, adot, nu, lam, alpha2, family) -> np.ndarray:
        n = len(R)
        mx = int(R.max()) if n else 0
        if mx == 0:
            return np.zeros(n)
        cv = max(0.3, self.pos_cv[pos] + alpha2 * (adot - self.adot_pos[pos]))
        m = self.player_pos_mean(pid, pos) * np.exp(lam * nu) * np.ones(n)
        if family == "gamma":
            a = 1 / cv ** 2
            D = rng.gamma(a, 1.0, (n, mx)) * (m * cv ** 2)[:, None]
        else:
            s2 = np.log(1 + cv ** 2)
            D = np.exp((np.log(m) - s2 / 2)[:, None] + np.sqrt(s2) * rng.standard_normal((n, mx)))
        negp = self.neg_pool[pos]
        Z = negp[rng.integers(0, len(negp), (n, mx))]
        D = np.where(rng.random((n, mx)) < self.pi0[pos], Z, D)
        mask = np.arange(mx)[None, :] < R[:, None]
        return (D * mask).sum(1)


def fit_volume3(team_games) -> dict:
    """Poisson GLM with offset log(rate); NegBin size fixed at 42.1 (not refit). Columns: t, rate, total, spread, opp_rel, script."""
    y = team_games.t.values.astype(float)
    off = np.log(team_games.rate.values)
    X = np.column_stack([np.ones(len(y)), (team_games.total.values - 44) / 10, team_games.spread.values / 7,
                         np.log(team_games.opp_rel.values), team_games.script.values])
    b = np.zeros(X.shape[1])
    for _ in range(100):
        mu = np.exp(off + X @ b)
        H = X.T @ (X * mu[:, None]) + 1e-6 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - mu))
        b += step
        if np.abs(step).max() < 1e-9:
            break
    mu = np.exp(off + X @ b)
    # sandwich-free NB-scaled standard errors (Var = mu + mu^2/r)
    Wt = mu / (1 + mu / NB_R)
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ (X * Wt[:, None]))))
    names = ["b0", "b_total", "b_spread", "b_opp", "b_script"]
    out = {k: float(v) for k, v in zip(names, b)}
    out["se"] = {k: float(v) for k, v in zip(names, se)}
    out["nb_size"] = NB_R
    out["nb_size_moment_estimate_report_only"] = float(np.sum(mu ** 2) / max(np.sum((y - mu) ** 2 - mu), 1e-6))
    out["corr_spread_script"] = float(np.corrcoef(team_games.spread.values, team_games.script.values)[0, 1])
    out["n_team_games"] = int(len(y))
    return out


def team_mu(ww: W2.WeekStateW2, team, opp, total, spread, script, vol) -> float:
    b = ww.base
    z = vol["b0"]
    if total == total and spread == spread:
        z += vol["b_total"] * (total - 44) / 10 + vol["b_spread"] * spread / 7
    z += vol["b_opp"] * np.log(ww.opp_rel.get(opp, 1.0)) + vol.get("b_script", 0.0) * (script if script == script else 0.0)
    return float(b.team_t.get(team, b.lg_tt) * np.exp(z))


def allocate(rng, TT, m, kappa, joint: bool, kappa_other: float) -> np.ndarray:
    """TT: (n,) team targets. m: (k,) candidate means (OTHER appended internally). Returns (n, k) targets."""
    n, k = len(TT), len(m)
    s = float(np.sum(m))
    if s > 0.98:
        m = m * 0.98 / s
    mo = max(0.02, 1 - float(np.sum(m)))
    if joint:
        G = rng.gamma(np.r_[kappa * m, kappa_other * mo], 1.0, (n, k + 1)) / np.r_[kappa, kappa_other]
        S = G / G.sum(1, keepdims=True)
        return rng.multinomial(TT.astype(np.int64), S)[:, :k]
    out = np.zeros((n, k), dtype=int)
    for j in range(k):
        p = rng.beta(m[j] * kappa[j], (1 - m[j]) * kappa[j], n)
        out[:, j] = rng.binomial(TT.astype(int), p)
    return out


def simulate_team(rng, n, ww: W2.WeekStateW2, law: CatchLaw, tiers, cands, team, opp, total, spread, script, P: dict) -> dict:
    """Joint receiving simulation for one team-game.

    tiers: {pid: (tier, share, pos, adot)}; P keys: vol, kappa{tier}, omega{tier}, kappa_other, joint, sigma_nu,
    lam{tier}, alpha1, alpha2, family, wholeplay. Returns {pid: dict(targets, catches, yds)} and the team totals."""
    TT = rng.poisson(rng.gamma(P["vol"]["nb_size"], team_mu(ww, team, opp, total, spread, script, P["vol"]) / P["vol"]["nb_size"], n))
    m, kap = [], []
    for pid in cands:
        t, sh, pos, _ = tiers[pid]
        da = ww.def_allow(opp, pos)
        m.append(float(np.clip(sh * (1 + P["omega"][t] * (da - 1)), 0.003, 0.6)))
        kap.append(P["kappa"][t])
    Tm = allocate(rng, TT, np.array(m), np.array(kap, float), P["joint"], P["kappa_other"])
    nu = P["sigma_nu"] * rng.standard_normal(n) if P["sigma_nu"] > 0 else np.zeros(n)
    out = {"_team_targets": TT, "_nu": nu}
    for j, pid in enumerate(cands):
        t, sh, pos, adot = tiers[pid]
        d = ww.base.player(pid)
        d = dict(d, pos=pos, adot=adot)
        cr = W2.player_cr(ww, pid, d, P["alpha1"])
        R = W2.catches_nu(rng, Tm[:, j], cr, nu)
        if P.get("wholeplay"):
            Y = W.yards_wholeplay(rng, R, ww.base, pid, d)
        else:
            Y = law.draw(rng, R, pid, pos, adot, nu, P["lam"][t], P["alpha2"], P["family"])
        out[pid] = {"targets": Tm[:, j], "catches": R, "yds": Y}
    return out
