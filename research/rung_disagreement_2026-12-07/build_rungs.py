"""One row per FanDuel over rung with our engine's chance of clearing it and the result.

python research/rung_disagreement_2026-12-07/build_rungs.py --data /tmp/bt --out /tmp/bt/rd

Sources (all saved before kickoff):
  wk8-12  parlay-reads legs_scored.csv: FanDuel alt-over rungs (wk8-9 Odds API ~90 min pre-KO, wk10-12 FanDuel public
          JSON ~2-3 h pre-KO) with walk-forward sim_v7 (p_mc) and spatial (p_sp) chances.
  wk13    FanDuel ladders from the odds history (last snapshot before kickoff) + the week-13 engine feed built 12-05,
          the day before the games (never refit, so week 13 is fully forward). Engine chance = P(X > rung) read off the
          feed's quantiles (p5..p95) and the sim's exceedance points.
Outputs: rungs.csv (over rungs, rec/rush yds), main_w13.csv (two-sided main lines wk13 incl. receptions).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from common import FEED, LEGS, be, norm, p_exceed  # noqa: E402

QK = {"p5": .05, "p05": .05, "p10": .10, "p15": .15, "p20": .20, "p25": .25, "median": .5, "p50": .5, "p75": .75,
      "p90": .90, "p95": .95}
MK = {"player_receiving_yards": "rec_yds", "player_rushing_yards": "rush_yds", "player_receptions": "receptions"}
PGCOL = {"rec_yds": "rec_yds", "rush_yds": "rush_yds", "receptions": "rec"}


def engine_probs(feed_dir):
    """{(game_id, nkey, market): (fn_mc, fn_sp, blend_median)}"""
    out = {}
    for f in sorted(glob.glob(f"{feed_dir}/*.json")):
        d = json.load(open(f))
        for p in d["players"]:
            for mk in ("rec_yds", "rush_yds", "receptions"):
                m = p["markets"].get(mk)
                if not m:
                    continue
                eng = {}
                for e in ("sim_v7_mc", "spatial"):
                    if e in m and m[e].get("q"):
                        q = {QK[k]: v for k, v in m[e]["q"].items() if k in QK}
                        if max(q.values()) <= 0:       # engine gives no role (e.g. WR rushing)
                            continue
                        eng[e] = (q, m[e].get("ex"))
                if eng:
                    out[(d["game_id"], norm(p["player"]), mk)] = (eng, m.get("blend_median"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/rd")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    # ---- wk8-12 ----
    L = pd.read_csv(LEGS)
    A = pd.DataFrame({"game_id": L.game_id, "week": L.week, "player": L.player, "nkey": L.player.map(norm),
                      "market": L.mk, "rung": L.rung, "main_line": L.main_line, "price": L.price, "be": L.be,
                      "p_mc": L.p_mc, "p_sp": L.p_sp, "p_model": L.p_model, "med": L.med, "actual": L.actual,
                      "win": L.win, "src": L.src})

    # ---- wk13 ----
    q = pd.read_csv(f"{a.data}/quotes_props.csv.gz")
    q = q[q.pregame & (q.book == "fanduel") & (q.season == 2026) & (q.week == 13) & q.market.isin(MK)]
    q = q.assign(market=q.market.map(MK), nkey=q.player.map(norm))
    q = q.sort_values("snapshot_utc").groupby(["game_id", "nkey", "market", "line", "selection", "alt"]).tail(1)
    pg = pd.read_parquet(f"{a.data}/out/player_games.parquet")
    pg = pg[(pg.season == 2026) & (pg.week == 13)]
    pg = pg.assign(nkey=pg.name.map(norm))
    act = pd.concat([pg[["game_id", "nkey"]].assign(market=m, actual=pg[c].values) for m, c in PGCOL.items()])
    act = act.drop_duplicates(["game_id", "nkey", "market"])
    E = engine_probs(FEED)

    def eng_p(g, k, mk, x):
        v = E.get((g, k, mk))
        if not v:
            return (np.nan, np.nan, np.nan, np.nan)
        eng, med = v
        pm = p_exceed(*eng["sim_v7_mc"], x) if "sim_v7_mc" in eng else np.nan
        ps = p_exceed(*eng["spatial"], x) if "spatial" in eng else np.nan
        return (pm, ps, np.nanmean([pm, ps]), med)

    main = q[~q.alt]
    ml = main[main.selection == "over"].groupby(["game_id", "nkey", "market"]).line.first().rename("main_line")
    ov = q[(q.selection == "over") & q.market.isin(["rec_yds", "rush_yds"])]
    ov = ov.merge(ml.reset_index(), on=["game_id", "nkey", "market"], how="left")
    ov = ov.merge(act, on=["game_id", "nkey", "market"], how="inner")   # inner: inactive players' bets void
    rows = []
    for r in ov.itertuples():
        pm, ps, pb, med = eng_p(r.game_id, r.nkey, r.market, r.line)
        if np.isnan(pb):
            continue
        rows.append(dict(game_id=r.game_id.split("_", 2)[2], week=13, player=r.player, nkey=r.nkey, market=r.market,
                         rung=r.line, main_line=r.main_line, price=r.american, be=float(be(r.american)), p_mc=pm,
                         p_sp=ps, p_model=pb, med=med, actual=r.actual, win=int(r.actual > r.line),
                         src="fd_direct_lines_wk13"))
    B = pd.DataFrame(rows)
    R = pd.concat([A, B], ignore_index=True)
    R["main_line"] = R.main_line.fillna(R.groupby(["game_id", "nkey", "market"]).rung.transform("median"))
    R["off"] = R.rung - R.main_line
    R["period"] = np.select([R.week <= 9, R.week <= 12], ["wk8-9", "wk10-12"], "wk13 (forward)")
    R["gap"] = R.p_model - R.be
    R.to_csv(f"{a.out}/rungs.csv", index=False)
    print(R.groupby(["period", "market"]).agg(rungs=("win", "size"), games=("game_id", "nunique"),
                                             hit=("win", "mean"), be=("be", "mean"), model=("p_model", "mean")))

    # ---- wk13 two-sided main lines (rec yds, rush yds, receptions) ----
    two = main.pivot_table(index=["game_id", "nkey", "player", "market", "line"], columns="selection",
                           values="american", aggfunc="last").reset_index().dropna(subset=["over", "under"])
    two = two.merge(act, on=["game_id", "nkey", "market"], how="inner")
    po, pu = be(two.over), be(two.under)
    two["p_fair_over"] = po / (po + pu)
    pr = [eng_p(g, k, m, x) for g, k, m, x in zip(two.game_id, two.nkey, two.market, two.line)]
    two["p_model_over"] = [p[2] for p in pr]
    two = two.dropna(subset=["p_model_over"])
    two["over_win"] = (two.actual > two.line).astype(int)
    two["push"] = (two.actual == two.line).astype(int)
    two.to_csv(f"{a.out}/main_w13.csv", index=False)
    print("wk13 two-sided main lines:", len(two), two.groupby("market").size().to_dict())


if __name__ == "__main__":
    main()
