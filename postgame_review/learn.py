"""Step 4: walk-forward learner. Learns corrections to the engine from its own past misses.

For each week w (in time order across 2025 wk10-18 then 2026 wk4-12):
  fit on every graded row from weeks < w  ->  predict the correction for week w.
Nothing from week w (or later) is used to fit week w's correction.

Model per market: ridge regression on standardized features, target
  y = log((actual + k) / (engine median + k))      (yards / receptions markets)
  y = scored - P(engine)                           (anytime TD)
The correction multiplies the engine's whole quantile grid, so it moves
medians, P(over line) and alt-rung chances together.

Spread/total use a separate tiny learner on team rows (y = points error).

Every refit's coefficients are logged so we can see which lessons were stable
(same sign week after week) and which flipped (noise).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import GROUPS, K

CONT = ["rec_yds", "receptions", "rush_yds", "pass_yds", "combined_yds", "anytime_td"]
ALPHA = 200.0      # ridge penalty in standardized units (rows-equivalent); chosen before looking at 2026
MIN_TRAIN = 150
CLIP = 0.45


def ridge_fit(X, y, alpha=ALPHA):
    mu, sd = X.mean(0), X.std(0)
    sd[sd < 1e-9] = 1.0
    Z = (X - mu) / sd
    ym = y.mean()
    n, p = Z.shape
    beta = np.linalg.solve(Z.T @ Z + alpha * np.eye(p), Z.T @ (y - ym))
    return dict(mu=mu, sd=sd, beta=beta, b0=ym)


def ridge_pred(m, X):
    return m["b0"] + ((X - m["mu"]) / m["sd"]) @ m["beta"]


def feature_cols(drop_groups=(), groups=None):
    return [c for g, cs in (groups or GROUPS).items() if g not in drop_groups for c in cs]


def walk_forward(F: pd.DataFrame, drop_groups=(), markets=CONT, log_coefs=False, groups=None):
    """Returns F with column 'adj' (predicted correction, 0 where no history) and a coef log.

    groups: feature groups to use (default features.GROUPS); pass GROUPS | PFR_GROUPS to test the PFR features."""
    cols = feature_cols(drop_groups, groups)
    F = F.copy()
    adj = np.zeros(len(F))
    coefs = []
    X_all, y_all, o_all, mk_all = F[cols].values.astype(float), F.y.values.astype(float), F.ord.values, F.market.values
    for mk in markets:
        idx = np.where(mk_all == mk)[0]
        lab = idx[~np.isnan(y_all[idx])]
        for o in np.unique(o_all[idx]):
            tr = lab[o_all[lab] < o]
            if len(tr) < MIN_TRAIN:
                continue
            m = ridge_fit(X_all[tr], y_all[tr])
            te = idx[o_all[idx] == o]
            adj[te] = np.clip(ridge_pred(m, X_all[te]), -CLIP, CLIP)
            if log_coefs:
                coefs.append(dict(market=mk, ord=o, n_train=len(tr), intercept=m["b0"],
                                  **dict(zip(cols, m["beta"])), **{f"sd_{c}": s for c, s in zip(cols, m["sd"])}))
    F["adj"] = adj
    return F, pd.DataFrame(coefs)


def apply_adj(F: pd.DataFrame, Q: dict) -> pd.DataFrame:
    """Adjusted median and P(over line) from the shifted engine grid."""
    from .grade import p_ge, q_at
    F = F.copy()
    med, pov = [], []
    for r in F.itertuples():
        if r.market == "anytime_td":
            med.append(float(np.clip(r.proj_med + r.adj, 0.01, 0.95))); pov.append(np.nan); continue
        q = Q.get(r.Index)
        if q is None or r.market not in K:
            med.append(r.proj_med); pov.append(r.p_over); continue
        k = K[r.market]
        qa = np.clip((np.asarray(q) + k) * np.exp(r.adj) - k, 0, None)
        med.append(q_at(qa, .5))
        pov.append(p_ge(qa, r.line + 1e-6) if r.line == r.line else np.nan)
    F["adj_med"], F["adj_p_over"] = med, pov
    return F


# ---------------------------------------------------------------- team markets
TEAM_FEATS = ["t_home_bias", "t_away_bias", "t_qb_change", "t_weather", "t_line_gap"]


def team_features(F: pd.DataFrame, A_team_games: pd.DataFrame) -> pd.DataFrame:
    """Spread/total rows: learned team scoring bias (shrunk past points residual), QB change, weather, line gap."""
    T = F[F.market.isin(["spread", "total"])].copy()
    tg = A_team_games.sort_values(["team", "ord"]).copy()
    tg["pts_resid"] = tg.points - tg.proj_pts
    g = tg.groupby("team").pts_resid
    tg["bias"] = g.transform(lambda x: x.shift(1).rolling(6, min_periods=1).sum()) / (g.transform(lambda x: x.shift(1).rolling(6, min_periods=1).count()).fillna(0) + 4)
    b = tg.set_index(["game_id", "team"]).bias
    T["t_home_bias"] = [b.get((gid, t), 0) for gid, t in zip(T.game_id, T.team)]
    T["t_away_bias"] = [b.get((gid, t), 0) for gid, t in zip(T.game_id, T.opp)]
    T["t_qb_change"] = T.f_qb_change if "f_qb_change" in T else 0
    T["t_weather"] = T[["f_wind", "f_precip"]].max(axis=1) if "f_wind" in T else 0
    T["t_line_gap"] = T.line - T.proj_med
    T[TEAM_FEATS] = T[TEAM_FEATS].astype(float).fillna(0)
    return T


def walk_forward_team(T: pd.DataFrame, alpha=30.0, min_train=40):
    T = T.copy()
    T["adj"] = 0.0
    for mk in ("spread", "total"):
        M = T[T.market == mk].copy()
        M["y"] = M.actual - M.proj_med
        sign = np.where(mk == "total", 1, 1)
        X = M[TEAM_FEATS].values.copy()
        if mk == "total":
            X[:, 0] = M.t_home_bias + M.t_away_bias
            X[:, 1] = 0
        for o in sorted(M.ord.unique()):
            tr = M.ord < o
            if tr.sum() < min_train:
                continue
            m = ridge_fit(X[tr.values], M.y.values[tr.values], alpha)
            te = (M.ord == o).values
            T.loc[M.index[te], "adj"] = ridge_pred(m, X[te]) * sign
    T["adj_med"] = T.proj_med + T.adj
    return T
