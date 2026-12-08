"""Addendum A1 (Rico t561u): X rushing-tail tests on elite backs. See PREREGISTRATION_R2_ADDENDUM_ELITE.md.

  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_elite.py      # needs runs/eq_vwx_r2/ from run_r2.py build
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_r2 as R2  # noqa: E402
from run_r2 import CM, X, X2, R1, R1CFG, N  # noqa: E402

LIST_A = {"00-0032764": "Derrick Henry", "00-0035261": "Tony Pollard", "00-0038542": "Bijan Robinson", "00-0037840": "Kyren Williams",
          "00-0036275": "D'Andre Swift", "00-0036223": "Jonathan Taylor", "00-0039139": "Jahmyr Gibbs", "00-0036555": "Chuba Hubbard",
          "00-0033906": "Alvin Kamara", "00-0040666": "Omarion Hampton", "00-0040236": "Kyle Monangai (phonetic match for 'Malangai')",
          "00-0040242": "Jacory Croskey-Merritt (Addendum A2)"}
FIT = json.load(open(R2.FIT_FILE))


def elite_b_table(pbp, season, weeks) -> dict:
    """{week: set(pid)} by the pre-registered rule, current-season plays from weeks < w only."""
    out = {}
    C0 = X.carries_frame(pbp[pbp.season == season])
    for w in weeks:
        C = C0[C0.week < w]
        if C.empty:
            out[w] = set()
            continue
        backs = C[C.pos.isin(["RB", "FB"])]
        team_runs = C.groupby(["game_id", "posteam"]).size().rename("tr")
        pg = backs.groupby(["game_id", "posteam", "rusher_player_id"]).agg(c=("yards_gained", "size"), y=("yards_gained", "sum")).reset_index()
        pg = pg.join(team_runs, on=["game_id", "posteam"])
        a = pg.groupby("rusher_player_id").agg(g=("game_id", "nunique"), c=("c", "sum"), y=("y", "sum"), tr=("tr", "sum"))
        nonqb = C[C.pos != "QB"]
        lg = float((nonqb.yards_gained > X2.EXPL_RUN).mean())
        ex = backs.groupby("rusher_player_id").yards_gained.apply(lambda v: (v > X2.EXPL_RUN).sum())
        a["p"] = (ex.reindex(a.index).fillna(0) + 80 * lg) / (a.c + 80)
        vol = (a.g >= 4) & (a.y / a.g >= 65) & (a.c / a.tr >= 0.50)
        big = a[a.c >= 50]
        q75 = big.p.quantile(0.75) if len(big) else np.inf
        expl = (a.c >= 50) & (a.p >= q75)
        out[w] = set(a.index[vol | expl])
    return out


def rebuild_rush(block, rows, params_f2: dict | None):
    """Replays run_r2.build's rush RNG sequence for the given rows (identical P1b carries, P2a, P2b(F1)),
    then draws P2b under the subset's F2 parameters."""
    season = R2.SEASON[block]
    pbp = CM.load_pbp()
    kx, sg = R1CFG["X"]["kappa"], R1CFG["X"]["s_game"]
    g_role, dlt = FIT["role_share"]["gamma"], FIT["role_share"]["delta_blowout"]
    out = []
    for wk in sorted(set(rows.week)):
        xa = X2.WeekState2(pbp, season, wk, FIT["slopes_tau2"])
        xl = X2.WeekState2(pbp, season, wk, FIT["slopes_linear"])
        for r in rows[rows.week == wk].itertuples():
            rng = R1.rng_for(block, r.game_id, r.player_id, "X2")
            sl = X2.simulate_script_segments(rng, N, xl, r.team, r.spread, r.total, FIT["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            Cl = X2.carries_role(rng, sl, xl, r.team, r.player_id, kx, None, 0.0)
            X.rush_yards(rng, Cl, xl.base, r.player_id, sg)
            sc = X2.simulate_script_segments(rng, N, xa, r.team, r.spread, r.total, FIT["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            Ca = X2.carries_role(rng, sc, xa, r.team, r.player_id, kx, None, 0.0)
            X.rush_yards(rng, Ca, xa.base, r.player_id, sg)
            Cb = X2.carries_role(rng, sc, xa, r.team, r.player_id, kx, g_role, dlt)
            X.rush_yards(rng, Cb, xa.base, r.player_id, sg)
            p2a = X2.rush_yards_mix(rng, Cb, xa, r.player_id)
            p2b = X2.rush_yards_mix(rng, Cb, xa, r.player_id, FIT["P2b"]["sigma_eta"], FIT["P2b"]["beta_vol"])
            row = {"game_id": r.game_id, "player_id": r.player_id, "chk_P2a": np.quantile(p2a, CM.GRID), "chk_P2b": np.quantile(p2b, CM.GRID)}
            if params_f2 is not None:
                row["P2b_F2|yds"] = np.quantile(X2.rush_yards_mix(rng, Cb, xa, r.player_id, params_f2["sigma_eta"], params_f2["beta_vol"]), CM.GRID)
            out.append(row)
    return pd.DataFrame(out)


def refit_f2(rows25) -> dict:
    pbp = CM.load_pbp()
    ll = {(s, b): [] for s in R2.G_P2B["sigma_eta"] for b in R2.G_P2B["beta_vol"]}
    for wk in sorted(set(rows25.week)):
        ws = X2.WeekState2(pbp, 2025, wk, FIT["slopes_tau2"])
        for r in rows25[rows25.week == wk].itertuples():
            rng = R1.rng_for("fit", r.game_id, r.player_id, "X2grid")
            sc = X2.simulate_script_segments(rng, N, ws, r.team, r.spread, r.total, FIT["sigma_pre2024"], R1CFG["X"]["plays_b_total"])
            C = X2.carries_role(rng, sc, ws, r.team, r.player_id, R1CFG["X"]["kappa"], FIT["role_share"]["gamma"], FIT["role_share"]["delta_blowout"])
            for k in ll:
                ll[k].append(R2.llc_row(np.quantile(X2.rush_yards_mix(rng, C, ws, r.player_id, *k), CM.GRID), r.actual, r.proxy_line))
    best = R2._argmin(ll, lambda k: abs(k[0]) + abs(k[1]))
    return {"sigma_eta": best[0], "beta_vol": best[1], "n_fit_rows": int(len(rows25)), "n_fit_games": int(rows25.game_id.nunique()),
            "grid_LLc": {f"{s},{b}": round(float(np.mean(v)), 6) for (s, b), v in ll.items()}}


def split_half(pbp, pids_by_season: dict, label: str) -> dict:
    C = X.carries_frame(pbp[pbp.season.isin([2024, 2025])])
    C = C[C.pos.isin(["RB", "FB"])]
    res = {}
    for thr, nm in ((12, ">12"), (19, ">=20")):
        xs, ys, n = [], [], 0
        for s in (2024, 2025):
            cs = C[(C.season == s) & C.rusher_player_id.isin(pids_by_season[s])]
            for pid, g in cs.groupby("rusher_player_id"):
                o, e = g[g.week % 2 == 1], g[g.week % 2 == 0]
                if len(o) >= 30 and len(e) >= 30:
                    xs.append((o.yards_gained > thr).mean()); ys.append((e.yards_gained > thr).mean())
        r = float(np.corrcoef(xs, ys)[0, 1]) if len(xs) >= 3 else None
        res[nm] = {"n_back_seasons": len(xs), "split_half_r": None if r is None else round(r, 3),
                   "spearman_brown": None if r is None else round(2 * r / (1 + r), 3),
                   "mean_rate": round(float(np.mean(xs + ys)), 4) if xs else None,
                   "min_carries_per_half": 30}
    return res


def summarize(sub, label, f2_tag):
    y, line, gid = sub.actual.values, sub.proxy_line.values, sub.game_id.values
    meths = {"mc": None, "X_script": "X_script|yds", "P2a": "P2a|yds", "P2b_F1": "P2b|yds", "P2b_F2": "P2b_F2|yds"}
    M = {}
    for m, col in meths.items():
        qs = np.stack([CM.q_from_json(s) for s in sub["mc_q"]]) if m == "mc" else np.stack([np.asarray(v, float) for v in sub[col].values])
        M[m] = R2.per_row(qs, y, line)
    out = {"label": label, "n_rows": int(len(sub)), "n_games": int(len(set(gid))), "n_backs": int(sub.player_id.nunique()),
           "LOW_N": bool(len(sub) < 60 or len(set(gid)) < 30), "P2b_F2_params": f2_tag, "absolute": {}, "line+20_hit_rate": {}, "deltas": {}}
    for m in M:
        a = {k: round(float(M[m][k].mean()), 5) for k in ("LL0", "LL10", "LL20", "LL30", "LLc", "CRPS")}
        a["slope_line+20"] = R2.slope_ci(M[m]["_p20"], M[m]["_h20"], gid)
        out["absolute"][m] = a
        out["line+20_hit_rate"][m] = {"empirical": round(float(M[m]["_h20"].mean()), 4), "predicted_mean": round(float(M[m]["_p20"].mean()), 4)}
    for a, b in (("X_script", "mc"), ("P2a", "X_script"), ("P2a", "mc"), ("P2b_F1", "P2a"), ("P2b_F1", "mc"), ("P2b_F2", "P2a"), ("P2b_F2", "mc")):
        out["deltas"][f"{a}_vs_{b}"] = R2.gate(M[a], M[b], gid, "LL20")
    return out


def main():
    pbp = CM.load_pbp()
    res = {"addendum": "PREREGISTRATION_R2_ADDENDUM_ELITE.md", "block_2024": "second-look holdout (block previously viewed): 2024 wk10-18",
           "names": LIST_A}
    rows24 = pd.read_parquet(os.path.join(R2.OUT, "rows_indep_rush.parquet"))
    q24 = pd.read_parquet(os.path.join(R2.OUT, "q_indep_rush.parquet"))
    q24 = q24.drop(columns=[c for c in q24.columns if c in rows24.columns and c not in ("game_id", "player_id", "week")])
    rows24 = rows24.merge(q24, on=["game_id", "player_id", "week"])
    rows25 = pd.read_parquet(os.path.join(R2.OUT, "rows_fit_rush.parquet"))
    B24, B25 = elite_b_table(pbp, 2024, range(10, 19)), elite_b_table(pbp, 2025, range(10, 19))
    inA = lambda df: df.player_id.isin(LIST_A)
    inB = lambda df, B: np.array([p in B[w] for p, w in zip(df.player_id, df.week)])
    subsets = {"A_named_hindsight": (rows24[inA(rows24)], rows25[inA(rows25)]),
               "B_rule_pregame": (rows24[inB(rows24, B24)], rows25[inB(rows25, B25)])}
    res["subset_backs_2024"] = {k: sorted(set(v[0].player_id)) for k, v in subsets.items()}
    res["A_2025_fit_rows_by_name"] = rows25[inA(rows25)].player_id.map(LIST_A).value_counts().to_dict()
    for name, (s24, s25) in subsets.items():
        f2 = refit_f2(s25)
        rb = rebuild_rush("indep", s24, f2)
        s = s24.merge(rb, on=["game_id", "player_id"])
        # reproduction check vs the stored round-2 build
        chk = max(float(np.max(np.abs(np.asarray(a, float) - b))) for a, b in zip(s["P2a|yds"], s["chk_P2a"]))
        chk2 = max(float(np.max(np.abs(np.asarray(a, float) - b))) for a, b in zip(s["P2b|yds"], s["chk_P2b"]))
        r = summarize(s, name + (" (hindsight-selected)" if name.startswith("A") else " (pre-game rule)"), {k: f2[k] for k in ("sigma_eta", "beta_vol")})
        r["F2_fit"] = {k: v for k, v in f2.items() if k != "grid_LLc"}
        r["F2_fit"]["LOW_N_fit"] = bool(f2["n_fit_rows"] < 60 or f2["n_fit_games"] < 30)
        r["reproduction_max_abs_diff_yds"] = {"P2a": round(chk, 3), "P2b_F1": round(chk2, 3)}
        res[name] = r
        print(name, r["n_rows"], r["n_games"], f2["sigma_eta"], f2["beta_vol"], chk, chk2, flush=True)
    A_ids = {2024: set(LIST_A), 2025: set(LIST_A)}
    B_ids = {2024: set().union(*B24.values()), 2025: set().union(*B25.values())}
    C = X.carries_frame(pbp[pbp.season.isin([2024, 2025])])
    allb = {s: set(C[(C.season == s) & C.pos.isin(["RB", "FB"])].groupby("rusher_player_id").size().loc[lambda v: v >= 100].index) for s in (2024, 2025)}
    res["explosive_rate_split_half"] = {"A_named": split_half(pbp, A_ids, "A"), "B_rule": split_half(pbp, B_ids, "B"),
                                        "all_backs_100plus_carries": split_half(pbp, allb, "all")}
    json.dump(res, open(os.path.join(HERE, "results_elite_indep.json"), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print(json.dumps(res["explosive_rate_split_half"], indent=1))


if __name__ == "__main__":
    main()
