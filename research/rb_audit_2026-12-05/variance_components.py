"""Variance components (method of moments) for player, player-lane, defense, defense-lane, offense-lane carry effects.
Uses 2024 and 2025 full seasons only (no 2026), per season, then averages. Explains which effects are identifiable."""
import numpy as np, pandas as pd
from common import load, mom_tau2, dump, LANES

c, g, t = load()
out = {}
for s in (2024, 2025):
    d = c[c.season == s].copy()
    mu = d.groupby("lane").yards.mean(); d["r"] = d.yards - d.lane.map(mu)
    d["rw"] = d.r.clip(-10, 30)  # winsorised view for heavy tail sensitivity
    res = {}
    for col in ("r", "rw"):
        s2 = d[col].var()
        pl = d.groupby("rusher_player_id")[col].agg(["mean", "size"]); pl = pl[pl["size"] >= 20]
        res[f"player_{col}"] = mom_tau2(pl["mean"], pl["size"], s2)
        de = d.groupby("defteam")[col].agg(["mean", "size"])
        res[f"defense_{col}"] = mom_tau2(de["mean"], de["size"], s2)
        of = d.groupby("posteam")[col].agg(["mean", "size"])
        res[f"offense_{col}"] = mom_tau2(of["mean"], of["size"], s2)
        # lane deviations after removing unit mean
        for unit, key in (("player", "rusher_player_id"), ("defense", "defteam"), ("offense", "posteam")):
            um = d.groupby(key)[col].transform("mean"); x = d.assign(dv=d[col] - um)
            gl = x.groupby([key, "lane"]).dv.agg(["mean", "size"]); gl = gl[gl["size"] >= 5]
            res[f"{unit}_lane_dev_{col}"] = mom_tau2(gl["mean"], gl["size"], x.dv.var())
        # explosive rate (10+) and stuff rate (<=0) by player/defense
        for nm, cond in (("p10", d.yards >= 10), ("p20", d.yards >= 20), ("stuff", d.yards <= 0)):
            x = d.assign(z=cond.astype(float)); p = x.z.mean()
            pl = x.groupby("rusher_player_id").z.agg(["mean", "size"]); pl = pl[pl["size"] >= 20]
            res[f"player_{nm}"] = mom_tau2(pl["mean"], pl["size"], p * (1 - p))
            de = x.groupby("defteam").z.agg(["mean", "size"])
            res[f"defense_{nm}"] = mom_tau2(de["mean"], de["size"], p * (1 - p))
    out[s] = res
# summary: k per component averaged across seasons
summ = {}
for k in out[2024]:
    a, b = out[2024][k], out[2025][k]
    summ[k] = {"tau_2024": round(np.sqrt(a["tau2"]), 4), "tau_2025": round(np.sqrt(b["tau2"]), 4),
               "k_2024": round(a["k"], 1), "k_2025": round(b["k"], 1), "units": [a["units"], b["units"]]}
for k, v in summ.items(): print(f"{k:28s}", v)
dump("variance_components.json", {"by_season": out, "summary": summ,
     "note": "tau = SD of true unit effect (yards/carry or rate). k = within/between variance = shrinkage pseudo-carries."})
