"""Strong-lean / ceiling rule v2 backtest: receiving AND rushing, sim_v7 mc + spatial (sp) engines.

Rows: walk-forward, every input as of each week's first kickoff.
  sp     runs/spatial_wf/rows_hinge.parquet  (python -m engines.spatial.validate run --weeks 2025:10-18 2026:4-12
         --n 4000 --variants V3_plus_def_completion --out runs/spatial_wf/rows_hinge.parquet)
  sim_v7 runs/simv7_wf/bt25.parquet (calibration backtest --season 2025 --weeks 10-18 --n 4000, csv saved as parquet)
         and bt26_fresh.parquet (research/mnf_grade_2026-12-01/simv7_bt26_fresh.py: w1_12 pbp, fresh games.csv spreads)
Dev = 2025 wk10-18 (cut chosen here). Eval = 2026 wk4-12 (never used to choose).
Ceiling event: receiving yards >= 90, rushing yards >= 100 (the 'projected 60-70 but can hit 90-100' question).
"""
import json, sys
import numpy as np, pandas as pd

GRID = np.linspace(0, 1, 101)
def p_ge(qjson, t):
    q = np.asarray(json.loads(qjson)); return float(1 - np.interp(t - 1e-9, q, GRID, left=0, right=1)) if q[-1] > q[0] else float(q[0] >= t)
def med(qjson): return float(json.loads(qjson)[50])

sp = pd.read_parquet("runs/spatial_wf/rows_hinge.parquet")
bt = pd.concat([pd.read_parquet(f) for f in ("runs/simv7_wf/bt25.parquet", "runs/simv7_wf/bt26_fresh.parquet")])
bt = bt[bt.market.isin(["rec_yds", "rush_yds"])].drop_duplicates(["game_id", "player_id", "market"], keep="last")

KIND = {"rec_yds": dict(kind="recv", T=90, sp_col="rec_yds_pover_89.5", mid=70, y="rec_yds_y", spmed="rec_yds_p50", T2=70, sp2="rec_yds_pover_69.5"),
        "rush_yds": dict(kind="rush", T=100, sp_col=None, mid=80, y="rush_yds_y", spmed="rush_yds_p50", T2=80, sp2="rush_yds_pover_79.5")}
frames = []
for mkt, k in KIND.items():
    s = sp[sp.kind == k["kind"]][["season", "week", "game_id", "player_id", "pos", k["y"], k["spmed"], k["sp2"]] + ([k["sp_col"]] if k["sp_col"] else [])]
    b = bt[bt.market == mkt][["game_id", "player_id", "actual", "proxy_line", "mc_q"]]
    j = s.merge(b, on=["game_id", "player_id"], how="inner")
    j["market"] = mkt; j["y"] = j["actual"]
    j["mc_pT"] = [p_ge(q, k["T"]) for q in j.mc_q]
    j["mc_pT2"] = [p_ge(q, k["T2"]) for q in j.mc_q]
    j["mc_med"] = [med(q) for q in j.mc_q]
    j["sp_pT"] = j[k["sp_col"]] if k["sp_col"] else np.nan
    j["sp_pT2"] = j[k["sp2"]]; j["sp_med"] = j[k["spmed"]]
    # ensemble: mean of engines that price the ceiling threshold (rushing 100+: mc only in the rows)
    j["ens_pT"] = j[["mc_pT", "sp_pT"]].mean(axis=1)
    j["ens_pT2"] = j[["mc_pT2", "sp_pT2"]].mean(axis=1)
    j["ens_med"] = j[["mc_med", "sp_med"]].mean(axis=1)
    j["hit"] = (j.y >= k["T"]).astype(int); j["hit2"] = (j.y >= k["T2"]).astype(int)
    j["T"] = k["T"]; j["mid"] = k["mid"]
    frames.append(j.drop(columns=["mc_q", k["y"], k["spmed"], k["sp2"]] + ([k["sp_col"]] if k["sp_col"] else [])))
