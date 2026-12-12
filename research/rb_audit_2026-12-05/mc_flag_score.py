"""Score mc_flag_backtest arms: rushing CRPS, MAE of median, bias, carries MAE, Brier at 40/60/80/100/125/150,
80% coverage; paired game-clustered CIs of v3_act minus base_act (flag effect) and v3_act minus base."""
import json, numpy as np, pandas as pd
from common import boot, dump
GRID = np.linspace(0, 1, 101); TAU = GRID[1:-1]
def crps(q, y): d = y - np.asarray(q)[1:-1]; return 2 * np.mean(np.maximum(TAU * d, (TAU - 1) * d))
def pov(q, t): q = np.maximum.accumulate(q); return 1 - np.interp(t, q, GRID, left=0, right=1)
res = {}
for split in ("dev", "eval"):
    d = pd.read_parquet(f"/tmp/rb_audit/mcflag_{split}.parquet").dropna(subset=["base_q", "base_act_q", "v3_act_q", "v3k_act_q"])
    y = d.act_ry.values; out = {"n": len(d), "games": int(d.game_id.nunique()), "rows_with_inactive_teammate": int((d.n_excl_team > 0).sum())}
    C = {}
    for a in ("base", "base_act", "v3_act", "v3k_act"):
        Q = [np.array(json.loads(s)) for s in d[f"{a}_q"]]
        C[a] = np.array([crps(q, v) for q, v in zip(Q, y)])
        o = {"crps": round(C[a].mean(), 3), "mae_median": round(np.mean([abs(q[50] - v) for q, v in zip(Q, y)]), 2),
             "bias_mean_proxy": round(np.mean([q.mean() for q in Q]) - y.mean(), 2),
             "carries_mae": round(np.abs(d[f"{a}_car"] - d.act_car).mean(), 3), "carries_bias": round((d[f"{a}_car"] - d.act_car).mean(), 3),
             "cover80": round(np.mean([(q[10] <= v <= q[90]) for q, v in zip(Q, y)]), 3)}
        for t in (39.5, 59.5, 79.5, 99.5, 124.5, 149.5):
            p = np.array([pov(q, t) for q in Q]); ob = (y > t).astype(float)
            o[f"brier_{t}"] = round(float(((p - ob) ** 2).mean()), 5); o[f"said_{t}"] = round(float(p.mean()), 4); o[f"hit_{t}"] = round(float(ob.mean()), 4)
            d[f"{a}_b{t}"] = (p - ob) ** 2
        out[a] = o
    out["flag_effect_crps (v3_act - base_act)"] = boot(d.game_id, C["v3_act"], C["base_act"])
    out["total_vs_today_crps (v3_act - base)"] = boot(d.game_id, C["v3_act"], C["base"])
    out["inactives_only_crps (base_act - base)"] = boot(d.game_id, C["base_act"], C["base"])
    out["flag_effect_carries_mae"] = boot(d.game_id, np.abs(d.v3_act_car - d.act_car), np.abs(d.base_act_car - d.act_car))
    for t in (59.5, 79.5, 99.5): out[f"flag_effect_brier_{t}"] = boot(d.game_id, d[f"v3_act_b{t}"], d[f"base_act_b{t}"])
    out["flag_keepmass_effect_crps (v3k_act - base_act)"] = boot(d.game_id, C["v3k_act"], C["base_act"])
    out["flag_keepmass_effect_carries_mae"] = boot(d.game_id, np.abs(d.v3k_act_car - d.act_car), np.abs(d.base_act_car - d.act_car))
    for t in (59.5, 79.5, 99.5): out[f"flag_keepmass_effect_brier_{t}"] = boot(d.game_id, d[f"v3k_act_b{t}"], d[f"base_act_b{t}"])
    rc = d.n_excl_team > 0
    if rc.any(): out["role_change_rows_flag_effect_crps"] = boot(d.game_id[rc], C["v3_act"][rc], C["base_act"][rc])
    res[split] = out
dump("mc_flag_results.json", res); print(json.dumps(res, indent=1))
