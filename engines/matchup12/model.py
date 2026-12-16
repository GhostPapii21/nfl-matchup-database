"""Small, inspectable models on standardized features (numpy only, no sklearn/scipy in this environment).

A "parameter set" is a JSON-able dict:
  {"features": [...], "mu": [...], "sd": [...],
   "logit": {"b0": .., "w": [...]},        P(breakout)
   "q90":   {"b0": .., "w": [...]},        90th-percentile PPR (linear quantile regression)
   "mean":  {"b0": .., "w": [...]}}        mean PPR (ridge) -> RMSE guardrail
Weights live in standardized units so the +-5% weekly drift cap means the same thing for every feature.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import features as F

Q = 0.9


def matrix(df: pd.DataFrame, feats, mu=None, sd=None):
    X = df.reindex(columns=feats).astype(float).fillna(0.0).values
    if mu is None:
        mu = X.mean(axis=0)
        sd = X.std(axis=0)
        sd[sd < 1e-9] = 1.0
    return np.clip((X - mu) / sd, -5, 5), np.asarray(mu), np.asarray(sd)


def fit_logit(X, y, ridge=1.0, iters=50):
    n, k = X.shape
    A = np.hstack([np.ones((n, 1)), X])
    b = np.zeros(k + 1)
    b[0] = np.log((y.mean() + 1e-3) / (1 - y.mean() + 1e-3))
    R = ridge * np.eye(k + 1)
    R[0, 0] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(A @ b, -30, 30)))
        W = p * (1 - p) + 1e-6
        g = A.T @ (p - y) + R @ b
        H = (A * W[:, None]).T @ A + R
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-7:
            break
    return {"b0": float(b[0]), "w": [float(v) for v in b[1:]]}


def fit_ridge(X, y, ridge=1.0):
    n, k = X.shape
    A = np.hstack([np.ones((n, 1)), X])
    R = ridge * np.eye(k + 1)
    R[0, 0] = 0
    b = np.linalg.solve(A.T @ A + R, A.T @ y)
    return {"b0": float(b[0]), "w": [float(v) for v in b[1:]]}


def fit_quantile(X, y, q=Q, ridge=1.0, iters=200):
    """Linear quantile regression by iteratively reweighted least squares on the check loss."""
    n, k = X.shape
    A = np.hstack([np.ones((n, 1)), X])
    R = ridge * np.eye(k + 1)
    R[0, 0] = 0
    b = np.linalg.solve(A.T @ A + R, A.T @ y)
    b[0] += np.quantile(y - A @ b, q)
    for _ in range(iters):
        r = y - A @ b
        w = np.where(r >= 0, q, 1 - q) / np.maximum(np.abs(r), 0.05)
        nb = np.linalg.solve((A * w[:, None]).T @ A + R, (A * w[:, None]).T @ y)
        if np.abs(nb - b).max() < 1e-6:
            b = nb
            break
        b = nb
    return {"b0": float(b[0]), "w": [float(v) for v in b[1:]]}


def _lin(part, X):
    return part["b0"] + X @ np.asarray(part["w"])


def fit(df: pd.DataFrame, feats, ridge=1.0) -> dict:
    X, mu, sd = matrix(df, feats)
    y = df.breakout.values.astype(float)
    ppr = df.ppr.values.astype(float)
    return {"features": list(feats), "mu": mu.tolist(), "sd": sd.tolist(), "logit": fit_logit(X, y, ridge),
            "q90": fit_quantile(X, ppr, Q, ridge), "mean": fit_ridge(X, ppr, ridge), "n_train": int(len(df))}


def predict(params: dict, df: pd.DataFrame) -> pd.DataFrame:
    X, _, _ = matrix(df, params["features"], np.asarray(params["mu"]), np.asarray(params["sd"]))
    out = pd.DataFrame(index=df.index)
    out["p_breakout"] = 1 / (1 + np.exp(-np.clip(_lin(params["logit"], X), -30, 30)))
    out["q90_ppr"] = _lin(params["q90"], X)
    out["mean_ppr"] = _lin(params["mean"], X)
    return out


def capped_update(champion: dict, fitted: dict, cap=0.05, floor=0.05) -> dict:
    """Move each weight from the champion toward the new fit by at most cap x max(|w_champ|, floor), in standardized
    units. Scaling (mu/sd) is taken from the new fit, and champion weights are first re-expressed in that scaling so
    the cap acts on the effect of a raw feature, not on the bookkeeping of the standardization."""
    out = {k: v for k, v in fitted.items()}
    if champion is None or champion["features"] != fitted["features"]:
        return fitted
    sd_old, sd_new = np.asarray(champion["sd"]), np.asarray(fitted["sd"])
    mu_old, mu_new = np.asarray(champion["mu"]), np.asarray(fitted["mu"])
    for part in ("logit", "q90", "mean"):
        wc = np.asarray(champion[part]["w"]) * sd_new / sd_old            # same raw effect, new scaling
        b0c = champion[part]["b0"] + float(np.sum(np.asarray(champion[part]["w"]) * (mu_new - mu_old) / sd_old))
        wf = np.asarray(fitted[part]["w"])
        lim = cap * np.maximum(np.abs(wc), floor)
        w = wc + np.clip(wf - wc, -lim, lim)
        lim0 = cap * max(abs(b0c), floor)
        b0 = b0c + float(np.clip(fitted[part]["b0"] - b0c, -lim0, lim0))
        out[part] = {"b0": b0, "w": [float(v) for v in w]}
    out["capped_from"] = champion.get("version")
    return out


# ---------------------------------------------------------------- scores
def precision_at_k(df: pd.DataFrame, score_col: str, k=10) -> float:
    top = df.sort_values(score_col, ascending=False).head(k)
    return float(top.breakout.mean()) if len(top) else np.nan


def pinball(y, q, tau=Q):
    r = np.asarray(y) - np.asarray(q)
    return float(np.mean(np.maximum(tau * r, (tau - 1) * r)))


def rmse(y, m):
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(m)) ** 2)))


def score_week(df: pd.DataFrame, pred: pd.DataFrame, k=10) -> dict:
    d = df.drop(columns=[c for c in pred.columns if c in df.columns]).join(pred)
    return {"p_at_k": precision_at_k(d, "p_breakout", k), "hits": int(d.sort_values("p_breakout", ascending=False).head(k).breakout.sum()),
            "q90_loss": pinball(d.ppr, d.q90_ppr), "rmse": rmse(d.ppr, d.mean_ppr),
            "logloss": float(-np.mean(d.breakout * np.log(np.clip(d.p_breakout, 1e-6, 1)) +
                                      (1 - d.breakout) * np.log(np.clip(1 - d.p_breakout, 1e-6, 1)))),
            "n": int(len(d)), "breakouts": int(d.breakout.sum())}


FEATURE_SETS = {"baseline": F.BASE, "full": F.ALL}
