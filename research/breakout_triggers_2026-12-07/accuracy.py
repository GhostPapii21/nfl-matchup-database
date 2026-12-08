"""How often the model's calls hit: hit rates, calibration, TD calls and parlay-leg safety (Rico's 12-07 reframe).

python research/breakout_triggers_2026-12-07/accuracy.py --out /tmp/bt/out

Not about beating FanDuel's price: every number here is "how often was the call right".
1. Main-line calls (over/under), 42 graded games wk10-13: packet projection vs FanDuel main line (A_props_graded.csv
   from markets.py), by market, side, position and confidence (how far our number was from the line).
2. Rung calibration: "the read says X%, it hit Y%". Reads = the parlay-reads probability for each FanDuel alt rung
   (FanDuel price + our engine gap). wk8-12: out-of-sample halves (legs_scored.csv, parlay reads PR). wk13: reads saved
   before kickoff (forward test). Also the engines alone (no FanDuel input), and FanDuel's price alone.
3. TD calls: red-zone usage model (red-zone targets + goal-line carries per game, last 8, team total), fit on 2024,
   scored on 2025 and 2026. Plus week 13 vs FanDuel's anytime price.
4. Parlay legs: hit rate of legs the read rated 70%+, 80%+, by market and rung; and how often 2-, 3- and 4-leg slips
   built from them hit (random same-week combos from different games), vs what the reads predicted.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from markets import summarize, wilson  # noqa: E402

LEGS = "/mnt/project-files/parlay-reads-2026-12-05/legs_scored.csv"
RNG = np.random.default_rng(3)
BKT = [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0]


def calib(d: pd.DataFrame, p: str, by: list[str] | None = None) -> pd.DataFrame:
    out = []
    groups = d.groupby(by) if by else [((), d)]
    for k, g in groups:
        g = g.assign(b=pd.cut(g[p], BKT))
        for b, h in g.groupby("b", observed=True):
            lo, hi = wilson(h.win.sum(), len(h))
            out.append({**(dict(zip(by, k if isinstance(k, tuple) else (k,))) if by else {}), "says": str(b), "n": len(h),
                        "said_avg": h[p].mean(), "hit": h.win.mean(), "ci_lo": lo, "ci_hi": hi,
                        "calibrated": bool(lo <= h[p].mean() <= hi)})
    return pd.DataFrame(out)


def rung_band(off, mk):
    return pd.cut(off, [-999, -15, -5, 5, 15, 25, 999], labels=["step down 15+", "step down 5-15", "main", "+5..15", "+15..25", "+25 up"]).astype(str)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    pd.set_option("display.width", 220)
    res = {}

    # 1. main-line calls
    A = pd.read_csv(f"{a.out}/A_props_graded.csv")
    A["confidence"] = pd.cut(A.gap_pct, [-1, .10, .25, .5, 99], labels=["<10% off line", "10-25%", "25-50%", "50%+"]).astype(str)
    for name, by in [("market", ["market_type"]), ("market_side", ["market_type", "side"]), ("position", ["market_type", "pos"]),
                     ("confidence", ["market_type", "confidence"]), ("week", ["week"]), ("all", ["kind"])]:
        t = summarize(A, by).drop(columns=["break_even", "roi", "call"])
        t["call"] = np.where(t.n < 100, "too thin", np.where(t.ci_lo > .5, "right more than half", np.where(t.ci_hi < .5, "wrong more than half", "coin flip so far")))
        res[f"main_{name}"] = t
        print(f"\n== main-line calls by {name}\n", t.round(3).to_string(index=False))

    # 2. rung calibration
    L = pd.read_csv(LEGS)
    L["band"] = rung_band(L.off, L.mk)
    B = pd.read_csv(f"{a.out}/B_rungs_graded.csv")
    B = B[B.rung.isin(["line-20", "line-10", "main", "line+10", "line+20"])].copy()
    B["off"] = B.rung.map({"line-20": -20, "line-10": -10, "main": 0, "line+10": 10, "line+20": 20})
    B["mk"] = B.stat
    B["band"] = rung_band(B.off, B.mk)
    B = B[B.stat.isin(["rec_yds", "rush_yds"])]
    for name, d, p in [("read_wk8_12", L, "p_read"), ("engine_only_wk8_12", L, "p_model"), ("fanduel_only_wk8_12", L, "p_devig"),
                       ("read_wk13_forward", B, "read")]:
        t = calib(d, p)
        res[f"calib_{name}"] = t
        print(f"\n== calibration {name}\n", t.round(3).to_string(index=False))
    t = calib(L, "p_read", ["mk"])
    res["calib_read_by_market"] = t
    print("\n== read calibration by market wk8-12\n", t.round(3).to_string(index=False))

    # 4. parlay legs
    allr = pd.concat([L.assign(src="wk8-12", p=L.p_read, stat=L.mk)[["game_id", "week", "player", "stat", "band", "p", "win", "src"]],
                      B.assign(src="wk13", p=B.read, week=13)[["game_id", "week", "player", "stat", "band", "p", "win", "src"]]])
    rows = []
    for thr in (.6, .7, .8, .9):
        s = allr[allr.p >= thr]
        for (src, st, bd), g in s.groupby(["src", "stat", "band"]):
            lo, hi = wilson(g.win.sum(), len(g))
            rows.append({"read_at_least": thr, "weeks": src, "market": st, "rung": bd, "n": len(g), "read_avg": g.p.mean(),
                         "hit": g.win.mean(), "ci_lo": lo, "ci_hi": hi})
        lo, hi = wilson(s.win.sum(), len(s))
        rows.append({"read_at_least": thr, "weeks": "all", "market": "all", "rung": "all", "n": len(s), "read_avg": s.p.mean(),
                     "hit": s.win.mean(), "ci_lo": lo, "ci_hi": hi})
    legs = pd.DataFrame(rows)
    res["legs"] = legs
    print("\n== legs by read threshold\n", legs[legs.n >= 20].round(3).to_string(index=False))
    # random multi-leg slips: one leg per game, same week, legs read >= thr
    slips = []
    for thr in (.7, .8):
        pool = allr[(allr.p >= thr)].sort_values("p", ascending=False).drop_duplicates(["game_id", "player", "stat"])
        for k in (2, 3, 4, 6):
            hits, preds = [], []
            for wk, g in pool.groupby("week"):
                games = g.game_id.unique()
                if len(games) < k:
                    continue
                for _ in range(400):
                    gs = RNG.choice(games, k, replace=False)
                    pick = [g[g.game_id == x].sample(1, random_state=int(RNG.integers(1e9))).iloc[0] for x in gs]
                    hits.append(all(x.win == 1 for x in pick))
                    preds.append(float(np.prod([x.p for x in pick])))
            if hits:
                slips.append({"legs_read_at_least": thr, "legs": k, "slips_sampled": len(hits), "hit": float(np.mean(hits)),
                              "read_said": float(np.mean(preds))})
    sl = pd.DataFrame(slips)
    res["slips"] = sl
    print("\n== random slips from different games\n", sl.round(3).to_string(index=False))

    # 3. TD calls
    pg = pd.read_parquet(f"{a.out}/player_games.parquet")
    pg = pg[pg.grp.isin(["WR", "TE", "RB"]) & (pg.n_prior >= 4)].copy()
    pg["td"] = ((pg.rec_td + pg.rush_td) > 0).astype(int)
    pg["rz_use"] = pg.rz_tgt_l8.fillna(0) + pg.gl_car_l8.fillna(0)
    X = pd.DataFrame({"rz_use": np.log1p(pg.rz_use), "tgt": pg.targets_l8.fillna(0), "car": pg.carries_l8.fillna(0),
                      "tt": pg.implied_tt.fillna(pg.implied_tt.median()), "rb": (pg.grp == "RB").astype(int),
                      "te": (pg.grp == "TE").astype(int)})
    tr = pg.season == 2024
    m = LogisticRegression(C=1.0, max_iter=1000).fit(X[tr], pg.td[tr])
    pg["p_td"] = m.predict_proba(X)[:, 1]
    pg["win"] = pg.td
    tdc = []
    for s in (2025, 2026):
        t = calib(pg[pg.season == s], "p_td")
        t.insert(0, "season", s)
        tdc.append(t)
    tdc = pd.concat(tdc)
    res["td_calibration"] = tdc
    print("\n== TD model calibration (fit 2024)\n", tdc.round(3).to_string(index=False))
    # week 13 vs FanDuel anytime
    td = pd.read_csv(f"{a.out}/anytime_td_wk13.csv")
    from build import norm
    pg["nkey"] = pg.name.map(norm)
    td = td.merge(pg[["game_id", "nkey", "p_td"]], on=["game_id", "nkey"], how="inner")
    td["model_says_yes"] = td.p_td >= .5
    res["td_wk13"] = {"n": len(td), "model_brier": float(((td.p_td - td.hit) ** 2).mean()),
                      "fanduel_brier": float(((td.implied - td.hit) ** 2).mean()),
                      "top10_by_model_hit": float(td.nlargest(10, "p_td").hit.mean()),
                      "top10_by_fanduel_hit": float(td.nlargest(10, "implied").hit.mean())}
    print("\n== TD wk13\n", res["td_wk13"])

    with open(f"{a.out}/accuracy.json", "w") as fh:
        json.dump({k: (v.round(4).to_dict("records") if isinstance(v, pd.DataFrame) else v) for k, v in res.items()}, fh, indent=1, default=str)


if __name__ == "__main__":
    main()
