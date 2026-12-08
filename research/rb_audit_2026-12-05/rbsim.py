"""RB-G: compact generative RB game model (the recommended replacement architecture), with ablations.
Per RB-game: team RB carry budget -> active-set Dirichlet share -> carries; carry outcome buckets from the D5 multinomial
(context + shrunk player + shrunk defence); within-bucket yards from the empirical league bucket distribution (field-capped by
construction); optional game-level efficiency latent; targets from team RB target budget x share with a role latent shared
with carries (D8). Rush and receiving come from the same trial. Selection on DEV, frozen for EVAL."""
import sys, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from common import OUT, DEV, EVAL, BUCKETS, load, window_games, def_window, dump
from carry_models import design, logit

c, g, tg = load()
W = pd.read_parquet(OUT / "workload_rows.parquet")
F = pd.read_parquet(OUT / "carry_features.parquet")
THR = [39.5, 59.5, 79.5, 99.5, 124.5, 149.5]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
GRID = np.linspace(0, 1, 101)


def aggregates(T):
    prior = c[(c.t < T) & (c.t >= T - 200)].copy()
    prior["e10"] = (prior.yards >= 10).astype(float); prior["st"] = (prior.yards <= 0).astype(float); prior["yw"] = prior.yards.clip(-10, 30)
    mu = prior.groupby("lane").yw.mean(); prior["r"] = prior.yw - prior.lane.map(mu)
    rr = prior.groupby("rusher_player_id").r.agg(["sum", "size"]); prior["r2"] = prior.r - prior.rusher_player_id.map(rr["sum"] / (rr["size"] + 300)).fillna(0)
    wg = window_games(g, T)[["player_id", "game_id"]].rename(columns={"player_id": "rusher_player_id"})
    pw = prior.merge(wg, on=["rusher_player_id", "game_id"])
    P = pw.groupby("rusher_player_id").agg(p_n=("r", "size"), p_s=("r", "sum"), p_e10=("e10", "sum"), p_st=("st", "sum"))
    dd = prior.merge(def_window(tg, T), on=["defteam", "game_id"])
    D = dd.groupby("defteam").agg(d_n=("r2", "size"), d_s=("r2", "sum"), d_e10=("e10", "sum"), d_st=("st", "sum"))
    return P, D, prior.e10.mean(), prior.st.mean()


def bucket_model(train):
    m = LogisticRegression(C=1.0, max_iter=2000); Z = design(train); m.fit(Z, train.bucket)
    rng = np.random.default_rng(0)
    ctx_sample = Z[rng.choice(len(Z), 600, replace=False)]  # marginalise over real carry contexts (avoids Jensen bias)
    return m, ctx_sample


def player_bucket_probs(m, ctx_mean, rows, P, D, mu_e10, mu_st, use_player, use_def, kx=300):
    S = ctx_mean
    x = rows[["player_id", "defteam"]].join(P, on="player_id").join(D, on="defteam").fillna(0)
    cols = {}
    if True:
        pe = logit((x.p_e10 + kx * mu_e10) / (x.p_n + kx)) - logit(mu_e10); ps = logit((x.p_st + kx * mu_st) / (x.p_n + kx)) - logit(mu_st); pr = x.p_s / (x.p_n + kx)
        de = logit((x.d_e10 + kx * mu_e10) / (x.d_n + kx)) - logit(mu_e10); ds = logit((x.d_st + kx * mu_st) / (x.d_n + kx)) - logit(mu_st); dr = x.d_s / (x.d_n + kx)
    Z = np.tile(S, (len(rows), 1)); k0 = Z.shape[1] - 6; rep = lambda v: np.repeat(np.asarray(v, float), len(S))
    if use_player: Z[:, k0], Z[:, k0 + 1], Z[:, k0 + 2] = rep(pe), rep(ps), rep(pr)
    else: Z[:, k0:k0 + 3] = 0
    if use_def: Z[:, k0 + 3], Z[:, k0 + 4], Z[:, k0 + 5] = rep(de), rep(ds), rep(dr)
    else: Z[:, k0 + 3:k0 + 6] = 0
    Pm = np.zeros((len(Z), 9)); Pm[:, m.classes_] = m.predict_proba(Z)
    return Pm.reshape(len(rows), len(S), 9).mean(1)


