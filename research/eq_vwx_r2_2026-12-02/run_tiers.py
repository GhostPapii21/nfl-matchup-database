"""Addendum A2 (Rico t562u): A/B/C tiers for RBs and receivers, named (hindsight) lists, tier-as-covariate test.
See PREREGISTRATION_R2_ADDENDUM_TIERS.md.   PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_tiers.py
"""
from __future__ import annotations

import json
import os
import sys
import types

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_r2 as R2  # noqa: E402
from run_r2 import CM, X, X2, W, W2, R1, R1CFG, N  # noqa: E402
from run_elite import LIST_A as RB_NAMED  # noqa: E402

FIT = json.load(open(R2.FIT_FILE))
REC_NAMED = {"00-0040667": "Matthew Golden", "00-0038124": "Christian Watson", "00-0039075": "Puka Nacua", "00-0031381": "Davante Adams",
             "00-0038543": "Jaxon Smith-Njigba", "00-0036963": "Amon-Ra St. Brown", "00-0037238": "Drake London", "00-0037744": "Trey McBride",
             "00-0038559": "Michael Wilson", "00-0040129": "Emeka Egbuka", "00-0040124": "Tetairoa McMillan", "00-0039491": "Jalen Coker",
             "00-0039338": "Brock Bowers", "00-0038563": "Tre Tucker", "00-0036912": "DeVonta Smith", "00-0031588": "Stefon Diggs",
             "00-0039337": "Malik Nabers", "00-0037838": "Isaiah Likely"}


def _tiers(stats: pd.DataFrame, elig: pd.Series, cols) -> dict:
    e = stats[elig]
    if len(e) < 5:
        return {}
    comp = sum(e[c].rank(pct=True) for c in cols) / len(cols)
    q90, q65 = comp.quantile(0.90), comp.quantile(0.65)
    return {p: ("A" if v >= q90 else "B" if v >= q65 else "C") for p, v in comp.items()}


def rb_tiers(pbp, season, weeks):
    C0 = X.carries_frame(pbp[pbp.season == season])
    out = {}
    for w in weeks:
        C = C0[C0.week < w]
        backs = C[C.pos.isin(["RB", "FB"])]
        tr = C.groupby(["game_id", "posteam"]).size().rename("tr")
        pg = backs.groupby(["game_id", "posteam", "rusher_player_id"]).agg(c=("yards_gained", "size"), y=("yards_gained", "sum"),
                                                                            e=("yards_gained", lambda v: (v > X2.EXPL_RUN).sum())).reset_index().join(tr, on=["game_id", "posteam"])
        a = pg.groupby("rusher_player_id").agg(g=("game_id", "nunique"), c=("c", "sum"), y=("y", "sum"), e=("e", "sum"), tr=("tr", "sum"))
        lg = float((C[C.pos != "QB"].yards_gained > X2.EXPL_RUN).mean())
        a["ypg"], a["share"], a["pexp"] = a.y / a.g, a.c / a.tr, (a.e + 80 * lg) / (a.c + 80)
        t = _tiers(a, (a.g >= 4) & (a.c >= 30), ["ypg", "share", "pexp"])
        bt = backs.rusher_player_id.map(lambda p: t.get(p, "C"))
        all_ypc, all_p = backs.yards_gained.mean(), (backs.yards_gained > X2.EXPL_RUN).mean()
        ratio = {k: {"ypc": float(g.yards_gained.mean() / all_ypc), "pexp": float((g.yards_gained > X2.EXPL_RUN).mean() / all_p)}
                 for k, g in backs.groupby(bt)}
        out[w] = (t, ratio)
    return out


