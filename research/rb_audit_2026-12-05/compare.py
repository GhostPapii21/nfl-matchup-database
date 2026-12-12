"""Compare RB-G variants with the existing engines (Legacy MC = sim_v7 mc, GR = sim_v7 gr, Spatial) on identical
player-games, and with FanDuel / multi-book rushing markets (main line, +10/+20/+30 alt rungs) for 2026 wk8-12."""
import json, pickle, re, numpy as np, pandas as pd
from pathlib import Path
from common import OUT, boot, dump
from rbsim import crps_samples_q, GRID

ROOT = Path(__file__).resolve().parents[2]
PF = Path("/mnt/project-files/parlay-reads-2026-12-05")
THR = [39.5, 59.5, 79.5, 99.5, 124.5, 149.5]
MAIN = ["G1_workload_D6", "G3_+defense_D2", "G4_+game_latent"]


def qf(s): return np.maximum.accumulate(np.asarray(json.loads(s) if isinstance(s, str) else s, float))
def p_over(q, t): return float(1 - np.interp(t, q, GRID, left=0.0, right=1.0))
def norm(s): return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", re.sub(r"[^a-z ]", "", str(s).lower().replace("-", " "))).split().__str__()


def engines():
    e = pd.concat([pd.read_parquet(ROOT / "runs/simv7_wf/bt25.parquet"), pd.read_parquet(ROOT / "runs/simv7_wf/bt26_fresh.parquet")])
    e = e[e.market == "rush_yds"][["game_id", "player_id", "mc_q", "gr_q", "actual"]]
    e["mc_q"] = e.mc_q.map(qf); e["gr_q"] = e.gr_q.map(qf)
    s = pd.read_parquet(ROOT / "runs/spatial_wf/rows.parquet"); s = s[s.kind == "rush"]
    s = s[["game_id", "player_id", "rush_yds_mean", "rush_yds_p50", "rush_yds_crps", "rush_yds_pover_39.5", "rush_yds_pover_59.5", "rush_yds_pover_79.5"]]
    return e, s


def model_rows(R, name): return R[name].reset_index(drop=True)


res = {}
e, s = engines()
for split in ("dev", "eval"):
    R = pickle.load(open(OUT / f"rbsim_{split}.pkl", "rb"))
    base = model_rows(R, "G3_+defense_D2")
    x = base.merge(e, on=["game_id", "player_id"]).merge(s, on=["game_id", "player_id"], how="left")
    x = x[np.isclose(x.actual, x.rush_yds)]
    y = x.rush_yds.values
    out = {"n_rows": len(x), "games": int(x.game_id.nunique())}
    crps = {"mc": np.array([crps_samples_q(q, v) for q, v in zip(x.mc_q, y)]), "gr": np.array([crps_samples_q(q, v) for q, v in zip(x.gr_q, y)])}
    for nm in MAIN:
        m = model_rows(R, nm).set_index(["game_id", "player_id"]).loc[list(zip(x.game_id, x.player_id))]
        crps[nm] = np.array([crps_samples_q(q, v) for q, v in zip(m.q_rush, y)])
        for t in THR: x[f"{nm}_p{t}"] = m[f"p_rush_{t}"].values
        x[f"{nm}_med"] = [q[50] for q in m.q_rush]; x[f"{nm}_mean"] = m.mean_rush.values
    out["crps"] = {k: round(v.mean(), 3) for k, v in crps.items()}
    out["crps_G3_minus_mc"] = boot(x.game_id, crps["G3_+defense_D2"], crps["mc"]); out["crps_G3_minus_gr"] = boot(x.game_id, crps["G3_+defense_D2"], crps["gr"])
    out["crps_G1_minus_mc"] = boot(x.game_id, crps["G1_workload_D6"], crps["mc"])
    sp = x.rush_yds_crps.notna()
    out["spatial_subset"] = {"n": int(sp.sum()), "crps_spatial": round(x.rush_yds_crps[sp].mean(), 3), "crps_G3": round(crps["G3_+defense_D2"][sp].mean(), 3),
                             "crps_mc": round(crps["mc"][sp].mean(), 3),
                             "G3_minus_spatial": boot(x.game_id[sp], crps["G3_+defense_D2"][sp], x.rush_yds_crps[sp])}
    out["mae_median"] = {"mc": round(np.abs(np.array([q[50] for q in x.mc_q]) - y).mean(), 2), "gr": round(np.abs(np.array([q[50] for q in x.gr_q]) - y).mean(), 2),
                         "spatial": round(np.abs(x.rush_yds_p50[sp] - y[sp]).mean(), 2)} | {nm: round(np.abs(x[f"{nm}_med"] - y).mean(), 2) for nm in MAIN}
    out["bias_mean"] = {"mc": round(np.mean([q.mean() for q in x.mc_q]) - y.mean(), 2), "gr": round(np.mean([q.mean() for q in x.gr_q]) - y.mean(), 2),
                        "spatial": round((x.rush_yds_mean[sp] - y[sp]).mean(), 2)} | {nm: round((x[f"{nm}_mean"] - y).mean(), 2) for nm in MAIN}
    thr = {}
    for t in THR:
        o = (y > t).astype(float)
        pm = np.array([p_over(q, t) for q in x.mc_q]); pg = np.array([p_over(q, t) for q in x.gr_q]); p3 = x[f"G3_+defense_D2_p{t}"].values
        d = {"hit": round(o.mean(), 4), "said_mc": round(pm.mean(), 4), "said_gr": round(gr_ := pg.mean(), 4), "said_G3": round(p3.mean(), 4),
             "brier_mc": round(((pm - o) ** 2).mean(), 5), "brier_gr": round(((pg - o) ** 2).mean(), 5), "brier_G3": round(((p3 - o) ** 2).mean(), 5),
             "G3_minus_mc": boot(x.game_id, (p3 - o) ** 2, (pm - o) ** 2)}
        if t <= 79.5:
            ps = x[f"rush_yds_pover_{t}"].values
            d["brier_spatial"] = round(np.nanmean((ps - o) ** 2), 5); d["said_spatial"] = round(np.nanmean(ps), 4)
        thr[str(t)] = d
    out["thresholds"] = thr
    res[split] = out
    x.drop(columns=["mc_q", "gr_q"]).to_parquet(OUT / f"compare_rows_{split}.parquet")

