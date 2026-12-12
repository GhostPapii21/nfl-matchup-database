"""Round-3 tier-conditioned W/X: fit (2025 wk10-18 only), build, score. See PREREGISTRATION.md (committed first).

  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py build --block fit      # W_vol / X_script reference quantiles
  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py build --block indep
  PYTHONPATH=. python3 research/eq_wx_tiers_r3_2026-12-02/run_r3.py fit
  PYTHONPATH=. python3 research/eq_wx_tiers_r3_2026-12-02/run_r3.py build --block fit|indep
  PYTHONPATH=. python3 research/eq_wx_tiers_r3_2026-12-02/run_r3.py score --block fit|indep
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research", "eq_vwx_2026-12-02"))
from engines.equations import common as CM, eq_w as W, eq_x as X, eq_w2 as W2, eq_x2 as X2  # noqa: E402
from engines.equations import eq_w_exact as W3, eq_x_exact as X3, tiers_exact as TR  # noqa: E402
import run_wx as R1  # noqa: E402  (round-1 row loader / seeding, read-only)

N = 2000
N_FIT = 1000
R1CFG = json.load(open(os.path.join(ROOT, "research", "eq_vwx_2026-12-02", "fit_choices.json")))
R2CFG = json.load(open(os.path.join(ROOT, "research", "eq_vwx_r2_2026-12-02", "fit_r2.json")))
FIT_FILE = os.path.join(HERE, "fit_exact.json")
OUT = os.path.join(CM.REPO, "runs", "eq_wx_exact")
R2OUT = os.path.join(CM.REPO, "runs", "eq_vwx_r2")
SEASON = {"fit": 2025, "indep": 2024}
LABEL = {"fit": "FIT block (in-sample): 2025 wk10-18",
         "indep": "second-look historical evaluation (block previously viewed by rounds 1-2, not a pristine holdout): 2024 wk10-18"}
TIERS = ("1A", "1B", "2", "3", "U")
SPEC_KW = {"1A": 80.0, "1B": 80.0, "2": 55.0, "3": 30.0}
SPEC_OW = {"1A": 0.35, "1B": 0.45, "2": 0.50, "3": 0.50}
SPEC_KX = {"1A": 25.0, "1B": 25.0, "2": 12.0, "3": 8.0}
POOL_KW, POOL_OW, POOL_KX = R1CFG["W"]["kappa"], R1CFG["W"]["lam_def"], R1CFG["X"]["kappa"]
N0 = 200.0
SIGMA = R2CFG["sigma_pre2024"]
PBT = R1CFG["X"]["plays_b_total"]
_G: dict = {}


# ------------------------------------------------------------------------------------------- shared state per week
def states(season, wk):
    k = (season, wk)
    if k not in _G:
        pbp = CM.load_pbp()
        if "tg" not in _G:
            _G["tg"] = W.targets_frame(pbp)
        ww = W2.WeekStateW2(_G["tg"], season, wk)
        xs = X2.WeekState2(pbp, season, wk, R2CFG["slopes_tau2"])
        xl = X2.WeekState2(pbp, season, wk, R2CFG["slopes_linear"])
        ts = TR.TierState(pbp, season, wk)
        rl = X3.RunLaw(xs, X.carries_frame(CM.window(pbp, season, wk)))
        _G[k] = dict(ww=ww, xs=xs, xl=xl, ts=ts, law=W3.CatchLaw(ww), rl=rl)
    return _G[k]


def bt_frame(block):
    b = pd.read_parquet(os.path.join(CM.REPO, R1.BT[block]))
    b["pos"] = b.player_id.map(CM.positions()).replace({"FB": "RB"})
    return b


def bt_frame_cached(block):
    if "bt_" + block not in _G:
        _G["bt_" + block] = bt_frame(block)
    return _G["bt_" + block]


def candidates(bt, gid, team, kind):
    if kind == "rec":
        s = bt[(bt.game_id == gid) & (bt.team == team) & (bt.market == "rec_yds") & bt.pos.isin(["WR", "TE", "RB"])]
    else:
        s = bt[(bt.game_id == gid) & (bt.team == team) & (bt.market == "rush_yds") & (bt.pos == "RB")]
    return sorted(set(s.player_id))


def game_env(gid, team):
    g = CM.load_games().set_index("game_id").loc[gid]
    home = team == g.home_team
    return (g.away_team if home else g.home_team), (g.spread_line if home else -g.spread_line), g.total_line


def w_tiers(st, cands):
    ts, ww = st["ts"], st["ww"]
    out = {}
    for p in cands:
        d = ww.base.player(p)
        pos = d["pos"]
        adot = float(ts.T.adot[p]) if p in ts.T.index and np.isfinite(ts.T.adot[p]) else d["adot"]
        out[p] = (ts.wtier(p), ts.tshare(p), pos, adot)
    return out


# ------------------------------------------------------------------------------------------- parameter sets
def wparams(cfg, var):
    v = cfg["W"]
    base = dict(vol=v["vol"], kappa_other=POOL_KW, joint=True, sigma_nu=v["sigma_nu"], alpha1=R2CFG["alpha1"]["alpha1"],
                alpha2=R2CFG["P4"]["alpha2"], family=v["family"], wholeplay=False, adot_shock_scale=v.get("adot_shock_scale", 0.0))
    if var == "U":
        return base | dict(kappa={t: POOL_KW for t in TIERS}, omega={t: POOL_OW for t in TIERS}, lam={t: v["lam_pool"] for t in TIERS})
    if var == "T":
        return base | dict(kappa=SPEC_KW | {"U": POOL_KW}, omega=SPEC_OW | {"U": POOL_OW}, lam={t: v["lam_pool"] for t in TIERS})
    th = base | dict(kappa=v["kappa_tier"], omega=v["omega_tier"], lam=v["lam_tier"])
    if var == "TH":
        return th
    if var == "TH_nojoint":
        return th | dict(joint=False)
    if var == "TH_noomega":
        return th | dict(omega={t: 0.0 for t in TIERS})
    if var == "TH_noshock":
        return th | dict(sigma_nu=0.0)
    if var == "TH_noadot":
        return th | dict(alpha1=None, alpha2=0.0)
    if var == "TH_wholeplay":
        return th | dict(wholeplay=True)
    raise KeyError(var)


W_VARS = ["U", "T", "TH", "TH_nojoint", "TH_noomega", "TH_noshock", "TH_noadot", "TH_wholeplay"]
X_VARS = ["U", "T", "TH", "TH_lin", "TH_noscript", "TH_r1law", "TH_noeta", "TH_novol"]


def xparams(cfg, var):
    v = cfg["X"]
    base = dict(sigma_eta=v["sigma_eta"], s_eps=v["s_eps"], beta_vol=v["beta_vol"], path="tau2", law="mix", prior="tier")
    if var == "U":
        return base | dict(kappa={t: POOL_KX for t in TIERS}, gamma={t: v["gamma_pool"] for t in TIERS},
                           delta={t: v["delta_pool"] for t in TIERS}, prior="global")
    if var == "T":
        return base | dict(kappa=SPEC_KX | {"U": POOL_KX}, gamma={t: v["gamma_pool"] for t in TIERS}, delta={t: v["delta_pool"] for t in TIERS})
    th = base | dict(kappa=v["kappa_tier"], gamma=v["gamma_tier"], delta=v["delta_tier"])
    return {"TH": th, "TH_lin": th | dict(path="linear"), "TH_noscript": th | dict(gamma={t: 0.0 for t in TIERS}, delta={t: 0.0 for t in TIERS}),
            "TH_r1law": th | dict(law="r1"), "TH_noeta": th | dict(sigma_eta=0.0), "TH_novol": th | dict(beta_vol=0.0)}[var]


def sim_x_team(rng_seed, n, st, cands, team, spread, total, P):
    rng = np.random.default_rng(rng_seed)
    xs = st["xs"] if P["path"] == "tau2" else st["xl"]
    ts = st["ts"]
    sc = X2.simulate_script_segments(rng, n, xs, team, spread, total, SIGMA, PBT)
    tiers = [ts.rtier(p) for p in cands]
    m = np.array([float(np.clip(ts.cshare(p), 0.003, 0.9)) for p in cands])
    kap = np.array([P["kappa"][t] for t in tiers], float)
    C, other = X3.allocate_segments(rng, sc, m, kap, tiers, P["gamma"], P["delta"], POOL_KX)
    eta = rng.normal(0, P["sigma_eta"], n) if P["sigma_eta"] > 0 else np.zeros(n)
    eps = rng.normal(0, P["s_eps"], n) if P["s_eps"] > 0 else np.zeros(n)
    out = {"_runs": sc["runs"].sum(0), "_other": other, "_final_margin": sc["final_margin_sim"]}
    for j, p in enumerate(cands):
        if P["law"] == "r1":
            Y = X.rush_yards(rng, C[:, j], xs.base, p, R1CFG["X"]["s_game"])
        else:
            pi = ts.pexp(p) if P["prior"] == "tier" else (float(ts.T.pexp_global[p]) if p in ts.T.index else ts.lg_pexp)
            Y = st["rl"].draw(rng, C[:, j], p, pi, eta, eps, P["beta_vol"])
        out[p] = {"carries": C[:, j], "yds": Y, "tier": tiers[j]}
    return out


def sim_w_team(rng_seed, n, st, cands, team, opp, total, spread, P, tiers=None):
    rng = np.random.default_rng(rng_seed)
    sc = X2.simulate_script_segments(np.random.default_rng(rng_seed + 1), 400, st["xs"], team, spread, total, SIGMA, PBT)
    script = float(X3.script_exp(sc, st["xs"], team).mean())
    tiers = tiers or w_tiers(st, cands)
    return W3.simulate_team(rng, n, st["ww"], st["law"], tiers, cands, team, opp, total, spread, script, P), script


def seed(*parts):
    return int(R1.rng_for(*parts).integers(0, 2 ** 62))


# ------------------------------------------------------------------------------------------- fit (2025 only)
def _vol_week(wk):
    pbp = CM.load_pbp()
    st = states(2025, wk)
    tg = _G["tg"]
    cur = tg[(tg.season == 2025) & (tg.week == wk)].groupby(["game_id", "posteam", "defteam"]).size().rename("t").reset_index()
    rows = []
    for r in cur.itertuples():
        opp, spread, total = game_env(r.game_id, r.posteam)
        sc = X2.simulate_script_segments(np.random.default_rng(seed("vol", r.game_id, r.posteam)), 400, st["xs"], r.posteam, spread, total, SIGMA, PBT)
        rows.append(dict(game_id=r.game_id, team=r.posteam, t=r.t, rate=st["ww"].base.team_t.get(r.posteam, st["ww"].base.lg_tt),
                         total=total, spread=spread, opp_rel=st["ww"].opp_rel.get(opp, 1.0), script=float(X3.script_exp(sc, st["xs"], r.posteam).mean())))
    del pbp
    return rows


def _alloc_rows_week(wk):
    """Observed shares for kappa/omega/gamma/delta fits: 2025 wk10-18 candidates (sim_v7's own pregame sets)."""
    pbp = CM.load_pbp()
    st = states(2025, wk)
    bt = bt_frame_cached("fit")
    P = pbp[(pbp.season == 2025) & (pbp.week == wk)]
    T = W.targets_frame(P)
    C = X.carries_frame(P)
    wr, xr, pl = [], [], []
    ts, ww = st["ts"], st["ww"]
    for (gid, team), sub in bt[bt.week == wk].groupby(["game_id", "team"]):
        opp, spread, total = game_env(gid, team)
        TT = int(((T.game_id == gid) & (T.posteam == team)).sum())
        tcount = T[(T.game_id == gid) & (T.posteam == team)].receiver_player_id.value_counts()
        for p in candidates(bt, gid, team, "rec"):
            d = ww.base.player(p)
            wr.append(dict(game_id=gid, pid=p, tier=ts.wtier(p), m=ts.tshare(p), da=ww.def_allow(opp, d["pos"]), T=TT, t=int(tcount.get(p, 0))))
        Cg = C[(C.game_id == gid) & (C.posteam == team)]
        TC = len(Cg)
        ccount = Cg.rusher_player_id.value_counts()
        backs = candidates(bt, gid, team, "rush")
        for p in backs:
            xr.append(dict(game_id=gid, pid=p, tier=ts.rtier(p), m=ts.cshare(p), T=TC, t=int(ccount.get(p, 0))))
        # play-level rows for gamma/delta (designed runs by this team, each candidate back)
        if backs and TC:
            mm = np.clip(Cg.score_differential.fillna(0).values / 7.0, -3, 3)
            tau = np.clip(1 - Cg.game_seconds_remaining.fillna(1800).values / 3600.0, 0, 1)
            for p in backs:
                pl.append(pd.DataFrame({"week": wk, "y": (Cg.rusher_player_id.values == p).astype(float), "m": mm, "tau": tau,
                                        "tier": ts.rtier(p), "off": X2._logit(np.clip(ts.cshare(p), 0.005, 0.9))}))
    return wr, xr, (pd.concat(pl) if pl else pd.DataFrame())


def kappa_moment(df) -> float:
    m = np.clip(df.m.values, 0.003, 0.9)
    T = df["T"].values.astype(float)
    ok = T > 0
    x = df.t.values[ok] / T[ok]
    m, T = m[ok], T[ok]
    num = np.sum((x - m) ** 2 - m * (1 - m) / T)
    den = np.sum(m * (1 - m) * (1 - 1 / T))
    inv = max(num / den, 1e-3)
    return float(1 / inv - 1)


def pool_log(raw, pooled, n):
    w = n / (n + N0)
    return float(np.exp(w * np.log(max(raw, 1.0)) + (1 - w) * np.log(max(pooled, 1.0))))


def omega_grid(df) -> float:
    best, arg = None, 0.0
    for om in np.round(np.arange(0.0, 1.01, 0.05), 2):
        p = np.clip(df.m.values * (1 + om * (df.da.values - 1)), 1e-4, 0.95)
        ll = np.sum(df.t.values * np.log(p) + (df["T"].values - df.t.values) * np.log(1 - p))
        if best is None or ll > best + 1e-9:
            best, arg = ll, float(om)
    return arg


def fit_script(PL, ridge_h):
    """gamma_t = gamma + u_t, delta_t = delta + v_t; ridge ridge_h on u, v (partial pooling). Newton on Bernoulli rows."""
    tiers = list(TIERS)
    mt = (PL.m * PL.tau).values
    B = ((PL.m > 2.5) & (PL.tau > 0.75)).values.astype(float)
    Ti = np.column_stack([(PL.tier == t).values.astype(float) for t in tiers])
    if ridge_h is None:
        Xd = np.column_stack([mt, -B])
        pen = np.array([1.0, 1.0])
    else:
        Xd = np.column_stack([mt, -B] + [mt * Ti[:, j] for j in range(len(tiers))] + [-B * Ti[:, j] for j in range(len(tiers))])
        pen = np.r_[1.0, 1.0, np.full(2 * len(tiers), ridge_h)]
    y, off = PL.y.values, PL.off.values
    b = np.zeros(Xd.shape[1])
    for _ in range(100):
        mu = X2._expit(off + Xd @ b)
        H = Xd.T @ (Xd * (mu * (1 - mu))[:, None]) + np.diag(pen)
        step = np.linalg.solve(H, Xd.T @ (y - mu) - pen * b)
        b += step
        if np.abs(step).max() < 1e-9:
            break
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    if ridge_h is None:
        return {"gamma": float(b[0]), "delta": float(b[1]), "se": [float(se[0]), float(se[1])]}
    k = len(tiers)
    return {"gamma_tier": {t: float(b[0] + b[2 + j]) for j, t in enumerate(tiers)},
            "delta_tier": {t: float(b[1] + b[2 + k + j]) for j, t in enumerate(tiers)},
            "gamma": float(b[0]), "delta": float(b[1])}


def script_ll(PL, fit):
    mt = (PL.m * PL.tau).values
    B = ((PL.m > 2.5) & (PL.tau > 0.75)).values.astype(float)
    g = PL.tier.map(fit["gamma_tier"]).values
    d = PL.tier.map(fit["delta_tier"]).values
    mu = X2._expit(PL.off.values + g * mt - d * B)
    return float(np.mean(CM.logloss(mu, PL.y.values)))


def llc(q, y, line):
    return 0.5 * float(CM.logloss(CM.p_over_q(q, line), float(y > line))) + 0.5 * float(CM.logloss(CM.p_over_q(q, line + 20), float(y > line + 20)))


def _grid_w_week(args):
    wk, cfg, combos = args
    rec, _ = R1.load_rows("fit")
    rec = rec[rec.week == wk]
    bt = bt_frame_cached("fit")
    st = states(2025, wk)
    res = {c: [] for c in combos}
    for (gid, team), rr in rec.groupby(["game_id", "team"]):
        opp, spread, total = game_env(gid, team)
        cands = candidates(bt, gid, team, "rec")
        tiers = w_tiers(st, cands)
        for c in combos:
            P = wparams(cfg, "U") | dict(family=c[0], sigma_nu=c[1], lam={t: c[2] for t in TIERS}, adot_shock_scale=0.0 if c[3] is None else c[3])
            o, _ = sim_w_team(seed("fitW", gid, team), N_FIT, st, cands, team, opp, total, spread, P, tiers)
            for r in rr.itertuples():
                res[c].append((r.player_id, tiers[r.player_id][0], llc(np.quantile(o[r.player_id]["yds"], CM.GRID), r.actual, r.proxy_line)))
    return res


def _grid_x_week(args):
    wk, cfg, combos = args
    _, rush = R1.load_rows("fit")
    rush = rush[rush.week == wk]
    bt = bt_frame_cached("fit")
    st = states(2025, wk)
    res = {c: [] for c in combos}
    for (gid, team), rr in rush.groupby(["game_id", "team"]):
        opp, spread, total = game_env(gid, team)
        cands = candidates(bt, gid, team, "rush")
        for c in combos:
            P = xparams(cfg, "U") | dict(s_eps=c[0], sigma_eta=c[1], beta_vol=c[2], prior="tier")
            o = sim_x_team(seed("fitX", gid, team), N_FIT, st, cands, team, spread, total, P)
            for r in rr.itertuples():
                if r.player_id in o:
                    res[c].append((r.player_id, o[r.player_id]["tier"], llc(np.quantile(o[r.player_id]["yds"], CM.GRID), r.actual, r.proxy_line)))
    return res


def _merge(parts):
    out = {}
    for p in parts:
        for k, v in p.items():
            out.setdefault(k, []).extend(v)
    return out


def _best(res, size):
    m = {k: float(np.mean([x[2] for x in v])) for k, v in res.items()}
    lo = min(m.values())
    return min([k for k, v in m.items() if v <= lo + 1e-5], key=size), m


def fit_stage():
    t0 = time.time()
    CM.load_pbp()
    for wk in range(10, 19):   # precompute in the parent so forked workers share them
        states(2025, wk)
    bt_frame_cached("fit")
    cfg = {"prereg": "PREREGISTRATION.md", "fit_block": "2025 wk10-18 only",
           "reused_from_round2_fit_2025": {"slopes_tau2": R2CFG["slopes_tau2"], "slopes_linear": R2CFG["slopes_linear"],
                                            "alpha1": R2CFG["alpha1"], "alpha2": R2CFG["P4"]["alpha2"], "sigma_pre2024": SIGMA}}
    with mp.get_context("fork").Pool(4) as pool:
        vr = sum(pool.map(_vol_week, range(10, 19)), [])
        ar = pool.map(_alloc_rows_week, range(10, 19))
    vol = W3.fit_volume3(pd.DataFrame(vr))
    print("vol3", vol, f"{time.time() - t0:.0f}s", flush=True)
    WR = pd.DataFrame(sum([a[0] for a in ar], []))
    XR = pd.DataFrame(sum([a[1] for a in ar], []))
    PL = pd.concat([a[2] for a in ar], ignore_index=True)
    # W kappa / omega, hierarchical (log-scale partial pooling toward the pooled estimate, n0 = 200 player-games)
    kw_pool, ow_pool = kappa_moment(WR), omega_grid(WR)
    kt, ot, kraw, oraw, nw = {}, {}, {}, {}, {}
    for t in TIERS:
        s = WR[WR.tier == t]
        nw[t] = int(len(s))
        kraw[t] = kappa_moment(s) if len(s) > 20 else kw_pool
        oraw[t] = omega_grid(s) if len(s) > 20 else ow_pool
        kt[t] = pool_log(kraw[t], kw_pool, len(s))
        w = len(s) / (len(s) + N0)
        ot[t] = float(w * oraw[t] + (1 - w) * ow_pool)
    kx_pool = kappa_moment(XR)
    kxt, kxraw, nx = {}, {}, {}
    for t in TIERS:
        s = XR[XR.tier == t]
        nx[t] = int(len(s))
        kxraw[t] = kappa_moment(s) if len(s) > 20 else kx_pool
        kxt[t] = pool_log(kxraw[t], kx_pool, len(s))
    pooled = fit_script(PL, None)
    # ridge for tier deviations chosen by leave-one-week-out log loss on 2025 play rows
    cv = {}
    for rh in (1.0, 10.0, 100.0, 1000.0):
        lls = []
        for wk in range(10, 19):
            f = fit_script(PL[PL.week != wk], rh)
            lls.append(script_ll(PL[PL.week == wk], f) * (PL.week == wk).sum())
        cv[rh] = float(np.sum(lls) / len(PL))
    rh = min(cv, key=lambda k: (round(cv[k], 7), -k))
    hier = fit_script(PL, rh)
    cfg["W"] = {"vol": vol, "kappa_pool_moment": kw_pool, "omega_pool_fit": ow_pool, "kappa_tier_raw": kraw, "omega_tier_raw": oraw,
                "kappa_tier": kt, "omega_tier": ot, "n_player_games_by_tier": nw}
    cfg["X"] = {"kappa_pool_moment": kx_pool, "kappa_tier_raw": kxraw, "kappa_tier": kxt, "n_player_games_by_tier": nx,
                "gamma_pool": pooled["gamma"], "delta_pool": pooled["delta"], "script_pool_se": pooled["se"],
                "script_ridge_cv_logloss": {str(k): v for k, v in cv.items()}, "script_ridge": rh,
                "gamma_tier": hier["gamma_tier"], "delta_tier": hier["delta_tier"], "n_play_rows": int(len(PL)),
                "n_play_rows_by_tier": PL.tier.value_counts().to_dict(), "n_blowout_rows": int(((PL.m > 2.5) & (PL.tau > 0.75)).sum())}
    print("alloc", json.dumps({k: cfg["W"][k] for k in ("kappa_tier", "omega_tier")}), json.dumps({k: cfg["X"][k] for k in ("kappa_tier", "gamma_tier", "delta_tier")}), f"{time.time() - t0:.0f}s", flush=True)
    # ---- W efficiency grids (on U allocation): family at sigma_nu 0; then sigma_nu x lambda; then tier lambda
    cfg["W"].update(sigma_nu=0.0, family="gamma", lam_pool=0.0)
    with mp.get_context("fork").Pool(4) as pool:
        combos = [(f, 0.0, 0.0, None) for f in ("gamma", "lognormal")]
        r = _merge(pool.map(_grid_w_week, [(wk, cfg, combos) for wk in range(10, 19)]))
        (fam, _, _, _), mfam = _best(r, lambda k: 0 if k[0] == "gamma" else 1)
        cfg["W"]["family"] = fam
        combos = [(fam, s, l, None) for s in (0.0, 0.1, 0.2, 0.3) for l in ((0.0,) if s == 0 else (0.0, 0.5, 1.0))]
        r = _merge(pool.map(_grid_w_week, [(wk, cfg, combos) for wk in range(10, 19)]))
        (_, sn, lp, _), msl = _best(r, lambda k: k[1] + k[2])
        cfg["W"].update(sigma_nu=sn, lam_pool=lp)
        # Select common-shock aDOT scaling only on training games.
        shock_grid = [(fam, sn, lp, scale) for scale in (0.0, 0.025)]
        shock_results = _merge(pool.map(_grid_w_week, [(wk, cfg, shock_grid) for wk in range(10, 19)]))
        chosen, shock_scores = _best(shock_results, lambda k: k[3])
        cfg["W"]["adot_shock_scale"] = chosen[3]
        cfg["W"]["adot_shock_grid_LLc"] = {str(k): v for k,v in shock_scores.items()}
        # tier lambda: per tier the grid value with the lowest LLc on that tier's rows, partially pooled to lam_pool
        lt, lraw = {}, {}
        if sn > 0:
            combos = [(fam, sn, l, None) for l in (0.0, 0.5, 1.0)]
            r = _merge(pool.map(_grid_w_week, [(wk, cfg, combos) for wk in range(10, 19)]))
            for t in TIERS:
                m = {c[2]: np.mean([x[2] for x in v if x[1] == t]) for c, v in r.items() if any(x[1] == t for x in v)}
                n = sum(1 for x in next(iter(r.values())) if x[1] == t)
                lraw[t] = float(min(m, key=lambda k: (round(m[k], 5), k))) if m else lp
                w = n / (n + N0)
                lt[t] = float(w * lraw[t] + (1 - w) * lp)
        else:
            lt = {t: lp for t in TIERS}
            lraw = {t: None for t in TIERS}
        cfg["W"].update(lam_tier=lt, lam_tier_raw=lraw, grid_family_LLc={str(k): v for k, v in mfam.items()},
                        grid_sigma_lambda_LLc={str(k): v for k, v in msl.items()})
        print("W grids", cfg["W"]["family"], sn, lp, lt, f"{time.time() - t0:.0f}s", flush=True)
        # ---- X grids (on U allocation, tier explosive prior): s_eps x sigma_eta at beta 0, then beta_vol
        cfg["X"].update(s_eps=0.0, sigma_eta=0.0, beta_vol=0.0)
        combos = [(se, sg, 0.0) for se in (0.0,) for sg in (0.0, 0.2, 0.4)]
        r = _merge(pool.map(_grid_x_week, [(wk, cfg, combos) for wk in range(10, 19)]))
        (se, sg, _), m1 = _best(r, lambda k: k[0] + k[1])
        combos = [(se, sg, b) for b in (0.0, 0.1, 0.2)]
        r2 = _merge(pool.map(_grid_x_week, [(wk, cfg, combos) for wk in range(10, 19)]))
        (_, _, bv), m2 = _best(r2, lambda k: k[2])
        cfg["X"].update(s_eps=se, sigma_eta=sg, beta_vol=bv, grid_eps_eta_LLc={str(k): v for k, v in m1.items()},
                        grid_beta_vol_LLc={str(k): v for k, v in m2.items()})
    print("X grids", se, sg, bv, f"{time.time() - t0:.0f}s", flush=True)
    # double-count check: partial correlation of realized ypc with realized-carries deviation, holding realized margin (2025 fit rows)
    _, rush = R1.load_rows("fit")
    pbp = CM.load_pbp()
    g = CM.load_games().set_index("game_id")
    rr = rush.assign(ypc=rush.actual / rush.c_actual.clip(lower=1),
                     cdev=rush.c_actual - rush.c_mc_q.map(lambda q: float(np.mean(CM.q_from_json(q)))),
                     marg=[(g.loc[a].result if t == g.loc[a].home_team else -g.loc[a].result) for a, t in zip(rush.game_id, rush.team)])
    rr = rr[rush.c_actual >= 5]
    Xd = np.column_stack([np.ones(len(rr)), rr.marg])
    res = lambda v: v - Xd @ np.linalg.lstsq(Xd, v, rcond=None)[0]
    cfg["X"]["double_count_check"] = {"partial_corr_ypc_vs_carry_deviation_given_margin": float(np.corrcoef(res(rr.ypc.values), res(rr.cdev.values))[0, 1]),
                                      "raw_corr": float(np.corrcoef(rr.ypc, rr.cdev)[0, 1]), "n": int(len(rr)),
                                      "note": "carry deviation = actual - sim_v7 mc mean (pregame); used only as a diagnostic, never as a predictor"}
    cfg["fit_seconds"] = round(time.time() - t0)
    json.dump(cfg, open(FIT_FILE, "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in cfg.items()}, indent=1, default=float)[:4000])


# ------------------------------------------------------------------------------------------- build
def _build_week(args):
    block, wk, cfg = args
    season = SEASON[block]
    rec, rush = R1.load_rows(block)
    bt = bt_frame_cached(block)
    st = states(season, wk)
    out = {"rec": [], "rush": [], "checks": []}
    rec, rush = rec[rec.week == wk], rush[rush.week == wk]
    for (gid, team), rr in rec.groupby(["game_id", "team"]):
        opp, spread, total = game_env(gid, team)
        cands = candidates(bt, gid, team, "rec")
        tiers = w_tiers(st, cands)
        rows = {r.player_id: dict(game_id=gid, player_id=r.player_id, week=wk, team=team, tier=tiers[r.player_id][0],
                                  share=tiers[r.player_id][1], adot=tiers[r.player_id][3], pos=tiers[r.player_id][2]) for r in rr.itertuples()}
        for v in W_VARS:
            o, script = sim_w_team(seed(block, "W3", gid, team), N, st, cands, team, opp, total, spread, wparams(cfg, v), tiers)
            tsum = np.sum([o[p]["targets"] for p in cands], axis=0)
            out["checks"].append(dict(kind="rec", var=v, game_id=gid, team=team, max_excess=int((tsum - o["_team_targets"]).max()),
                                      rec_gt_tgt=int(sum(int((o[p]["catches"] > o[p]["targets"]).sum()) for p in cands)),
                                      neg_yds_share=float(np.mean([np.mean(o[p]["yds"] < 0) for p in cands])),
                                      nu_corr=float(np.corrcoef(o[cands[0]]["yds"], o[cands[1]]["yds"])[0, 1]) if len(cands) > 1 and np.std(o[cands[0]]["yds"]) > 0 and np.std(o[cands[1]]["yds"]) > 0 else None))
            for p, row in rows.items():
                row[f"{v}|yds"] = np.quantile(o[p]["yds"], CM.GRID).astype(np.float32)
                row[f"{v}|tgt"] = np.quantile(o[p]["targets"], CM.GRID).astype(np.float32)
                row["script_exp"] = script
        out["rec"].extend(rows.values())
    for (gid, team), rr in rush.groupby(["game_id", "team"]):
        opp, spread, total = game_env(gid, team)
        cands = candidates(bt, gid, team, "rush")
        rows = {}
        for v in X_VARS:
            o = sim_x_team(seed(block, "X3", gid, team), N, st, cands, team, spread, total, xparams(cfg, v))
            csum = np.sum([o[p]["carries"] for p in cands], axis=0) + o["_other"]
            out["checks"].append(dict(kind="rush", var=v, game_id=gid, team=team, carries_reconcile=bool(np.all(csum == o["_runs"])),
                                      neg_yds_share=float(np.mean([np.mean(o[p]["yds"] < 0) for p in cands]))))
            for r in rr.itertuples():
                if r.player_id not in o:
                    continue
                row = rows.setdefault(r.player_id, dict(game_id=gid, player_id=r.player_id, week=wk, team=team, tier=o[r.player_id]["tier"],
                                                        share=st["ts"].cshare(r.player_id), pexp=st["ts"].pexp(r.player_id)))
                row[f"{v}|yds"] = np.quantile(o[r.player_id]["yds"], CM.GRID).astype(np.float32)
                row[f"{v}|car"] = np.quantile(o[r.player_id]["carries"], CM.GRID).astype(np.float32)
        out["rush"].extend(rows.values())
    print(f"{block} wk{wk} done", flush=True)
    return out


def build(block):
    cfg = json.load(open(FIT_FILE))
    season = SEASON[block]
    CM.load_pbp()
    weeks0 = sorted(set(R1.load_rows(block)[0].week))
    for wk in weeks0:
        states(season, wk)
    bt_frame_cached(block)
    weeks = sorted(set(R1.load_rows(block)[0].week))
    t0 = time.time()
    with mp.get_context("fork").Pool(4) as pool:
        parts = pool.map(_build_week, [(block, wk, cfg) for wk in weeks])
    os.makedirs(OUT, exist_ok=True)
    for k in ("rec", "rush"):
        df = pd.DataFrame(sum([p[k] for p in parts], []))
        for c in df.columns:
            if isinstance(df[c].iloc[0], np.ndarray):
                df[c] = df[c].map(lambda a: a.tolist())
        df.to_parquet(os.path.join(OUT, f"q3_{block}_{k}.parquet"), compression="gzip")
    pd.DataFrame(sum([p["checks"] for p in parts], [])).to_csv(os.path.join(OUT, f"checks_{block}.csv"), index=False)
    print(f"build {block} {season}: {time.time() - t0:.0f}s")


# ------------------------------------------------------------------------------------------- score
FIXED = (40, 60, 80, 100)


def metrics(qs, y, line):
    P = {k: np.array([CM.p_over_q(q, L + k) for q, L in zip(qs, line)]) for k in (0, 20, 30)}
    H = {k: (y > line + k).astype(float) for k in (0, 20, 30)}
    m = {f"LL{k}": CM.logloss(P[k], H[k]) for k in P}
    m["LLc"] = 0.5 * m["LL0"] + 0.5 * m["LL20"]
    m["Brier0"], m["Brier20"] = CM.brier(P[0], H[0]), CM.brier(P[20], H[20])
    m["CRPS"] = np.array([CM.crps_q(q, a) for q, a in zip(qs, y)])
    m["bias"] = qs.mean(1) - y
    m["cov80"] = ((y >= qs[:, 10]) & (y <= qs[:, 90])).astype(float)
    m["cov90"] = ((y >= qs[:, 5]) & (y <= qs[:, 95])).astype(float)
    for lv in (80, 90, 95):
        m[f"above_p{lv}"] = (y > qs[:, lv]).astype(float)
    for t in FIXED:
        p = np.array([CM.p_over_q(q, t) for q in qs])
        m[f"fixLL{t}"] = CM.logloss(p, (y > t).astype(float))
    m["_p20"], m["_h20"] = P[20], H[20]
    return m


def accept(a, b, gid) -> dict:
    """Rico's rule, verbatim: (a) LLc hi90 < 0; or (b) one of LL0/LL20 hi90 < 0, the other hi90 < +0.002, CRPS hi90 < +0.05."""
    d = {k: CM.paired_boot(gid, a[k], b[k]) for k in ("LL0", "LL20", "LL30", "LLc", "CRPS", "Brier0", "Brier20", "bias")}
    ra = d["LLc"]["hi90"] < 0
    rb = ((d["LL0"]["hi90"] < 0 and d["LL20"]["hi90"] < 0.002) or (d["LL20"]["hi90"] < 0 and d["LL0"]["hi90"] < 0.002)) and d["CRPS"]["hi90"] < 0.05
    d["rule_a_LLc"], d["rule_b_threshold_noninf"], d["PASS"] = bool(ra), bool(rb), bool(ra or rb)
    return d


def summarize(M, gid, mask=None):
    sel = (lambda v: v[mask]) if mask is not None else (lambda v: v)
    g = sel(gid)
    s = {k: round(float(np.mean(sel(v))), 5) for k, v in M.items() if not k.startswith("_")}
    from importlib import import_module
    R2 = import_module("run_r2")
    s["slope_line+20"] = R2.slope_ci(sel(M["_p20"]), sel(M["_h20"]), g) if len(g) >= 30 else None
    s["n_rows"], s["n_games"] = int(len(g)), int(len(set(g)))
    s["LOW_N"] = bool(len(g) < 60 or len(set(g)) < 30)
    return s


def score(block):
    sys.path.insert(0, os.path.join(ROOT, "research", "eq_vwx_r2_2026-12-02"))
    out = {"block": block, "label": LABEL[block], "threshold": "model threshold (point-in-time sim_v7 median + 0.5) - NOT a market line",
           "market_lines": "UNAVAILABLE for 2024/2025 (no stored pregame book prices before 2026 wk8); fixed thresholds reported separately",
           "bootstrap": "paired game-clustered bootstrap, B=2000, seed 7, 90% interval",
           "rule": "PASS = LLc hi90<0, OR (one of LL0/LL20 hi90<0 AND other hi90<+0.002 AND CRPS hi90<+0.05)"}
    for mk, kind, vars_, ref in (("rec_yds", "rec", W_VARS, "W_vol"), ("rush_yds", "rush", X_VARS, "X_script")):
        rows = pd.read_parquet(os.path.join(R2OUT, f"rows_{block}_{kind}.parquet"))
        q2 = pd.read_parquet(os.path.join(R2OUT, f"q_{block}_{kind}.parquet"))[["game_id", "player_id", "week", f"{ref}|yds"]]
        q3 = pd.read_parquet(os.path.join(OUT, f"q3_{block}_{kind}.parquet"))
        rows = rows.merge(q2, on=["game_id", "player_id", "week"]).merge(q3, on=["game_id", "player_id", "week"], suffixes=("", "_r3"))
        y, line, gid = rows.actual.values, rows.proxy_line.values, rows.game_id.values
        M = {"mc": metrics(np.stack([CM.q_from_json(s) for s in rows["mc_q"]]), y, line)}
        M[ref] = metrics(np.stack(rows[f"{ref}|yds"].values), y, line)
        for v in vars_:
            M[v] = metrics(np.stack(rows[f"{v}|yds"].values), y, line)
        tier = rows.tier.values
        blk = {"n_rows": int(len(rows)), "n_games": int(len(set(gid))), "tier_counts": pd.Series(tier).value_counts().to_dict(),
               "absolute": {m: summarize(M[m], gid) for m in M}, "by_tier": {}, "comparisons": {}}
        for t in TIERS:
            mk_ = tier == t
            if mk_.sum() == 0:
                continue
            blk["by_tier"][t] = {m: summarize(M[m], gid, mk_) for m in ("mc", ref, "U", "T", "TH")}
            blk["by_tier"][t]["TH_vs_U"] = accept({k: v[mk_] for k, v in M["TH"].items()}, {k: v[mk_] for k, v in M["U"].items()}, gid[mk_])
            blk["by_tier"][t]["TH_vs_mc"] = accept({k: v[mk_] for k, v in M["TH"].items()}, {k: v[mk_] for k, v in M["mc"].items()}, gid[mk_])
        C = blk["comparisons"]
        for v in ("U", "T", "TH"):
            C[f"{v}_vs_mc"] = accept(M[v], M["mc"], gid)
            C[f"{v}_vs_{ref}"] = accept(M[v], M[ref], gid)
        C["T_vs_U"] = accept(M["T"], M["U"], gid)
        C["TH_vs_U"] = accept(M["TH"], M["U"], gid)
        C["TH_vs_T"] = accept(M["TH"], M["T"], gid)
        for v in vars_:
            if v.startswith("TH_"):
                C[f"TH_vs_{v}"] = accept(M["TH"], M[v], gid)   # negative = the removed component helped
        blk["fixed_thresholds"] = {m: {f"LL>{t}": round(float(M[m][f"fixLL{t}"].mean()), 5) for t in FIXED} for m in M}
        blk["fixed_threshold_deltas_TH_vs_mc"] = {f">{t}": CM.paired_boot(gid, M["TH"][f"fixLL{t}"], M["mc"][f"fixLL{t}"]) for t in FIXED}
        blk["fixed_threshold_deltas_TH_vs_ref"] = {f">{t}": CM.paired_boot(gid, M["TH"][f"fixLL{t}"], M[ref][f"fixLL{t}"]) for t in FIXED}
        prom = {}
        for v in ("U", "T", "TH"):
            prom[v] = bool(C[f"{v}_vs_mc"]["PASS"] and C[f"{v}_vs_{ref}"]["PASS"])
        prom["tiers_add_value_T"] = bool(prom["T"] and C["T_vs_U"]["PASS"])
        prom["tiers_add_value_TH"] = bool(prom["TH"] and C["TH_vs_U"]["PASS"])
        blk["promotion"] = prom
        out[mk] = blk
    json.dump(out, open(os.path.join(HERE, f"results_exact_{block}.json"), "w"), indent=1, default=float)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["fit", "build", "score"])
    ap.add_argument("--block", default="indep")
    a = ap.parse_args()
    if a.stage == "fit":
        fit_stage()
    elif a.stage == "build":
        build(a.block)
    else:
        r = score(a.block)
        print(json.dumps({mk: r[mk]["promotion"] for mk in ("rec_yds", "rush_yds")}, indent=1))