def rec_tiers(tg_all, season, weeks):
    T0 = tg_all[tg_all.season == season]
    out = {}
    for w in weeks:
        T = T0[T0.week < w]
        tt = T.groupby(["game_id", "posteam"]).size().rename("tt")
        pg = T.groupby(["game_id", "posteam", "receiver_player_id"]).agg(t=("rec", "size"), r=("rec", "sum"), y=("yds", "sum"),
                                                                           x=("yds", lambda v: (v >= 20).sum())).reset_index().join(tt, on=["game_id", "posteam"])
        a = pg.groupby("receiver_player_id").agg(g=("game_id", "nunique"), t=("t", "sum"), r=("r", "sum"), y=("y", "sum"), x=("x", "sum"), tt=("tt", "sum"))
        Cc = T[T.rec == 1]
        lg = float((Cc.yds >= 20).mean())
        a["ypg"], a["share"], a["xr"] = a.y / a.g, a.t / a.tt, (a.x + 60 * lg) / (a.r + 60)
        t = _tiers(a, (a.g >= 4) & (a.t >= 20), ["ypg", "share", "xr"])
        ct = Cc.receiver_player_id.map(lambda p: t.get(p, "C"))
        allm = Cc.yds.mean()
        ratio = {k: float(g.yds.mean() / allm) for k, g in Cc.groupby(ct)}
        out[w] = (t, ratio)
    return out


def _ypc_counts(pbp, season, week):
    P = CM.window(pbp, season, week)
    C = X.carries_frame(P)
    nonqb = C[C.pos != "QB"]
    lg_ypc = float(np.average(nonqb.yards_gained, weights=nonqb.wt))
    st = nonqb.assign(v=nonqb.yards_gained * nonqb.wt, e=(nonqb.yards_gained > X2.EXPL_RUN) * nonqb.wt).groupby("rusher_player_id").agg(
        n=("wt", "sum"), v=("v", "sum"), e=("e", "sum"))
    return lg_ypc, st


