"""Equation X, round 3: tier-conditioned rushing (PREREGISTRATION_R3.md). OPT-IN (NFL_EQ_X3=1); OFF by default.

X1  logit P(run_k) = b0 + a_team + b1 m_k + b2 m_k tau_k^2 + b3 tau_k      (round-2 slopes, fitted on 2025 only)
    m_k = clip(team margin / 7, -3, 3) at the start of segment k; tau_k = elapsed share of regulation (segment midpoint).
X2  per segment: log-share_ik = log g_i + gamma_tier m_k tau_k - delta_tier B_k,  B_k = I(|m_k| > 2.5, tau_k > 0.75)
    g_i ~ Gamma(kappa_i m_i, 1/kappa_i) once per trial (OTHER = QB designed runs and non-backs, no script terms);
    carries_k ~ Multinomial(runs_k, softmax) -> backs' carries + OTHER = team designed runs exactly.
X3  Y_c ~ (1 - p_ig) Emp_<=12 (incl. negatives, + ordinary shift + eps_g) + p_ig Emp_>12
    logit p_ig = logit p_i(tier prior, k=80) + eta_g + beta_vol (C - E[C]) / SD(C)   (E, SD from the simulated carries)
    eta_g and eps_g are shared by every back of the team in the trial.
"""
from __future__ import annotations

import numpy as np

from . import eq_x2 as X2

EXPL_RUN = 12
K_ORD = 60


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _expit(z):
    return 1 / (1 + np.exp(-z))


class RunLaw:
    """Point-in-time ordinary (<=12) / explosive (>12) pools and each back's shrunk ordinary-run mean."""

    def __init__(self, xs: X2.WeekState2, pbp_window_carries):
        self.short, self.expl = xs.short_pool, xs.expl_pool
        self.lg_short = float(self.short.mean())
        C = pbp_window_carries
        C = C[(C.pos != "QB") & (C.yards_gained <= EXPL_RUN)]
        st = C.assign(v=C.yards_gained * C.wt).groupby("rusher_player_id").agg(n=("wt", "sum"), v=("v", "sum"))
        self.ord_shift = ((st.v + K_ORD * self.lg_short) / (st.n + K_ORD) - self.lg_short).to_dict()

    def draw(self, rng, C, pid, p_i, eta, eps, beta_vol) -> np.ndarray:
        n = len(C)
        mx = int(C.max()) if n else 0
        if mx == 0:
            return np.zeros(n)
        z = _logit(p_i) + eta
        if beta_vol:
            sd = C.std()
            if sd > 0:
                z = z + beta_vol * (C - C.mean()) / sd
        p = _expit(z)[:, None]
        S = self.short[rng.integers(0, len(self.short), (n, mx))] + self.ord_shift.get(pid, 0.0) + eps[:, None]
        S = np.minimum(S, EXPL_RUN)
        E = self.expl[rng.integers(0, len(self.expl), (n, mx))]
        D = np.where(rng.random((n, mx)) < p, E, S)
        mask = np.arange(mx)[None, :] < C[:, None]
        return (D * mask).sum(1)


def allocate_segments(rng, sc: dict, m, kappa, tiers, gamma: dict, delta: dict, kappa_other: float) -> np.ndarray:
    """Returns (n, k) carries for the k candidates; OTHER takes the rest of each segment's designed runs."""
    runs = sc["runs"]
    nseg, n = runs.shape
    k = len(m)
    s = float(np.sum(m))
    if s > 0.97:
        m = m * 0.97 / s
    mo = max(0.03, 1 - float(np.sum(m)))
    G = rng.gamma(np.r_[kappa * m, kappa_other * mo], 1.0, (n, k + 1)) / np.r_[kappa, kappa_other]
    L0 = np.log(np.maximum(G, 1e-300))
    gv = np.array([gamma.get(t, 0.0) for t in tiers] + [0.0])
    dv = np.array([delta.get(t, 0.0) for t in tiers] + [0.0])
    C = np.zeros((n, k + 1), dtype=np.int64)
    for j in range(nseg):
        mm, tau = sc["m"][j], sc["tau"][j]
        B = ((np.abs(mm) > 2.5) & (tau > 0.75)).astype(float)
        Z = L0 + (mm * tau)[:, None] * gv[None, :] - B[:, None] * dv[None, :]
        Z -= Z.max(1, keepdims=True)
        S = np.exp(Z)
        S /= S.sum(1, keepdims=True)
        C += rng.multinomial(runs[j].astype(np.int64), S)
    return C[:, :k], C[:, k]


def script_exp(sc: dict, xs: X2.WeekState2, team) -> np.ndarray:
    """Per-trial pregame expected pass-rate shift implied by X1 over the simulated path (team intercept cancels)."""
    out = 0.0
    for j in range(sc["m"].shape[0]):
        tau = sc["tau"][j]
        out = out + (_logit(xs.p_run(team, 0.0 * sc["m"][j], tau)) - _logit(xs.p_run(team, sc["m"][j], tau)))
    return out / sc["m"].shape[0]
