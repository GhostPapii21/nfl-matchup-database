"""Equation V evaluation: medical availability (A) and workload-given-active scenarios (B) for returning players.

Blocks: fit = 2025 (whole regular season; k chosen on a within-2025 time split: weeks 1-9 build cells, 10-18 score),
exploratory = 2026 weeks 1-10 (the injury-report file stops at week 10; weeks 11-12 fail closed), independent =
2024 (scored once after CANDIDATES_FROZEN_V.json is committed).
Baselines for B: B0 = return at the pre-absence baseline (what the engines do for returning players since PR #186),
B1 = baseline x pooled ratio distribution (no evidence). Baseline for A: status-only rates (fit on 2025).

  PYTHONPATH=. python research/eq_vwx_2026-12-02/run_v.py fit
  PYTHONPATH=. python research/eq_vwx_2026-12-02/run_v.py score --block explore|indep
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from engines.equations import common as CM, eq_v as V  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SEASON = {"fit": 2025, "explore": 2026, "indep": 2024}
N = 4000
SPECS = {"miss|prac|pos": ["miss_b", "prac", "pos"], "miss|prac": ["miss_b", "prac"], "prac": ["prac"], "miss": ["miss_b"],
         "prac|pos": ["prac", "pos"]}


def with_cell(ev, spec):
    ev = ev.copy()
    ev["cell"] = ev[SPECS[spec]].astype(str).agg("|".join, axis=1)
    return ev


def crps_samples(x, y):
    return CM.crps_q(np.quantile(x, CM.GRID), y)


def score_workload(model, ev, seed=11):
    rng = np.random.default_rng(seed)
    res = {}
    for mtr in V.METRICS:
        e = ev[(ev[f"base_{mtr}"] >= V.MIN_BASE[mtr]) & ev[f"y_{mtr}"].notna() & ev.evidence_ok]
        if len(e) < 10:
            res[mtr] = {"n": int(len(e)), "status": "TOO_FEW_ROWS"}
            continue
        c0, c1, cv, b0f, b1f, vf, b1l, vl, l1, lv, hf, hl = ([] for _ in range(12))
        for r in e.itertuples():
            base, y = getattr(r, f"base_{mtr}"), getattr(r, f"y_{mtr}")
            d1 = np.clip(base * V.predict_ratio({**model, "cells": {mtr: {}}}, mtr, "", N, rng), 0, 1)
            dv = np.clip(base * V.predict_ratio(model, mtr, r.cell, N, rng), 0, 1)
            c0.append(abs(y - base)); c1.append(crps_samples(d1, y)); cv.append(crps_samples(dv, y))
            full, lim = float(y >= 0.8 * base), float(y < 0.5 * base)
            hf.append(full); hl.append(lim)
            b1f.append(np.mean(d1 >= 0.8 * base)); vf.append(np.mean(dv >= 0.8 * base))
            l1.append(np.mean(d1 < 0.5 * base)); lv.append(np.mean(dv < 0.5 * base))
        gid = e.game_id.values
        hf, hl = np.array(hf), np.array(hl)
        res[mtr] = {"n": int(len(e)), "n_games": int(e.game_id.nunique()),
                    "mean_ratio_observed": round(float((e[f"y_{mtr}"] / e[f"base_{mtr}"]).clip(0, 3).mean()), 3),
                    "crps": {"B0_point_baseline": round(float(np.mean(c0)), 4), "B1_pooled": round(float(np.mean(c1)), 4), "V": round(float(np.mean(cv)), 4)},
                    "crps_V_minus_B0": CM.paired_boot(gid, cv, c0), "crps_V_minus_B1": CM.paired_boot(gid, cv, c1),
                    "full_workload_(>=80%_of_baseline)": {"base_rate": round(float(hf.mean()), 3),
                        "B0_brier": round(float(np.mean((1 - hf) ** 2)), 4),
                        "B1": {"brier": round(float(CM.brier(b1f, hf).mean()), 4), "logloss": round(float(CM.logloss(b1f, hf).mean()), 4)},
                        "V": {"brier": round(float(CM.brier(vf, hf).mean()), 4), "logloss": round(float(CM.logloss(vf, hf).mean()), 4)},
                        "V_minus_B1_logloss": CM.paired_boot(gid, CM.logloss(vf, hf), CM.logloss(b1f, hf))},
                    "limited_(<50%_of_baseline)": {"base_rate": round(float(hl.mean()), 3),
                        "B1": {"brier": round(float(CM.brier(l1, hl).mean()), 4), "logloss": round(float(CM.logloss(l1, hl).mean()), 4)},
                        "V": {"brier": round(float(CM.brier(lv, hl).mean()), 4), "logloss": round(float(CM.logloss(lv, hl).mean()), 4)},
                        "V_minus_B1_logloss": CM.paired_boot(gid, CM.logloss(lv, hl), CM.logloss(l1, hl))}}
    return res


def score_availability(model, av):
    av = av.copy()
    pb = av.status.map(model["status"]).values
    pv = np.array([V.p_active(model, s, p, k) for s, p, k in zip(av.status, av.prac, av.streak_b)])
    y = av.y.values.astype(float)
    q = av.status == "Questionable"
    out = {"n": int(len(av)), "n_questionable": int(q.sum()), "played_rate": round(float(y.mean()), 4),
           "status_only": {"brier": round(float(CM.brier(pb, y).mean()), 5), "logloss": round(float(CM.logloss(pb, y).mean()), 5)},
           "V": {"brier": round(float(CM.brier(pv, y).mean()), 5), "logloss": round(float(CM.logloss(pv, y).mean()), 5)},
           "V_minus_status_logloss": CM.paired_boot(av.game_id.values, CM.logloss(pv, y), CM.logloss(pb, y)),
           "questionable_only": {"status_only_logloss": round(float(CM.logloss(pb[q], y[q]).mean()), 5),
                                 "V_logloss": round(float(CM.logloss(pv[q], y[q]).mean()), 5),
                                 "V_minus_status": CM.paired_boot(av.game_id.values[q], CM.logloss(pv[q], y[q]), CM.logloss(pb[q], y[q])),
                                 "reliability_V": CM.reliability(pv[q], y[q])}}
    return out


def fit():
    ev = V.return_events(2025)
    av = V.availability_rows(2025)
    log = {"workload_k": {}, "availability_k": {}}
    for spec in SPECS:
        e2 = with_cell(ev, spec)
        tr, te = e2[e2.week <= 9], e2[e2.week >= 10]
        for k in (2.0, 5.0, 10.0, 20.0, 50.0, 200.0):
            s = score_workload(V.fit_workload(tr, k), te)
            log["workload_k"][f"{spec}@{k}"] = round(float(np.mean([s[m]["crps"]["V"] for m in V.METRICS if "crps" in s[m]])), 5)
    best = min(log["workload_k"], key=lambda k: log["workload_k"][k])
    spec_w, k_w = best.split("@")[0], float(best.split("@")[1])
    ev = with_cell(ev, spec_w)
    atr, ate = av[av.week <= 9], av[av.week >= 10]
    for k in (2.0, 5.0, 10.0, 20.0, 50.0, 200.0):
        log["availability_k"][str(k)] = score_availability(V.fit_availability(atr, k), ate)["V"]["logloss"]
    k_a = float(min(log["availability_k"], key=lambda k: log["availability_k"][k]))
    model = {"workload": {**V.fit_workload(ev, k_w), "spec": spec_w}, "availability": V.fit_availability(av, k_a), "fit_log": log,
             "fit_rows": {"return_events_2025": int(len(ev)), "availability_rows_2025": int(len(av))}}
    json.dump(model, open(os.path.join(HERE, "v_model_2025.json"), "w"))
    print(json.dumps({"spec_w": spec_w, "k_w": k_w, "k_a": k_a, **log, **model["fit_rows"]}, indent=1))


def score(block):
    m = json.load(open(os.path.join(HERE, "v_model_2025.json")))
    s = SEASON[block]
    ev, av = with_cell(V.return_events(s), m["workload"]["spec"]), V.availability_rows(s)
    out = {"block": block, "season": s, "return_events": int(len(ev)), "return_events_with_evidence": int(ev.evidence_ok.sum()),
           "workload": score_workload(m["workload"], ev), "availability": score_availability(m["availability"], av),
           "routes": "UNAVAILABLE (no 2026 participation data; fail closed)"}
    json.dump(out, open(os.path.join(HERE, f"results_v_{block}.json"), "w"), indent=1)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["fit", "score"])
    ap.add_argument("--block", default="explore")
    a = ap.parse_args()
    if a.stage == "fit":
        fit()
    else:
        print(json.dumps(score(a.block), indent=1)[:3000])
