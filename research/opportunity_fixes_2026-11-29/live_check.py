"""Scores the kept fix (S2, weights fitted on 2024-25 only) on the weeks 10-12 boards as they stood before kickoff.

    python3 research/opportunity_fixes_2026-11-29/live_check.py <dir with graded.json from opportunity_live_track>
"""
import json, math, sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1]))
import features as F  # noqa: E402
from dashboard import opportunity_recal as R  # noqa: E402

W = R.load(HERE / "weights_fit_2024_2025.json")
G = pd.DataFrame(json.load(open(Path(sys.argv[1]) / "graded.json")))
G = G[G.vol_raw.notna() & G.player_id.notna()].reset_index(drop=True)
rows = G.assign(season=2026, player=G.player_id)[["season", "week", "team", "player"]]
snaps = F.snap_table([2026])
U = F.player_usage(rows, snaps, F.route_table([]), [2026])
G = pd.concat([G, U[["snap_w", "snap_l3", "tps_w"]]], axis=1)
nn = lambda v: None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)
G["p_new"] = [R.adjust(W, r.stat, r.p, r.vol_raw, nn(r.snap_w), nn(r.snap_l3), nn(r.tps_w)) for r in G.itertuples()]
def sc(p, y): p = np.clip(np.array(p), 1e-4, 1 - 1e-4); y = np.array(y); return round(float(((p - y) ** 2).mean()), 4), round(float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean()), 4), round(float(p.mean()), 3), round(float(y.mean()), 3)
res = {"rows": int(len(G)), "snap_coverage": round(float(G.snap_w.notna().mean()), 3)}
for stat in ("rec", "rush"):
    d = G[G.stat == stat]
    for t in ("70", "80", "90", "100"):
        y = (d.actual >= int(t)).astype(int).values
        old = [r[t] for r in d.p]; new = [r[t] for r in d.p_new]
        res[f"{stat}_{t}"] = {"n": len(d), "old (brier, logloss, said, hit)": sc(old, y), "new": sc(new, y)}
    for t, key in (("80", "fd79"), ("100", "fd99"), ("70", "fd69"), ("90", "fd89")):
        m = d[d[key].notna()]
        if len(m) < 5: continue
        y = (m.actual >= int(t)).astype(int).values
        lg = lambda p: math.log(min(max(p, 1e-4), 1 - 1e-4) / (1 - min(max(p, 1e-4), 1 - 1e-4)))
        bl = lambda a, b: 1 / (1 + math.exp(-(0.5 * lg(a) + 0.5 * lg(b))))
        old = [r[t] for r in m.p]; new = [r[t] for r in m.p_new]; bk = list(m[key])
        res[f"fanduel_{stat}_{t}"] = {"n": len(m), "brier_fanduel": sc(bk, y)[0], "brier_old": sc(old, y)[0], "brier_new": sc(new, y)[0],
                                     "brier_blend_old": sc([bl(a, b) for a, b in zip(old, bk)], y)[0], "brier_blend_new": sc([bl(a, b) for a, b in zip(new, bk)], y)[0],
                                     "said_old": round(float(np.mean(old)), 3), "said_new": round(float(np.mean(new)), 3), "book": round(float(np.mean(bk)), 3), "hit": round(float(y.mean()), 3)}
(HERE / "live_check_results.json").write_text(json.dumps(res, indent=1) + "\n")
for k, v in res.items(): print(k, v)
