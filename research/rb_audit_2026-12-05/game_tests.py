"""Game-level tests: RB-D6 workload (windows, share renormalisation over the active set, script inputs, dispersion),
RB-D7 early-game coaching response (play-level, controlling for score/time/down), RB-D8 rush-receiving dependence."""
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from common import OUT, DEV, EVAL, boot, dump
import build

c = pd.read_parquet(OUT / "carries.parquet"); g = pd.read_parquet(OUT / "rb_games.parquet"); tg = pd.read_parquet(OUT / "team_games.parquet")
res = {}

# ------------------------------------------------------------------ D6 workload
rows = []
for T in sorted(t_ for t_ in g.t.unique() if t_ in DEV + EVAL or (202406 <= t_ < 202510)):
    tgt = g[g.t == T]
    prior = g[g.t < T].sort_values("t")
    w13 = prior.groupby("player_id", group_keys=False).tail(13)
    feats = {}
    for n in (3, 5, 13):
        w = prior.groupby("player_id", group_keys=False).tail(n)
        feats[f"car_L{n}"] = w.groupby("player_id").carries.mean(); feats[f"tgt_L{n}"] = w.groupby("player_id").targets.mean()
        feats[f"ry_L{n}"] = w.groupby("player_id").rush_yds.mean(); feats[f"rec_L{n}"] = w.groupby("player_id").rec_yds.mean()
    # exp-weighted share of team RB carries (half-life 3 appearances), from W13 appearances
    w13 = w13.assign(sh=w13.carries / w13.rb_carries.clip(lower=1), tsh=w13.targets / w13.rb_targets.clip(lower=1))
    w13["age"] = w13.groupby("player_id").cumcount(ascending=False)
    w13["wt"] = 0.5 ** (w13.age / 3)
    feats["share_ew"] = (w13.sh * w13.wt).groupby(w13.player_id).sum() / w13.wt.groupby(w13.player_id).sum()
    feats["tshare_ew"] = (w13.tsh * w13.wt).groupby(w13.player_id).sum() / w13.wt.groupby(w13.player_id).sum()
    feats["n_app"] = w13.groupby("player_id").size()
    tp = tg[tg.t < T].sort_values("t").groupby("posteam", group_keys=False).tail(13)
    team_rb = tp.groupby("posteam").rb_carries.mean(); team_tg = tp.groupby("posteam").rb_targets.mean()
    team_margin = tp.groupby("posteam").final_margin.mean()
    dp = tg[tg.t < T].sort_values("t").groupby("defteam", group_keys=False).tail(13)
    def_margin = -dp.groupby("defteam").final_margin.mean()  # opponents' margin vs this defence
    x = tgt.copy()
    for k, s in feats.items(): x[k] = x.player_id.map(s)
    x["team_rb_exp"] = x.posteam.map(team_rb); x["team_tg_exp"] = x.posteam.map(team_tg)
    x["power_diff"] = x.posteam.map(team_margin) - x.defteam.map(-def_margin)  # market-independent strength proxy
    x["share_ew"] = x.share_ew.fillna(0.05); x["tshare_ew"] = x.tshare_ew.fillna(0.05)
    # renormalise shares across the ACTIVE set (players who appear in the target game = known at inactives, ~90 min pre-KO)
    x["share_norm"] = x.share_ew / x.groupby(["game_id", "posteam"]).share_ew.transform("sum")
    x["tshare_norm"] = x.tshare_ew / x.groupby(["game_id", "posteam"]).tshare_ew.transform("sum")
    rows.append(x)
