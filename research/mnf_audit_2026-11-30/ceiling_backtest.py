"""Backtest of the 'ceiling lean' rule in engines/spatial/edges.py on the spatial walk-forward rows
(V3_plus_def_completion, 2025 wk10-18 + 2026 wk4-12, all inputs as of each week's first kickoff).

Question: among receivers the model sees as 'moderate' (median 35-70 rec yds), does a high model P(rec yds >= 90)
pick out players who really reach 90+ / 70+ more often?

    python research/mnf_audit_2026-11-30/ceiling_backtest.py --rows runs/spatial_wf/rows_rushfix.parquet \
        --out research/mnf_audit_2026-11-30/ceiling_backtest.json
"""
import argparse, json
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--rows"); ap.add_argument("--out"); a = ap.parse_args()
r = pd.read_parquet(a.rows); r = r[r.kind == "recv"].copy()
r["hit90"] = (r.rec_yds_y > 89.5).astype(int); r["hit70"] = (r.rec_yds_y > 69.5).astype(int)
mid = r[(r.rec_yds_p50 >= 35) & (r.rec_yds_p50 <= 70)].copy()
mid["lean"] = mid["rec_yds_pover_89.5"] > 0.18
def s(d):
    return {"n": int(len(d)), "pred_p90plus": round(float(d["rec_yds_pover_89.5"].mean()), 3), "obs_90plus": round(float(d.hit90.mean()), 3),
            "pred_p70plus": round(float(d["rec_yds_pover_69.5"].mean()), 3), "obs_70plus": round(float(d.hit70.mean()), 3),
            "median_mean": round(float(d.rec_yds_p50.mean()), 1), "actual_mean": round(float(d.rec_yds_y.mean()), 1)}
rng = np.random.default_rng(1)
g = mid.game_id.unique(); ix = {k: np.flatnonzero(mid.game_id.values == k) for k in g}
bs = []
for _ in range(1000):
    d = mid.iloc[np.concatenate([ix[k] for k in rng.choice(g, len(g))])]
    bs.append(d[d.lean].hit90.mean() - d[~d.lean].hit90.mean())
doc = {"rule": "median rec yds <= 70 and model P(rec yds >= 90) > 0.18 (among median 35-70)",
       "all_receivers_base_rate_90plus": round(float(r.hit90.mean()), 3),
       "lean": s(mid[mid.lean]), "not_lean": s(mid[~mid.lean]),
       "lift_90plus_ci90_game_bootstrap": [round(float(x), 3) for x in np.quantile(bs, [.05, .95])],
       "by_season": {int(k): {"lean": s(v[v.lean]), "not_lean": s(v[~v.lean])} for k, v in mid.groupby("season")},
       "by_bucket": {str(k): s(v) for k, v in mid.groupby(pd.cut(mid["rec_yds_pover_89.5"], [0, .1, .14, .18, .25, 1]), observed=True)}}
json.dump(doc, open(a.out, "w"), indent=1); print(json.dumps({k: doc[k] for k in ("lean", "not_lean", "lift_90plus_ci90_game_bootstrap")}, indent=1))
