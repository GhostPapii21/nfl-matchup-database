"""Non-mechanistic team-volume baselines and benchmarks (all fitted on team-games before cutoff).

  league   climatology: empirical distribution of the metric over the last 400 days (every team)
  team     team EWMA mean (alpha .2, current + prior season) + empirical league residual distribution
  V1       opponent-adjusted volume: log y = b'x + u_off + v_def + e  (x = intercept, offense spread, game total),
           ridge (hierarchical-shrinkage) team-season effects, decay-weighted; predictive = mu * exp(resampled e)
  V2       V1 for plays and possessions + game-level coaching split: dropbacks ~ plays x p_db,
           logit p_db = c'x + u_coach + v_def + e2 ; targets ~ dropbacks x p_tgt (QB/team rate) ; designed =
           plays - dropbacks - kneels/spikes (league rate). Script context enters through the spread.
Possession-count benchmark (Eq A): Poisson, negative binomial, discretised normal and a double-Poisson style
under-dispersed fit are compared by out-of-sample log score in the walk-forward report.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import nbinom, norm, poisson

from . import data as D
from .glm import make_group, ridge_effects
from .models import decay_w

METRICS = ("possessions", "plays", "dropbacks", "targets", "pass_att", "sacks", "scrambles", "designed",
           "third_att", "third_conv", "rz_poss", "off_td", "top_sec")


def _ols(X, y, w):
    W = np.sqrt(w)[:, None]
    b, *_ = np.linalg.lstsq(X * W, y * W[:, 0], rcond=None)
    return b


class CountModels:
    def __init__(self, cutoff: str, half_life=300.0, lam=8.0, window_days=800):
        since = (pd.Timestamp(cutoff) - pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")
        tg = D.team_games(cutoff, since)
        tg = tg[tg.plays > 20].copy()
        self.tg = tg
        self.cutoff = cutoff
        w = decay_w(tg.game_date.values, cutoff, half_life)
        self.w = w
        recent = tg.game_date >= (pd.Timestamp(cutoff) - pd.Timedelta(days=400)).strftime("%Y-%m-%d")
        self.clim = {m: tg.loc[recent, m].values.astype(float) for m in METRICS}
        tg["off_k"] = tg.posteam + "_" + tg.season.astype(str)
        tg["def_k"] = tg.defteam + "_" + tg.season.astype(str)
        X = self._X(tg.off_spread.fillna(0).values, tg.total_line.fillna(44).values)
        self.v1 = {}
        for m in METRICS:
            y = np.log(np.clip(tg[m].values.astype(float), 0.5, None) + 1.0)
            b = _ols(X, y, w)
            r = y - X @ b
            groups = [make_group("off", tg.off_k.values, (0,), lam), make_group("def", tg.def_k.values, (0,), lam)]
            mu0, eff = ridge_effects(r, groups, w, lam=lam)
            fit = X @ b + mu0
            for gname in ("off", "def"):
                lv, u = eff[gname]
                mp = dict(zip(lv, u))
                fit = fit + tg[f"{gname}_k"].map(mp).fillna(0).values
            res = y - fit
            self.v1[m] = dict(b=b, mu0=mu0, off=dict(zip(*eff["off"])), dfn=dict(zip(*eff["def"])), res=res)
        # team EWMA means
        self.team_mean = {}
        for m in METRICS:
            s = tg.sort_values("game_date").groupby("posteam")[m].apply(lambda x: x.astype(float).ewm(alpha=0.2).mean().iloc[-1])
            self.team_mean[m] = s.to_dict()
        lg = {m: float(np.average(tg[m], weights=w)) for m in METRICS}
        self.league = lg
        self.team_res = {m: (tg[m].values - tg.groupby("posteam")[m].transform(lambda x: x.astype(float).ewm(alpha=0.2).mean().shift().fillna(lg[m])).values) for m in METRICS}
        # V2 game-level coaching split
        db_rate = (tg.dropbacks / tg.plays.clip(lower=1)).clip(0.05, 0.95)
        z = np.log(db_rate / (1 - db_rate))
        b2 = _ols(X, z.values, w)
        r2 = z.values - X @ b2
        groups = [make_group("coach", tg.coach.astype(str).values, (0,), lam), make_group("def", tg.def_k.values, (0,), lam)]
        mu2, eff2 = ridge_effects(r2, groups, w, lam=lam)
        fit2 = X @ b2 + mu2 + tg.coach.astype(str).map(dict(zip(*eff2["coach"]))).fillna(0).values + \
            tg.def_k.map(dict(zip(*eff2["def"]))).fillna(0).values
        self.v2 = dict(b=b2, mu0=mu2, coach=dict(zip(*eff2["coach"])), dfn=dict(zip(*eff2["def"])), res=z.values - fit2)
        tr = (tg.targets / tg.dropbacks.clip(lower=1)).clip(0.3, 0.99)
        self.tgt_rate = (tg.assign(tr=tr).groupby("off_k").apply(lambda d: (d.tr * d.dropbacks).sum() + 40 * float(np.average(tr, weights=w)), include_groups=False)
                         / (tg.groupby("off_k").dropbacks.sum() + 40)).to_dict()
        self.tgt_rate_lg = float(np.average(tr, weights=w))
        self.other_rate = float(np.average((tg.kneels + tg.spikes) / tg.plays.clip(lower=1), weights=w))

    @staticmethod
    def _X(spread, total):
        spread, total = np.atleast_1d(spread).astype(float), np.atleast_1d(total).astype(float)
        return np.column_stack([np.ones(len(spread)), spread / 7.0, (total - 44.0) / 7.0, (spread / 7.0) ** 2])

    def sample(self, method, team, opp, season, coach, spread, total, n, rng):
        """Draws [n] for every metric (dict). spread = offense-perspective (positive = favoured)."""
        X = self._X(spread, total)
        out = {}
        if method == "league":
            for m in METRICS:
                out[m] = rng.choice(self.clim[m], n)
            return out
        if method == "team":
            for m in METRICS:
                mu = self.team_mean[m].get(team, self.league[m])
                out[m] = np.clip(mu + rng.choice(self.team_res[m], n), 0, None)
            return out
        ok, dk = f"{team}_{season}", f"{opp}_{season}"
        for m in METRICS:
            v = self.v1[m]
            eta = float((X @ v["b"])[0] + v["mu0"] + v["off"].get(ok, 0.0) + v["dfn"].get(dk, 0.0))
            out[m] = np.clip(np.exp(eta + rng.choice(v["res"], n)) - 1.0, 0, None)
        if method == "V2":
            v = self.v2
            eta = float((X @ v["b"])[0] + v["mu0"] + v["coach"].get(str(coach), 0.0) + v["dfn"].get(dk, 0.0))
            p = 1 / (1 + np.exp(-(eta + rng.choice(v["res"], n))))
            plays = np.round(out["plays"]).astype(int)
            db = rng.binomial(plays, np.clip(p, 0.01, 0.99))
            tr = self.tgt_rate.get(ok, self.tgt_rate_lg)
            out["dropbacks"] = db.astype(float)
            out["targets"] = rng.binomial(db, tr).astype(float)
            oth = rng.binomial(plays - db, self.other_rate)
            out["designed"] = (plays - db - oth).astype(float)
        return out


# ------------------------------------------------------------------------- Eq A possession-count benchmark
def possession_benchmark(cm: CountModels, rows: pd.DataFrame) -> pd.DataFrame:
    """Out-of-sample log score of count families for possessions, all sharing the V1 mean."""
    v = cm.v1["possessions"]
    res = v["res"]
    tg = cm.tg
    X = cm._X(tg.off_spread.fillna(0).values, tg.total_line.fillna(44).values)
    mu_tr = np.exp(X @ v["b"] + v["mu0"] + tg.posteam.add("_" + tg.season.astype(str)).map(v["off"]).fillna(0).values +
                   tg.defteam.add("_" + tg.season.astype(str)).map(v["dfn"]).fillna(0).values) - 1
    y_tr = tg.possessions.values.astype(float)
    var_ratio = float(np.mean((y_tr - mu_tr) ** 2) / np.mean(mu_tr))   # <1 means under-dispersed
    sd = float(np.std(y_tr - mu_tr))
    out = []
    for r in rows.itertuples(index=False):
        Xr = cm._X(r.off_spread if np.isfinite(r.off_spread) else 0.0, r.total_line if np.isfinite(r.total_line) else 44.0)
        mu = float(np.exp((Xr @ v["b"])[0] + v["mu0"] + v["off"].get(f"{r.posteam}_{r.season}", 0) + v["dfn"].get(f"{r.defteam}_{r.season}", 0)) - 1)
        y = int(r.possessions)
        k = max(mu ** 2 / max(mu * var_ratio - mu, 1e-3), 1e-3) if var_ratio > 1 else 1e6
        p_pois = poisson.pmf(y, mu)
        p_nb = nbinom.pmf(y, k, k / (k + mu)) if var_ratio > 1 else p_pois
        p_dn = norm.cdf(y + 0.5, mu, sd) - norm.cdf(y - 0.5, mu, sd)
        # under-dispersed: binomial with fixed N = 20 and p = mu/20 matched to the variance ratio approximately
        Nb = max(int(round(mu / max(1 - var_ratio, 0.05))), y + 1)
        from scipy.stats import binom
        p_bin = binom.pmf(y, Nb, min(mu / Nb, 0.999))
        out.append(dict(game_id=r.game_id, team=r.posteam, y=y, mu=mu, var_ratio_train=var_ratio,
                        ls_poisson=-np.log(max(p_pois, 1e-12)), ls_negbin=-np.log(max(p_nb, 1e-12)),
                        ls_discrete_normal=-np.log(max(p_dn, 1e-12)), ls_binomial=-np.log(max(p_bin, 1e-12))))
    return pd.DataFrame(out)
