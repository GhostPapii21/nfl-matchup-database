"""Scoring for the learner: does learning from past misses help OUT OF SAMPLE?"""
from __future__ import annotations

import numpy as np
import pandas as pd

RNG = np.random.default_rng(11)


def boot_ci(df, stat, by="game_id", n=1000):
    games = df[by].unique()
    if len(games) < 5:
        return (np.nan, np.nan)
    grp = {g: d for g, d in df.groupby(by)}
    vals = []
    for _ in range(n):
        pick = RNG.choice(games, len(games))
        vals.append(stat(pd.concat([grp[g] for g in pick])))
    return tuple(np.percentile(vals, [2.5, 97.5]))


def mae_gain(d):
    """Positive = adjusted projection is closer to what happened than the raw engine."""
    return float((d.actual - d.proj_med).abs().mean() - (d.actual - d.adj_med).abs().mean())


def brier(p, y):
    m = p.notna() & y.notna()
    return float(((p[m] - y[m]) ** 2).mean()) if m.any() else np.nan


def score_market(d: pd.DataFrame, ci=True) -> dict:
    out = dict(n=len(d), games=d.game_id.nunique())
    if d.market.iloc[0] == "anytime_td":
        out.update(brier_raw=brier(d.proj_med, d.actual), brier_adj=brier(d.adj_med, d.actual),
                   base_rate=float(d.actual.mean()))
        out["gain"] = out["brier_raw"] - out["brier_adj"]
        if ci:
            out["gain_ci"] = boot_ci(d, lambda x: brier(x.proj_med, x.actual) - brier(x.adj_med, x.actual))
        return out
    out.update(mae_raw=float((d.actual - d.proj_med).abs().mean()), mae_adj=float((d.actual - d.adj_med).abs().mean()))
    out["gain"] = out["mae_raw"] - out["mae_adj"]
    if ci:
        out["gain_ci"] = boot_ci(d, mae_gain)
    L = d[d.line.notna() & d.over_hit.notna()]
    if len(L) and "adj_p_over" in d:
        side_raw = np.where(L.p_over >= .5, L.over_hit, 1 - L.over_hit)
        side_adj = np.where(L.adj_p_over >= .5, L.over_hit, 1 - L.over_hit)
        out.update(n_line=len(L), mae_book=float((L.actual - L.line).abs().mean()),
                   mae_raw_lined=float((L.actual - L.proj_med).abs().mean()),
                   mae_adj_lined=float((L.actual - L.adj_med).abs().mean()),
                   side_hit_raw=float(side_raw.mean()), side_hit_adj=float(side_adj.mean()),
                   brier_book=brier(L.nv_over, L.over_hit), brier_raw=brier(L.p_over, L.over_hit),
                   brier_adj=brier(L.adj_p_over, L.over_hit), over_rate=float(L.over_hit.mean()))
    return out


def coef_stability(C: pd.DataFrame, feats) -> pd.DataFrame:
    rows = []
    for (mk), g in C.groupby("market"):
        g = g[g.ord >= 202604]
        for f in feats:
            if f not in g or g[f].abs().sum() == 0:
                continue
            s = np.sign(g[f])
            rows.append(dict(market=mk, feature=f, refits=len(g), mean_coef=float(g[f].mean()),
                             last_coef=float(g[f].iloc[-1]), same_sign_share=float(max((s > 0).mean(), (s < 0).mean()))))
    return pd.DataFrame(rows)
