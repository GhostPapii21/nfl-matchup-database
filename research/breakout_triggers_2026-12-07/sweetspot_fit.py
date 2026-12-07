"""Fit the sweet-spot confidence model and check it on games it never saw.

python research/breakout_triggers_2026-12-07/sweetspot_fit.py --out /tmp/bt/out

Model, per market and rung k (yards: -15, -10, 0, +10, +15; receptions: -2, -1, 0, +1, +2):
    logit P(actual > line + k) = a_k + b_k * logit(FanDuel no-vig P(over main line)) + d_k * log(line)  [+ c * gap]
  * a, b, d are fitted on 2024-25 FanDuel main lines only (6,000+ player-games per market).
  * c * gap is the engine adjustment: gap = (engine median - line) / max(line, 10), capped at +/-1, and c = 0.468 is the
    weight already fitted and tested in the parlay-reads work (read_model.json, 2026 wk8-12). It is NOT refitted here.
Checks (nothing below is used to fit):
  1. 2026 FanDuel main lines, price only (wk3-13, all players).
  2. 2026 wk10-13 pre-game packets (42 graded games): packet projection as the engine number.
  3. 2026 wk13 live reads saved before kickoff (engine proj_med as the engine number).
Writes sweetspot/coef.json in the repo and sweetspot_validation.csv in --out.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sweetspot import confidence as C  # noqa: E402  (repo package; import before the research dir shadows the name)

sys.path.insert(1, __file__.rsplit("/", 1)[0])
from build import norm  # noqa: E402
from markets import wilson  # noqa: E402

KS = {"player_receiving_yards": [-15, -10, 0, 10, 15], "player_rushing_yards": [-15, -10, 0, 10, 15],
      "player_receptions": [-2, -1, 0, 1, 2]}
SHORT = {"player_receiving_yards": "rec_yds", "player_rushing_yards": "rush_yds", "player_receptions": "receptions"}


def feats(p_over, line):
    p = np.clip(np.asarray(p_over, float), .02, .98)
    return np.column_stack([np.log(p / (1 - p)), np.log(np.maximum(np.asarray(line, float), .5))])


def fit(rows):
    coef = {}
    tr = rows[rows.season.isin([2024, 2025])].dropna(subset=["p_over", "actual", "line"])
    for mk, ks in KS.items():
        g = tr[tr.market == mk]
        coef[SHORT[mk]] = {}
        for k in ks:
            y = (g.actual > g.line + k).astype(int)
            if mk == "player_receptions":
                m = LogisticRegression(C=1e4, max_iter=2000).fit(feats(g.p_over, g.line), y)
                b, d = float(m.coef_[0][0]), float(m.coef_[0][1])
            else:
                # FanDuel yardage lines in 2024-25 are almost all -110/-110 (no-vig 0.5), so the price term cannot be
                # learned there (it came out unstable, e.g. -2.7 / +3.3 for rush yds). Yards use the line only (b = 0).
                m = LogisticRegression(C=1e4, max_iter=2000).fit(feats(g.p_over, g.line)[:, 1:], y)
                b, d = 0.0, float(m.coef_[0][0])
            coef[SHORT[mk]][str(k)] = {"a": float(m.intercept_[0]), "b": b, "d": d, "n": int(len(g))}
    return coef


def bucket_rows(label, mk, k, p, y):
    out = []
    df = pd.DataFrame({"p": p, "y": y}).dropna()
    # confidence of the side the model takes
    side_p = np.where(df.p >= .5, df.p, 1 - df.p)
    right = np.where(df.p >= .5, df.y, 1 - df.y)
    over = (df.p >= .5).values
    for (lo, hi, name), sd in [(b, s_) for b in [(0, .6, "below 60%"), (.6, .7, "60-70% (sweet spot)"), (.7, .8, "70-80%"),
                                                  (.8, 1.01, "80%+")] for s_ in ("over", "under")]:
        sel = (side_p >= lo) & (side_p < hi) & (over if sd == "over" else ~over)
        n = int(sel.sum())
        if n == 0:
            continue
        w = int(right[sel].sum())
        a, b = wilson(w, n)
        out.append({"check": label, "market": mk, "rung": k, "side": sd, "band": name, "n": n, "said": float(side_p[sel].mean()),
                    "hit": w / n, "lo": a, "hi": b})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bt/out")
    ap.add_argument("--data", default="/tmp/bt")
    a = ap.parse_args()
    rows = pd.read_parquet(f"{a.out}/rows_prepped.parquet")
    coef = fit(rows)
    meta = {"fitted_on": "FanDuel main lines 2024-25 (a, b, d)", "engine_weight_c": C.ENGINE_C,
            "engine_weight_from": "parlay-reads read_model.json (2026 wk8-12 FanDuel alt-over rungs, n=9082)",
            "combined_yds": "no history of FanDuel combined lines before 2026: uses rec_yds coefficients, PROVISIONAL",
            "markets": coef}
    path = Path(__file__).resolve().parents[2] / "sweetspot" / "coef.json"
    path.write_text(json.dumps(meta, indent=1))
    C._COEF = None  # reload
    V = []
    # 1. 2026 main lines, price only
    t = rows[rows.season == 2026].dropna(subset=["p_over", "actual"])
    for mk, ks in KS.items():
        g = t[t.market == mk]
        for k in ks:
            p = C.confidence(SHORT[mk], g.line.values, k, p_over_main=g.p_over.values)
            V += bucket_rows("2026 FanDuel price only (wk3-13)", SHORT[mk], k, p, (g.actual > g.line + k).astype(int).values)
    # 2. packets wk10-13 with packet projection
    A = pd.read_csv(f"{a.out}/A_props_graded.csv")
    A["actual"] = pd.to_numeric(A["actual.value"], errors="coerce")
    A["mk"] = A.market_type.map({"receiving_yards": "player_receiving_yards", "rushing_yards": "player_rushing_yards", "receptions": "player_receptions"})
    A["nk"] = A.player.map(norm)
    t["nk"] = t.player.map(norm)
    A = A.merge(t[["game_id", "market", "nk", "p_over"]], left_on=["game_id", "mk", "nk"], right_on=["game_id", "market", "nk"], how="left")
    A["p_over"] = A.p_over.fillna(.5)
    for mk, ks in KS.items():
        g = A[A.mk == mk]
        for k in ks:
            p = C.confidence(SHORT[mk], g.line.values, k, p_over_main=g.p_over.values, engine_median=g.proj.values)
            V += bucket_rows("2026 wk10-13 pre-game packets (42 games)", SHORT[mk], k, p, (g.actual > g.line + k).astype(int).values)
    # 3. wk13 live reads saved before kickoff
    L = pd.read_csv(f"{a.data}/live13.csv")
    G = pd.read_csv(f"{a.data}/wk13/2026_wk13_graded.csv") if Path(f"{a.data}/wk13/2026_wk13_graded.csv").exists() else None
    pg = pd.read_parquet(f"{a.out}/player_games.parquet")
    pg = pg[(pg.season == 2026) & (pg.week == 13)]
    pg["nk"] = pg.name.map(norm)
    act = pd.concat([pg[["game_id", "nk"]].assign(market=m, actual=pg[c]) for m, c in
                     [("rec_yds", "rec_yds"), ("rush_yds", "rush_yds"), ("receptions", "rec")]])
    L["nk"] = L.player.map(norm)
    L = L.merge(act, on=["game_id", "nk", "market"], how="inner")
    inv = {v: k for k, v in SHORT.items()}
    L["mk"] = L.market.map(inv)
    L = L.merge(t[["game_id", "market", "nk", "p_over"]].rename(columns={"market": "mk"}), on=["game_id", "mk", "nk"], how="left")
    L["p_over"] = L.p_over.fillna(.5)
    for mk, ks in KS.items():
        g = L[L.mk == mk]
        for k in ks:
            p = C.confidence(SHORT[mk], g.line.values, k, p_over_main=g.p_over.values, engine_median=g.proj_med.values)
            V += bucket_rows("2026 wk13 live reads saved pre-kick", SHORT[mk], k, p, (g.actual > g.line + k).astype(int).values)
    V = pd.DataFrame(V)
    V.to_csv(f"{a.out}/sweetspot_validation.csv", index=False)
    pd.set_option("display.width", 220)
    print(json.dumps(coef, indent=1)[:1500])
    # pooled view across markets: by check x rung type x band
    V["rung_type"] = np.where(V.rung == 0, "main", np.where(V.rung < 0, "step-down", "step-up"))
    agg = V.groupby(["check", "rung_type", "side", "band"]).apply(lambda g: pd.Series({"n": g.n.sum(), "said": (g.said * g.n).sum() / g.n.sum(),
                                                                                 "hit": (g.hit * g.n).sum() / g.n.sum()}))
    print(agg.round(3).to_string())
    print(V.round(3).to_string(index=False))
    a2 = V.groupby(["check", "market", "rung", "side", "band"])[["n"]].sum()
    a2.to_csv(f"{a.out}/sweetspot_validation_counts.csv")


if __name__ == "__main__":
    main()
