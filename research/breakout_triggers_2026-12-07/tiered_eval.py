"""Grade the sweet-spot board and its tiered slips on games it never saw, at FanDuel's real prices.

python research/breakout_triggers_2026-12-07/tiered_eval.py --data /tmp/bt --out /tmp/bt/out

Sources (both saved before kickoff): the 42 graded pre-game packets (wk10-13, packet projection = engine number) and the
week-13 live reads (engine proj_med). The board's coefficients come from 2024-25 only; the engine weight from wk8-12.
Week 10-12 packets overlap the weeks the engine weight was fitted on; week 13 overlaps nothing.
For each confidence floor (60%, 70%, 80%) the tiered rule picks, per player, the over rung closest to the line that still
reaches the floor. Legs: hit rate vs stated confidence, and ROI at the FanDuel alt price when one is within 3 yards.
Slips: 3,000 random slips per size from legs in different games of the same week; slip ROI only on slips whose legs all
have a FanDuel price.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sweetspot.board import build_board, pick_legs  # noqa: E402

sys.path.insert(1, __file__.rsplit("/", 1)[0])
from markets import wilson  # noqa: E402

MKT = {"receiving_yards": "rec_yds", "rushing_yards": "rush_yds", "receptions": "receptions"}


def actuals(out):
    pg = pd.read_parquet(f"{out}/player_games.parquet")
    pg = pg[pg.season == 2026]
    from sweetspot.board import _norm
    pg["nk"] = pg.name.map(_norm)
    return pd.concat([pg[["game_id", "nk", "week"]].assign(market=m, actual=pg[c].values) for m, c in
                      [("rec_yds", "rec_yds"), ("rush_yds", "rush_yds"), ("receptions", "rec")]]).drop_duplicates(["game_id", "nk", "market"])


def slips(legs, n, rng, n_slips=3000):
    hits, rets, conf = [], [], []
    weeks = [w for _, w in legs.groupby("week") if w.game_id.nunique() >= n]
    if not weeks:
        return None
    for _ in range(n_slips):
        w = weeks[rng.integers(len(weeks))]
        gs = rng.choice(w.game_id.unique(), n, replace=False)
        sl = pd.concat([w[w.game_id == g].sample(1, random_state=int(rng.integers(1e9))) for g in gs])
        hit = bool((sl.actual > sl.threshold).all())
        hits.append(hit)
        conf.append(float(np.prod(sl.confidence)))
        if sl.fd_price.notna().all():
            D = float(np.prod(1 + np.where(sl.fd_price > 0, sl.fd_price / 100, 100 / -sl.fd_price)))
            hitfd = bool((sl.actual > sl.fd_line).all())
            rets.append(D - 1 if hitfd else -1.0)
    return {"slips": n_slips, "slip_hit": float(np.mean(hits)), "product_of_conf": float(np.mean(conf)),
            "priced_slips": len(rets), "slip_roi": float(np.mean(rets)) if rets else np.nan}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    act = actuals(a.out)
    A = pd.read_csv(f"{a.out}/A_props_graded.csv")
    P = pd.DataFrame({"game_id": A.game_id, "player": A.player, "market": A.market_type.map(MKT), "line": A.line, "proj_med": A.proj})
    L = pd.read_csv(f"{a.data}/live13.csv")
    srcs = {"pre-game packets wk10-13 (42 games)": P, "wk13 live reads (pre-kick)": L}
    rng = np.random.default_rng(11)
    leg_rows, slip_rows, band_rows = [], [], []
    for name, R in srcs.items():
        B = build_board(R, "proj_med", f"{a.data}/quotes_props.csv.gz")
        B = B.merge(act, on=["game_id", "nk", "market"], how="inner")
        B["hit"] = np.where(B.side == "OVER", B.actual > B.threshold, B.actual <= B.threshold)
        # board bands (both sides): does stated confidence match?
        for (bd, sd), g in B.groupby(["band", "side"]):
            lo, hi = wilson(int(g.hit.sum()), len(g))
            band_rows.append({"source": name, "band": bd, "side": sd, "n": len(g), "said": g.confidence.mean(), "hit": g.hit.mean(), "lo": lo, "hi": hi})
        for floor in (0.6, 0.7, 0.8):
            legs = pick_legs(B, floor)
            legs = legs.assign(fd_hit=(legs.actual > legs.fd_line))
            pr = legs[legs.fd_price.notna()]
            dec = 1 + np.where(pr.fd_price > 0, pr.fd_price / 100, 100 / -pr.fd_price)
            ret = np.where(pr.fd_hit, dec - 1, -1.0)
            lo, hi = wilson(int((legs.actual > legs.threshold).sum()), len(legs))
            leg_rows.append({"source": name, "floor": floor, "legs": len(legs), "games": legs.game_id.nunique(),
                             "said": legs.confidence.mean(), "hit": (legs.actual > legs.threshold).mean(), "lo": lo, "hi": hi,
                             "mix": legs.groupby("market").size().to_dict(), "rungs": legs.rung.value_counts().to_dict(),
                             "priced_legs": len(pr), "priced_hit": pr.fd_hit.mean() if len(pr) else np.nan,
                             "priced_break_even": float(np.mean(1 / dec)) if len(pr) else np.nan,
                             "leg_roi": float(ret.mean()) if len(pr) else np.nan})
            for n in (2, 3, 4):
                s = slips(legs, n, rng)
                if s:
                    slip_rows.append({"source": name, "floor": floor, "legs": n, **s})
    T1, T2, T3 = pd.DataFrame(band_rows), pd.DataFrame(leg_rows), pd.DataFrame(slip_rows)
    T1.to_csv(f"{a.out}/board_bands_graded.csv", index=False)
    T2.to_csv(f"{a.out}/tiered_legs_graded.csv", index=False)
    T3.to_csv(f"{a.out}/tiered_slips_graded.csv", index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 80)
    print(T1.round(3).to_string(index=False))
    print(T2.round(3).to_string(index=False))
    print(T3.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
