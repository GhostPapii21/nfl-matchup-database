"""Out-of-sample carry-level tests for RB-D1 (player lane skill), RB-D2 (defense lane vulnerability),
RB-D3 (coaching lane adaptation) and RB-D5 (explosive / bucket distribution).
Selection on DEV (2025 wk10-18); frozen values scored once on EVAL (2026 wk4-12). CIs: 90% game-clustered paired bootstrap."""
import itertools, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from common import OUT, DEV, EVAL, LANES, GROUP, BNAMES, boot, dump

def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))


def design(x, player=True, defense=True, lanefx=False, kx=300):
    Z = pd.DataFrame(index=x.index)
    for gname in ("edge", "tackle"): Z[f"g_{gname}"] = (x.lane.map(GROUP) == gname).astype(float)
    yl = x.yardline_100
    for lo, hi in ((0, 5), (5, 10), (10, 20), (20, 40), (40, 60), (60, 80)): Z[f"yl_{hi}"] = ((yl > lo) & (yl <= hi)).astype(float)
    for d_ in (2, 3, 4): Z[f"down{d_}"] = (x.down == d_).astype(float)
    Z["short"] = (x.ydstogo <= 2).astype(float); Z["long"] = (x.ydstogo >= 11).astype(float)
    bx = x.n_defense_box
    Z["box_light"] = (bx <= 6).astype(float); Z["box_heavy"] = (bx >= 8).astype(float); Z["box_na"] = bx.isna().astype(float)
    Z["shotgun"] = x.shotgun.fillna(0).astype(float)
    Z["q4_lead"] = ((x.qtr == 4) & (x.score_differential >= 9)).astype(float)
    Z["q4_trail"] = ((x.qtr == 4) & (x.score_differential <= -9)).astype(float)
    if player:
        Z["p_e10"] = logit((x.p_e10 + kx * x.mu_e10) / (x.p_n + kx)) - logit(x.mu_e10)
        Z["p_st"] = logit((x.p_st + kx * x.mu_st) / (x.p_n + kx)) - logit(x.mu_st)
        Z["p_r"] = x.p_s / (x.p_n + kx)
    if defense:
        Z["d_e10"] = logit((x.d_e10 + kx * x.mu_e10) / (x.d_n + kx)) - logit(x.mu_e10)
        Z["d_st"] = logit((x.d_st + kx * x.mu_st) / (x.d_n + kx)) - logit(x.mu_st)
        Z["d_r"] = x.d_s / (x.d_n + kx)
    if lanefx:
        Z["pl_e10"] = logit((x.pl_e10 + 25 * x.mu_e10) / (x.pl_n + 25)) - logit(x.mu_e10)
        Z["dl_e10"] = logit((x.dl_e10 + 25 * x.mu_e10) / (x.dl_n + 25)) - logit(x.mu_e10)
    return Z.values




