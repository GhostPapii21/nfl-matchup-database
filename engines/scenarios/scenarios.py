"""Probability-weighted game environments over shared simulation realizations.

A scenario is not a script we impose. Every trial of a joint simulation already carries one score path, one set
of possessions, one clock and every player's line from that same game. This module labels each trial with the
game environment it produced and works with those labels:

  script  (home-team perspective, final margin m)   home_blowout m>=15 | home_control 8..14 | one_score |m|<=7 |
                                                     away_control -14..-8 | away_blowout m<=-15
  scoring (final total t)                            low t<38 | mid 38..50 | high t>50
  half_flip                                          the half-time leader is not the final leader

Weights are the share of trials in each environment (emergent from the engine), optionally re-weighted to a
timestamped market line by exponential tilting (``market_tilt``): each trial keeps its whole realization and only
its weight changes, so joint outcomes stay internally consistent (no player line is moved on its own).

Sensitivity: for any per-trial outcome x and threshold c, P(x > c | environment) per environment, the spread of
those conditional probabilities, and the narrow-assumption flag: the event happens mostly inside one environment
that the engine itself thinks is unlikely (P(env) < NARROW_MAX_WEIGHT but P(env | event) > NARROW_MIN_SHARE).
"""
from __future__ import annotations

import numpy as np

SCRIPTS = ("home_blowout", "home_control", "one_score", "away_control", "away_blowout")
SCORING = ("low", "mid", "high")
NARROW_MAX_WEIGHT = 0.25     # fixed a priori (not tuned on the holdout)
NARROW_MIN_SHARE = 0.50
MIN_ENV_WEIGHT = 0.05        # environments lighter than this are not used for sensitivity spans


def script_class(margin_home) -> np.ndarray:
    m = np.asarray(margin_home, float)
    return np.select([m >= 15, m >= 8, m > -8, m > -15], [0, 1, 2, 3], 4).astype(np.int8)


def scoring_class(total) -> np.ndarray:
    t = np.asarray(total, float)
    return np.select([t < 38, t <= 50], [0, 1], 2).astype(np.int8)


def team_script(script_home: np.ndarray, side: str) -> np.ndarray:
    """Flip a home-perspective script class to the team's own perspective (0 = team blowout win)."""
    return script_home if side == "h" else (4 - script_home).astype(np.int8)


def half_flip(half_margin_home, final_margin_home) -> np.ndarray:
    h = np.asarray(half_margin_home, float)
    f = np.asarray(final_margin_home, float)
    return (np.sign(h) != 0) & (np.sign(f) != np.sign(h))


def weights_of(labels: np.ndarray, k: int, w: np.ndarray | None = None) -> np.ndarray:
    w = np.ones(len(labels)) if w is None else np.asarray(w, float)
    p = np.bincount(labels, weights=w, minlength=k)[:k]
    return p / max(p.sum(), 1e-12)


def market_tilt(margin_home, total, target_margin, target_total, max_iter=60):
    """Exponential tilting w_i ∝ exp(a*m_i + b*t_i) so the weighted mean margin and total equal the market's.

    Minimum-KL re-weighting of the engine's own trials (each realization stays whole). Returns (weights, info).
    Newton on the convex dual; refuses (returns uniform weights, ok=False) if the target sits outside the trial
    range, because then no re-weighting of these trials can reach it without inventing outcomes.
    """
    X = np.column_stack([np.asarray(margin_home, float), np.asarray(total, float)])
    tgt = np.array([target_margin, target_total], float)
    n = len(X)
    if not np.all((X.min(0) < tgt) & (tgt < X.max(0))):
        return np.full(n, 1.0 / n), dict(ok=False, reason="target outside simulated range")
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    zt = (tgt - mu) / sd
    lam = np.zeros(2)
    for _ in range(max_iter):
        e = Z @ lam
        w = np.exp(e - e.max())
        w /= w.sum()
        m = w @ Z
        g = m - zt
        if np.abs(g).max() < 1e-6:
            break
        C = (Z - m).T @ ((Z - m) * w[:, None]) + 1e-9 * np.eye(2)
        step = np.linalg.solve(C, g)
        t = 1.0
        while t > 1e-4:
            e2 = Z @ (lam - t * step)
            w2 = np.exp(e2 - e2.max())
            w2 /= w2.sum()
            if np.abs(w2 @ Z - zt).max() < np.abs(g).max():
                break
            t /= 2
        lam = lam - t * step
    e = Z @ lam
    w = np.exp(e - e.max())
    w /= w.sum()
    ess = 1.0 / float((w ** 2).sum())
    return w, dict(ok=bool(np.abs(w @ Z - zt).max() < 1e-3), lam=lam.tolist(), ess=ess, ess_frac=ess / n)


def wquantile(x, q, w=None):
    x = np.asarray(x, float)
    if w is None:
        return np.quantile(x, q)
    o = np.argsort(x)
    cw = np.cumsum(np.asarray(w, float)[o])
    cw /= cw[-1]
    return np.interp(q, cw, x[o])


def sensitivity(x, threshold, env: np.ndarray, k: int, w=None, names=None) -> dict:
    """How much does P(x > threshold) depend on the game environment?"""
    x = np.asarray(x, float)
    w = np.ones(len(x)) / len(x) if w is None else np.asarray(w, float) / np.sum(w)
    ev = x > threshold
    p_env = np.bincount(env, weights=w, minlength=k)[:k]
    p_ev = float(w[ev].sum())
    cond = {}
    share = {}
    for s in range(k):
        m = env == s
        ws = w[m].sum()
        cond[s] = float(w[m & ev].sum() / ws) if ws > 0 else None
        share[s] = float(w[m & ev].sum() / p_ev) if p_ev > 0 else None
    heavy = [s for s in range(k) if p_env[s] >= MIN_ENV_WEIGHT and cond[s] is not None]
    span = (max(cond[s] for s in heavy) - min(cond[s] for s in heavy)) if len(heavy) >= 2 else 0.0
    narrow = [s for s in range(k) if p_env[s] < NARROW_MAX_WEIGHT and (share[s] or 0) > NARROW_MIN_SHARE]
    lab = (lambda s: names[s]) if names else (lambda s: s)
    return dict(p=p_ev, span=float(span), narrow=bool(narrow), narrow_env=[lab(s) for s in narrow],
                by_env={lab(s): dict(weight=float(p_env[s]), p_event=cond[s], share_of_event=share[s])
                        for s in range(k)})


def game_environments(z: dict, method: str = "dooe", w=None) -> dict:
    """Environment weights for one stored game (keys as written by engines.scenarios.trials)."""
    mh = z[f"{method}_h_points"] - z[f"{method}_a_points"]
    tot = z[f"{method}_h_points"] + z[f"{method}_a_points"]
    sc, so = script_class(mh), scoring_class(tot)
    out = dict(script=dict(zip(SCRIPTS, weights_of(sc, 5, w).round(4).tolist())),
               scoring=dict(zip(SCORING, weights_of(so, 3, w).round(4).tolist())))
    if method == "dooe" and "dooe_half_margin_home" in z:
        hf = half_flip(z["dooe_half_margin_home"], mh)
        ww = np.ones(len(mh)) / len(mh) if w is None else np.asarray(w) / np.sum(w)
        out["half_flip"] = float(ww[hf].sum())
    joint = weights_of(sc * 3 + so, 15, w)
    out["joint"] = {f"{SCRIPTS[i // 3]}|{SCORING[i % 3]}": round(float(p), 4) for i, p in enumerate(joint) if p > 0}
    return out