def simulate(rows, Pb, bucket_vals, rec_per_tgt, cfg, rng):
    n = len(rows); out = {}
    mu_team = rows.team_rb_exp.values if cfg["workload"] == "team_share" else None
    share = rows.share_norm.clip(0.01, 0.99).values; tshare = rows.tshare_norm.clip(0.01, 0.99).values
    kap, kapt = cfg["kappa"], cfg["kappa_t"]
    # correlated role latent (D8) through a Gaussian copula on the Beta share draws
    z1 = rng.standard_normal((n, N)); z2 = cfg["rho"] * z1 + np.sqrt(1 - cfg["rho"] ** 2) * rng.standard_normal((n, N))
    from scipy.stats import norm, beta as B, nbinom
    u1, u2 = norm.cdf(z1), norm.cdf(z2)
    if cfg["workload"] == "team_share":
        r = mu_team[:, None] / (cfg["team_disp"] - 1)  # NB with var/mean = team_disp
        team = nbinom.ppf(rng.random((n, N)), r, 1 / cfg["team_disp"])
        sh = B.ppf(u1, kap * share[:, None], kap * (1 - share[:, None]))
        car = rng.binomial(team.astype(int), sh)
    else:  # naive: NB around W13 carries mean
        m = np.maximum(rows.car_L13.values, 0.3)[:, None]; r = m / 1.5
        car = nbinom.ppf(rng.random((n, N)), r, 1 / 2.5).astype(int)
    tt = nbinom.ppf(rng.random((n, N)), np.maximum(rows.team_tg_exp.values, .5)[:, None] / 0.45, 1 / 1.45)
    tsh = B.ppf(u2, kapt * tshare[:, None], kapt * (1 - tshare[:, None]))
    tgts = rng.binomial(tt.astype(int), tsh)
    # rushing yards: per-carry bucket draw, optional game efficiency latent shifting the cumulative logits
    maxc = int(car.max()) if car.size else 0
    ry = np.zeros((n, N))
    cum = np.cumsum(Pb, 1)[:, :-1]
    for i in range(n):
        ci = car[i]
        if cfg["sigma_u"] > 0:
            u = rng.normal(0, cfg["sigma_u"], N)
            lc = logit(np.clip(cum[i], 1e-6, 1 - 1e-6))[None, :] - u[:, None]  # u>0 shifts mass to higher buckets
            cdf = 1 / (1 + np.exp(-lc))
        else:
            cdf = np.tile(cum[i], (N, 1))
        mc = ci.max()
        if mc == 0: continue
        uu = rng.random((N, mc))
        b = (uu[:, :, None] > cdf[:, None, :]).sum(2)  # bucket index per carry
        yv = np.empty_like(uu)
        for k in range(9):
            msk = b == k
            if msk.any(): yv[msk] = rng.choice(bucket_vals[k], msk.sum())
        yv[np.arange(mc)[None, :] >= ci[:, None]] = 0
        ry[i] = yv.sum(1)
    # receiving: catches and yards per target from the league RB per-target distribution, scaled by player shrunk yds/target
    scale = rows.rec_scale.values[:, None]
    rec = np.zeros((n, N)); mt = int(tgts.max()) if tgts.size else 0
    if mt:
        draws = rng.choice(rec_per_tgt, (n, N, mt)) * (np.arange(mt)[None, None, :] < tgts[:, :, None])
        rec = draws.sum(2) * scale
    return car, ry, tgts, rec


def summarise(rows, car, ry, rec):
    q = np.quantile(ry, GRID, axis=1).T; qc = np.quantile(ry + rec, GRID, axis=1).T
    d = {"q_rush": list(q), "q_comb": list(qc), "mean_rush": ry.mean(1), "mean_car": car.mean(1)}
    for t in THR: d[f"p_rush_{t}"] = (ry > t).mean(1)
    return pd.DataFrame(d, index=rows.index)


def crps_samples_q(q, y):
    tau = GRID[1:-1]; qt = np.asarray(q)[1:-1]; dlt = y - qt
    return 2 * np.mean(np.maximum(tau * dlt, (tau - 1) * dlt))


