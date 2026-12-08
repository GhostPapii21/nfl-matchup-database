"""Equation W: line-relative receiving yards for WR / TE / receiving RBs.

    rec_yds = sum_{c=1..R} Y_c,   R ~ Binomial(T, cr),   T = targets
    Y_c     ~ (1 - pi) * Ordinary_pos(scaled to the player's shrunk ordinary mean, capped at 19)
              + pi * Explosive_pos (league 20+ catches at the position, shared tail)

Explosives are drawn ONLY through the mixture indicator, which replaces the per-catch law. They are never added on top
of a whole-play draw (the whole-play law already contains them), so the two laws are alternative candidates, not
layers. Volume T is either the engine's own simulated targets (to isolate the per-catch law) or the Equation W volume
model: team targets ~ NegBin(team rate x game environment), player share ~ Beta(shrunk recent share x defense allowance
to the position). Inputs are point-in-time (plays before the week's first kickoff); spread/total are the pregame lines
already stored in games.csv. OPT-IN only (see engines/equations/__init__.py).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import common as CM

EXPL = 20          # explosive catch threshold (yards)
K_CR, K_EXPL, K_DEEP, K_ADOT, K_ORD, K_OWN = 20, 60, 40, 30, 30, 30


def _logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def targets_frame(pbp: pd.DataFrame) -> pd.DataFrame:
    tg = pbp[(pbp.pass_attempt == 1) & pbp.receiver_player_id.notna() & (pbp.sack != 1)].copy()
    tg["ay"] = tg.air_yards.fillna(0.0)
    tg["rec"] = tg.complete_pass.fillna(0).astype(int)
    tg["yds"] = np.where(tg.rec == 1, tg.yards_gained.fillna(0), 0.0)
    tg["pos"] = tg.receiver_player_id.map(CM.positions()).fillna("WR")
    tg.loc[tg.pos == "FB", "pos"] = "RB"
    tg.loc[~tg.pos.isin(["WR", "TE", "RB"]), "pos"] = "WR"
    return tg


class WeekState:
    """Everything Equation W needs for one (season, week) cutoff, built from plays strictly before it."""

    def __init__(self, tg_all: pd.DataFrame, season: int, week: int, prior_w: float = 0.5):
        T = CM.window(tg_all, season, week, prior_w)
        self.season, self.week = season, week
        C = T[T.rec == 1]
        self.pool = {p: C[C.pos == p].yds.values.astype(float) for p in ("WR", "TE", "RB")}
        self.ord_pool = {p: v[v < EXPL] for p, v in self.pool.items()}
        self.exp_pool = {p: v[v >= EXPL] for p, v in self.pool.items()}
        lg = {}
        for p in ("WR", "TE", "RB"):
            Tp, Cp = T[T.pos == p], C[C.pos == p]
            lg[p] = dict(cr=np.average(Tp.rec, weights=Tp.wt), expl=np.average(Cp.yds >= EXPL, weights=Cp.wt),
                         deep=np.average(Tp.ay >= 20, weights=Tp.wt), adot=np.average(Tp.ay, weights=Tp.wt),
                         ordm=np.average(Cp.yds[Cp.yds < EXPL], weights=Cp.wt[Cp.yds < EXPL]))
        self.lg = lg
        g = T.assign(w_rec=T.rec * T.wt, w_deep=(T.ay >= 20) * T.wt, w_ay=T.ay * T.wt)
        P = g.groupby("receiver_player_id").agg(n=("wt", "sum"), rec=("w_rec", "sum"), deep=("w_deep", "sum"),
                                                ay=("w_ay", "sum"), pos=("pos", "last"))
        Cw = C.assign(w_ex=(C.yds >= EXPL) * C.wt, w_o=np.where(C.yds < EXPL, C.yds, 0) * C.wt,
                      w_on=(C.yds < EXPL) * C.wt)
        Q = Cw.groupby("receiver_player_id").agg(nc=("wt", "sum"), ex=("w_ex", "sum"), o=("w_o", "sum"), on=("w_on", "sum"))
        P = P.join(Q, how="left").fillna({"nc": 0, "ex": 0, "o": 0, "on": 0})
        L = pd.DataFrame([lg[p] for p in P.pos], index=P.index)
        P["cr"] = (P.rec + K_CR * L.cr) / (P.n + K_CR)
        P["expl"] = (P.ex + K_EXPL * L.expl) / (P.nc + K_EXPL)
        P["deep"] = (P.deep + K_DEEP * L.deep) / (P.n + K_DEEP)
        P["adot"] = (P.ay + K_ADOT * L.adot) / (P.n + K_ADOT)
        P["ordm"] = (P.o + K_ORD * L.ordm) / (P.on + K_ORD)
        P["ord_ratio"] = (P.ordm / L.ordm).clip(0.6, 1.6)
        self.P = P
        self.own = C.groupby("receiver_player_id").yds.apply(lambda v: v.values.astype(float)).to_dict()
        # volume pieces: last-8 player-game target shares, team targets per game, defense allowance by position
        pg = T.groupby(["season", "week", "game_id", "posteam", "receiver_player_id"]).size().rename("t").reset_index()
        team_g = T.groupby(["season", "week", "game_id", "posteam"]).size().rename("team_t").reset_index()
        pg = pg.merge(team_g, on=["season", "week", "game_id", "posteam"])
        pg = pg.sort_values(["season", "week"])
        l8 = pg.groupby("receiver_player_id").tail(8).groupby("receiver_player_id").agg(g=("t", "size"), t=("t", "sum"), tt=("team_t", "sum"))
        self.share = ((l8.t + 0.5) / (l8.tt + 5)).to_dict()
        self.share_g = l8.g.to_dict()
        tt8 = team_g.sort_values(["season", "week"]).groupby("posteam").tail(8).groupby("posteam").team_t.agg(["mean", "size"])
        lg_tt = team_g.team_t.mean()
        self.team_t = ((tt8["mean"] * tt8["size"] + lg_tt * 3) / (tt8["size"] + 3)).to_dict()
        self.lg_tt = lg_tt
        dpos = T.groupby(["season", "week", "game_id", "defteam", "pos"]).size().rename("n").reset_index()
        cur = dpos[dpos.season == season]
        self.def_allow = {}
        if len(cur):   # current-season defense allowance only (rosters and schemes change between seasons)
            dd = cur.groupby(["defteam", "pos"]).agg(n=("n", "sum"), g=("game_id", "nunique"))
            per_team_game = cur.groupby("pos").n.sum() / cur.groupby(["game_id", "defteam"]).ngroups
            for (dteam, p), r in dd.iterrows():
                self.def_allow[(dteam, p)] = float((r.n + 4 * per_team_game[p]) / (r.g + 4) / per_team_game[p])

    # ---------------------------------------------------------------- per-player parameters
    def player(self, pid: str) -> dict:
        pos = CM.positions().get(pid, "WR")
        pos = "RB" if pos == "FB" else (pos if pos in ("WR", "TE", "RB") else "WR")
        lg = self.lg[pos]
        if pid in self.P.index:
            r = self.P.loc[pid]
            d = dict(pos=pos, n=float(r.n), nc=float(r.nc), cr=float(r.cr), expl=float(r.expl), deep=float(r.deep),
                     adot=float(r.adot), ord_ratio=float(r.ord_ratio))
        else:
            d = dict(pos=pos, n=0.0, nc=0.0, cr=lg["cr"], expl=lg["expl"], deep=lg["deep"], adot=lg["adot"], ord_ratio=1.0)
        d["lg_expl"] = lg["expl"]
        return d


# -------------------------------------------------------------------- explosive-probability models
def pi_features(d: dict) -> np.ndarray:
    """Pregame features for P(explosive | catch): player's shrunk explosive rate, deep-target rate, aDOT, archetype."""
    return np.array([1.0, _logit(d["expl"]) - _logit(d["lg_expl"]), d["deep"] - 0.12, (d["adot"] - 8.0) / 5.0,
                     float(d["pos"] == "TE"), float(d["pos"] == "RB")])