D = pd.concat(frames, ignore_index=True)
D["split"] = np.where(D.season == 2025, "dev", "eval")
D.to_parquet("research/mnf_grade_2026-12-01/ceiling_rows.parquet")

def stats(d, flag):
    f = d[flag]; nw = d.groupby(["season", "week"]).ngroups
    return dict(flags=int(len(f)), per_week=round(len(f) / max(nw, 1), 1),
                hit_rate=round(float(f.hit.mean()), 3) if len(f) else None,
                pred=round(float(f.ens_pT.mean()), 3) if len(f) else None,
                hit2_rate=round(float(f.hit2.mean()), 3) if len(f) else None,
                caught_share=round(float(f.hit.sum() / max(d.hit.sum(), 1)), 3),
                base_rate=round(float(d.hit.mean()), 3), base_hits=int(d.hit.sum()))

RULES = {
    "old_sp_rec_only": lambda d: (d.market == "rec_yds") & (d.sp_med <= 70) & (d.sp_pT > 0.18),
    "watch_like_any_engine_p(T2)>=.40": lambda d: d[["mc_pT2", "sp_pT2"]].max(axis=1) >= 0.40,
}
out = {"n_rows": {m: {s: int(len(x)) for s, x in g.groupby("split")} for m, g in D.groupby("market")}, "dev_choice": {}, "eval": {}}
# choose the ensemble cut on dev per market: smallest c (>= 20 flags) whose dev hit rate is at least 4x the market's base rate
cuts = np.round(np.arange(0.10, 0.46, 0.02), 2)
chosen = {}
for m, g in D[D.split == "dev"].groupby("market"):
    tab = {str(c): stats(g, g.ens_pT >= c) for c in cuts}
    out["dev_choice"][m] = tab
    base = g.hit.mean()
    ok = [c for c in cuts if tab[str(c)]["flags"] >= 20 and tab[str(c)]["hit_rate"] >= 4 * base]
    chosen[m] = float(ok[0]) if ok else float(cuts[-1])
out["chosen_cut"] = chosen
def new_rule(d): return np.where(d.market == "rec_yds", d.ens_pT >= chosen["rec_yds"], d.ens_pT >= chosen["rush_yds"]).astype(bool)
RULES["new_ensemble_cut"] = new_rule
RULES["new_ensemble_cut_moderate_only"] = lambda d: new_rule(d) & (d.ens_med <= d.mid)
for split in ("dev", "eval"):
    for m, g in D[D.split == split].groupby("market"):
        out["eval" if split == "eval" else "dev_rules"] = out.get("eval" if split == "eval" else "dev_rules", {})
        out["eval" if split == "eval" else "dev_rules"].setdefault(m, {})
        for name, fn in RULES.items():
            out["eval" if split == "eval" else "dev_rules"][m][name] = stats(g, np.asarray(fn(g), bool))
# calibration of the ensemble ceiling probability on eval
ev = D[D.split == "eval"]
out["eval_calibration"] = {m: [dict(bucket=str(b), n=int(len(x)), pred=round(float(x.ens_pT.mean()), 3), obs=round(float(x.hit.mean()), 3))
                                for b, x in g.groupby(pd.cut(g.ens_pT, [0, .05, .1, .2, .3, .4, 1]), observed=True)] for m, g in ev.groupby("market")}
# how many ceiling games no rule could see (model P < 10%)
out["eval_unseeable"] = {m: dict(ceiling_games=int(g.hit.sum()), with_model_p_below_10pct=int(((g.ens_pT < .10) & (g.hit == 1)).sum()))
                         for m, g in ev.groupby("market")}
json.dump(out, open("research/mnf_grade_2026-12-01/ceiling_v2_backtest.json", "w"), indent=1)
print(json.dumps({k: out[k] for k in ("n_rows", "chosen_cut", "eval", "eval_calibration", "eval_unseeable")}, indent=1))