def build_rush(rows, tiers):
    pbp = CM.load_pbp()
    kx, sg = R1CFG["X"]["kappa"], R1CFG["X"]["s_game"]
    g_role, dlt = FIT["role_share"]["gamma"], FIT["role_share"]["delta_blowout"]
    out = []
    for wk in sorted(set(rows.week)):
        xa = X2.WeekState2(pbp, 2024, wk, FIT["slopes_tau2"])
        xl = X2.WeekState2(pbp, 2024, wk, FIT["slopes_linear"])
        lg_ypc, st = _ypc_counts(pbp, 2024, wk)
        tmap, ratio = tiers[wk]
        for r in rows[rows.week == wk].itertuples():
            tier = tmap.get(r.player_id, "C")
            rt = ratio.get(tier, {"ypc": 1.0, "pexp": 1.0})
            n, v, e = (st.loc[r.player_id, ["n", "v", "e"]].values if r.player_id in st.index else (0.0, 0.0, 0.0))
            # X_script replay (round-1 stream) then the tier-YPC version on the same carries
            rng = R1.rng_for("indep", r.game_id, r.player_id, "X")
            ws = xa.base
            Cmc = np.round(CM.sample_q(CM.q_from_json(r.c_mc_q), N, rng)).astype(int)
            X.rush_yards(rng, Cmc, ws, r.player_id, sg); X.rush_yards(rng, Cmc, ws, r.player_id, 0.0)
            sc = X.simulate_script(rng, N, ws, r.team, r.spread, r.total, R1CFG["X"]["sigma"], R1CFG["X"]["plays_b_total"])
            C = X.carries_from_runs(rng, sc["runs"], ws, r.player_id, kx)
            ys = X.rush_yards(rng, C, ws, r.player_id, sg)
            ypc_t = (v + 60 * lg_ypc * rt["ypc"]) / (n + 60)
            ws_t = types.SimpleNamespace(pool=ws.pool, lg_ypc=ws.lg_ypc, ypc={r.player_id: ws.lg_ypc + (ypc_t - lg_ypc)})
            yt = X.rush_yards(rng, C, ws_t, r.player_id, sg)
            # round-2 stream replay to P1b carries, P2a, P2b, then P2a_tier on the same carries
            rng = R1.rng_for("indep", r.game_id, r.player_id, "X2")
            sl = X2.simulate_script_segments(rng, N, xl, r.team, r.spread, r.total, FIT["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            Cl = X2.carries_role(rng, sl, xl, r.team, r.player_id, kx, None, 0.0)
            X.rush_yards(rng, Cl, xl.base, r.player_id, sg)
            sc = X2.simulate_script_segments(rng, N, xa, r.team, r.spread, r.total, FIT["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            Ca = X2.carries_role(rng, sc, xa, r.team, r.player_id, kx, None, 0.0)
            X.rush_yards(rng, Ca, xa.base, r.player_id, sg)
            Cb = X2.carries_role(rng, sc, xa, r.team, r.player_id, kx, g_role, dlt)
            X.rush_yards(rng, Cb, xa.base, r.player_id, sg)
            p2a = X2.rush_yards_mix(rng, Cb, xa, r.player_id)
            X2.rush_yards_mix(rng, Cb, xa, r.player_id, FIT["P2b"]["sigma_eta"], FIT["P2b"]["beta_vol"])
            pt = (e + X2.K_PEXP * xa.lg_pexp * rt["pexp"]) / (n + X2.K_PEXP)
            ws2 = types.SimpleNamespace(pexp={r.player_id: pt}, lg_pexp=xa.lg_pexp, short_pool=xa.short_pool, expl_pool=xa.expl_pool)
            p2t = X2.rush_yards_mix(rng, Cb, ws2, r.player_id)
            out.append({"game_id": r.game_id, "player_id": r.player_id, "tier": tier,
                        "chk_X_script": np.quantile(ys, CM.GRID), "chk_P2a": np.quantile(p2a, CM.GRID),
                        "X_script_tier|yds": np.quantile(yt, CM.GRID), "P2a_tier|yds": np.quantile(p2t, CM.GRID)})
        print("rush wk", wk, flush=True)
    return pd.DataFrame(out)


def build_rec(rows, tiers):
    pbp = CM.load_pbp()
    tg_all = W.targets_frame(pbp)
    out = []
    for wk in sorted(set(rows.week)):
        ww = W2.WeekStateW2(tg_all, 2024, wk)
        tmap, ratio = tiers[wk]
        for r in rows[rows.week == wk].itertuples():
            tier = tmap.get(r.player_id, "C")
            rt = ratio.get(tier, 1.0)
            d = ww.base.player(r.player_id)
            rng = R1.rng_for("indep", r.game_id, r.player_id, "W2")
            T3 = W2.draw_targets2(rng, N, ww, r.player_id, r.team, r.opp, r.total, r.spread, FIT["volume2"], R1CFG["W"]["kappa"], R1CFG["W"]["lam_def"])
            R3 = W2.catches_nu(rng, T3, d["cr"], 0.0)
            y3 = W2.yards_nu(rng, R3, ww, r.player_id, d, 0.0, 0.0)
            ys = ww.base.own.get(r.player_id, np.array([]))
            pool = ww.base.pool[d["pos"]]
            lm, lv, k = pool.mean() * rt, pool.var() * rt ** 2, len(ys)
            m = (ys.sum() + W2.K_OWN * lm) / (k + W2.K_OWN)
            v = ((ys.var() if k > 1 else lv) * k + lv * W2.K_OWN) / (k + W2.K_OWN)
            a, th = m * m / v, v / m
            yt = np.zeros(N)
            pos = R3 > 0
            yt[pos] = rng.gamma(R3[pos] * a, th)
            out.append({"game_id": r.game_id, "player_id": r.player_id, "tier": tier, "chk_P3a": np.quantile(y3, CM.GRID),
                        "P3a_tier|yds": np.quantile(yt, CM.GRID)})
        print("rec wk", wk, flush=True)
    return pd.DataFrame(out)


def summarize(sub, meths, comps):
    y, line, gid = sub.actual.values, sub.proxy_line.values, sub.game_id.values
    M = {}
    for m in meths:
        qs = np.stack([CM.q_from_json(s) for s in sub["mc_q"]]) if m == "mc" else np.stack([np.asarray(v, float) for v in sub[f"{m}|yds"].values])
        M[m] = R2.per_row(qs, y, line)
    o = {"n_rows": int(len(sub)), "n_games": int(len(set(gid))), "n_players": int(sub.player_id.nunique()),
         "LOW_N": bool(len(sub) < 60 or len(set(gid)) < 30), "absolute": {}, "deltas": {}}
    for m in meths:
        a = {k: round(float(M[m][k].mean()), 5) for k in ("LL0", "LL10", "LL20", "LL30", "LLc", "CRPS")}
        a["slope_line+20"] = R2.slope_ci(M[m]["_p20"], M[m]["_h20"], gid) if len(set(gid)) >= 10 else "too few games"
        a["line+20_hit"] = {"empirical": round(float(M[m]["_h20"].mean()), 4), "predicted": round(float(M[m]["_p20"].mean()), 4),
                            "emp_minus_pred": CM.paired_boot(gid, M[m]["_h20"], M[m]["_p20"])}
        o["absolute"][m] = a
    for a_, b_ in comps:
        o["deltas"][f"{a_}_vs_{b_}"] = R2.gate(M[a_], M[b_], gid, "LL20")
    return o


def main():
    pbp = CM.load_pbp()
    tg_all = W.targets_frame(pbp)
    res = {"addendum": "PREREGISTRATION_R2_ADDENDUM_TIERS.md", "block": "second-look holdout (block previously viewed): 2024 wk10-18",
           "fit": "F1 (fit_r2.json reused; no per-tier refit)"}
    for kind in ("rush", "rec"):
        rows = pd.read_parquet(os.path.join(R2.OUT, f"rows_indep_{kind}.parquet"))
        q = pd.read_parquet(os.path.join(R2.OUT, f"q_indep_{kind}.parquet"))
        q = q.drop(columns=[c for c in q.columns if c in rows.columns and c not in ("game_id", "player_id", "week")])
        rows = rows.merge(q, on=["game_id", "player_id", "week"])
        if kind == "rush":
            tiers = rb_tiers(pbp, 2024, range(10, 19))
            b = build_rush(rows, tiers)
            rows = rows.merge(b, on=["game_id", "player_id"])
            chk = {k: max(float(np.max(np.abs(np.asarray(a, float) - c))) for a, c in zip(rows[f"{k}|yds"], rows[f"chk_{k}"])) for k in ("X_script", "P2a")}
            meths = ["mc", "X_script", "P2a", "P2b", "X_script_tier", "P2a_tier"]
            comps = [("X_script", "mc"), ("P2a", "X_script"), ("P2a", "mc"), ("P2b", "P2a"), ("P2b", "mc"),
                     ("X_script_tier", "X_script"), ("P2a_tier", "P2a")]
            named = RB_NAMED
        else:
            tiers = rec_tiers(tg_all, 2024, range(10, 19))
            b = build_rec(rows, tiers)
            rows = rows.merge(b, on=["game_id", "player_id"])
            chk = {"P3a": max(float(np.max(np.abs(np.asarray(a, float) - c))) for a, c in zip(rows["P3a|yds"], rows["chk_P3a"]))}
            meths = ["mc", "W_vol", "P3a", "P3b", "P4", "P3a_tier"]
            comps = [("W_vol", "mc"), ("P3a", "W_vol"), ("P3a", "mc"), ("P4", "P3b"), ("P4", "mc"), ("P3a_tier", "P3a")]
            named = REC_NAMED
        blk = {"reproduction_max_abs_diff_yds": {k: round(v, 3) for k, v in chk.items()},
               "tier_counts_rows": rows.tier.value_counts().to_dict(), "subsets": {}}
        blk["subsets"]["ALL"] = summarize(rows, meths, comps)
        for t in ("A", "B", "C"):
            blk["subsets"][f"tier_{t}"] = summarize(rows[rows.tier == t], meths, comps)
        nm = rows[rows.player_id.isin(named)]
        blk["subsets"]["named_hindsight"] = summarize(nm, meths, comps)
        blk["named_players_with_2024_rows"] = sorted(set(nm.player_id.map(named)))
        blk["named_tier_mix_2024_rows"] = nm.tier.value_counts().to_dict()
        res["RB_rush_yds" if kind == "rush" else "receivers_rec_yds"] = blk
        print(kind, chk, blk["tier_counts_rows"], flush=True)
    json.dump(res, open(os.path.join(HERE, "results_tiers_indep.json"), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))


if __name__ == "__main__":
    main()