def fit_pi_logistic(X: np.ndarray, y: np.ndarray, ridge: float = 1.0) -> np.ndarray:
    b = np.zeros(X.shape[1])
    b[0] = _logit(y.mean())
    for _ in range(100):
        mu = 1 / (1 + np.exp(-X @ b))
        W = mu * (1 - mu) + 1e-9
        H = X.T @ (X * W[:, None]) + ridge * np.eye(len(b))
        H[0, 0] -= ridge
        g = X.T @ (y - mu) - ridge * np.r_[0, b[1:]]
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-9:
            break
    return b


# -------------------------------------------------------------------- per-catch laws (vectorised over trials)
def _catches(rng, T: np.ndarray, cr: float) -> np.ndarray:
    a = np.clip(cr, 0.05, 0.92)
    v = 0.06 ** 2
    k = a * (1 - a) / v - 1
    p = rng.beta(a * k, (1 - a) * k, len(T))
    return rng.binomial(np.maximum(T.astype(int), 0), p)


def yards_gamma(rng, R, ws: WeekState, pid, d) -> np.ndarray:
    """sim_v7-style law: sum of iid Gammas with the player's shrunk per-catch mean/variance (k=30)."""
    ys = ws.own.get(pid, np.array([]))
    pool = ws.pool[d["pos"]]
    lm, lv = pool.mean(), pool.var()
    k = len(ys)
    m = (ys.sum() + K_OWN * lm) / (k + K_OWN)
    v = ((ys.var() if k > 1 else lv) * k + lv * K_OWN) / (k + K_OWN)
    a, th = m * m / v, v / m
    out = np.zeros(len(R))
    pos = R > 0
    out[pos] = rng.gamma(R[pos] * a, th)
    return out


