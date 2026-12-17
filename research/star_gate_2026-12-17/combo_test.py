"""One pre-declared follow-up (single hypothesis, so no multiple-testing inflation): v2 = base - l_ex + opp_pos_ypg + is_te.
Chosen because drop-one showed l_ex adds nothing (z 0.27) and the two PROMISING full-coverage candidates were opp_pos_ypg and is_te.
ngs_air_share is excluded: only 79% coverage, so it cannot gate every player. Same bar A-D as test_candidates.py, v2 vs live base on identical rows."""
import json, numpy as np
import test_candidates as T
import features as FT

df = FT.build(); df["hit80"] = (df.y_yds >= 80).astype(int); df = df.reset_index(drop=True)
V2 = [c for c in T.BASE if c != "l_ex"] + ["opp_pos_ypg", "is_te"]
d = T.standardize(df.dropna(subset=T.BASE + V2).copy(), ["opp_pos_ypg"], df[df.season.isin(T.TRAIN)])
tr, te = d[d.season.isin(T.TRAIN)], d[d.season.isin(T.TEST)]
y = te.hit80.to_numpy()
m1 = T.fit(tr, V2)
p0, p1 = T.pred(T.fit(tr, T.BASE), te, T.BASE), T.pred(m1, te, V2)
a, b = T.metrics(y, p0), T.metrics(y, p1)
lo, hi = T.boot_gain(T.ll_each(y, p0) - T.ll_each(y, p1), (te.season.astype(str) + "-" + te.week.astype(str)).to_numpy())
folds = {}
for yr in (2023, 2024, 2025, 2026):
    t, v = d[d.season < yr], d[d.season == yr]; yy = v.hit80.to_numpy()
    folds[yr] = round(float(T.ll_each(yy, T.pred(T.fit(t, T.BASE), v, T.BASE)).mean() - T.ll_each(yy, T.pred(T.fit(t, V2), v, V2)).mean()), 5)
out = {"v2_features": V2, "coef": {k: round(float(v), 4) for k, v in m1.params.items()}, "z": {k: round(float(m1.params[k] / m1.bse[k]), 2) for k in m1.params.index},
       "base": a, "v2": b, "logloss_gain": round(a["logloss"] - b["logloss"], 5), "gain_ci95": [round(lo, 5), round(hi, 5)], "folds": folds,
       "bar": {"B": b["logloss"] < a["logloss"] and b["brier"] < a["brier"], "C": sum(g > 0 for g in folds.values()) >= 3, "D": lo > 0},
       "record_base": T.star_record(d, T.BASE, label="live base"), "record_v2": T.star_record(d, V2, label="v2")}
(T.HERE / "combo_results.json").write_text(json.dumps(out, indent=1, default=float))
print(json.dumps({k: out[k] for k in ("coef", "z", "base", "v2", "logloss_gain", "gain_ci95", "folds", "bar")}, indent=1))
for k in ("record_base", "record_v2"):
    r = out[k]; print(k, r["metrics"], "ece", r["ece"], r["3"], r["2"], r["1"], r["all_stars"])
