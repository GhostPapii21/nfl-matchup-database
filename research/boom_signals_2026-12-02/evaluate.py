"""Do public "boom" signals add anything to the engines' ceiling probabilities?

For each market (rec 90+, rush 100+, and the lower 70/80 rungs) fit
    logit P(hit) = a + b*logit(engine p) [+ c*z(feature)]
on one split and score the other (both directions: dev=2025 wk10-18 -> eval=2026 wk4-12, and back).
Report Brier / log loss deltas vs the recalibration-only model, with a paired game bootstrap 90% CI.
Research only; nothing here changes any engine.
"""
import json
import os
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
REC = ["deep_rate", "adot", "expl_per_tgt", "yacoe", "ay_share", "tgt_share", "wopr", "rec_cv", "ymax",
       "implied_tt", "team_spread", "total_line_f", "opp_pass_expl", "deep_x_opp"]
RUSH = ["breakaway", "expl10", "rush_cv", "cmean", "implied_tt", "team_spread", "total_line_f",
        "opp_rush_expl", "opp_rush_b15", "brk_x_opp"]
B = 2000
rng = np.random.default_rng(7)


def lg(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def design(d, pcol, feats, mu, sd):
    X = [lg(d[pcol].values)]
    for f in feats:
        X.append(((d[f] - mu[f]) / sd[f]).fillna(0).values)
    return np.column_stack(X)


def fit_score(tr, te, pcol, ycol, feats):
    mu = tr[feats].mean() if feats else {}
    sd = tr[feats].std() if feats else {}
    m = LogisticRegression(C=1e4, max_iter=2000).fit(design(tr, pcol, feats, mu, sd), tr[ycol])
    p = m.predict_proba(design(te, pcol, feats, mu, sd))[:, 1]
    return p, m.coef_[0]


def losses(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return (p - y) ** 2, -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(te, a, b):
    """paired game bootstrap of mean(a-b)"""
    g = te.game_id.values
    ug = np.unique(g)
    idx = {k: np.where(g == k)[0] for k in ug}
    diff = a - b
    sums = np.array([diff[idx[k]].sum() for k in ug])
    cnts = np.array([len(idx[k]) for k in ug])
    stats = []
    for _ in range(B):
        s = rng.integers(0, len(ug), len(ug))
        stats.append(sums[s].sum() / cnts[s].sum())
    return float(diff.mean()), float(np.percentile(stats, 5)), float(np.percentile(stats, 95))


def main():
    d = pd.read_parquet(os.path.join(HERE, "features.parquet"))
    out = {}
    for market, feats in [("rec_yds", REC), ("rush_yds", RUSH)]:
        dm = d[d.market == market].copy()
        for pcol, ycol, label in [("ens_pT", "hit", "T"), ("ens_pT2", "hit2", "T2")]:
            if market == "rush_yds":
                pcol = pcol.replace("ens", "mc")  # rush ceiling uses sim_v7 mc (spatial not priced at 100)
            for tr_s, te_s in [("dev", "eval"), ("eval", "dev")]:
                tr, te = dm[dm.split == tr_s], dm[dm.split == te_s]
                y = te[ycol].values
                raw_b, raw_l = losses(y, te[pcol].values)
                p0, c0 = fit_score(tr, te, pcol, ycol, [])
                b0, l0 = losses(y, p0)
                key = f"{market}|{label}|{tr_s}->{te_s}"
                res = {"n": int(len(te)), "hits": int(y.sum()), "raw_brier": float(raw_b.mean()), "recal_brier": float(b0.mean()),
                       "raw_ll": float(raw_l.mean()), "recal_ll": float(l0.mean()), "recal_slope": float(c0[0]),
                       "recal_vs_raw_ll": boot(te, l0, raw_l), "features": {}}
                for f in feats:
                    p1, c1 = fit_score(tr, te, pcol, ycol, [f])
                    b1, l1 = losses(y, p1)
                    res["features"][f] = {"coef": float(c1[1]), "d_brier": boot(te, b1, b0), "d_ll": boot(te, l1, l0)}
                # all features together
                p2, c2 = fit_score(tr, te, pcol, ycol, feats)
                b2, l2 = losses(y, p2)
                res["all"] = {"d_brier": boot(te, b2, b0), "d_ll": boot(te, l2, l0)}
                # "Coker" games: hits the engine had under 10%
                miss = (te[pcol].values < 0.10) & (y == 1)
                res["low_p_hits"] = {"n": int(miss.sum()), "raw_mean_p": float(te[pcol].values[miss].mean()) if miss.any() else None,
                                     "recal_mean_p": float(p0[miss].mean()) if miss.any() else None,
                                     "all_feat_mean_p": float(p2[miss].mean()) if miss.any() else None}
                out[key] = res
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    # print compact table
    for k, r in out.items():
        print(f"\n== {k} n={r['n']} hits={r['hits']} raw ll {r['raw_ll']:.4f} recal ll {r['recal_ll']:.4f} slope {r['recal_slope']:.2f} "
              f"recal-raw {r['recal_vs_raw_ll'][0]:+.4f} [{r['recal_vs_raw_ll'][1]:+.4f},{r['recal_vs_raw_ll'][2]:+.4f}]")
        for f, v in r["features"].items():
            dl = v["d_ll"]
            flag = " <== helps" if dl[2] < 0 else (" (hurts)" if dl[1] > 0 else "")
            print(f"  {f:14s} coef {v['coef']:+.2f}  dLL {dl[0]:+.4f} [{dl[1]:+.4f},{dl[2]:+.4f}]  dBrier {v['d_brier'][0]:+.5f}{flag}")
        a = r["all"]["d_ll"]
        print(f"  ALL            dLL {a[0]:+.4f} [{a[1]:+.4f},{a[2]:+.4f}]  low-p hits {r['low_p_hits']}")


if __name__ == "__main__":
    main()
