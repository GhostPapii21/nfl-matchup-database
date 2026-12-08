"""Paired game-level bootstrap: V5_coverage_tilt vs V3_plus_def_completion (same uniforms per game)."""
import json, sys
import numpy as np, pandas as pd
rows = pd.read_parquet(sys.argv[1]); rows = rows[rows.kind == "recv"]
out = {}
for blk, (s, w0, w1) in {"dev_2025_wk10_18": (2025, 10, 18), "eval_2026_wk4_12": (2026, 4, 12)}.items():
    d = rows[(rows.season == s) & rows.week.between(w0, w1)]
    a = d[d.variant == "V3_plus_def_completion"].set_index(["game_id", "player_id"])
    b = d[d.variant == "V5_coverage_tilt"].set_index(["game_id", "player_id"])
    j = a.join(b, lsuffix="_a", rsuffix="_b", how="inner")
    res = {"player_games": int(len(j))}
    rng = np.random.default_rng(11)
    for m in ("targets", "rec", "rec_yds"):
        diff = (j[f"{m}_crps_b"] - j[f"{m}_crps_a"]).groupby(level=0).agg(["sum", "size"])
        g = len(diff); bs = []
        for _ in range(2000):
            ix = rng.integers(0, g, g); bs.append(diff["sum"].values[ix].sum() / diff["size"].values[ix].sum())
        res[m] = {"crps_V3": float(j[f"{m}_crps_a"].mean()), "crps_V5": float(j[f"{m}_crps_b"].mean()),
                  "diff_V5_minus_V3": float(diff["sum"].sum() / diff["size"].sum()), "ci90": [float(np.quantile(bs, .05)), float(np.quantile(bs, .95))]}
        for th in (69.5, 89.5) if m == "rec_yds" else ():
            o = (j["rec_yds_y_a"] > th).astype(float)
            res[m][f"brier_{th}"] = {"V3": float(((j[f"rec_yds_pover_{th}_a"] - o) ** 2).mean()), "V5": float(((j[f"rec_yds_pover_{th}_b"] - o) ** 2).mean())}
        res[m]["bias_V3"] = float((j[f"{m}_mean_a"] - j[f"{m}_y_a"]).mean()); res[m]["bias_V5"] = float((j[f"{m}_mean_b"] - j[f"{m}_y_a"]).mean())
        res[m]["cov80_V3"] = float(((j[f"{m}_y_a"] >= j[f"{m}_p10_a"]) & (j[f"{m}_y_a"] <= j[f"{m}_p90_a"])).mean())
        res[m]["cov80_V5"] = float(((j[f"{m}_y_a"] >= j[f"{m}_p10_b"]) & (j[f"{m}_y_a"] <= j[f"{m}_p90_b"])).mean())
    out[blk] = res
json.dump(out, open(sys.argv[2], "w"), indent=1); print(json.dumps(out, indent=1))