def main():
    global F, dev, ev, res
    F = pd.read_parquet(OUT / "carry_features.parquet")
    dev, ev = F[F.t.isin(DEV)], F[F.t.isin(EVAL)]
    res = {"n_dev": len(dev), "n_eval": len(ev)}


    # ---------------------------------------------------------------- D1/D2 efficiency
    def eff(x, k1=300, k2=None, kd=None, kdl=None, ko=None, long=False, repo=False):
        if repo:  # repo directional(): lane mean shrunk to the player's raw mean with k=25 (no league shrink)
            p0 = np.where(x.p_n > 0, x.p_s / x.p_n.clip(lower=1), 0)
            return x.mu_l + np.where(x.p_n > 0, (x.pl_s + 25 * p0) / (x.pl_n + 25), 0)
        ri = (x.pa_s / (x.pa_n + k1)) if long else (x.p_s / (x.p_n + k1))
        y = x.mu_l + ri
        if k2 is not None: y = y + (x.pl_s - x.pl_n * ri) / (x.pl_n + k2)
        if kd is not None:
            vd = x.d_s / (x.d_n + kd); y = y + vd
            if kdl is not None: y = y + (x.dl_s - x.dl_n * vd) / (x.dl_n + kdl)
        if ko is not None: y = y + x.o_s / (x.o_n + ko)
        return y


    def mse(x, p, col="yw"): return (x[col] - p) ** 2


    grid = {}
    for k1 in (25, 50, 100, 200, 300, 500, 1000, 1e9):
        grid[f"player_k1={k1}"] = mse(dev, eff(dev, k1)).mean()
        grid[f"player_long_k1={k1}"] = mse(dev, eff(dev, k1, long=True)).mean()
    grid["league_only"] = mse(dev, dev.mu_l).mean()
    best_k1 = min((25, 50, 100, 200, 300, 500, 1000, 1e9), key=lambda k: grid[f"player_k1={k}"])
    best_long = min((25, 50, 100, 200, 300, 500, 1000, 1e9), key=lambda k: grid[f"player_long_k1={k}"])
    use_long = grid[f"player_long_k1={best_long}"] < grid[f"player_k1={best_k1}"]
    K1 = best_long if use_long else best_k1
    for k2 in (5, 25, 100, 400, 1600):
        grid[f"+lane_k2={k2}"] = mse(dev, eff(dev, K1, k2, long=use_long)).mean()
    for kd in (100, 300, 1000, 3000):
        grid[f"+def_kd={kd}"] = mse(dev, eff(dev, K1, kd=kd, long=use_long)).mean()
    KD = min((100, 300, 1000, 3000), key=lambda k: grid[f"+def_kd={k}"])
    for kdl in (5, 25, 100, 400, 1600):
        grid[f"+def+deflane_kdl={kdl}"] = mse(dev, eff(dev, K1, kd=KD, kdl=kdl, long=use_long)).mean()
    for ko in (300, 1000, 3000):
        grid[f"+def+off_ko={ko}"] = mse(dev, eff(dev, K1, kd=KD, ko=ko, long=use_long)).mean()
    KO = min((300, 1000, 3000), key=lambda k: grid[f"+def+off_ko={k}"])
    grid["repo_directional_k25"] = mse(dev, eff(dev, repo=True)).mean()
    res["d1d2_dev_grid_mse_winsor"] = {k: round(v, 4) for k, v in grid.items()}
    res["d1d2_selected"] = {"k1": K1, "player_window": "2-season" if use_long else "W13", "kd": KD, "ko": KO}

    specs = {"league": dict(), "player": dict(k1=K1, long=use_long), "player+lane(D1,k2=25)": dict(k1=K1, k2=25, long=use_long),
             "player+def(D2 overall)": dict(k1=K1, kd=KD, long=use_long), "player+def+deflane(D2 lane,kdl=25)": dict(k1=K1, kd=KD, kdl=25, long=use_long),
             "player+def+off": dict(k1=K1, kd=KD, ko=KO, long=use_long)}
    for nm, x in (("dev", dev), ("eval", ev)):
        pr = {s: (x.mu_l if not kw else eff(x, **kw)) for s, kw in specs.items()}
        pr["repo_directional_k25"] = eff(x, repo=True)
        out = {}
        for s, p in pr.items():
            out[s] = {"mse_winsor": round(mse(x, p).mean(), 4), "mse_raw": round(mse(x, p, "yards").mean(), 3),
                      "vs_player_winsor": boot(x.game_id, mse(x, p), mse(x, pr["player"])),
                      "vs_league_winsor": boot(x.game_id, mse(x, p), mse(x, x.mu_l))}
        res[f"d1d2_{nm}"] = out

    # ---------------------------------------------------------------- D3 lane choice
    def lane_ll(x, alpha=10, beta=0.0, gamma=0.0, kd=KD, kdl=25):
        pc = x[[f"pc_{L}" for L in LANES]].values; oc = x[[f"oc_{L}" for L in LANES]].values; lg = x[[f"lg_{L}" for L in LANES]].values
        osh = (oc + 5 * lg) / (oc.sum(1, keepdims=True) + 5)
        b = (pc + alpha * osh) / (pc.sum(1, keepdims=True) + alpha)
        vd = (x.d_s / (x.d_n + kd)).values[:, None]
        ds, dn = x[[f"ds_{L}" for L in LANES]].values, x[[f"dn_{L}" for L in LANES]].values
        V = vd + (ds - dn * vd) / (dn + kdl)
        dsh = x[[f"dsh_{L}" for L in LANES]].values; dshare = (dsh + 5 * lg) / (dsh.sum(1, keepdims=True) + 5)
        z = np.log(b) + beta * V + gamma * np.log(dshare / lg)
        z -= z.max(1, keepdims=True); p = np.exp(z); p /= p.sum(1, keepdims=True)
        idx = np.array([LANES.index(l) for l in x.lane])
        return np.log(p[np.arange(len(x)), idx])

    ll = {}
    for a in (2, 5, 10, 20, 50): ll[f"alpha={a}"] = lane_ll(dev, a).mean()
    A = max((2, 5, 10, 20, 50), key=lambda a: ll[f"alpha={a}"])
    for b in (-0.5, -0.25, -0.1, 0, 0.1, 0.25, 0.5, 1.0): ll[f"beta={b}"] = lane_ll(dev, A, beta=b).mean()
    B = max((-0.5, -0.25, -0.1, 0, 0.1, 0.25, 0.5, 1.0), key=lambda b: ll[f"beta={b}"])
    for gm in (-0.5, -0.25, 0, 0.25, 0.5, 1.0): ll[f"gamma={gm}"] = lane_ll(dev, A, gamma=gm).mean()
    G = max((-0.5, -0.25, 0, 0.25, 0.5, 1.0), key=lambda gm: ll[f"gamma={gm}"])
    # uniform-league reference
    res["d3_dev_ll_per_carry"] = {k: round(v, 5) for k, v in ll.items()}
    res["d3_selected"] = {"alpha": A, "beta_vulnerability": B, "gamma_def_faced_share": G}
    for nm, x in (("dev", dev), ("eval", ev)):
        base = lane_ll(x, A)
        res[f"d3_{nm}"] = {"ll_base": round(base.mean(), 5),
                           "beta_sel_minus_base": boot(x.game_id, lane_ll(x, A, beta=B), base),
                           "beta_0.5_minus_base": boot(x.game_id, lane_ll(x, A, beta=0.5), base),
                           "gamma_sel_minus_base": boot(x.game_id, lane_ll(x, A, gamma=G), base),
                           "league_share_only_minus_base": boot(x.game_id, np.log(x.apply(lambda r: r[f"lg_{r.lane}"], axis=1)), base)}

    # ---------------------------------------------------------------- D5 bucket distribution
    def bucket_eval(train, test, **kw):
        if kw.get("marginal"):
            p = np.bincount(train.bucket, minlength=9) / len(train); P = np.tile(p, (len(test), 1))
        else:
            m = LogisticRegression(C=1.0, max_iter=2000); m.fit(design(train, **{k: v for k, v in kw.items()}), train.bucket)
            P = np.zeros((len(test), 9)); P[:, m.classes_] = m.predict_proba(design(test, **kw))
        ll = -np.log(np.clip(P[np.arange(len(test)), test.bucket.values], 1e-9, 1))
        e10 = P[:, 5:].sum(1); e20 = P[:, 7:].sum(1)
        return P, ll, e10, e20


    variants = {"marginal": dict(marginal=True), "context": dict(player=False, defense=False),
                "context+player": dict(player=True, defense=False), "context+player+defense": dict(player=True, defense=True),
                "context+player+defense+lane": dict(player=True, defense=True, lanefx=True)}
    for nm, (tr, te) in (("dev", (F[(F.t < 202510)], dev)), ("eval", (F[F.t < 202600], ev))):
        out, base = {}, None
        for v, kw in variants.items():
            P, ll_, e10, e20 = bucket_eval(tr, te, **kw)
            y10, y20 = (te.yards >= 10).values, (te.yards >= 20).values
            if v == "context": base = (ll_, (e10 - y10) ** 2, (e20 - y20) ** 2)
            out[v] = {"logloss": round(ll_.mean(), 5), "brier10": round(((e10 - y10) ** 2).mean(), 5), "brier20": round(((e20 - y20) ** 2).mean(), 5),
                      "mean_p10": round(e10.mean(), 4), "obs10": round(y10.mean(), 4), "mean_p20": round(e20.mean(), 4), "obs20": round(y20.mean(), 4)}
            if base is not None and v != "context":
                out[v]["ll_minus_context"] = boot(te.game_id, ll_, base[0])
                out[v]["brier10_minus_context"] = boot(te.game_id, (e10 - y10) ** 2, base[1])
            if v == "context+player+defense" and nm == "eval":
                np.save(OUT / "bucket_probs_eval.npy", P)
        res[f"d5_{nm}"] = out
    # explosive-yardage tail: conditional distribution of 40+ carries and field cap
    c40 = F[F.yards >= 40]
    res["d5_tail"] = {"n_40plus": len(c40), "mean_40plus": round(c40.yards.mean(), 1), "median_40plus": float(c40.yards.median()),
                      "share_td_capped": round((c40.yards >= c40.yardline_100).mean(), 3),
                      "excess_over_40_mean": round((c40.yards - 40).mean(), 1),
                      "frac_of_40plus_that_were_fieldcapped": round(((c40.yardline_100 - c40.yards) <= 0).mean(), 3)}
    dump("carry_models.json", res)
    import json; print(json.dumps(res, indent=1, default=str)[:9000])


if __name__ == '__main__':
    main()