# ---------------------------------------------------------------- markets
ros = pd.concat([pd.read_parquet(ROOT / "data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet")])
name2id = {}
for n_, i_ in zip(ros.full_name, ros.gsis_id):
    if isinstance(n_, str): name2id.setdefault(norm(n_), i_)
lad = pd.read_csv(PF / "fd_ladders_wk10_12.csv"); lad = lad[lad.mk == "rush_yds"].copy()
lad["player_id"] = lad.player.map(lambda n_: name2id.get(norm(n_)))
lad["be"] = np.where(lad.price < 0, -lad.price / (-lad.price + 100), 100 / (lad.price + 100))
w89 = pd.read_csv(ROOT / "data/odds_history/alt_ladders_wk8_9/backtest/graded_rungs.csv"); w89 = w89[w89.market == "rush"].rename(columns={"gsis_id": "player_id"})
# wk8-9 main line proxy: rung whose break-even is nearest 0.5
w89["main_line"] = w89.groupby(["game_id", "player_id"]).apply(lambda g_: g_.rung.values[np.argmin(np.abs(g_.be.values - 0.5))]).reindex(
    pd.MultiIndex.from_frame(w89[["game_id", "player_id"]])).values
L = pd.concat([lad[["game_id", "week", "player_id", "rung", "be", "main_line"]], w89[["game_id", "week", "player_id", "rung", "be", "main_line"]]]).dropna(subset=["player_id"])
main = pd.read_csv(ROOT / "research/book_test_2026-12-02/main_lines_pregame_3mk.csv"); main = main[main.market == "rushing_yards"].copy()
main["player_id"] = main.player_norm.map(lambda n_: name2id.get(norm(n_)))
R = pickle.load(open(OUT / "rbsim_eval.pkl", "rb"))
G = {nm: model_rows(R, nm).set_index(["game_id", "player_id"]) for nm in MAIN}
e2 = e.set_index(["game_id", "player_id"])
mk = {}
# (a) main line, multi-book no-vig
mm = main.dropna(subset=["player_id"]).merge(G["G3_+defense_D2"][["rush_yds", "q_rush"]].reset_index(), on=["game_id", "player_id"]).merge(e2[["mc_q", "gr_q"]].reset_index(), on=["game_id", "player_id"])
o = (mm.rush_yds > mm.line).astype(float); push = mm.rush_yds == mm.line
mm = mm[~push]; o = o[~push]
P = {"market_novig": mm.fair_over.values, "G3": np.array([p_over(q, l) for q, l in zip(mm.q_rush, mm.line)]),
     "mc": np.array([p_over(q, l) for q, l in zip(mm.mc_q, mm.line)]), "gr": np.array([p_over(q, l) for q, l in zip(mm.gr_q, mm.line)])}
P["blend_G3_market_50"] = 0.5 * P["G3"] + 0.5 * P["market_novig"]
mk["main_line"] = {"n": len(mm), "games": int(mm.game_id.nunique()), "over_rate": round(o.mean(), 3)}
for k_, p in P.items():
    mk["main_line"][k_] = {"brier": round(((p - o) ** 2).mean(), 5), "logloss": round(float(-np.mean(o * np.log(np.clip(p, 1e-4, 1)) + (1 - o) * np.log(np.clip(1 - p, 1e-4, 1)))), 5),
                           "acc": round(((p > 0.5) == (o > 0.5)).mean(), 3), "mean_p": round(p.mean(), 3)}
    if k_ != "market_novig": mk["main_line"][k_]["brier_minus_market"] = boot(mm.game_id, (p - o) ** 2, (P["market_novig"] - o) ** 2)