W = pd.concat(rows, ignore_index=True)
W = W[W.n_app.fillna(0) >= 1]  # need history
W.to_parquet(OUT / "workload_rows.parquet")
tr = W[W.t < 202510]
# script coefficients fitted on training only: team RB carries ~ team_rb_exp + b*spread  /  + b*power_diff
from numpy.linalg import lstsq
tt = tr.drop_duplicates(["game_id", "posteam"])
Xs = np.c_[np.ones(len(tt)), tt.team_rb_exp, tt.spread_line]; bs = lstsq(Xs, tt.rb_carries, rcond=None)[0]
Xp = np.c_[np.ones(len(tt)), tt.team_rb_exp, tt.power_diff.fillna(0)]; bp = lstsq(Xp, tt.rb_carries, rcond=None)[0]
res["d6_script_coef"] = {"spread_market": bs.round(3).tolist(), "power_diff_independent": bp.round(3).tolist()}


def preds(x):
    P = {"L3": x.car_L3, "L5": x.car_L5, "W13": x.car_L13,
         "team_x_share_raw": x.team_rb_exp * x.share_ew,
         "team_x_share_active": x.team_rb_exp * x.share_norm,
         "+script_market": (bs[0] + bs[1] * x.team_rb_exp + bs[2] * x.spread_line) * x.share_norm,
         "+script_independent": (bp[0] + bp[1] * x.team_rb_exp + bp[2] * x.power_diff.fillna(0)) * x.share_norm}
    return P


for nm, x in (("dev", W[W.t.isin(DEV)]), ("eval", W[W.t.isin(EVAL)])):
    P = preds(x); base = np.abs(x.carries - P["W13"])
    res[f"d6_{nm}"] = {k: {"mae": round(np.abs(x.carries - p).mean(), 3), "bias": round((p - x.carries).mean(), 3),
                            "vs_W13": boot(x.game_id, np.abs(x.carries - p), base)} for k, p in P.items()}
    # role-change slice: a teammate who led W13 share is absent from the target game
    lead_absent = []
    for (gid, tm), grp in x.groupby(["game_id", "posteam"]):
        lead_absent += [grp.share_ew.sum() < 0.75] * len(grp)
    x = x.assign(role_change=lead_absent); rc = x[x.role_change]
    if len(rc):
        Pr = preds(rc)
        res[f"d6_{nm}_role_change"] = {k: {"n": len(rc), "mae": round(np.abs(rc.carries - p).mean(), 3), "bias": round((p - rc.carries).mean(), 3)} for k, p in Pr.items()}
# dispersion: given team RB carries, is a player's count multinomial or overdispersed (Dirichlet-multinomial kappa)?
x = W[W.t.isin(DEV)]
n = x.rb_carries; p = x.share_norm.clip(1e-3, 1 - 1e-3)
var_obs = ((x.carries - n * p) ** 2).mean(); var_mult = (n * p * (1 - p)).mean()
infl = var_obs / var_mult; nbar = (n * n * p * (1 - p)).mean() / var_mult
kappa = (nbar - infl) / (infl - 1) if infl > 1 else float("inf")
res["d6_dispersion_dev"] = {"var_obs": round(var_obs, 2), "var_multinomial": round(var_mult, 2), "inflation": round(infl, 2), "kappa_dirichlet": round(kappa, 1)}

# ------------------------------------------------------------------ D7 early-game response (play level)
cols = ["season", "season_type", "week", "game_id", "play_id", "posteam", "play_type", "qb_scramble", "two_point_attempt", "qb_spike", "qtr",
        "down", "ydstogo", "yardline_100", "score_differential", "game_seconds_remaining", "rusher_player_id"]
