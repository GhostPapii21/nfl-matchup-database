"""Head-to-head: the research engines (sim_v7 mc, spatial, their blend) vs the live board's usage simulation
(dashboard/opportunity.py via dashboard.backtest_opportunity) on the same player-games, walk-forward.

Board rows: python -m dashboard.backtest_opportunity --seasons 2025 2026 (pregame/.cache built from the committed pbp files,
roster_weekly 2024/25 from nflverse releases, and a fresh nflverse games.csv), copied to board_backtest_rows.parquet.
Engine rows: ceiling_rows.parquet from ceiling_v2_backtest.py.
"""
import json
import numpy as np, pandas as pd

D = pd.read_parquet("research/mnf_grade_2026-12-01/ceiling_rows.parquet")
B = pd.read_parquet("research/mnf_grade_2026-12-01/board_backtest_rows.parquet")
B = B.rename(columns={"player": "player_id"})
out = {}
SPEC = {"rec_yds": ("rec", [("70+", "mc_pT2", "sp_pT2", "p_y70", 70), ("90+", "mc_pT", "sp_pT", "p_y90", 90)]),
        "rush_yds": ("rush", [("80+", "mc_pT2", "sp_pT2", "p_y80", 80), ("100+", "mc_pT", None, "p_y100", 100)])}
def brier(p, y): return float(np.mean((np.clip(p, 0, 1) - y) ** 2))
def logl(p, y): p = np.clip(p, .005, .995); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
rng = np.random.default_rng(5)
for mkt, (kind, ths) in SPEC.items():
    b = B[B.kind == kind][["game_id", "player_id", "season", "week"] + [t[3] for t in ths] + ["actual_yards"]]
    j = D[D.market == mkt].merge(b.drop(columns=["season", "week"]), on=["game_id", "player_id"], how="inner")
    out[mkt] = {}
    for split, g in j.groupby("split"):
        res = {"n": int(len(g)), "games": int(g.game_id.nunique())}
        for lab, mc, sp, bd, T in ths:
            y = (g.y >= T).astype(float).values
            cand = {"board": g[bd].values, "sim_v7_mc": g[mc].values}
            if sp:
                cand["spatial"] = g[sp].values
                cand["blend_mc_sp"] = g[[mc, sp]].mean(axis=1).values
            r = {k: {"brier": round(brier(v, y), 4), "logloss": round(logl(v, y), 4), "mean_p": round(float(np.mean(v)), 3)} for k, v in cand.items()}
            r["observed"] = round(float(y.mean()), 3)
            # paired game bootstrap: best engine candidate minus board (negative = engine better)
            best = min((k for k in cand if k != "board"), key=lambda k: r[k]["brier"])
            gid = g.game_id.values; ug = np.unique(gid); idx = {u: np.flatnonzero(gid == u) for u in ug}
            d = (np.clip(cand[best], 0, 1) - y) ** 2 - (np.clip(cand["board"], 0, 1) - y) ** 2
            bs = [d[np.concatenate([idx[u] for u in rng.choice(ug, len(ug))])].mean() for _ in range(1000)]
            r["best_engine"] = best
            r["best_minus_board_brier_ci90"] = [round(float(x), 4) for x in np.quantile(bs, [.05, .95])]
            res[lab] = r
        # equal-count ceiling test: each week, flag the same number of players by each model's ceiling chance
        lab, mc, sp, bd, T = ths[-1]
        g = g.copy(); g["eng"] = g[[mc, sp]].mean(axis=1) if sp else g[mc]
        cut = 0.12 if mkt == "rec_yds" else 0.18
        tot = {"v2_engines": [0, 0], "board_same_count": [0, 0]}
        for _, w in g.groupby(["season", "week"]):
            k = int((w.eng >= cut).sum())
            if not k:
                continue
            for name, col in (("v2_engines", "eng"), ("board_same_count", bd)):
                top = w.nlargest(k, col)
                tot[name][0] += k; tot[name][1] += int((top.y >= T).sum())
        allhits = int((g.y >= T).sum())
        res["ceiling_equal_count"] = {k: {"flags": v[0], "hits": v[1], "hit_rate": round(v[1] / max(v[0], 1), 3),
                                          "caught_share": round(v[1] / max(allhits, 1), 3)} for k, v in tot.items()}
        res["ceiling_equal_count"]["all_ceiling_games"] = allhits
        out[mkt][split] = res
json.dump(out, open("research/mnf_grade_2026-12-01/engines_vs_board.json", "w"), indent=1)
print(json.dumps(out, indent=1))