mk["main_line"]["median_proj_minus_line_G3"] = round(float(np.mean([q[50] for q in mm.q_rush] - mm.line)), 2)
# (b) ladder rungs relative to main line: +10/+20/+30 (and -10/-20), FanDuel implied (with vig) vs model
lr = L.merge(G["G3_+defense_D2"][["rush_yds", "q_rush"]].reset_index(), on=["game_id", "player_id"])
lr["off"] = lr.rung - lr.main_line
rows = []
for dlt in (-20, -10, 0, 10, 20, 30):
    sub = lr[np.abs(lr.off - dlt) <= 2.6].copy()
    sub = sub.loc[sub.groupby(["game_id", "player_id"]).off.apply(lambda s_: (s_ - dlt).abs().idxmin())]
    o = (sub.rush_yds > sub.rung).astype(float); pg = np.array([p_over(q, r_) for q, r_ in zip(sub.q_rush, sub.rung)])
    rows.append({"delta": dlt, "n": len(sub), "games": int(sub.game_id.nunique()), "hit": round(o.mean(), 3), "fd_implied": round(sub.be.mean(), 3), "G3_said": round(pg.mean(), 3),
                 "brier_fd": round(((sub.be - o) ** 2).mean(), 5), "brier_G3": round(((pg - o) ** 2).mean(), 5),
                 "G3_minus_fd": boot(sub.game_id, (pg - o) ** 2, (sub.be.values - o) ** 2)})
mk["ladder"] = rows
res["market_2026"] = mk
dump("compare.json", res)
print(json.dumps(res, indent=1, default=str)[:12000])

# (c) does the independent projection add information to FanDuel's ladder price? (read-model form, swap-fold by week block)
from sklearn.linear_model import LogisticRegression
lr2 = lr[(lr.off >= -22) & (lr.off <= 32)].copy()
lr2 = lr2.merge(e2[["mc_q"]].reset_index(), on=["game_id", "player_id"], how="left")
lr2["o"] = (lr2.rush_yds > lr2.rung).astype(int)
lg_ = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))
lr2["pG3"] = [p_over(q, r_) for q, r_ in zip(lr2.q_rush, lr2.rung)]
lr2["pmc"] = [p_over(q, r_) if isinstance(q, np.ndarray) else np.nan for q, r_ in zip(lr2.mc_q, lr2.rung)]
lr2["gap"] = [(q[50] - m_) / max(m_, 10) for q, m_ in zip(lr2.q_rush, lr2.main_line)]
lr2["fold"] = (lr2.week >= 10).astype(int)
fx = {}
for nm, cols in (("fd_only", ["lbe"]), ("fd+G3_logit_diff", ["lbe", "dG3"]), ("fd+G3_gap", ["lbe", "gap"]), ("fd+mc_logit_diff", ["lbe", "dmc"])):
    d_ = lr2.assign(lbe=lg_(lr2.be), dG3=lg_(lr2.pG3) - lg_(lr2.be), dmc=lg_(lr2.pmc) - lg_(lr2.be)).dropna(subset=cols)
    pr = np.zeros(len(d_))
    for f in (0, 1):
        tr_, te_ = d_.fold != f, d_.fold == f
        m_ = LogisticRegression(C=100).fit(d_.loc[tr_, cols], d_.o[tr_]); pr[te_.values] = m_.predict_proba(d_.loc[te_, cols])[:, 1]
    full = LogisticRegression(C=100).fit(d_[cols], d_.o)
    fx[nm] = {"n": len(d_), "oos_logloss": round(float(-np.mean(d_.o * np.log(pr) + (1 - d_.o) * np.log(1 - pr))), 5),
              "oos_brier": round(float(((pr - d_.o) ** 2).mean()), 5), "coef_all": [round(float(c_), 3) for c_ in full.coef_[0]],
              "raw_fd_brier_same_rows": round(float(((d_.be - d_.o) ** 2).mean()), 5)}
    fx[nm]["_pr"] = pr; fx[nm]["_d"] = d_
b0 = fx["fd_only"]
for nm in ("fd+G3_logit_diff", "fd+G3_gap"):
    fx[nm]["brier_minus_fd_only"] = boot(fx[nm]["_d"].game_id, (fx[nm]["_pr"] - fx[nm]["_d"].o) ** 2, (b0["_pr"] - b0["_d"].o) ** 2)
for v in fx.values(): v.pop("_pr"); v.pop("_d")
res["market_2026"]["ladder_read_model"] = fx
dump("compare.json", res)
print(json.dumps(fx, indent=1, default=str))