pl = pd.concat([pd.read_parquet(p, columns=cols).assign() for p in build.PBP.values()])
pl = pl[(pl.season_type == "REG") & pl.play_type.isin(["run", "pass"]) & pl.two_point_attempt.fillna(0).eq(0) & pl.qb_spike.fillna(0).eq(0) & pl.down.notna()]
pl["run"] = (pl.play_type.eq("run") & pl.qb_scramble.fillna(0).eq(0)).astype(int)
pl["t"] = pl.season * 100 + pl.week
rbc = c[c.is_rb & (c.qtr == 1)].groupby(["game_id", "posteam"]).agg(q1_n=("yards", "size"), q1_y=("yards", "sum"))
pl = pl.join(rbc, on=["game_id", "posteam"]).fillna({"q1_n": 0, "q1_y": 0})
# pregame expected YPC for the team's RBs = prior-13-game team RB ypc shrunk to league (k=300)
ypc = {}
for T in sorted(pl.t.unique()):
    pr = c[c.is_rb & (c.t < T) & (c.t >= T - 200)]
    lg = pr.yards.mean() if len(pr) else 4.3
    g13 = tg[tg.t < T].sort_values("t").groupby("posteam", group_keys=False).tail(13)[["posteam", "game_id"]]
    q = pr.merge(g13, on=["posteam", "game_id"]).groupby("posteam").yards.agg(["sum", "size"])
    for tm, r in q.iterrows(): ypc[(T, tm)] = (r["sum"] + 300 * lg) / (r["size"] + 300)
    for tm in tg.posteam.unique(): ypc.setdefault((T, tm), lg)
pl["exp_ypc"] = [ypc.get((a, b), 4.3) for a, b in zip(pl.t, pl.posteam)]
pl["early_resid"] = ((pl.q1_y - pl.q1_n * pl.exp_ypc) / (6.0 * np.sqrt(pl.q1_n.clip(lower=1)))).clip(-2.5, 2.5) * (pl.q1_n > 0)
# team pregame run rate (prior 13 games, neutral situations)
pre = {}
for T in sorted(pl.t.unique()):
    pr = pl[(pl.t < T) & (pl.t >= T - 200) & pl.qtr.isin([1, 2, 3]) & pl.score_differential.abs().le(7) & pl.down.isin([1, 2])]
    r = pr.groupby("posteam").run.mean(); lg = pr.run.mean() if len(pr) else 0.5
    for tm in tg.posteam.unique(): pre[(T, tm)] = r.get(tm, lg)
pl["pre_rr"] = pd.Series([pre[(a, b)] for a, b in zip(pl.t, pl.posteam)], index=pl.index).fillna(0.45).clip(0.2, 0.8)
q1rr = pl[pl.qtr == 1].groupby(["game_id", "posteam"]).run.mean().rename("q1_rr")
pl = pl.join(q1rr, on=["game_id", "posteam"])
late = pl[(pl.qtr >= 2) & (pl.t >= 202404)].dropna(subset=["q1_rr"]).copy()


def design7(x, early=True, q1rr=True):
    sd = x.score_differential.clip(-28, 28)
    Z = np.c_[np.log(x.pre_rr / (1 - x.pre_rr)), sd / 7, (sd / 7) ** 2, (sd > 0) * x.qtr.eq(4) * sd / 7, (sd < 0) * x.qtr.eq(4) * sd / 7,
              x.game_seconds_remaining / 3600, x.down.eq(1), x.down.eq(2), x.down.eq(3), np.log1p(x.ydstogo), x.yardline_100 / 100,
              x.yardline_100.le(5), x.qtr.eq(2) & x.game_seconds_remaining.lt(1920)]
    if q1rr: Z = np.c_[Z, x.q1_rr]
    if early: Z = np.c_[Z, x.early_resid]
    return Z.astype(float)


trn = late[late.t < 202510]
out7 = {}
for nm, te in (("dev", late[late.t.isin(DEV)]), ("eval", late[late.t.isin(EVAL)])):
    trn_ = late[late.t < (202510 if nm == "dev" else 202600)]
    m0 = LogisticRegression(max_iter=3000, C=10).fit(design7(trn_, early=False), trn_.run)
    m1 = LogisticRegression(max_iter=3000, C=10).fit(design7(trn_), trn_.run)
    p0 = m0.predict_proba(design7(te, early=False))[:, 1]; p1 = m1.predict_proba(design7(te))[:, 1]
    ll = lambda p: -(te.run * np.log(p) + (1 - te.run) * np.log(1 - p))
    out7[nm] = {"theta_early_resid": round(float(m1.coef_[0][-1]), 4), "n_plays": len(te),
                "ll_with_minus_without": boot(te.game_id, ll(p1), ll(p0))}
