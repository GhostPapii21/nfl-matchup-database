"""Walk-forward per-player fits for the box-registry shadow_eligible lessons (refs NFL-98).

Approved by Rico Dec 11, 2026 4:41 PM ET: let these lessons change the lesson-overlay number.
Shadow only: the baseline is emitted unchanged next to the overlay. No sim_v7 weight or formula changes.

Forms (pre-stated here before fitting; one coefficient each, fit through the origin):
  market_gap (rec_yds, rush_yds): log((actual+1)/(proj+1)) = b * log((line+1)/(proj+1)), b clipped to [0, 1].
      PULLS THE PROJECTION TOWARD THE FANDUEL LINE (the line is the book's number; this agrees with the book, it does not beat it).
  inj_report (rush_yds):          log((actual+1)/(proj+1)) = b * inj_out_car  (share of team carries held by teammates listed Out).
  spread_cal (rec_yds): NOT FIT -> reported only. It rescales the band width (p10-p90), not the median, so it cannot
      move a median number honestly; the overlay has no band input.
Walk-forward: the fit for target week W uses only rows from weeks before W; fit_through_date is the last game date used.
Cap: total overlay shift +-0.03 log units (kept at the 0.03 cap; SHADOW_PREREG.md allows up to 0.15 per lesson).
Rows: rcv-layer/closed_loop/results/v3_1/shadow_v3_1_projections.parquet (2025 wk10-18, 2026 wk4-13), snapshot in
learning/sources/registry_fit_rows.parquet. Lines in those rows are FanDuel lines as stored by the closed loop.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ROWS = HERE / "sources" / "registry_fit_rows.parquet"
OUT = HERE / "lessons_store" / "registry_fits.json"
GAMES = ROOT / "data" / "historical" / "nflverse" / "games.csv"
CAP = 0.03
FORMS = {
    "rec_yds:market_gap": ("rec_yds", "gap", (0.0, 1.0)),
    "rush_yds:market_gap": ("rush_yds", "gap", (0.0, 1.0)),
    "rush_yds:inj_report": ("rush_yds", "inj_out_car", (None, None)),
}
REPORTED_ONLY = {"rec_yds:spread_cal": "dispersion (band width) lesson: does not move the median; no band input in the overlay"}


def rows() -> pd.DataFrame:
    d = pd.read_parquet(ROWS)
    d = d[d.played.astype(bool) & d.actual.notna() & d.proj_med.notna()].copy()
    d["ord"] = d.season * 100 + d.week
    d["y"] = np.log((d.actual.clip(lower=0) + 1) / (d.proj_med.clip(lower=0) + 1))
    d["gap"] = np.log((d.line.clip(lower=0) + 1) / (d.proj_med.clip(lower=0) + 1))
    return d


def last_dates() -> dict:
    g = pd.read_csv(GAMES, usecols=["season", "week", "gameday", "game_type"])
    g = g[g.game_type == "REG"]
    return {int(s * 100 + w): str(v) for (s, w), v in g.groupby(["season", "week"]).gameday.max().items()}


def fit_one(d, col, clip):
    x, y = d[col].astype(float), d.y.astype(float)
    m = x.notna() & y.notna()
    x, y = x[m].values, y[m].values
    if len(x) < 150 or float((x * x).sum()) == 0:
        return None, int(len(x))
    b = float((x * y).sum() / (x * x).sum())
    lo, hi = clip
    if lo is not None:
        b = max(lo, min(hi, b))
    return b, int(len(x))


def run(targets=None):
    d, dates = rows(), last_dates()
    ords = sorted(d.ord.unique())
    targets = targets or [o for o in ords if o >= 202606] + [202614]
    out = {"schema": "registry-fits/1", "cap_log": CAP, "forms": {k: v[1] for k, v in FORMS.items()},
           "reported_only": REPORTED_ONLY, "fits": {}, "walk_forward_eval": {}, "projection_ready": False,
           "pulls_toward_fanduel": ["rec_yds:market_gap", "rush_yds:market_gap"]}
    for lid, (mk, col, clip) in FORMS.items():
        D = d[d.market == mk]
        fits, ev = {}, {"n": 0, "abs_base": 0.0, "abs_shadow": 0.0}
        for t in targets:
            tr = D[D.ord < t]
            b, n = fit_one(tr, col, clip)
            if b is None:
                continue
            fits[str(t)] = {"b": round(b, 5), "n": n, "fit_through_date": dates.get(int(tr.ord.max()), "unknown"),
                            "train_ords": [int(tr.ord.min()), int(tr.ord.max())]}
            te = D[(D.ord == t) & D[col].notna()]
            if len(te):
                s = np.clip(b * te[col].values, -CAP, CAP)
                sh = (te.proj_med.values + 1) * np.exp(s) - 1
                ev["n"] += len(te); ev["abs_base"] += float(np.abs(te.actual - te.proj_med).sum())
                ev["abs_shadow"] += float(np.abs(te.actual.values - sh).sum())
        if ev["n"]:
            ev = {"n": ev["n"], "mae_base": round(ev["abs_base"] / ev["n"], 3), "mae_shadow": round(ev["abs_shadow"] / ev["n"], 3),
                  "weeks": "2026 wk6-13, each fit on earlier weeks only"}
        out["fits"][lid] = fits
        out["walk_forward_eval"][lid] = ev
    return out


def main():
    out = run()
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k in ("walk_forward_eval",)}))
    print(json.dumps({k: v.get("202614") for k, v in out["fits"].items()}))


if __name__ == "__main__":
    main()
