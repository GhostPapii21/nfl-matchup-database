"""Equation X: game-script-dependent rushing.

Volume. Each trial simulates the game's own margin path over 8 segments of 7.5 minutes from PREGAME inputs only
(spread and total from the stored schedule lines, team pace). The final margin is never an input: it is an output of
the path. In segment k the team runs plays ~ Poisson(plays/8 x pace) and calls a designed run with

    logit P(run) = a_team + b1 * m_k + b2 * m_k * tau_k + b3 * tau_k,     m_k = clip(margin_k / 7, -3, 3),
                                                                          tau_k = elapsed share of regulation

fitted on plays before the cutoff (scrambles/sacks/spikes/kneels excluded). The hierarchical variant gives each team
its own lead slope b1_team = b1 + u_team, shrunk toward b1 (ridge penalty chosen on the fit block). Lead share
(segments with the lead) and plays (a proxy for possessions) come out of the same path, so carries move with the
simulated script instead of a realized final margin.

Per-carry yards. League empirical per-carry draws (non-QB designed runs, point-in-time window) shifted to the back's
shrunk mean (k=60) plus one shared game-level shift per trial ~ N(0, s^2) (blocking / defense on the day). No player
breakaway add-on (PR #189: 30+ run rate split-half reliability 0.02). OPT-IN only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import common as CM

K_YPC = 60
SEG = 8


def run_plays(pbp: pd.DataFrame) -> pd.DataFrame:
    """Offensive snaps that are a real pass/run call (designed run vs dropback)."""
    d = pbp[((pbp.pass_attempt == 1) | (pbp.rush_attempt == 1) | (pbp.sack == 1))
            & (pbp.qb_kneel.fillna(0) == 0) & (pbp.qb_spike.fillna(0) == 0)].copy()
    d["run"] = ((d.rush_attempt == 1) & (d.qb_scramble.fillna(0) == 0)).astype(int)
    d["m"] = np.clip(d.score_differential.fillna(0) / 7.0, -3, 3)
    d["tau"] = np.clip(1 - d.game_seconds_remaining.fillna(1800) / 3600.0, 0, 1)
    return d


def carries_frame(pbp: pd.DataFrame) -> pd.DataFrame:
    pos = CM.positions()
    r = pbp[(pbp.rush_attempt == 1) & pbp.rusher_player_id.notna() & (pbp.qb_scramble.fillna(0) == 0)
            & (pbp.qb_kneel.fillna(0) == 0)].copy()
    r["pos"] = r.rusher_player_id.map(pos)
    return r


def fit_run_model(W: pd.DataFrame, teams: list, hier_ridge: float | None, ridge_a: float = 20.0) -> dict:
    """IRLS logistic: team intercepts (ridge toward the league), shared b1/b2/b3, optional team lead slopes."""
    tix = {t: i for i, t in enumerate(teams)}
    ti = W.posteam.map(tix).values
    nT = len(teams)
    m, tau, y, w = W.m.values, W.tau.values, W.run.values.astype(float), W.wt.values
    ncols = 1 + nT + 3 + (nT if hier_ridge is not None else 0)

    def design(idx):
        X = np.zeros((len(idx), ncols))
        X[:, 0] = 1
        X[np.arange(len(idx)), 1 + ti[idx]] = 1
        X[:, 1 + nT] = m[idx]
        X[:, 2 + nT] = m[idx] * tau[idx]
        X[:, 3 + nT] = tau[idx]
        if hier_ridge is not None:
            X[np.arange(len(idx)), 4 + nT + ti[idx]] = m[idx]
        return X
    X = design(np.arange(len(W)))
    pen = np.zeros(ncols)
    pen[1:1 + nT] = ridge_a
    if hier_ridge is not None:
        pen[4 + nT:] = hier_ridge
    b = np.zeros(ncols)
    b[0] = np.log(y.mean() / (1 - y.mean()))
    for _ in range(60):
        mu = 1 / (1 + np.exp(-X @ b))
        Wt = w * mu * (1 - mu) + 1e-9
        H = X.T @ (X * Wt[:, None]) + np.diag(pen) + 1e-8 * np.eye(ncols)
        g = X.T @ (w * (y - mu)) - pen * b
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-7:
            break
    out = {"b0": float(b[0]), "a": {t: float(b[1 + i]) for t, i in tix.items()}, "b1": float(b[1 + nT]),
           "b2": float(b[2 + nT]), "b3": float(b[3 + nT]), "u": {}}
    if hier_ridge is not None:
        out["u"] = {t: float(b[4 + nT + i]) for t, i in tix.items()}
    return out


class WeekState:
    def __init__(self, pbp: pd.DataFrame, season: int, week: int, hier_ridge: float | None, prior_w: float = 0.5):
        P = CM.window(pbp, season, week, prior_w)
        self.season, self.week = season, week
        RP = run_plays(P)
        teams = sorted(set(RP.posteam.dropna()))
        self.run = fit_run_model(RP, teams, hier_ridge)
        tg = RP.groupby(["season", "week", "game_id", "posteam"]).size().rename("plays").reset_index().sort_values(["season", "week"])
        l8 = tg.groupby("posteam").tail(8).groupby("posteam").plays.agg(["mean", "size"])
        lg = tg.plays.mean()
        self.plays = ((l8["mean"] * l8["size"] + lg * 3) / (l8["size"] + 3)).to_dict()
        self.lg_plays = lg
        C = carries_frame(P)
        nonqb = C[C.pos != "QB"]
        self.pool = nonqb.yards_gained.values.astype(float)
        self.lg_ypc = float(np.average(nonqb.yards_gained, weights=nonqb.wt))
        st = nonqb.assign(v=nonqb.yards_gained * nonqb.wt).groupby("rusher_player_id").agg(n=("wt", "sum"), v=("v", "sum"))
        self.ypc = ((st.v + K_YPC * self.lg_ypc) / (st.n + K_YPC)).to_dict()
        # carry share among the team's designed runs, last 8 team games the player appeared in
        cg = C.groupby(["season", "week", "game_id", "posteam", "rusher_player_id"]).size().rename("c").reset_index()
        tc = C.groupby(["season", "week", "game_id", "posteam"]).size().rename("tc").reset_index()
        cg = cg.merge(tc, on=["season", "week", "game_id", "posteam"]).sort_values(["season", "week"])
        l8c = cg.groupby("rusher_player_id").tail(8).groupby("rusher_player_id").agg(c=("c", "sum"), tc=("tc", "sum"))
        self.share = ((l8c.c + 0.5) / (l8c.tc + 5)).to_dict()

    def p_run(self, team, m, tau):
        a = self.run["a"].get(team, 0.0)
        u = self.run["u"].get(team, 0.0)
        z = self.run["b0"] + a + (self.run["b1"] + u) * m + self.run["b2"] * m * tau + self.run["b3"] * tau
        return 1 / (1 + np.exp(-z))


def simulate_script(rng, n, ws: WeekState, team, spread, total, sigma: float, plays_b_total: float) -> dict:
    """Margin path and team designed-run counts per trial. spread: team perspective, + = favoured (pregame line)."""
    spread = 0.0 if spread != spread else spread
    plays = ws.plays.get(team, ws.lg_plays)
    if total == total:
        plays = plays * np.exp(plays_b_total * (total - 44) / 10)
    pace = rng.lognormal(0, 0.06, n)
    margin = np.zeros(n)
    runs = np.zeros(n)
    lead = np.zeros(n)
    tot_plays = np.zeros(n)
    inc_sd = sigma / np.sqrt(SEG)
    for k in range(SEG):
        tau = (k + 0.5) / SEG
        m = np.clip(margin / 7.0, -3, 3)
        npl = rng.poisson(plays / SEG * pace)
        runs += rng.binomial(npl, ws.p_run(team, m, tau))
        tot_plays += npl
        lead += margin > 0
        margin = margin + rng.normal(spread / SEG, inc_sd, n)
    return {"runs": runs, "lead_share": lead / SEG, "plays": tot_plays, "final_margin_sim": margin}


def carries_from_runs(rng, runs, ws: WeekState, pid, kappa: float) -> np.ndarray:
    m = float(np.clip(ws.share.get(pid, 0.05), 0.005, 0.9))
    p = rng.beta(m * kappa, (1 - m) * kappa, len(runs))
    return rng.binomial(runs.astype(int), p)


def rush_yards(rng, C: np.ndarray, ws: WeekState, pid, s_game: float) -> np.ndarray:
    pool = ws.pool
    mx = int(C.max()) if len(C) else 0
    shift = ws.ypc.get(pid, ws.lg_ypc) - ws.lg_ypc
    if mx == 0:
        return np.zeros(len(C))
    D = pool[rng.integers(0, len(pool), (len(C), mx))]
    mask = np.arange(mx)[None, :] < C[:, None]
    g = rng.normal(0, s_game, len(C)) if s_game > 0 else 0.0
    return (D * mask).sum(1) + C * (shift + g)
