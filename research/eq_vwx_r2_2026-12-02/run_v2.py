"""Round-2 Equation V (t560u Priority 5): hierarchical ridge on the logit share shift. See PREREGISTRATION_R2.md.

  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_v2.py fit      # 2025 only: CV lambda, fit, write v2_model_2025.json
  PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/run_v2.py score    # 2024 second-look holdout
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
R1DIR = os.path.join(os.path.abspath(os.path.join(HERE, "..")), "eq_vwx_2026-12-02")
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, R1DIR)
from engines.equations import common as CM, eq_v as V, eq_v2 as V2  # noqa: E402
import run_v as RV1  # noqa: E402

N = 4000
MODEL = os.path.join(HERE, "v2_model_2025.json")


def fit():
    ev = V2.return_events2(2025)
    out = {"what": "Equation V round 2, fitted on 2025 return events (game_back 1 and 2)",
           "practice_trajectory": "UNAVAILABLE (one practice status per player-week in the nflverse injury file); substitute = final practice status",
           "n_events": {"game_back1": int((ev.game_back == 1).sum()), "game_back2": int((ev.game_back == 2).sum())},
           "inj_type_counts": ev[ev.game_back == 1].inj_type.value_counts().to_dict(),
           "prac_counts": ev[ev.game_back == 1].prac.value_counts().to_dict(), "metrics": {}}
    for m in V2.METRICS2:
        e = V2.metric_rows(ev, m)
        cv = V2.cv_lambda(e)
        lam = min(cv, key=lambda k: (round(cv[k], 10), -k))
        mod = V2.fit_ridge(e, lam)
        mod["cv_mse"] = {str(k): round(v, 6) for k, v in cv.items()}
        out["metrics"][m] = mod
    json.dump(out, open(MODEL, "w"), indent=1)
    print(json.dumps(out, indent=1))


def crps_s(x, y):
    return CM.crps_q(np.quantile(x, CM.GRID), y)


def score():
    v2 = json.load(open(MODEL))
    r1 = json.load(open(os.path.join(R1DIR, "v_model_2025.json")))["workload"]
    ev = V2.return_events2(2024)
    ev = RV1.with_cell(ev, r1["spec"])
    rng = np.random.default_rng(11)
    res = {"block": "second-look holdout (block previously viewed): 2024 season return events",
           "n_events": {"game_back1": int((ev.game_back == 1).sum()), "game_back2": int((ev.game_back == 2).sum())},
           "practice_trajectory": v2["practice_trajectory"], "metrics": {}}
    for m in V2.METRICS2:
        e = V2.metric_rows(ev, m)
        e = e[e.evidence_ok]
        S2 = V2.predict(v2["metrics"][m], e, m, N, rng)
        blk = {}
        for gb in (1, 2):
            msk = (e.game_back == gb).values
            ee = e[msk]
            y, base, gid = ee[f"y_{m}"].values, ee[f"base_{m}"].values, ee.game_id.values
            c2, c1v, cb1, cb0, mu2, mu1v, mub1 = [], [], [], [], [], [], []
            for j, r in enumerate(ee.itertuples()):
                d2 = S2[np.where(msk)[0][j]]
                d1 = np.clip(base[j] * V.predict_ratio({**r1, "cells": {m: {}}}, m, "", N, rng), 0, 1)
                dv = np.clip(base[j] * V.predict_ratio(r1, m, r.cell, N, rng), 0, 1)
                c2.append(crps_s(d2, y[j])); c1v.append(crps_s(dv, y[j])); cb1.append(crps_s(d1, y[j])); cb0.append(abs(y[j] - base[j]))
                mu2.append(d2.mean()); mu1v.append(dv.mean()); mub1.append(d1.mean())
            c2, c1v, cb1, cb0 = map(np.array, (c2, c1v, cb1, cb0))
            rm = lambda p: round(float(np.sqrt(np.mean((np.array(p) - y) ** 2))), 4)
            blk[f"game_back{gb}"] = {
                "n": int(len(ee)), "n_games": int(len(set(gid))),
                "crps": {"V2": round(float(c2.mean()), 4), "V_round1": round(float(c1v.mean()), 4), "B1_pooled": round(float(cb1.mean()), 4), "B0_point": round(float(cb0.mean()), 4)},
                "rmse_of_mean": {"V2": rm(mu2), "V_round1": rm(mu1v), "B1_pooled": rm(mub1), "B0_point": rm(base)},
                "crps_V2_minus_V_round1": CM.paired_boot(gid, c2, c1v), "crps_V2_minus_B1": CM.paired_boot(gid, c2, cb1),
                "crps_V2_minus_B0": CM.paired_boot(gid, c2, cb0),
                "sqerr_V2_minus_V_round1": CM.paired_boot(gid, (np.array(mu2) - y) ** 2, (np.array(mu1v) - y) ** 2)}
        res["metrics"][m] = blk
    g = res["metrics"]
    snap = g["snap"]["game_back1"]["crps_V2_minus_V_round1"]["hi90"] < 0
    ni = {m: g[m]["game_back1"]["crps_V2_minus_V_round1"]["hi90"] < 0.002 for m in ("target", "carry")}
    res["rule"] = {"snap_crps_superior": bool(snap), "noninf_target": bool(ni["target"]), "noninf_carry": bool(ni["carry"]),
                   "PASS": bool(snap and all(ni.values()))}
    json.dump(res, open(os.path.join(HERE, "results_v2_indep.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["fit", "score"])
    a = ap.parse_args()
    fit() if a.stage == "fit" else score()
