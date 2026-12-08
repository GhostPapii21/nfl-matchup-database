"""Small, dependency-free (numpy + scipy) penalised GLMs used by DOOE.

mlogit: multinomial logit with dense class-specific coefficients plus ridge-shrunk group (random-effect style)
offsets that act on a chosen subset of classes. Ridge on a group effect is the MAP of a Normal(0, 1/lam) random
effect, i.e. hierarchical shrinkage with a fixed variance; lam is selected chronologically (see models.tune).

    eta[n, k] = X[n] @ W[k] + sum_g U_g[idx_g[n], k in classes_g]          (class 0 is the reference, eta=0)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp


@dataclass
class Group:
    name: str
    idx: np.ndarray            # [n] int, -1 = no level
    levels: list               # level labels
    classes: tuple             # classes (>=1) the effect enters
    lam: float = 20.0


@dataclass
class MLogit:
    K: int
    W: np.ndarray = None                      # [K, p]
    U: dict = field(default_factory=dict)     # name -> [n_levels, len(classes)]
    groups_meta: dict = field(default_factory=dict)  # name -> (levels, classes)
    nll: float = float("nan")
    n: int = 0

    def eta(self, X, gidx: dict | None = None):
        e = X @ self.W.T
        for nm, (levels, cls) in self.groups_meta.items():
            if not gidx or nm not in gidx:
                continue
            ix = np.asarray(gidx[nm])
            ok = ix >= 0
            if ok.any():
                e[np.ix_(ok, list(cls))] += self.U[nm][ix[ok]]
        e[:, 0] = 0.0
        return e

    def proba(self, X, gidx=None, offset=None):
        e = self.eta(X, gidx)
        if offset is not None:
            e = e + offset
        e -= e.max(1, keepdims=True)
        p = np.exp(e)
        return p / p.sum(1, keepdims=True)

    def level_index(self, name, labels):
        levels = self.groups_meta[name][0]
        m = {l: i for i, l in enumerate(levels)}
        return np.array([m.get(l, -1) for l in np.atleast_1d(labels)], dtype=np.int64)

    def effect(self, name, label, cls_pos=0):
        i = self.level_index(name, [label])[0]
        return 0.0 if i < 0 else float(self.U[name][i, cls_pos])


def fit_mlogit(X, y, K, groups: list | None = None, w=None, lam_dense=1e-2, maxiter=400) -> MLogit:
    X = np.asarray(X, float)
    y = np.asarray(y, int)
    n, p = X.shape
    w = np.ones(n) if w is None else np.asarray(w, float)
    groups = groups or []
    Y = np.zeros((n, K))
    Y[np.arange(n), y] = 1.0
    sizes = [(K - 1) * p] + [len(g.levels) * len(g.classes) for g in groups]
    offs = np.cumsum([0] + sizes)

    def unpack(th):
        W = np.zeros((K, p))
        W[1:] = th[:offs[1]].reshape(K - 1, p)
        U = [th[offs[i + 1]:offs[i + 2]].reshape(len(g.levels), len(g.classes)) for i, g in enumerate(groups)]
        return W, U

    pen = np.ones(p)
    pen[0] = 0.0  # unpenalised intercept

    def f(th):
        W, U = unpack(th)
        e = X @ W.T
        for g, u in zip(groups, U):
            ok = g.idx >= 0
            e[np.ix_(ok, list(g.classes))] += u[g.idx[ok]]
        lse = logsumexp(e, axis=1)
        ll = (w * ((e * Y).sum(1) - lse)).sum()
        P = np.exp(e - lse[:, None])
        G = w[:, None] * (P - Y)
        gW = (G[:, 1:].T @ X) + lam_dense * W[1:] * pen
        val = -ll + 0.5 * lam_dense * ((W[1:] ** 2) * pen).sum()
        grads = [gW.ravel()]
        for g, u in zip(groups, U):
            gu = np.zeros_like(u)
            ok = g.idx >= 0
            np.add.at(gu, g.idx[ok], G[np.ix_(ok, list(g.classes))])
            gu += g.lam * u
            val += 0.5 * g.lam * (u ** 2).sum()
            grads.append(gu.ravel())
        return val, np.concatenate(grads)

    th0 = np.zeros(offs[-1])
    # intercepts at marginal log-odds for faster convergence
    freq = (Y * w[:, None]).sum(0) + 1.0
    th0[:offs[1]].reshape(K - 1, p)[:, 0] = np.log(freq[1:] / freq[0])
    r = minimize(f, th0, jac=True, method="L-BFGS-B", options={"maxiter": maxiter})
    W, U = unpack(r.x)
    m = MLogit(K=K, W=W, U={g.name: u for g, u in zip(groups, U)},
               groups_meta={g.name: (list(g.levels), tuple(g.classes)) for g in groups}, nll=float(r.fun), n=n)
    return m


def make_group(name, labels, classes, lam, min_count=1, w=None):
    labels = np.asarray(labels, dtype=object)
    ok = np.array([l is not None and l == l and l != "" for l in labels])
    lv, cnt = np.unique(labels[ok].astype(str), return_counts=True)
    lv = [l for l, c in zip(lv, cnt) if c >= min_count]
    m = {l: i for i, l in enumerate(lv)}
    idx = np.array([m.get(str(l), -1) if o else -1 for l, o in zip(labels, ok)], dtype=np.int64)
    return Group(name, idx, lv, tuple(classes), lam)


def mlogit_logloss(model: MLogit, X, y, gidx=None, w=None):
    P = model.proba(X, gidx)
    y = np.asarray(y, int)
    ll = -np.log(np.clip(P[np.arange(len(y)), y], 1e-12, None))
    return float(np.average(ll, weights=w))


def ridge_effects(y, groups: list, w=None, lam=50.0, iters=30):
    """Additive Gaussian ridge y = mu + sum_g u_g[idx]; backfitting. Returns mu, {name: (levels, effects)}."""
    y = np.asarray(y, float)
    w = np.ones(len(y)) if w is None else np.asarray(w, float)
    mu = np.average(y, weights=w)
    U = {g.name: np.zeros(len(g.levels)) for g in groups}
    for _ in range(iters):
        fit = np.full(len(y), mu)
        for g in groups:
            ok = g.idx >= 0
            fit[ok] += U[g.name][g.idx[ok]]
        for g in groups:
            ok = g.idx >= 0
            r = y - fit
            r[ok] += U[g.name][g.idx[ok]]
            num = np.bincount(g.idx[ok], weights=(w * r)[ok], minlength=len(g.levels))
            den = np.bincount(g.idx[ok], weights=w[ok], minlength=len(g.levels)) + lam
            new = num / den
            fit[ok] += new[g.idx[ok]] - U[g.name][g.idx[ok]]
            U[g.name] = new
        mu = np.average(y - (fit - mu), weights=w)
    return mu, {g.name: (list(g.levels), U[g.name]) for g in groups}
