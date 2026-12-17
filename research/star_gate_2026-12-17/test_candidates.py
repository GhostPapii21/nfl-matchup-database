"""Which candidate inputs improve the 80-yard receiver star model? (WR/TE, 2022 to 2026 Week 14)

Base model = the live one: logistic on [l_tgt, l_yds, implied, team_pass, l_ex, g80_pg] for hit80 (receiving yards >= 80).
Every candidate is added alone to the base model and judged on the SAME rows as the base (rows where the candidate exists).

Pre-set bar, written before any result was seen (the repo's rule from research/star_review_2026-11-23, plus two guards):
  A. the candidate's coefficient has |z| >= 2 when fitted on 2022-2024;
  B. held-out 2025-2026 (weights fitted on 2022-2024 only): log loss AND Brier both improve;
  C. forward by season (fit on all earlier seasons, test 2023, 2024, 2025, 2026): log loss improves in at least 3 of 4;
  D. paired bootstrap over game weeks: the 95% interval of the held-out log-loss gain excludes zero.
  KEEP = A and B and C and D.  PROMISING = A and B and C but not D.  Everything else is dropped.
With about 30 candidates, one or two will pass A by chance, which is why C and D are required.
Also run: drop-one tests of the six base inputs, a joint model of the kept candidates, and the star record before and after.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as FT  # noqa: E402

BASE = FT.BASE
TRAIN, TEST = (2022, 2023, 2024), (2025, 2026)
RNG = np.random.default_rng(20261217)
CANDIDATES = {
    # from the pasted challengers and the star-review follow-ups
    "adot": "average depth of target", "deep_rate": "share of targets 20+ air yards (deep share)",
    "air_share": "share of team air yards", "ex20_rate": "his rate of 20+ yard catches per target",
    "ex30_rate": "his rate of 30+ yard catches per target", "ex20_l3": "20+ yard catches, last 3 games",
    "hist80": "share of prior games over 100 yards", "yds_l3_ratio": "last-3 yards vs season average (form)",
    "ngs_sep": "NGS average separation", "ngs_cushion": "NGS average cushion", "ngs_yac_ae": "NGS yards after catch over expected",
    "ngs_air_share": "NGS share of intended air yards",
    "opp_pressure": "opponent's rate of sacks+hits per dropback", "opp_blitz": "opponent's blitz rate (FTN)",
    "own_pace": "team plays per game", "opp_pace": "opponent plays per game", "game_pace": "own + opponent pace",
    "team_pass_epa": "team pass EPA per dropback (drive-sustain proxy)", "team_fd_rate": "team first-down rate per dropback",
    "team_db_pg": "team dropbacks per game",
    "opp_ypa": "opponent pass yards per attempt vs league", "opp_pos_ypg": "opponent yards a game to his position",
    "is_te": "tight end", "windy": "wind 15+ mph outdoors", "cold": "32 F or colder outdoors", "qb_new": "starting QB changed",
    "share_same_qb": "target share with this QB",
    "deep_x_opp20": "deep share x opponent 20+ allowance", "deep_x_press": "deep share x opponent pressure",
    "air_x_opp20": "air share x opponent 20+ allowance", "ex20_x_opp20": "his 20+ rate x opponent 20+ allowance",
    "sep_x_deep": "separation x deep share",
}
DROP_ONE = BASE


def fit(tr, X, y="hit80"):
    return sm.GLM(tr[y], sm.add_constant(tr[X], has_constant="add"), family=sm.families.Binomial()).fit()


def pred(m, d, X):
    return np.clip(m.predict(sm.add_constant(d[X], has_constant="add")).to_numpy(), 1e-6, 1 - 1e-6)


def ll_each(y, p):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def metrics(y, p):
    return {"logloss": float(ll_each(y, p).mean()), "brier": float(np.mean((p - y) ** 2)), "auc": float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else float("nan")}


def boot_gain(d_ll, weeks, n=2000):
    """Bootstrap by game week of the mean log-loss gain (base minus candidate). Positive = candidate better."""
    wk = pd.Series(weeks).astype(str).to_numpy()
    uniq = np.unique(wk)
    idx = {w: np.flatnonzero(wk == w) for w in uniq}
    gains = np.empty(n)
    for i in range(n):
        pick = RNG.choice(uniq, len(uniq))
        gains[i] = d_ll[np.concatenate([idx[w] for w in pick])].mean()
    return float(np.percentile(gains, 2.5)), float(np.percentile(gains, 97.5))


def standardize(df, cols, ref):
    out = df.copy()
    for c in cols:
        mu, sd = ref[c].mean(), ref[c].std()
        out[c] = (df[c] - mu) / (sd if sd else 1.0)
    return out


def test_one(df, cand, base=BASE):
    d = df.dropna(subset=base + [cand]).copy()
    cov = len(d) / len(df)
    tr, te = d[d.season.isin(TRAIN)], d[d.season.isin(TEST)]
    ref = tr
    d = standardize(d, [cand], ref)
    tr, te = d[d.season.isin(TRAIN)], d[d.season.isin(TEST)]
    m0, m1 = fit(tr, base), fit(tr, base + [cand])
    z = float(m1.params[cand] / m1.bse[cand])
    y = te.hit80.to_numpy()
    p0, p1 = pred(m0, te, base), pred(m1, te, base + [cand])
    a, b = metrics(y, p0), metrics(y, p1)
    d_ll = ll_each(y, p0) - ll_each(y, p1)
    lo, hi = boot_gain(d_ll, (te.season.astype(str) + "-" + te.week.astype(str)).to_numpy())
    folds = {}
    for yr in (2023, 2024, 2025, 2026):
        t, v = d[d.season < yr], d[d.season == yr]
        if len(t) < 500 or len(v) < 100:
            continue
        mm0, mm1 = fit(t, base), fit(t, base + [cand])
        yy = v.hit80.to_numpy()
        folds[yr] = round(float(ll_each(yy, pred(mm0, v, base)).mean() - ll_each(yy, pred(mm1, v, base + [cand])).mean()), 5)
    wins = sum(1 for g in folds.values() if g > 0)
    A = abs(z) >= 2
    B = b["logloss"] < a["logloss"] and b["brier"] < a["brier"]
    C = wins >= 3
    D = lo > 0
    verdict = "KEEP" if (A and B and C and D) else "PROMISING" if (A and B and C) else "drop"
    return {"candidate": cand, "what": CANDIDATES.get(cand, cand), "coverage": round(cov, 3), "rows_test": int(len(te)), "z_train_fit": round(z, 2),
            "coef_per_sd": round(float(m1.params[cand]), 4), "base": {k: round(v, 5) for k, v in a.items()}, "with": {k: round(v, 5) for k, v in b.items()},
            "logloss_gain": round(a["logloss"] - b["logloss"], 5), "gain_ci95": [round(lo, 5), round(hi, 5)], "folds_logloss_gain": folds,
            "folds_won": f"{wins}/{len(folds)}", "bar": {"A_z": A, "B_both_metrics": B, "C_3_of_4": C, "D_ci_excludes_0": D}, "verdict": verdict}


def drop_one(df):
    d = df.dropna(subset=BASE).copy()
    out = []
    tr, te = d[d.season.isin(TRAIN)], d[d.season.isin(TEST)]
    y = te.hit80.to_numpy()
    p_full = pred(fit(tr, BASE), te, BASE)
    full = metrics(y, p_full)
    for c in DROP_ONE:
        X = [x for x in BASE if x != c]
        p = pred(fit(tr, X), te, X)
        m = metrics(y, p)
        z = float(fit(tr, BASE).params[c] / fit(tr, BASE).bse[c])
        lo, hi = boot_gain(ll_each(y, p) - ll_each(y, p_full), (te.season.astype(str) + "-" + te.week.astype(str)).to_numpy())
        out.append({"dropped": c, "z_in_full_fit": round(z, 2), "logloss_full": round(full["logloss"], 5), "logloss_without": round(m["logloss"], 5),
                    "brier_full": round(full["brier"], 5), "brier_without": round(m["brier"], 5), "helps_if_positive": round(m["logloss"] - full["logloss"], 5),
                    "ci95": [round(lo, 5), round(hi, 5)]})
    return out


def star_record(df, X, cuts=(0.5, 0.4, 0.3), label=""):
    d = df.dropna(subset=X).copy()
    tr, te = d[d.season.isin(TRAIN)], d[d.season.isin(TEST)]
    p = pred(fit(tr, X), te, X)
    te = te.assign(p=p)
    weeks = te.groupby(["season", "week"]).ngroups
    out = {"label": label, "weeks": int(weeks), "all_80_games": int(te.hit80.sum()), "metrics": {k: round(v, 5) for k, v in metrics(te.hit80.to_numpy(), p).items()}}
    bins = pd.cut(p, [0, .05, .1, .2, .3, .4, .5, 1.0001])
    cal = te.groupby(bins, observed=True).agg(n=("p", "size"), predicted=("p", "mean"), happened=("hit80", "mean")).reset_index(drop=True)
    out["ece"] = round(float((np.abs(cal.predicted - cal.happened) * cal.n).sum() / cal.n.sum()), 4)
    for lab, lo, hi in (("3", cuts[0], 2), ("2", cuts[1], cuts[0]), ("1", cuts[2], cuts[1])):
        x = te[(te.p >= lo) & (te.p < hi)]
        out[lab] = {"per_week": round(len(x) / weeks, 1), "predicted": round(float(x.p.mean()), 3) if len(x) else None, "hit80": round(float(x.hit80.mean()), 3) if len(x) else None}
    s = te[te.p >= cuts[2]]
    out["all_stars"] = {"per_week": round(len(s) / weeks, 1), "hit80": round(float(s.hit80.mean()), 3), "share_of_80_games_caught": round(float(s.hit80.sum() / te.hit80.sum()), 3),
                        "hits": int(s.hit80.sum()), "stars": int(len(s))}
    return out


def main():
    df = FT.build()
    df["hit80"] = (df.y_yds >= 80).astype(int)
    df = df.reset_index(drop=True)
    res = {"rows": int(len(df)), "seasons": sorted(int(s) for s in df.season.unique()), "train": TRAIN, "test": TEST, "base": BASE, "bar": __doc__.split("Pre-set bar")[1].split("Also run")[0].strip()}
    base_rows = df.dropna(subset=BASE)
    res["base_heldout"] = metrics(base_rows[base_rows.season.isin(TEST)].hit80.to_numpy(), pred(fit(base_rows[base_rows.season.isin(TRAIN)], BASE), base_rows[base_rows.season.isin(TEST)], BASE))
    res["candidates"] = [test_one(df, c) for c in CANDIDATES if c in df.columns]
    res["candidates"].sort(key=lambda r: (-{"KEEP": 2, "PROMISING": 1, "drop": 0}[r["verdict"]], -r["logloss_gain"]))
    res["drop_one"] = drop_one(df)
    keep = [r["candidate"] for r in res["candidates"] if r["verdict"] == "KEEP"]
    prom = [r["candidate"] for r in res["candidates"] if r["verdict"] == "PROMISING"]
    res["kept"], res["promising"] = keep, prom
    # joint model: kept candidates, standardised on the training seasons, judged on the same rows as the base
    if keep:
        d = df.dropna(subset=BASE + keep).copy()
        d = standardize(d, keep, d[d.season.isin(TRAIN)])
        res["joint"] = {"features": BASE + keep, "base_record": star_record(d, BASE, label="live base"), "new_record": star_record(d, BASE + keep, label="base + kept")}
        m = fit(d[d.season.isin(TRAIN)], BASE + keep)
        res["joint"]["coef"] = {k: round(float(v), 4) for k, v in m.params.items()}
        res["joint"]["z"] = {k: round(float(m.params[k] / m.bse[k]), 2) for k in m.params.index}
    else:
        res["joint"] = {"features": BASE, "base_record": star_record(df, BASE, label="live base")}
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print(f"base held-out: {res['base_heldout']}")
    for r in res["candidates"]:
        print(f"{r['verdict']:<10} {r['candidate']:<14} cov {r['coverage']:.2f} z {r['z_train_fit']:>6} gain {r['logloss_gain']:>9.5f} CI {r['gain_ci95']} folds {r['folds_won']} brier {r['base']['brier']:.5f}->{r['with']['brier']:.5f}")
    print("\ndrop-one (positive = model better WITHOUT it):")
    for r in res["drop_one"]:
        print(f"  {r['dropped']:<10} z {r['z_in_full_fit']:>6} delta logloss {r['helps_if_positive']:+.5f} CI {r['ci95']}")
    print("\nkept:", keep, "| promising:", prom)
    print(json.dumps(res["joint"].get("new_record") or res["joint"]["base_record"], indent=1))


if __name__ == "__main__":
    main()
