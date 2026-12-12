"""Split-half reliability: does a unit's lane-specific deviation in odd games predict the same deviation in even games?
Corrects the downward bias of method-of-moments on deviations. Also bootstraps CI over units."""
import numpy as np, pandas as pd
from common import load, dump

c, g, t = load()
rng = np.random.default_rng(3)
out = {}
for s in (2024, 2025):
    d = c[c.season == s].copy()
    mu = d.groupby("lane").yards.mean(); d["r"] = (d.yards - d.lane.map(mu)).clip(-10, 30)
    d["half"] = d.week % 2
    res = {}
    for unit, key in (("player", "rusher_player_id"), ("defense", "defteam"), ("offense", "posteam")):
        um = d.groupby([key, "half"]).r.transform("mean"); x = d.assign(dv=d.r - um)
        a = x.groupby([key, "lane", "half"]).dv.agg(["mean", "size"]).unstack("half")
        a = a[(a[("size", 0)] >= 8) & (a[("size", 1)] >= 8)]
        r_lane = np.corrcoef(a[("mean", 0)], a[("mean", 1)])[0, 1]
        b = d.groupby([key, "half"]).r.agg(["mean", "size"]).unstack("half")
        b = b[(b[("size", 0)] >= 40) & (b[("size", 1)] >= 40)]
        r_unit = np.corrcoef(b[("mean", 0)], b[("mean", 1)])[0, 1]
        # bootstrap over cells
        bs = []
        for _ in range(1000):
            i = rng.integers(0, len(a), len(a)); bs.append(np.corrcoef(a[("mean", 0)].values[i], a[("mean", 1)].values[i])[0, 1])
        # explosive lane deviation
        x2 = d.assign(e=(d.yards >= 10).astype(float)); x2["edv"] = x2.e - x2.groupby([key, "half"]).e.transform("mean")
        e = x2.groupby([key, "lane", "half"]).edv.agg(["mean", "size"]).unstack("half")
        e = e[(e[("size", 0)] >= 8) & (e[("size", 1)] >= 8)]
        res[unit] = {"overall_split_half_r": round(r_unit, 3), "overall_units": len(b),
                     "lane_dev_split_half_r": round(r_lane, 3), "lane_dev_ci90": [round(np.percentile(bs, 5), 3), round(np.percentile(bs, 95), 3)],
                     "lane_cells": len(a), "lane_explosive_dev_r": round(np.corrcoef(e[("mean", 0)], e[("mean", 1)])[0, 1], 3)}
        # lane SHARE reliability (where they run) - expected to be high
        sh = d.groupby([key, "half", "lane"]).size().unstack("lane", fill_value=0)
        sh = sh.div(sh.sum(axis=1), axis=0).unstack("half").dropna()
        cols0 = [c_ for c_ in sh.columns if c_[1] == 0]; cols1 = [c_ for c_ in sh.columns if c_[1] == 1]
        res[unit]["lane_share_split_half_r"] = round(np.corrcoef(sh[cols0].values.ravel(), sh[cols1].values.ravel())[0, 1], 3)
    out[s] = res
    print(s, res)
dump("split_half.json", out)
