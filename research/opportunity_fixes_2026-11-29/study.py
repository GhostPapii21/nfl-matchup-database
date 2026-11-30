"""Tests the opportunity fixes against the simulation as it is, using only pregame information.

    python3 -m dashboard.backtest_opportunity --seasons 2024 2025 2026     # writes the rows this reads
    python3 research/opportunity_fixes_2026-11-29/study.py

Each stage is a logistic layer on top of the simulation's own chance (logit scale), fitted on 2024-2025 and scored on
2026 (weeks 5-12), which the fit never saw. A stage is kept only if it improves both log loss and Brier on 2026 and its
new terms have |z| >= 2 in the fit.

  S0  the simulation as it is
  S1  recalibrated: a + b*logit(p) + c*ln(projected targets or carries)   (fixes the shrink on stars and lead backs)
  S2  S1 + role from snaps: snap share (window), last-3 minus window, targets per snap        (route-rate proxy)
  S3  S2 + quarterback vs the blitz and pressure: the defense's blitz and pressure rates, the offense's yards per
      dropback against each minus without, and their products (the matchup)
The true route participation (on the field for dropbacks) is tested 2024 -> 2025 only: nflverse has not posted 2026.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402

CACHE = F.CACHE
THR = {"rec": (70, 80, 90, 100), "rush": (70, 80, 90, 100)}
EPS = 1e-4


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def fit_logistic(X, y, lam=1.0, iters=50):
    """Ridge logistic by Newton steps (no penalty on the intercept). Returns (coef, z)."""
    X = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], lam); pen[0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + pen * w
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(pen)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    p = 1 / (1 + np.exp(-X @ w))
    H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(pen)
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return w, w / se


def predict(w, X):
    return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X)), X]) @ w)))


def scores(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return {"n": int(len(y)), "said": round(float(p.mean()), 4), "hit": round(float(y.mean()), 4),
            "brier": round(float(((p - y) ** 2).mean()), 5), "logloss": round(float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), 5),
            "top_decile_said": round(float(p[p >= np.quantile(p, .9)].mean()), 3), "top_decile_hit": round(float(y[p >= np.quantile(p, .9)].mean()), 3)}


def design(d, kind, stage, t, fill):
    lp = logit(d[f"p_y{t}"].values)
    vol = np.log(np.maximum(d["exp_targets" if kind == "rec" else "exp_carries"].values, 0.5))
    cols, names = [lp, vol], ["logit_p", "ln_volume"]
    if stage in ("S2", "S3", "S2r"):
        sw = d.snap_w.fillna(fill["snap_w"]).values
        cols += [sw, d.snap_l3.fillna(d.snap_w).fillna(fill["snap_w"]).values - sw]
        names += ["snap_share", "snap_last3_minus_window"]
        if kind == "rec":
            cols.append(np.log(np.maximum(d.tps_w.fillna(fill["tps_w"]).values, 0.01))); names.append("ln_targets_per_snap")
    if stage == "S2r":
        cols += [d.rp_w.fillna(fill["rp_w"]).values]; names.append("route_participation")
        if kind == "rec":
            cols.append(np.log(np.maximum(d.tprr_w.fillna(fill["tprr_w"]).values, 0.01))); names.append("ln_targets_per_route")
    if stage == "S3":
        db, dp = d.d_blitz.fillna(0).values, d.d_press.fillna(0).values
        qb, qp = d.q_blitz.fillna(0).values, d.q_press.fillna(0).values
        cols += [db, dp, qb, qp, db * qb, dp * qp]
        names += ["def_blitz_rate", "def_pressure_rate", "qb_vs_blitz", "qb_vs_pressure", "blitz_x_qb", "pressure_x_qb"]
    return np.column_stack(cols), names


def run(rows, kind, stage, fit_mask, test_mask):
    out = {}
    d = rows[rows.kind == kind]
    fill = {c: float(d.loc[fit_mask[d.index], c].median()) for c in ("snap_w", "tps_w", "rp_w", "tprr_w") if c in d}
    for t in THR[kind]:
        y = d[f"a_y{t}"].values.astype(float)
        ftr, te = fit_mask[d.index].values, test_mask[d.index].values
        if stage == "S0":
            p = d[f"p_y{t}"].values[te]
            out[t] = {"test": scores(p, y[te])}
            continue
        X, names = design(d, kind, stage, t, fill)
        w, z = fit_logistic(X[ftr], y[ftr])
        out[t] = {"test": scores(predict(w, X[te]), y[te]), "coef": dict(zip(["const"] + names, np.round(w, 4).tolist())),
                  "z": dict(zip(["const"] + names, np.round(z, 2).tolist()))}
    return out


def build(seasons=(2023, 2024, 2025, 2026)):
    rows = pd.read_parquet(CACHE / "opportunity_backtest_rows.parquet")
    snaps, routes = F.snap_table(seasons), F.route_table(seasons)
    rows = F.player_usage(rows, snaps, routes, seasons)
    tg = F.team_games(seasons)
    qd = [F.qb_def_features(tg, r.season, r.week, r.team, r.opp) for r in rows[["season", "week", "team", "opp"]].itertuples()]
    rows = pd.concat([rows, pd.DataFrame(qd)], axis=1)
    for c in ("d_blitz", "d_press", "q_blitz", "q_press", "rp_w", "tprr_w", "snap_w", "snap_l3", "tps_w"):
        if c not in rows:
            rows[c] = np.nan
    return rows, tg


def main():
    rows, tg = build()
    rows.to_parquet(CACHE / "opportunity_fix_rows.parquet")
    tg.to_parquet(CACHE / "opportunity_team_games.parquet")
    res = {"coverage": {c: round(float(rows[c].notna().mean()), 3) for c in ("snap_w", "tps_w", "rp_w", "d_blitz", "d_press", "q_blitz", "q_press")}}
    fit, test = rows.season.isin([2024, 2025]), rows.season == 2026
    for kind in ("rec", "rush"):
        res[kind] = {s: run(rows, kind, s, fit, test) for s in ("S0", "S1", "S2", "S3")}
        # true route participation vs the snap proxy: fit 2024, test 2025
        f24, t25 = rows.season == 2024, rows.season == 2025
        res[kind]["routes_2024_to_2025"] = {s: run(rows, kind, s, f24, t25) for s in ("S1", "S2", "S2r")}
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    for kind in ("rec", "rush"):
        print("==", kind)
        for s in ("S0", "S1", "S2", "S3"):
            print(s, {t: (v["test"]["said"], v["test"]["hit"], v["test"]["brier"], v["test"]["logloss"], v["test"]["top_decile_said"], v["test"]["top_decile_hit"]) for t, v in res[kind][s].items()})
        for s in ("S1", "S2", "S2r"):
            print(" 25:", s, {t: (v["test"]["brier"], v["test"]["logloss"]) for t, v in res[kind]["routes_2024_to_2025"][s].items()})
    print(json.dumps(res["coverage"]))


if __name__ == "__main__":
    main()


def fit_weights(rows, seasons, out_path):
    """Fits the kept stage (S2) per kind and threshold on `seasons` and writes the weights the board applies."""
    W = {"stage": "S2: recalibrated chance + snap-share role", "fit_seasons": list(map(int, seasons)), "thresholds": {}}
    for kind in ("rec", "rush"):
        d = rows[(rows.kind == kind) & rows.season.isin(seasons)]
        fill = {"snap_w": float(d.snap_w.median()), "tps_w": float(d.tps_w.median())}
        W["thresholds"][kind] = {"fill": fill}
        for t in THR[kind]:
            X, names = design(d, kind, "S2", t, fill)
            w, z = fit_logistic(X, d[f"a_y{t}"].values.astype(float))
            W["thresholds"][kind][str(t)] = {"coef": dict(zip(["const"] + names, np.round(w, 5).tolist())), "z": dict(zip(["const"] + names, np.round(z, 2).tolist())), "n": int(len(d))}
    Path(out_path).write_text(json.dumps(W, indent=1) + "\n")
    return W
