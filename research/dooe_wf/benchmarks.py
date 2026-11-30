"""Eq A possession-count family benchmark and Eq C third-down conversion benchmark, chronological walk-forward.

Every model is fitted on data strictly before each week's cutoff (the same cutoffs the DOOE walk-forward uses) and
scored on that week's games. Development block 2025 weeks 10-18, final evaluation block 2026 weeks 4-12.

    PYTHONPATH=. python research/dooe_wf/benchmarks.py --out runs/dooe_wf/benchmarks.json
"""
import argparse, json, os
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from engines.dooe import data as D
from engines.dooe.counts import CountModels, possession_benchmark

BLOCKS = {"development_2025_w10_18": [(2025, w) for w in range(10, 19)],
          "evaluation_2026_w4_12": [(2026, w) for w in range(4, 13)]}


def third_features(x):
    lt = np.log1p(np.clip(x.ydstogo.values.astype(float), 1, 40))
    return np.column_stack([np.ones(len(x)), lt, lt ** 2, x.ydstogo.values <= 1, x.yardline_100.values / 100,
                            x.yardline_100.values <= 10])


def fit_third(tr, lam_team=40.0):
    """Logistic on distance/field position + ridge offense and defense season effects (hierarchical shrinkage)."""
    X = third_features(tr)
    y = tr.conv.values.astype(float)
    off = (tr.posteam + "_" + tr.season.astype(str)).values
    dfn = (tr.defteam + "_" + tr.season.astype(str)).values
    uo, io = np.unique(off, return_inverse=True)
    ud, idd = np.unique(dfn, return_inverse=True)
    k = X.shape[1]

    def f(th):
        b, a, c = th[:k], th[k:k + len(uo)], th[k + len(uo):]
        eta = X @ b + a[io] + c[idd]
        p = expit(eta)
        ll = -(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)).sum()
        r = y - p
        g = np.concatenate([-(X.T @ r), -np.bincount(io, r, len(uo)) + a / lam_team,
                            -np.bincount(idd, r, len(ud)) + c / lam_team])
        return ll + 0.5 * (a @ a + c @ c) / lam_team, g

    th = minimize(f, np.zeros(k + len(uo) + len(ud)), jac=True, method="L-BFGS-B").x
    return dict(b=th[:k], off=dict(zip(uo, th[k:k + len(uo)])), dfn=dict(zip(ud, th[k + len(uo):])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    p = D.plays()
    third = p[(p.down == 3) & p.off_play & p.posteam.notna()].copy()
    third["conv"] = (third.third_down_converted.fillna(0) == 1)
    out = {"definitions": {
        "possession_benchmark": "log score of observed possessions under Poisson / negative binomial / discretised "
                                "normal / binomial with a shared V1 mean (Eq A); var_ratio_train < 1 = under-dispersed",
        "third_down": "play-level P(convert | 3rd down snap) scored by Brier and log loss; league = distance-bucket "
                      "rates over the trailing 800 days; model = logistic + ridge offense/defense season effects"}}
    for blk, weeks in BLOCKS.items():
        pb, td = [], []
        for season, wk in weeks:
            wkg = p[(p.season == season) & (p.week == wk)]
            if not len(wkg):
                continue
            cut = wkg.game_date.min()
            since = (pd.Timestamp(cut) - pd.Timedelta(days=800)).strftime("%Y-%m-%d")
            rows = D.team_games(games=set(wkg.game_id))
            if not len(rows):
                continue
            cm = CountModels(cut)
            r = possession_benchmark(cm, rows)
            r["season"], r["week"] = season, wk
            pb.append(r)
            tr = third[(third.game_date < cut) & (third.game_date >= since)]
            te = third[(third.season == season) & (third.week == wk)]
            bucket = lambda x: pd.cut(x.ydstogo, [0, 1, 2, 3, 5, 7, 10, 15, 99]).astype(str)
            lg = tr.groupby(bucket(tr)).conv.mean()
            p_lg = bucket(te).map(lg).fillna(tr.conv.mean()).values
            m = fit_third(tr)
            eta = third_features(te) @ m["b"] + (te.posteam + "_" + te.season.astype(str)).map(m["off"]).fillna(0).values \
                + (te.defteam + "_" + te.season.astype(str)).map(m["dfn"]).fillna(0).values
            td.append(pd.DataFrame(dict(season=season, week=wk, y=te.conv.values.astype(float), p_league=p_lg,
                                        p_model=expit(eta), p_const=tr.conv.mean())))
            print(blk, season, wk, len(r), len(te), flush=True)
        pb = pd.concat(pb)
        td = pd.concat(td)
        ls = {c: float(pb[c].mean()) for c in ("ls_poisson", "ls_negbin", "ls_discrete_normal", "ls_binomial")}
        diff = pb.ls_discrete_normal.values - pb.ls_poisson.values
        rng = np.random.default_rng(7)
        bs = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)]
        res3 = {}
        for c in ("p_const", "p_league", "p_model"):
            q = np.clip(td[c].values, 1e-6, 1 - 1e-6)
            res3[c] = dict(brier=float(((q - td.y) ** 2).mean()),
                           logloss=float(-(td.y * np.log(q) + (1 - td.y) * np.log(1 - q)).mean()))
        d3 = ((td.p_model - td.y) ** 2 - (td.p_league - td.y) ** 2).values
        bs3 = [d3[rng.integers(0, len(d3), len(d3))].mean() for _ in range(2000)]
        out[blk] = dict(
            possessions=dict(n=int(len(pb)), mean_log_score=ls, var_ratio_train=float(pb.var_ratio_train.mean()),
                             obs_var_over_mean=float(pb.y.var() / pb.y.mean()),
                             discrete_normal_minus_poisson=dict(mean=float(diff.mean()),
                                                                ci90=[float(np.quantile(bs, .05)), float(np.quantile(bs, .95))]),
                             negbin_note="negative binomial collapses to Poisson when the training var/mean < 1"),
            third_down=dict(n=int(len(td)), **res3, actual_rate=float(td.y.mean()),
                            brier_model_minus_league=dict(mean=float(d3.mean()),
                                                          ci90=[float(np.quantile(bs3, .05)), float(np.quantile(bs3, .95))])))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "definitions"}, indent=1))


if __name__ == "__main__":
    main()