# naive (no score control) coefficient, to show confounding
m_naive = LogisticRegression(max_iter=3000).fit(np.c_[np.log(trn.pre_rr / (1 - trn.pre_rr)), trn.early_resid], trn.run)
out7["theta_naive_no_score_control"] = round(float(m_naive.coef_[0][-1]), 4)
# bootstrap theta on training (game clusters)
gids = trn.game_id.unique(); rng = np.random.default_rng(5); th = []
for _ in range(40):
    s = rng.choice(gids, len(gids)); bt = trn.set_index("game_id").loc[s].reset_index()
    th.append(LogisticRegression(max_iter=3000, C=10).fit(design7(bt), bt.run).coef_[0][-1])
out7["theta_train_ci90"] = [round(float(np.percentile(th, 5)), 4), round(float(np.percentile(th, 95)), 4)]
# player-level: lead back share of post-Q1 RB carries vs his own Q1 efficiency residual
pc = c[c.is_rb].copy(); pc["late"] = pc.qtr >= 2
a = pc.groupby(["game_id", "posteam", "rusher_player_id"]).apply(lambda s: pd.Series({"q1_n": (~s.late).sum(), "q1_y": s.yards[~s.late].sum(), "late_n": s.late.sum()}))
a = a.reset_index(); a["team_late"] = a.groupby(["game_id", "posteam"]).late_n.transform("sum"); a["t"] = a.game_id.str[:4].astype(int) * 100 + a.game_id.str[5:7].astype(int)
a = a.merge(W[["game_id", "player_id", "share_norm"]].rename(columns={"player_id": "rusher_player_id"}), on=["game_id", "rusher_player_id"])
a = a[(a.q1_n >= 3) & (a.team_late >= 5)]
a["res"] = ((a.q1_y - a.q1_n * 4.3) / (6 * np.sqrt(a.q1_n))).clip(-2.5, 2.5)
a["late_share"] = a.late_n / a.team_late
X = np.c_[np.ones(len(a)), a.share_norm, a.res]; b = lstsq(X, a.late_share, rcond=None)[0]
out7["player_late_share_on_q1_resid"] = {"coef_per_sd": round(float(b[2]), 4), "n": len(a)}
res["d7"] = out7

# ------------------------------------------------------------------ D8 rush-receiving dependence
for nm, x in (("dev", W[W.t.isin(DEV)]), ("eval", W[W.t.isin(EVAL)])):
    x = x[x.car_L13 >= 5]
    r1 = x.rush_yds - x.ry_L13; r2 = x.rec_yds - x.rec_L13
    rc = x.carries - x.car_L13; rt = x.targets - x.tgt_L13
    # partial out team volume & script (final margin, team plays): what remains is player-level latent
    Z = np.c_[np.ones(len(x)), x.plays, x.final_margin, x.rb_carries, x.rb_targets]
    pr = lambda v: v - Z @ lstsq(Z, v, rcond=None)[0]
    res[f"d8_{nm}"] = {"n": len(x), "corr_rush_rec_yds_resid": round(np.corrcoef(r1, r2)[0, 1], 3),
                       "corr_carries_targets_resid": round(np.corrcoef(rc, rt)[0, 1], 3),
                       "corr_after_team_volume_and_margin": round(np.corrcoef(pr(r1.values), pr(r2.values))[0, 1], 3),
                       "corr_carries_targets_after_team": round(np.corrcoef(pr(rc.values), pr(rt.values))[0, 1], 3),
                       "sd_rush": round(r1.std(), 1), "sd_rec": round(r2.std(), 1)}
dump("game_tests.json", res)
import json; print(json.dumps(res, indent=1, default=str))