def _sum_draws(rng, R, sampler) -> np.ndarray:
    mx = int(R.max()) if len(R) else 0
    if mx == 0:
        return np.zeros(len(R))
    D = sampler((len(R), mx))
    mask = np.arange(mx)[None, :] < R[:, None]
    return (D * mask).sum(1)


def yards_wholeplay(rng, R, ws: WeekState, pid, d) -> np.ndarray:
    """Whole completed plays resampled: player's own catches with weight k/(k+30), else the position pool."""
    own = ws.own.get(pid, np.array([]))
    pool = ws.pool[d["pos"]]
    w = len(own) / (len(own) + K_OWN)

    def s(shape):
        a = pool[rng.integers(0, len(pool), shape)]
        if len(own):
            b = own[rng.integers(0, len(own), shape)]
            a = np.where(rng.random(shape) < w, b, a)
        return a
    return _sum_draws(rng, R, s)


def yards_mixture(rng, R, ws: WeekState, pid, d, pi: float) -> np.ndarray:
    """Ordinary/explosive mixture (replaces the per-catch law; explosives are drawn once, only via the indicator)."""
    op, ep = ws.ord_pool[d["pos"]], ws.exp_pool[d["pos"]]
    r = d["ord_ratio"]

    def s(shape):
        o = np.minimum(op[rng.integers(0, len(op), shape)] * r, EXPL - 1)
        e = ep[rng.integers(0, len(ep), shape)]
        return np.where(rng.random(shape) < pi, e, o)
    return _sum_draws(rng, R, s)


# -------------------------------------------------------------------- Equation W volume model
def fit_volume(team_games: pd.DataFrame) -> dict:
    """Poisson log-link fit of team targets on game environment, offset = log(team's shrunk recent rate).
    team_games columns: t (targets), rate (pregame shrunk team targets per game), total, spread (team, + = favoured)."""
    y = team_games.t.values.astype(float)
    off = np.log(team_games.rate.values)
    X = np.column_stack([np.ones(len(y)), (team_games.total.values - 44) / 10, team_games.spread.values / 7])
    b = np.zeros(3)
    for _ in range(100):
        mu = np.exp(off + X @ b)
        step = np.linalg.solve(X.T @ (X * mu[:, None]) + 1e-6 * np.eye(3), X.T @ (y - mu))
        b += step
        if np.abs(step).max() < 1e-9:
            break
    mu = np.exp(off + X @ b)
    # NegBin size by moments: Var = mu + mu^2 / r
    r = float(np.sum(mu ** 2) / max(np.sum((y - mu) ** 2 - mu), 1e-6))
    return {"b0": float(b[0]), "b_total": float(b[1]), "b_spread": float(b[2]), "nb_size": max(r, 1.0)}


def draw_targets_vol(rng, n, ws: WeekState, pid, team, opp, total, spread, vol: dict, kappa: float, lam_def: float,
                     use_env: bool = True) -> np.ndarray:
    rate = ws.team_t.get(team, ws.lg_tt)
    if use_env and total == total and spread == spread:
        mu = rate * np.exp(vol["b0"] + vol["b_total"] * (total - 44) / 10 + vol["b_spread"] * spread / 7)
    else:
        mu = rate * np.exp(vol["b0"])
    r = vol["nb_size"]
    lam = rng.gamma(r, mu / r, n)
    TT = rng.poisson(lam)
    d = ws.player(pid)
    sh = ws.share.get(pid, 0.03)
    adj = 1 + lam_def * (ws.def_allow.get((opp, d["pos"]), 1.0) - 1)
    m = float(np.clip(sh * adj, 0.005, 0.6))
    p = rng.beta(m * kappa, (1 - m) * kappa, n)
    return rng.binomial(TT, p)
