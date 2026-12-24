"""Do role-change signals add to what usage already expects?  (Rico 12-15: teammate injuries, defensive injuries by
unit, QB changes, bad / blitz-weak opposing QBs.)

    python -m engines.matchup12.role_study --out runs/matchup12/role_study

For each signal group: breakouts observed vs breakouts EXPECTED by the walk-forward usage-only model (fit on earlier
weeks). Lift = observed / expected; 95% CI from a player-game bootstrap. Lift > 1 with a CI above 1 in both seasons =
the signal sees something usage misses. Then each context feature is added to the usage model and scored
walk-forward (top-10 hits, q90 loss), and volume-driven misses are split into "visible before kickoff" (a regular at
his position was already out, or a QB change) vs "happened in the game".
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import audit as A, features as F

RNG = np.random.default_rng(11)
REC = ("WR", "TE")


def groups(d: pd.DataFrame) -> dict:
    rec = d.pos.isin(REC) & (d.tgt_share_l7.fillna(0) >= 0.12)
    rb = d.pos.eq("RB") & (d.carry_share_l7.fillna(0) >= 0.25)
    sk = rec | rb
    return {
        "WR/TE: teammate at his position out (10%+ target share vacated)": rec & (d.vac_tgt_same >= 0.10),
        "WR/TE: any teammate out (15%+ target share vacated)": rec & (d.vac_tgt >= 0.15),
        "WR/TE: expected inherited share 3%+": d.pos.isin(REC) & (d.inherit_tgt >= 0.03),
        "RB: other RB out (25%+ carry share vacated)": d.pos.eq("RB") & (d.vac_car_same >= 0.25),
        "WR/TE: opp 1+ secondary starter out": rec & (d.def_out_DB_pct >= 0.9),
        "WR/TE: opp 2+ secondary starters out": rec & (d.def_out_DB_pct >= 1.8),
        "RB: opp 1+ DL starter out": rb & (d.def_out_DL_pct >= 0.9),
        "RB: opp 1+ LB starter out": rb & (d.def_out_LB_pct >= 0.9),
        "skill: own QB change (new starter in last 3 games)": sk & (d.qb_change == 1),
        "skill: own QB weak (EPA/db 0.05+ below league)": sk & (d.qb_epa_rel <= -0.05),
        "skill: opp QB weak (EPA/db 0.05+ below league)": sk & (d.opp_qb_epa_rel <= -0.05),
        "skill: opp QB very weak (0.10+ below)": sk & (d.opp_qb_epa_rel <= -0.10),
        "skill: opp QB collapses vs blitz and we blitz (top 20%)": sk & (d.opp_blitz_collapse >= d.opp_blitz_collapse.quantile(0.8)),
        "skill: opp offense 3-and-out rate 5+ pts above league": sk & (d.opp_three_out_rel >= 0.05),
        "skill: none of the above (control)": sk & (d.vac_tgt < 0.05) & (d.vac_car_same < 0.1) & (d.qb_change == 0)
                                                & (d.opp_qb_epa_rel > -0.05) & (d.def_out_n == 0),
    }


def lift(d, mask, n=3000):
    x = d[mask]
    if len(x) < 15:
        return {"n": int(len(x))}
    obs, exp = x.breakout.values, x.p_base.values
    idx = RNG.integers(0, len(x), size=(n, len(x)))
    b = obs[idx].sum(axis=1) / np.maximum(exp[idx].sum(axis=1), 1e-9)
    return {"n": int(len(x)), "breakouts": int(obs.sum()), "expected": round(float(exp.sum()), 1),
            "lift": round(float(obs.sum() / max(exp.sum(), 1e-9)), 2),
            "ci95": [round(float(np.quantile(b, .025)), 2), round(float(np.quantile(b, .975)), 2)]}


def run(out):
    os.makedirs(out, exist_ok=True)
    res = {}
    for season, (start, end) in {2025: (4, 18), 2026: (4, 14)}.items():
        df = pd.read_parquet(os.path.join(F.data.REPO, f"runs/matchup12/features_{season}.parquet"))
        pb = A.expanding_preds(df, F.BASE, range(start, end + 1)).rename(columns={"p_breakout": "p_base"})
        r = {"groups": {k: lift(pb, m) for k, m in groups(pb).items()}}
        # walk-forward ablation, weeks 9..end
        wk = list(range(9, end + 1))
        base = A.weekly(A.expanding_preds(df, F.BASE, wk))
        abl = {}
        for name, extra in [("all role context", F.CONTEXT)] + [(f, [f]) for f in F.CONTEXT]:
            w = A.weekly(A.expanding_preds(df, F.BASE + extra, wk))
            m = base.merge(w, on="week", suffixes=("_b", "_c"))
            dh = (m.hits_c - m.hits_b).values
            abl[name] = {"hits": int(m.hits_c.sum()), "base_hits": int(m.hits_b.sum()), "d_hits": int(dh.sum()),
                         "ci95": A.boot_ci(dh), "d_q90": round(float((m.q90_loss_c - m.q90_loss_b).mean()), 4),
                         "d_logloss": round(float((m.logloss_c - m.logloss_b).mean()), 5)}
        r["ablation"] = abl
        # volume-driven misses: visible pre-game?
        miss = pb[(pb.breakout == 1)].copy()
        miss["rank"] = miss.groupby("week").p_base.rank(ascending=False)
        allr = pb.copy()
        allr["rank"] = allr.groupby("week").p_base.rank(ascending=False)
        fn = allr[(allr.breakout == 1) & (allr["rank"] > 20)].copy()
        opp_roll = fn.tgt_pg_l7.fillna(0) + fn.car_pg_l7.fillna(0)
        opp_game = fn.targets_game.fillna(0) + fn.carries_game.fillna(0)
        vol = ((opp_game >= 1.5 * opp_roll) & (opp_game >= opp_roll + 3)) | ((fn.snap_pct_game - fn.snap_pct_l3) >= 0.15)
        fv = fn[vol]
        pre = (fv.vac_tgt_same >= 0.05) | (fv.vac_car_same >= 0.15) | (fv.inherit_tgt >= 0.02) | (fv.inherit_car >= 0.1) | (fv.qb_change == 1)
        r["volume_misses"] = {"fn_total": int(len(fn)), "volume": int(len(fv)), "visible_pregame": int(pre.sum()),
                              "in_game_or_coach": int((~pre).sum()),
                              "visible_by": {"teammate same position out": int(((fv.vac_tgt_same >= 0.05) | (fv.vac_car_same >= 0.15)).sum()),
                                             "qb change": int((fv.qb_change == 1).sum())}}
        cols = ["week", "name", "pos", "team", "opp", "ppr", "targets_game", "tgt_pg_l7", "carries_game", "car_pg_l7",
                "vac_tgt_same", "vac_car_same", "inherit_tgt", "inherit_car", "teammates_out_ids", "qb_change",
                "qb_name", "opp_qb_name", "opp_qb_epa_rel", "def_out_names"]
        fv.assign(visible_pregame=pre.values)[cols + ["visible_pregame"]].to_csv(
            os.path.join(out, f"volume_misses_{season}.csv"), index=False)
        res[season] = r
    json.dump(res, open(os.path.join(out, "role_study.json"), "w"), indent=1, default=float)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(F.data.REPO, "runs/matchup12/role_study"))
    r = run(ap.parse_args(argv).out)
    for s, v in r.items():
        print(f"== {s}")
        for k, g in v["groups"].items():
            print(f"  {k:62s} {g}")
        for k, g in v["ablation"].items():
            print(f"  + {k:22s} {g}")
        print("  volume misses", v["volume_misses"])


if __name__ == "__main__":
    main()
