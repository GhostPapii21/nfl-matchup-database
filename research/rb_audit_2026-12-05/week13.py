"""Pre-inactives RB-G projections for 2026 Week 13 (research only, projection_ready false).
Active set = RBs who played for the team in its last 3 games, minus nflverse injury-report Out/Doubtful (wk13 rows).
Re-run after official inactives (~90 min pre-KO) with --inactive id1,id2 to renormalise shares over the true active set.
Usage: python3 week13.py [--inactive 00-00xxxx,...] [--n 4000]"""
import argparse, sys, numpy as np, pandas as pd
from pathlib import Path
sys.argv, _argv = sys.argv[:1], sys.argv
from rbsim import aggregates, bucket_model, player_bucket_probs, simulate, CFGS, THR, F, c, g, tg
import rbsim
from common import OUT
ap = argparse.ArgumentParser(); ap.add_argument("--inactive", default=""); ap.add_argument("--n", type=int, default=4000)
ap.add_argument("--injuries", default="/tmp/nfldata/injuries_2026.parquet"); ap.add_argument("--out", default=str(Path(__file__).parent / "week13"))
a = ap.parse_args(_argv[1:]); rbsim.N = a.n
ROOT = Path(__file__).resolve().parents[2]
T = 202613
games = pd.read_csv(ROOT / "data/historical/nflverse/games.csv"); games = games[(games.season == 2026) & (games.week == 13)]
inj = pd.read_parquet(a.injuries); inj = inj[(inj.week == 13) & inj.report_status.isin(["Out", "Doubtful"])]
inactive = set(inj.gsis_id) | set(x for x in a.inactive.split(",") if x)
rows = []
for _, gm in games.iterrows():
    for tm, opp, sgn in ((gm.home_team, gm.away_team, 1), (gm.away_team, gm.home_team, -1)):
        last3 = tg[(tg.posteam == tm) & (tg.t < T)].sort_values("t").tail(3).game_id
        cand = g[(g.posteam == tm) & g.game_id.isin(last3) & g.pos.isin(["RB", "FB"])].player_id.unique()
        prior = g[g.t < T].sort_values("t")
        for p in cand:
            w = prior[prior.player_id == p].tail(13)
            sh = (w.carries / w.rb_carries.clip(lower=1)).values; ts = (w.targets / w.rb_targets.clip(lower=1)).values
            wt = 0.5 ** (np.arange(len(w))[::-1] / 3)
            rows.append({"game_id": gm.game_id, "posteam": tm, "defteam": opp, "player_id": p, "t": T, "active": p not in inactive,
                         "share_ew": float((sh * wt).sum() / wt.sum()), "tshare_ew": float((ts * wt).sum() / wt.sum()), "car_L13": w.carries.mean(),
                         "ry_L13": w.rush_yds.mean(), "ry_L5": w.tail(5).rush_yds.mean(), "spread": -gm.spread_line * sgn if False else gm.spread_line * sgn})
X = pd.DataFrame(rows)
tp = tg[tg.t < T].sort_values("t").groupby("posteam", group_keys=False).tail(13)
X["team_rb_exp"] = X.posteam.map(tp.groupby("posteam").rb_carries.mean()); X["team_tg_exp"] = X.posteam.map(tp.groupby("posteam").rb_targets.mean())
X["share_norm"] = np.where(X.active, X.share_ew, 0) / X.assign(s=np.where(X.active, X.share_ew, 0)).groupby(["game_id", "posteam"]).s.transform("sum")
X["tshare_norm"] = np.where(X.active, X.tshare_ew, 0) / X.assign(s=np.where(X.active, X.tshare_ew, 0)).groupby(["game_id", "posteam"]).s.transform("sum")
A = X[X.active & (X.share_norm >= 0.03)].copy().reset_index(drop=True)
pg = g[g.t < T].sort_values("t").groupby("player_id", group_keys=False).tail(13).groupby("player_id")[["targets", "rec_yds"]].sum()
gg = g[(g.t < T) & (g.targets > 0)]; ypt = gg.rec_yds.sum() / gg.targets.sum(); cr = gg.receptions.sum() / gg.targets.sum()
A["rec_scale"] = A.player_id.map(((pg.rec_yds + 60 * ypt) / (pg.targets + 60)) / ypt).fillna(1.0)
rng = np.random.default_rng(13)
yrec = np.r_[np.zeros(int(1000 * (1 - cr))), rng.gamma(1.6, (ypt / cr) / 1.6, int(1000 * cr))]
m, ctx = bucket_model(F[F.t < T]); bv = [F[F.t < T].yards[F[F.t < T].bucket == k].values for k in range(9)]
P, D, me, ms = aggregates(T)
cfg = CFGS["G3_+defense_D2"]
Pb = player_bucket_probs(m, ctx, A, P, D, me, ms, True, True)
car, ry, tgts, rec = simulate(A, Pb, bv, yrec, cfg, rng)
name = pd.read_parquet(ROOT / "data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet").drop_duplicates("gsis_id").set_index("gsis_id").full_name
out = A[["game_id", "posteam", "defteam", "player_id"]].copy(); out.insert(4, "player", out.player_id.map(name))
out["share_active"] = A.share_norm.round(3); out["share_w13_ew"] = A.share_ew.round(3)
out["role_flag"] = np.where(A.share_norm / A.share_ew.clip(lower=0.02) >= 1.3, "PROMOTION", "")
out["team_rb_carries_exp"] = A.team_rb_exp.round(1); out["carries_mean"] = car.mean(1).round(1)
out["rush_p10"], out["rush_med"], out["rush_p90"] = np.percentile(ry, 10, 1).round(0), np.median(ry, 1).round(0), np.percentile(ry, 90, 1).round(0)
out["rush_mean"] = ry.mean(1).round(1); out["w13_avg"] = A.ry_L13.round(1); out["l5_avg"] = A.ry_L5.round(1)
for t in (60, 80, 100, 125, 150): out[f"p_rush_ge_{t}"] = (ry >= t).mean(1).round(3)
out["rec_med"] = np.median(rec, 1).round(0); out["comb_med"] = np.median(ry + rec, 1).round(0)
for t in (80, 100, 125): out[f"p_comb_ge_{t}"] = ((ry + rec) >= t).mean(1).round(3)
out = out.sort_values(["game_id", "posteam", "rush_mean"], ascending=[True, True, False])
Path(a.out).mkdir(exist_ok=True)
out.to_csv(Path(a.out) / "rbg_week13_pre_inactives.csv", index=False)
X[~X.active][["game_id", "posteam", "player_id"]].assign(player=lambda d: d.player_id.map(name)).to_csv(Path(a.out) / "treated_inactive.csv", index=False)
print(out[out.rush_med >= 30][["game_id", "player", "share_active", "role_flag", "carries_mean", "rush_med", "rush_p90", "p_rush_ge_80", "p_rush_ge_100", "comb_med"]].to_string(index=False))