CFGS = {"G0_naive_W13": dict(workload="naive", player=False, defense=False, sigma_u=0, kappa=7, kappa_t=7, rho=0, team_disp=1.9),
        "G1_workload_D6": dict(workload="team_share", player=False, defense=False, sigma_u=0, kappa=7, kappa_t=7, rho=0, team_disp=1.9),
        "G2_+player_eff": dict(workload="team_share", player=True, defense=False, sigma_u=0, kappa=7, kappa_t=7, rho=0, team_disp=1.9),
        "G3_+defense_D2": dict(workload="team_share", player=True, defense=True, sigma_u=0, kappa=7, kappa_t=7, rho=0, team_disp=1.9),
        "G4_+game_latent": dict(workload="team_share", player=True, defense=True, sigma_u=0.25, kappa=7, kappa_t=7, rho=0, team_disp=1.9),
        "G5_+role_corr_D8": dict(workload="team_share", player=True, defense=True, sigma_u=0.25, kappa=7, kappa_t=7, rho=0.3, team_disp=1.9)}


def run(split, cfg_names, extra=None):
    Ts = DEV if split == "dev" else EVAL
    train = F[F.t < (202510 if split == "dev" else 202600)]
    m, ctx = bucket_model(train)
    bucket_vals = [train.yards[train.bucket == k].values for k in range(9)]
    rb_t = c[(c.t < (202510 if split == "dev" else 202600))]
    allres = {k: [] for k in cfg_names}
    rng = np.random.default_rng(11)
    # league RB per-target yards (0 for incompletions), from prior pbp via rb_games aggregates approximation
    gg = g[(g.t < Ts[0]) & (g.targets > 0)]
    ypt = gg.rec_yds.sum() / gg.targets.sum(); cr = gg.receptions.sum() / gg.targets.sum()
    yrec = np.r_[np.zeros(int(1000 * (1 - cr))), rng.gamma(1.6, (ypt / cr) / 1.6, int(1000 * cr))]
    for T in Ts:
        rows = W[W.t == T].copy()
        if rows.empty: continue
        P, D, me, ms = aggregates(T)
        pg = g[g.t < T].sort_values("t").groupby("player_id", group_keys=False).tail(13).groupby("player_id")[["targets", "rec_yds"]].sum()
        rows["rec_scale"] = rows.player_id.map(((pg.rec_yds + 60 * ypt) / (pg.targets + 60)) / ypt).fillna(1.0).values
        for nm in cfg_names:
            cfg = dict(CFGS[nm]); cfg.update(extra or {})
            Pb = player_bucket_probs(m, ctx, rows, P, D, me, ms, cfg["player"], cfg["defense"])
            car, ry, tg_, rec = simulate(rows, Pb, bucket_vals, yrec, cfg, rng)
            s = summarise(rows, car, ry, rec)
            allres[nm].append(pd.concat([rows[["game_id", "player_id", "t", "posteam", "defteam", "carries", "rush_yds", "rec_yds", "car_L13", "ry_L13"]], s], axis=1))
    return {k: pd.concat(v) for k, v in allres.items()}


def score(df):
    y = df.rush_yds.values
    cr = np.array([crps_samples_q(q, yy) for q, yy in zip(df.q_rush, y)])
    crc = np.array([crps_samples_q(q, yy) for q, yy in zip(df.q_comb, df.rush_yds + df.rec_yds)])
    med = np.array([q[50] for q in df.q_rush])
    out = {"n": len(df), "crps_rush": cr.mean(), "crps_comb": crc.mean(), "mae_median": np.abs(med - y).mean(), "bias_mean": (df.mean_rush - y).mean(),
           "cover80": float(np.mean([(q[10] <= yy <= q[90]) for q, yy in zip(df.q_rush, y)]))}
    for t in THR:
        p = df[f"p_rush_{t}"].values; o = (y > t).astype(float)
        out[f"brier_{t}"] = float(((p - o) ** 2).mean()); out[f"said_{t}"] = float(p.mean()); out[f"hit_{t}"] = float(o.mean())
    return out, cr


if __name__ == "__main__":
    import pickle
    split = sys.argv[2] if len(sys.argv) > 2 else "dev"
    names = list(CFGS)
    R = run(split, names)
    pickle.dump(R, open(OUT / f"rbsim_{split}.pkl", "wb"))
    summ = {}; base = None
    for nm, df in R.items():
        s, cr = score(df)
        if nm == "G1_workload_D6": base = (df, cr)
        summ[nm] = s
    from common import boot
    for nm, df in R.items():
        s, cr = score(df)
        if base is not None: summ[nm]["crps_vs_G1"] = boot(df.game_id, cr, base[1])
    dump(f"rbsim_{split}.json", summ)
    for k, v in summ.items(): print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()})
