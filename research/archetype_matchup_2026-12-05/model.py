"""Interaction model vs FanDuel, the rules (rules.py) and the PR 209 engine actions, on the same held-out lines.

    python3 research/archetype_matchup_2026-12-05/model.py   -> model_results.json, model_preds.csv
Two folds: fit wk8-10 -> score wk11-12, fit wk11-12 -> score wk8-10. Every graded number is out of sample.
Under bets only exist on two-sided lines (wk10-12).
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze import DEV, HELD, boot, dec  # noqa: E402
from eval_rules import calls  # noqa: E402

ARCH = ["ALPHA", "DEEP", "MID", "SHORT"]
NUM = ["lane_z", "d_pass_yds_pg", "d_pos_yds_pg", "d_pass_att_pg", "d_expl_rate", "db_out", "lb_out", "cov_fit", "total_line",
       "implied_tt", "team_fav", "dome", "avg_gap", "med_gap", "eg", "tshare", "adot", "catch_rate", "cv", "man_pct", "mofo_pct"]


def prep():
    m = pd.read_csv(HERE / "main_rows.csv")
    y = m[(m.market == "receiving_yards") & m.archetype.isin(ARCH)].copy()
    y = y.dropna(subset=["over", "lane_z"]).reset_index(drop=True)
    be_o = 1 / dec(y.over)
    be_u = np.where(y.under.notna(), 1 / dec(y.under.fillna(-110)), np.nan)
    y["nv"] = np.where(np.isnan(be_u), be_o - 0.024, be_o / (be_o + be_u))
    y["mkt"] = logit(np.clip(y.nv, 0.03, 0.97))
    y["avg_gap"] = (y.ypg - y.line) / y.line.clip(lower=10)
    y["med_gap"] = (y.med_g - y.line) / y.line.clip(lower=10)
    y["eg"] = ((y.engine_med - y.line) / y.line.clip(lower=10)).clip(-1, 1)
    y["o"] = (y.actual > y.line).astype(int)
    y["engine_action"] = np.where(y.eg >= .15, "STEP_UP", np.where(y.eg <= -.15, "FADE", np.where(y.eg.notna(), "AGREE", "NO_ENGINE")))
    y = calls(y)
    for a in ARCH:
        y["A_" + a] = (y.archetype == a).astype(float)
    return y


def design(df, med, sc=None):
    X = df[NUM].astype(float).fillna(med)
    if sc is None:
        sc = StandardScaler().fit(X)
    Z = pd.DataFrame(sc.transform(X), columns=NUM, index=df.index)
    cols = {"mkt": df.mkt}
    for a in ARCH:
        cols["A_" + a] = df["A_" + a]
        for c in NUM:                               # archetype x every feature
            cols[f"{a}*{c}"] = df["A_" + a] * Z[c]
    for c in NUM:
        cols[c] = Z[c]
    return pd.DataFrame(cols), sc


def fit_predict(tr, te):
    med = tr[NUM].median()
    Xtr, sc = design(tr, med)
    Xte, _ = design(te, med, sc)
    out = {}
    lr = LogisticRegression(C=0.05, max_iter=5000).fit(Xtr, tr.o)       # strongly regularised interactions
    out["logit_interactions"] = lr.predict_proba(Xte)[:, 1]
    g_cols = ["mkt"] + NUM + ["A_" + a for a in ARCH]
    gb = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=150, min_samples_leaf=30, l2_regularization=1.0,
                                        random_state=0).fit(tr[g_cols], tr.o)
    out["gbm"] = gb.predict_proba(te[g_cols])[:, 1]
    # market-anchored GBM: boosts only the residual from FanDuel's price (init = market log-odds via an offset feature trick)
    lr0 = LogisticRegression(C=1e6).fit(tr[["mkt"]], tr.o)
    out["market_refit"] = lr0.predict_proba(te[["mkt"]])[:, 1]
    return out


def grade_policy(df, side_col, label):
    """side_col: 'over' / 'under' / '' per row. Flat 1u at FanDuel main line prices."""
    rec = {}
    for side in ("over", "under"):
        d = df[df[side_col] == side]
        if side == "under":
            d = d[d.under.notna()]
        if len(d) == 0:
            rec[side] = {"n": 0}
            continue
        win = (d.actual > d.line) if side == "over" else (d.actual < d.line)
        prof = np.where(d.actual == d.line, 0, np.where(win, dec(d[side]) - 1, -1.0))
        rec[side] = {"n": int(len(d)), "hit": round(float(win.mean()), 3), "priced": round(float((1 / dec(d[side])).mean()), 3),
                     "roi": round(float(prof.mean()), 3), "roi_ci": boot(d.assign(_p=prof), lambda x: x._p.mean()) if len(d) >= 15 else None}
    allb = df[(df[side_col] == "over") | ((df[side_col] == "under") & df.under.notna())]
    if len(allb):
        w = np.where(allb[side_col] == "over", allb.actual > allb.line, allb.actual < allb.line)
        pr = np.where(w, dec(np.where(allb[side_col] == "over", allb.over, allb.under)) - 1, -1.0)
        rec["all_bets"] = {"n": int(len(allb)), "hit": round(float(w.mean()), 3), "roi": round(float(pr.mean()), 3),
                           "roi_ci": boot(allb.assign(_p=pr), lambda x: x._p.mean())}
    return rec


def main():
    y = prep()
    preds = []
    for tr_w, te_w in [(DEV, HELD), (HELD, DEV)]:
        tr, te = y[y.week.isin(tr_w)], y[y.week.isin(te_w)].copy()
        for k, v in fit_predict(tr, te).items():
            te["p_" + k] = v
        preds.append(te)
    P = pd.concat(preds)
    P["p_fanduel"] = P.nv
    R = {"n": int(len(P)), "logloss": {}, "brier": {}, "policies": {}}
    print(f"{len(P)} receiving-yards main lines, all scored out of sample")
    print("\n== Log loss (lower is better), held wk11-12 | dev wk8-10 | all ==")
    for k in ["p_fanduel", "p_market_refit", "p_logit_interactions", "p_gbm"]:
        p = np.clip(P[k], 1e-4, 1 - 1e-4)
        ll = -(P.o * np.log(p) + (1 - P.o) * np.log(1 - p))
        R["logloss"][k] = [round(float(ll[P.week.isin(HELD)].mean()), 4), round(float(ll[P.week.isin(DEV)].mean()), 4), round(float(ll.mean()), 4)]
        print(f"  {k:22s} {R['logloss'][k]}")

    # policies
    thr = 0.06
    for k in ["p_logit_interactions", "p_gbm"]:
        P[k + "_side"] = np.where(P[k] - P.nv >= thr, "over", np.where(P.nv - P[k] >= thr, "under", ""))
    P["rules_side"] = P.call.map({"UNDER_LEAN": "under", "OVER_LEAN": "over", "OVER_OK": "over", "SKIP_OVER": "", "AGREE": ""}).fillna("")
    P["engine_side"] = P.engine_action.map({"STEP_UP": "over", "FADE": "under"}).fillna("")
    P["all_over"] = "over"
    P["all_under"] = "under"
    print(f"\n== Betting policies at the main line (model: bet when it differs from FanDuel no-vig by {thr:.0%}+) ==")
    for col, lab in [("all_over", "every over"), ("all_under", "every under"), ("engine_side", "PR 209 engine actions (step up = over, fade = under)"),
                     ("rules_side", "tier x defense rules (rules.py)"), ("p_logit_interactions_side", "interaction logistic"),
                     ("p_gbm_side", "gradient boosting")]:
        R["policies"][lab] = {"all": grade_policy(P, col, lab), "held": grade_policy(P[P.week.isin(HELD)], col, lab),
                              "dev": grade_policy(P[P.week.isin(DEV)], col, lab)}
        a = R["policies"][lab]
        f = lambda s: (f"{s['hit']:.0%} n{s['n']} ROI {s['roi']:+.0%} {s.get('roi_ci')}" if s.get("n") else "-")
        print(f"  {lab:52s} over {f(a['all']['over'])} | under {f(a['all']['under'])}\n{'':56s}held: over {f(a['held']['over'])} | under {f(a['held']['under'])}")

    # by archetype / defense tier for the best policies
    P["def_tier"] = pd.cut(P.d_pass_yds_pg, [0, 215, 250, 999], labels=["stingy (<215 pass yds/g)", "middle", "leaky (250+)"])
    R["by_tier"] = {}
    print("\n== Over hit at main by archetype x defense tier (all out of sample rows) ==")
    t = P.groupby(["archetype", "def_tier"], observed=True).apply(lambda g: f"{g.o.mean():.0%} n{len(g)} (priced {g.nv.mean():.0%})",
                                                                     include_groups=False).unstack()
    print(t)
    R["by_tier"]["over_hit"] = t.to_dict()
    for col in ["rules_side", "p_gbm_side", "p_logit_interactions_side", "engine_side"]:
        R["by_tier"][col] = {}
        for (a, dtier), g in P.groupby(["archetype", "def_tier"], observed=True):
            R["by_tier"][col][f"{a}|{dtier}"] = grade_policy(g, col, "")
    # what the GBM leans on
    tr = y
    g_cols = ["mkt"] + NUM + ["A_" + a for a in ARCH]
    from sklearn.inspection import permutation_importance
    gb = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=150, min_samples_leaf=30, l2_regularization=1.0,
                                        random_state=0).fit(tr[g_cols], tr.o)
    imp = permutation_importance(gb, tr[g_cols], tr.o, n_repeats=10, random_state=0, scoring="neg_log_loss")
    R["gbm_importance_in_sample"] = dict(sorted(zip(g_cols, imp.importances_mean.round(4)), key=lambda x: -x[1]))
    print("\nGBM permutation importance (in-sample, all weeks):", list(R["gbm_importance_in_sample"].items())[:10])
    P.to_csv(HERE / "model_preds.csv", index=False)
    json.dump(R, open(HERE / "model_results.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
