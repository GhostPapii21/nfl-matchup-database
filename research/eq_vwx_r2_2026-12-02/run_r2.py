"""Round-2 W/X ablations (t560u Priorities 1-4). See PREREGISTRATION_R2.md (committed before any fit).

  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py diag_tau          # linear-tau artifact check (2025 fit plays)
  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py fit               # every round-2 setting, 2025 wk10-18 only
  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py build --block indep|fit
  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_r2.py score --block indep|fit
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, os.path.join(os.path.abspath(os.path.join(HERE, "..")), "eq_vwx_2026-12-02"))
from engines.equations import common as CM, eq_w as W, eq_x as X, eq_w2 as W2, eq_x2 as X2  # noqa: E402
import run_wx as R1  # noqa: E402  (round-1 row loader and seeding; read-only)

N = 2000
R1CFG = json.load(open(os.path.join(HERE, "..", "eq_vwx_2026-12-02", "fit_choices.json")))
FIT_FILE = os.path.join(HERE, "fit_r2.json")
OUT = os.path.join(CM.REPO, "runs", "eq_vwx_r2")
SEASON = {"fit": 2025, "indep": 2024}
LABEL = {"fit": "FIT (2025 wk10-18)", "indep": "second-look holdout (block previously viewed): 2024 wk10-18"}
G_P2B = {"sigma_eta": [0.0, 0.2, 0.4, 0.6, 0.8], "beta_vol": [-0.2, -0.1, 0.0, 0.1, 0.2]}
G_P3B = {"sigma_nu": [0.0, 0.1, 0.2, 0.3, 0.4], "lambda": [0.0, 0.5, 1.0, 1.5]}
G_P4 = {"alpha2": [0.0, 0.01, 0.02, 0.03, 0.04], "family": ["gamma", "lognormal"]}


def sigma_pre2024() -> float:
    g = CM.load_games()
    g = g[(g.season < 2024) & g.result.notna() & g.spread_line.notna() & (g.game_type == "REG")]
    return float(np.std(g.result - g.spread_line))


def llc_row(q, y, line):
    p0, p20 = CM.p_over_q(q, line), CM.p_over_q(q, line + 20)
    return 0.5 * float(CM.logloss(p0, float(y > line))) + 0.5 * float(CM.logloss(p20, float(y > line + 20)))


# ------------------------------------------------------------------------------------------------ diag
def diag_tau():
    pbp = CM.load_pbp()
    P = pbp[(pbp.season == 2025) & pbp.week.between(10, 18)]
    RP = X.run_plays(P).assign(wt=1.0)
    out = {}
    for form in ("linear", "tau2"):
        s = X2.fit_run_slopes(RP, form)
        b1, b2 = s["b1"], s["b2"]
        f = (lambda t: t) if form == "linear" else (lambda t: t * t)
        out[form] = {k: round(s[k], 4) for k in ("b0", "b1", "b2", "b3")}
        out[form]["logit_change_lead14_vs_tied"] = {f"tau={t:.4f}": round(2 * (b1 + b2 * f(t)), 4) for t in (0.0, 1 / 16, 3 / 16, 0.5, 13 / 16, 15 / 16)}
        mu = 1 / (1 + np.exp(-(X2.run_design(RP.m.values, RP.tau.values, "tau2" if form == "tau2" else "linear")
                               @ np.array([s["b0"], s["b1"], s["b2"], s["b3"]]) + RP.posteam.map(s["a_fit"]).values)))
        out[form]["fit_logloss_per_play"] = round(float(CM.logloss(mu, RP.run.values).mean()), 5)
    # empirical: run rate by margin bucket, first quarter vs fourth quarter, team-adjusted (observed - team mean)
    RP["tm"] = RP.groupby("posteam").run.transform("mean")
    RP["mb"] = pd.cut(RP.score_differential, [-99, -10, -4, 3, 9, 99], labels=["<=-11", "-10..-4", "-3..+3", "+4..+9", ">=+10"])
    emp = {}
    for nm, msk in (("Q1", RP.qtr == 1), ("Q2", RP.qtr == 2), ("Q3", RP.qtr == 3), ("Q4", RP.qtr == 4)):
        g = RP[msk].groupby("mb", observed=True).agg(n=("run", "size"), run=("run", "mean"), adj=("tm", "mean"))
        emp[nm] = {str(k): {"n": int(r.n), "run_rate": round(float(r.run), 4), "minus_team_mean": round(float(r.run - r.adj), 4)} for k, r in g.iterrows()}
    out["empirical_2025wk10_18"] = emp
    # bucket-saturated check: lead >= 10 in Q1 (first 15 min) vs tied +-3 in Q1, team-adjusted logit difference
    q1 = RP[RP.qtr == 1]
    lead, tied = q1[q1.score_differential >= 10], q1[q1.score_differential.abs() <= 3]
    lg = lambda x: np.log(x / (1 - x))
    out["Q1_lead10plus_vs_tied_logit_diff_raw"] = round(float(lg(lead.run.mean()) - lg(tied.run.mean())), 4)
    out["Q1_lead10plus_n"] = int(len(lead))
    out["note"] = "Fitted on 2025 wk10-18 plays (FIT block). m = clip(margin/7,-3,3); a +14 lead is m = 2."
    json.dump(out, open(os.path.join(HERE, "diag_tau.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


# ------------------------------------------------------------------------------------------------ fit
def fit_gamma(pbp, slopes) -> dict:
    rows = []
    for wk in range(10, 19):
        ws = X2.WeekState2(pbp, 2025, wk, None)
        P = pbp[(pbp.season == 2025) & (pbp.week == wk)]
        C = X.carries_frame(P)
        C = C[C.pos != "QB"]
        C["m"] = np.clip(C.score_differential.fillna(0) / 7.0, -3, 3)
        C["tau"] = np.clip(1 - C.game_seconds_remaining.fillna(1800) / 3600.0, 0, 1)
        used = C.groupby(["game_id", "posteam"]).rusher_player_id.apply(set).to_dict()
        for (gid, team), idx in C.groupby(["game_id", "posteam"]).indices.items():
            cands = [p for p in used[(gid, team)] if (team, p) in ws.role]
            if not cands:
                continue
            sub = C.iloc[idx]
            for p in cands:
                rows.append(pd.DataFrame({"y": (sub.rusher_player_id.values == p).astype(float), "m": sub.m.values, "tau": sub.tau.values,
                                          "role": ws.role[(team, p)], "off": X2._logit(np.clip(ws.base.share.get(p, 0.05), 0.005, 0.9))}))
    D = pd.concat(rows, ignore_index=True)
    mt = D.m.values * D.tau.values
    Xd = np.column_stack([mt * (D.role == r).values for r in X2.ROLES] + [-((D.m > 2.5) & (D.tau > 0.75) & (D.role == "lead")).values.astype(float)])
    b = np.zeros(4)
    y, off = D.y.values, D.off.values
    for _ in range(100):
        mu = X2._expit(off + Xd @ b)
        H = Xd.T @ (Xd * (mu * (1 - mu))[:, None]) + np.eye(4)
        step = np.linalg.solve(H, Xd.T @ (y - mu) - b)
        b += step
        if np.abs(step).max() < 1e-9:
            break
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return {"gamma": {r: float(b[i]) for i, r in enumerate(X2.ROLES)}, "delta_blowout": float(b[3]),
            "se": {"gamma_" + r: float(se[i]) for i, r in enumerate(X2.ROLES)} | {"delta_blowout": float(se[3])},
            "n_rows": int(len(D)), "n_by_role": D.role.value_counts().to_dict(),
            "n_blowout_lead_rows": int(((D.m > 2.5) & (D.tau > 0.75) & (D.role == "lead")).sum())}


def volume_rows2(tg_all, season_fit=2025):
    rows = []
    g = CM.load_games().set_index("game_id")
    for wk in range(4, 19):
        ws = W2.WeekStateW2(tg_all, season_fit, wk)
        cur = tg_all[(tg_all.season == season_fit) & (tg_all.week == wk)].groupby(["game_id", "posteam", "defteam"]).size().rename("t").reset_index()
        gg = g.reindex(cur.game_id)
        home = cur.posteam.values == gg.home_team.values
        cur["spread"] = np.where(home, gg.spread_line.values, -gg.spread_line.values)
        cur["total"] = gg.total_line.values
        cur["rate"] = cur.posteam.map(ws.base.team_t).fillna(ws.base.lg_tt).values
        cur["opp_rel"] = cur.defteam.map(ws.opp_rel).fillna(1.0).values
        rows.append(cur)
    return pd.concat(rows).dropna()


def fit_alpha1(tg_all) -> dict:
    xs, ys, offs = [], [], []
    for wk in range(10, 19):
        ws = W2.WeekStateW2(tg_all, 2025, wk)
        T = tg_all[(tg_all.season == 2025) & (tg_all.week == wk)]
        cache = {}
        for pid, rec in zip(T.receiver_player_id, T.rec):
            if pid not in cache:
                d = ws.base.player(pid)
                cache[pid] = (d["adot"] - ws.adot_pos[d["pos"]], X2._logit(ws.cr_pos[d["pos"]]))
            xs.append(cache[pid][0]); offs.append(cache[pid][1]); ys.append(float(rec))
    x, y, off = np.array(xs), np.array(ys), np.array(offs)
    a = 0.0
    for _ in range(100):
        mu = X2._expit(off + a * x)
        h = np.sum(x * x * mu * (1 - mu)) + 1.0
        st = (np.sum(x * (y - mu)) - a) / h
        a += st
        if abs(st) < 1e-10:
            break
    return {"alpha1": float(a), "se": float(1 / np.sqrt(h)), "n_targets": int(len(y))}


def fit_stage():
    t0 = time.time()
    pbp = CM.load_pbp()
    tg_all = W.targets_frame(pbp)
    cfg = {"prereg": "PREREGISTRATION_R2.md", "sigma_pre2024": sigma_pre2024(), "N": N}
    P = pbp[(pbp.season == 2025) & pbp.week.between(10, 18)]
    RP = X.run_plays(P).assign(wt=1.0)
    cfg["slopes_tau2"] = {k: v for k, v in X2.fit_run_slopes(RP, "tau2").items() if k != "a_fit"}
    cfg["slopes_linear"] = {k: v for k, v in X2.fit_run_slopes(RP, "linear").items() if k != "a_fit"}
    cfg["role_share"] = fit_gamma(pbp, cfg["slopes_tau2"])
    print("gamma", cfg["role_share"], f"{time.time() - t0:.0f}s", flush=True)
    cfg["volume2"] = W2.fit_volume2(volume_rows2(tg_all))
    cfg["alpha1"] = fit_alpha1(tg_all)
    print("vol2", cfg["volume2"], "alpha1", cfg["alpha1"], f"{time.time() - t0:.0f}s", flush=True)
    rec, rush = R1.load_rows("fit")
    # X: P2b grid on P1b carries
    llx = {(s, b): [] for s in G_P2B["sigma_eta"] for b in G_P2B["beta_vol"]}
    for wk in sorted(set(rush.week)):
        ws = X2.WeekState2(pbp, 2025, wk, cfg["slopes_tau2"])
        for r in rush[rush.week == wk].itertuples():
            rng = R1.rng_for("fit", r.game_id, r.player_id, "X2grid")
            sc = X2.simulate_script_segments(rng, N, ws, r.team, r.spread, r.total, cfg["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            C = X2.carries_role(rng, sc, ws, r.team, r.player_id, R1CFG["X"]["kappa"], cfg["role_share"]["gamma"], cfg["role_share"]["delta_blowout"])
            for (s, b) in llx:
                Y = X2.rush_yards_mix(rng, C, ws, r.player_id, s, b)
                llx[(s, b)].append(llc_row(np.quantile(Y, CM.GRID), r.actual, r.proxy_line))
        print("X grid wk", wk, f"{time.time() - t0:.0f}s", flush=True)
    cfg["grid_P2b_LLc"] = {f"sigma_eta={s},beta_vol={b}": round(float(np.mean(v)), 6) for (s, b), v in llx.items()}
    best = _argmin(llx, lambda k: abs(k[0]) + abs(k[1]))
    cfg["P2b"] = {"sigma_eta": best[0], "beta_vol": best[1]}
    # W: P3b grid on P3a volume, then P4 grid on P3b
    llw = {(s, l): [] for s in G_P3B["sigma_nu"] for l in G_P3B["lambda"]}
    wss = {}
    for wk in sorted(set(rec.week)):
        wss[wk] = W2.WeekStateW2(tg_all, 2025, wk)
    for r in rec.itertuples():
        ws = wss[r.week]
        rng = R1.rng_for("fit", r.game_id, r.player_id, "W2grid")
        d = ws.base.player(r.player_id)
        Tv = W2.draw_targets2(rng, N, ws, r.player_id, r.team, r.opp, r.total, r.spread, cfg["volume2"], R1CFG["W"]["kappa"], R1CFG["W"]["lam_def"])
        z = rng.standard_normal(N)
        for (s, l) in llw:
            nu = s * z
            Rv = W2.catches_nu(rng, Tv, d["cr"], nu)
            Y = W2.yards_nu(rng, Rv, ws, r.player_id, d, nu, l)
            llw[(s, l)].append(llc_row(np.quantile(Y, CM.GRID), r.actual, r.proxy_line))
    print("W P3b grid", f"{time.time() - t0:.0f}s", flush=True)
    cfg["grid_P3b_LLc"] = {f"sigma_nu={s},lambda={l}": round(float(np.mean(v)), 6) for (s, l), v in llw.items()}
    best = _argmin(llw, lambda k: abs(k[0]) + abs(k[1]))
    cfg["P3b"] = {"sigma_nu": best[0], "lambda": best[1]}
    ll4 = {(a, f): [] for a in G_P4["alpha2"] for f in G_P4["family"]}
    for r in rec.itertuples():
        ws = wss[r.week]
        rng = R1.rng_for("fit", r.game_id, r.player_id, "W4grid")
        d = ws.base.player(r.player_id)
        Tv = W2.draw_targets2(rng, N, ws, r.player_id, r.team, r.opp, r.total, r.spread, cfg["volume2"], R1CFG["W"]["kappa"], R1CFG["W"]["lam_def"])
        nu = cfg["P3b"]["sigma_nu"] * rng.standard_normal(N)
        cr4 = W2.player_cr(ws, r.player_id, d, cfg["alpha1"]["alpha1"])
        for (a, f) in ll4:
            Rv = W2.catches_nu(rng, Tv, cr4, nu)
            Y = W2.yards_nu(rng, Rv, ws, r.player_id, d, nu, cfg["P3b"]["lambda"], a, f)
            ll4[(a, f)].append(llc_row(np.quantile(Y, CM.GRID), r.actual, r.proxy_line))
    print("W P4 grid", f"{time.time() - t0:.0f}s", flush=True)
    cfg["grid_P4_LLc"] = {f"alpha2={a},family={f}": round(float(np.mean(v)), 6) for (a, f), v in ll4.items()}
    best = _argmin(ll4, lambda k: abs(k[0]) + (0 if k[1] == "gamma" else 1e-9))
    cfg["P4"] = {"alpha2": best[0], "family": best[1]}
    # aDOT tercile cut points from the fit-block rows
    ad = [wss[r.week].base.player(r.player_id)["adot"] for r in rec.itertuples()]
    cfg["adot_terciles_fit"] = [float(np.quantile(ad, 1 / 3)), float(np.quantile(ad, 2 / 3))]
    cfg["fit_rows"] = {"rec": int(len(rec)), "rush": int(len(rush)), "weeks": sorted(int(w) for w in set(rec.week))}
    json.dump(cfg, open(FIT_FILE, "w"), indent=1)
    print(json.dumps({k: v for k, v in cfg.items() if not k.startswith("grid")}, indent=1))


def _argmin(d, size):
    m = {k: float(np.mean(v)) for k, v in d.items()}
    lo = min(m.values())
    tied = [k for k, v in m.items() if v <= lo + 1e-5]
    return min(tied, key=size)


# ------------------------------------------------------------------------------------------------ build
def build(block):
    cfg = json.load(open(FIT_FILE))
    season = SEASON[block]
    pbp = CM.load_pbp()
    tg_all = W.targets_frame(pbp)
    rec, rush = R1.load_rows(block)
    pi_b = np.array(R1CFG["W"]["pi_coef"])
    g_role, dlt = cfg["role_share"]["gamma"], cfg["role_share"]["delta_blowout"]
    kx, sg = R1CFG["X"]["kappa"], R1CFG["X"]["s_game"]
    t0 = time.time()
    Q = {"rec": [], "rush": []}
    games = CM.load_games().set_index("game_id")
    for wk in sorted(set(rec.week) | set(rush.week)):
        ww = W2.WeekStateW2(tg_all, season, wk)
        wsw = ww.base
        xa = X2.WeekState2(pbp, season, wk, cfg["slopes_tau2"])
        xl = X2.WeekState2(pbp, season, wk, cfg["slopes_linear"])
        for r in rec[rec.week == wk].itertuples():
            # round-1 W_vol reproduced with the identical RNG call sequence
            rng = R1.rng_for(block, r.game_id, r.player_id, "W")
            d = wsw.player(r.player_id)
            Tmc = np.round(CM.sample_q(CM.q_from_json(r.t_mc_q), N, rng)).astype(int)
            piF = float(1 / (1 + np.exp(-W.pi_features(d) @ pi_b)))
            R = W._catches(rng, Tmc, d["cr"])
            W.yards_gamma(rng, R, wsw, r.player_id, d); W.yards_wholeplay(rng, R, wsw, r.player_id, d)
            W.yards_mixture(rng, R, wsw, r.player_id, d, d["expl"]); W.yards_mixture(rng, R, wsw, r.player_id, d, piF)
            Tv = W.draw_targets_vol(rng, N, wsw, r.player_id, r.team, r.opp, r.total, r.spread, R1CFG["W"]["volume"], R1CFG["W"]["kappa"], R1CFG["W"]["lam_def"], True)
            Rv = W._catches(rng, Tv, d["cr"])
            out = {"W_vol": W.yards_gamma(rng, Rv, wsw, r.player_id, d)}
            # round-2 stack, own stream, shared targets and nu across stages
            rng = R1.rng_for(block, r.game_id, r.player_id, "W2")
            T3 = W2.draw_targets2(rng, N, ww, r.player_id, r.team, r.opp, r.total, r.spread, cfg["volume2"], R1CFG["W"]["kappa"], R1CFG["W"]["lam_def"])
            R3 = W2.catches_nu(rng, T3, d["cr"], 0.0)
            out["P3a"] = W2.yards_nu(rng, R3, ww, r.player_id, d, 0.0, 0.0)
            nu = cfg["P3b"]["sigma_nu"] * rng.standard_normal(N)
            R3b = W2.catches_nu(rng, T3, d["cr"], nu)
            out["P3b"] = W2.yards_nu(rng, R3b, ww, r.player_id, d, nu, cfg["P3b"]["lambda"])
            cr4 = W2.player_cr(ww, r.player_id, d, cfg["alpha1"]["alpha1"])
            R4 = W2.catches_nu(rng, T3, cr4, nu)
            out["P4"] = W2.yards_nu(rng, R4, ww, r.player_id, d, nu, cfg["P3b"]["lambda"], cfg["P4"]["alpha2"], cfg["P4"]["family"])
            row = dict(game_id=r.game_id, player_id=r.player_id, week=r.week, pos=d["pos"], adot=d["adot"], cr_r1=d["cr"], cr_p4=cr4)
            for k, v in out.items():
                row[f"{k}|yds"] = np.quantile(v, CM.GRID).astype(np.float32)
            Q["rec"].append(row)
        for r in rush[rush.week == wk].itertuples():
            rng = R1.rng_for(block, r.game_id, r.player_id, "X")
            ws = xa.base   # == round-1 pooled X.WeekState
            Cmc = np.round(CM.sample_q(CM.q_from_json(r.c_mc_q), N, rng)).astype(int)
            X.rush_yards(rng, Cmc, ws, r.player_id, sg); X.rush_yards(rng, Cmc, ws, r.player_id, 0.0)
            sc = X.simulate_script(rng, N, ws, r.team, r.spread, r.total, R1CFG["X"]["sigma"], R1CFG["X"]["plays_b_total"])
            C = X.carries_from_runs(rng, sc["runs"], ws, r.player_id, kx)
            out = {"X_script": (X.rush_yards(rng, C, ws, r.player_id, sg), C)}
            rng = R1.rng_for(block, r.game_id, r.player_id, "X2")
            sl = X2.simulate_script_segments(rng, N, xl, r.team, r.spread, r.total, cfg["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            Cl = X2.carries_role(rng, sl, xl, r.team, r.player_id, kx, None, 0.0)
            out["P1a_lin_control"] = (X.rush_yards(rng, Cl, xl.base, r.player_id, sg), Cl)
            sc = X2.simulate_script_segments(rng, N, xa, r.team, r.spread, r.total, cfg["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            Ca = X2.carries_role(rng, sc, xa, r.team, r.player_id, kx, None, 0.0)
            out["P1a"] = (X.rush_yards(rng, Ca, xa.base, r.player_id, sg), Ca)
            Cb = X2.carries_role(rng, sc, xa, r.team, r.player_id, kx, g_role, dlt)
            out["P1b"] = (X.rush_yards(rng, Cb, xa.base, r.player_id, sg), Cb)
            out["P2a"] = (X2.rush_yards_mix(rng, Cb, xa, r.player_id), Cb)
            out["P2b"] = (X2.rush_yards_mix(rng, Cb, xa, r.player_id, cfg["P2b"]["sigma_eta"], cfg["P2b"]["beta_vol"]), Cb)
            role = xa.role_of(r.team, r.player_id)
            fm = sc["final_margin_sim"]
            qs = np.quantile(fm, [0.25, 0.5, 0.75])
            qi = np.searchsorted(qs, fm)
            gg = games.loc[r.game_id]
            real_margin = gg.result if r.team == gg.home_team else -gg.result
            row = dict(game_id=r.game_id, player_id=r.player_id, week=r.week, role=role, real_margin=float(real_margin),
                       c_actual=float(r.c_actual), pexp=xa.pexp.get(r.player_id, xa.lg_pexp))
            for k, (y, c) in out.items():
                row[f"{k}|yds"] = np.quantile(y, CM.GRID).astype(np.float32)
                row[f"{k}|car"] = np.quantile(c, CM.GRID).astype(np.float32)
            for k, c in (("P1a", Ca), ("P1b", Cb)):
                for j in range(4):
                    row[f"{k}|car_mq{j + 1}"] = float(c[qi == j].mean())
            Q["rush"].append(row)
        print(f"{block} wk{wk}: {time.time() - t0:.0f}s", flush=True)
    os.makedirs(OUT, exist_ok=True)
    for k, rows in Q.items():
        df = pd.DataFrame(rows)
        for c in df.columns:
            if isinstance(df[c].iloc[0], np.ndarray):
                df[c] = df[c].map(lambda a: a.tolist())
        df.to_parquet(os.path.join(OUT, f"q_{block}_{k}.parquet"), compression="gzip")
    rec.to_parquet(os.path.join(OUT, f"rows_{block}_rec.parquet"), compression="gzip")
    rush.to_parquet(os.path.join(OUT, f"rows_{block}_rush.parquet"), compression="gzip")


# ------------------------------------------------------------------------------------------------ score
def per_row(qs, y, line):
    P = {k: np.array([CM.p_over_q(q, L + k) for q, L in zip(qs, line)]) for k in (0, 10, 20, 30)}
    H = {k: (y > line + k).astype(float) for k in (0, 10, 20, 30)}
    m = {f"LL{k}": CM.logloss(P[k], H[k]) for k in P}
    m["LLc"] = 0.5 * m["LL0"] + 0.5 * m["LL20"]
    m["CRPS"] = np.array([CM.crps_q(q, a) for q, a in zip(qs, y)])
    m["_p20"], m["_h20"] = P[20], H[20]
    return m


def slope_ci(p, h, gid, B=2000, seed=7):
    pt = CM.logit_recal(p, h)["slope"]
    ug = pd.Series(gid).astype("category")
    codes = ug.cat.codes.values
    idx_by = [np.where(codes == i)[0] for i in range(len(ug.cat.categories))]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(B):
        pick = rng.integers(0, len(idx_by), len(idx_by))
        ii = np.concatenate([idx_by[j] for j in pick])
        out.append(CM.logit_recal(p[ii], h[ii])["slope"])
    return {"slope": pt, "lo90": round(float(np.percentile(out, 5)), 4), "hi90": round(float(np.percentile(out, 95)), 4)}


def gate(m_a, m_b, gid, target):
    non = "LL20" if target == "LL0" else "LL0"
    d = {k: CM.paired_boot(gid, m_a[k], m_b[k]) for k in ("LL0", "LL10", "LL20", "LL30", "LLc", "CRPS")}
    sup = d["LLc"]["hi90"] < 0 or d[target]["hi90"] < 0
    ni_thr = d[non]["hi90"] < 0.002
    ni_crps = d["CRPS"]["hi90"] < 0.05
    d["skill_LLc"] = round(1 - float(m_a["LLc"].mean()) / float(m_b["LLc"].mean()), 5)
    d["skill_" + target] = round(1 - float(m_a[target].mean()) / float(m_b[target].mean()), 5)
    d["targeted"], d["non_targeted"] = target, non
    d["superiority"], d["noninf_" + non], d["noninf_CRPS"] = bool(sup), bool(ni_thr), bool(ni_crps)
    d["PASS"] = bool(sup and ni_thr and ni_crps)
    flags = []
    if not ni_thr:
        flags.append(f"NON-INFERIORITY FAIL at {non} (hi90 {d[non]['hi90']:+.5f} >= +0.002)")
    if not ni_crps:
        flags.append(f"NON-INFERIORITY FAIL on CRPS (hi90 {d['CRPS']['hi90']:+.4f} >= +0.05)")
    d["flags"] = flags
    return d


STACK_X = [("P1a", "X_script", "LL0"), ("P1b", "P1a", "LL0"), ("P2a", "P1b", "LL20"), ("P2b", "P2a", "LL20")]
STACK_W = [("P3a", "W_vol", "LL20"), ("P3b", "P3a", "LL20"), ("P4", "P3b", "LL20")]


def score(block):
    cfg = json.load(open(FIT_FILE))
    out = {"block": block, "label": LABEL[block], "lines": "PROXY (point-in-time sim_v7 median + 0.5)",
           "bootstrap": "paired game bootstrap, B=2000, seed 7, 90% interval, resampling game_id"}
    for mk, kind, stack, ref in (("rec_yds", "rec", STACK_W, "W_vol"), ("rush_yds", "rush", STACK_X, "X_script")):
        rows = pd.read_parquet(os.path.join(OUT, f"rows_{block}_{kind}.parquet"))
        q = pd.read_parquet(os.path.join(OUT, f"q_{block}_{kind}.parquet"))
        q = q.drop(columns=[c for c in q.columns if c in rows.columns and c not in ("game_id", "player_id", "week")])
        rows = rows.merge(q, on=["game_id", "player_id", "week"])
        y, line, gid = rows.actual.values, rows.proxy_line.values, rows.game_id.values
        methods = ["mc", ref] + [s for s, _, _ in stack] + (["P1a_lin_control"] if kind == "rush" else [])
        M = {}
        for m in methods:
            qs = np.stack([CM.q_from_json(s) for s in rows["mc_q"]]) if m == "mc" else np.stack(rows[f"{m}|yds"].values)
            M[m] = per_row(qs, y, line)
        blk = {"n_rows": int(len(rows)), "n_games": int(len(set(gid))), "absolute": {}, "stages": {}}
        for m in methods:
            blk["absolute"][m] = {k: round(float(M[m][k].mean()), 5) for k in ("LL0", "LL10", "LL20", "LL30", "LLc", "CRPS")}
            blk["absolute"][m]["slope_line+20"] = slope_ci(M[m]["_p20"], M[m]["_h20"], gid)
        blk["ref_vs_mc"] = gate(M[ref], M["mc"], gid, "LL0" if kind == "rush" else "LL20")
        for s, parent, tgt in stack:
            e = {"G_mc": gate(M[s], M["mc"], gid, tgt), "G_inc_vs_" + parent: gate(M[s], M[parent], gid, tgt)}
            if parent != ref:
                e["vs_round1_" + ref] = gate(M[s], M[ref], gid, tgt)
            e["PASS"] = bool(e["G_mc"]["PASS"] and e["G_inc_vs_" + parent]["PASS"])
            blk["stages"][s] = e
        if kind == "rush":
            blk["P1a_lin_control_vs_X_script"] = gate(M["P1a_lin_control"], M["X_script"], gid, "LL0")
            blk["P1a_vs_P1a_lin_control"] = gate(M["P1a"], M["P1a_lin_control"], gid, "LL0")
            # carries by simulated-margin quartile, by role; realized carries by realized-margin quartile, by role
            diag = {}
            for role, g in rows.groupby("role"):
                e = {"n_rows": int(len(g))}
                for k in ("P1a", "P1b"):
                    e[k + "_sim_carries_by_sim_margin_q1..q4"] = [round(float(g[f"{k}|car_mq{j}"].mean()), 2) for j in (1, 2, 3, 4)]
                qq = pd.qcut(rows.real_margin, 4, labels=False, duplicates="drop")
                e["realized_carries_by_realized_margin_q1..q4"] = [round(float(g.c_actual[qq[g.index] == j].mean()), 2) if (qq[g.index] == j).any() else None for j in range(4)]
                diag[role] = e
            blk["carries_by_margin_quartile"] = diag
        else:
            cuts = cfg["adot_terciles_fit"]
            terc = np.digitize(rows.adot.values, cuts)
            st = {}
            for j, nm in enumerate(("low_aDOT", "mid_aDOT", "high_aDOT")):
                mk_ = terc == j
                sub = lambda Mm: {k: v[mk_] for k, v in Mm.items()}
                st[nm] = {"n": int(mk_.sum()),
                          "P4_vs_P3b": {k: CM.paired_boot(gid[mk_], M["P4"][k][mk_], M["P3b"][k][mk_]) for k in ("LL20", "LL30", "CRPS")},
                          "P4_vs_mc": {k: CM.paired_boot(gid[mk_], M["P4"][k][mk_], M["mc"][k][mk_]) for k in ("LL20", "LL30", "CRPS")}}
            st["cut_points_from_fit_block"] = cuts
            blk["aDOT_terciles"] = st
            low = st["low_aDOT"]["P4_vs_P3b"]["CRPS"]["hi90"] < 0.05
            blk["stages"]["P4"]["low_aDOT_crps_condition"] = bool(low)
            blk["stages"]["P4"]["PASS"] = bool(blk["stages"]["P4"]["PASS"] and low)
        out[mk] = blk
    json.dump(out, open(os.path.join(HERE, f"results_r2_{block}.json"), "w"), indent=1)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["diag_tau", "fit", "build", "score"])
    ap.add_argument("--block", default="indep")
    a = ap.parse_args()
    if a.stage == "diag_tau":
        diag_tau()
    elif a.stage == "fit":
        fit_stage()
    elif a.stage == "build":
        build(a.block)
    else:
        r = score(a.block)
        print(json.dumps({mk: {s: e["PASS"] for s, e in r[mk]["stages"].items()} for mk in ("rec_yds", "rush_yds")}, indent=1))
