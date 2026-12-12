"""Fit the sim's single global yards multiplier (EFFICIENCY) on DEV weeks only.

Chooses the multiplier whose league-average simulated points per team best
matches actual points per team on 2026 weeks 6-9. Weeks 10-13 are never used
here; sim.backtest scores them afterwards.

    python -m sim.calibrate --weeks 6-9 --n 60
"""
from __future__ import annotations

import argparse
import json
import random

import numpy as np
import pandas as pd

from analytics import pit_data as D
from analytics.learning_blueprint import Blueprint
from reasoning.edge_backtest import game_ctx
from sim.pbp_sim import GameSim, Pools


def run(weeks, grid, n, features=()):
    g = D.games()
    g = g[(g.season == 2026) & (g.game_type == "REG")]
    plays = D.plays_2026()
    sims = {k: [] for k in grid}
    actual = []
    for w in weeks:
        wk = g[g.week == w]
        as_of = wk.kickoff_ts.min() - pd.Timedelta(minutes=1)
        bp = Blueprint.build(as_of, with_weather=False)
        bp.layers["weather"] = {}
        pools = Pools(bp.as_of)
        for row in wk.to_dict("records"):
            if pd.isna(row["home_score"]):
                continue
            ctx = game_ctx(row, bp, plays[plays.game_id == row["game_id"]])
            ctx["wind_mph"] = None
            actual += [row["home_score"], row["away_score"]]
            for k in grid:
                gs = GameSim(bp, ctx, [], pools, efficiency=k, features=features)
                rng = random.Random(11)
                pts = []
                for _ in range(n):
                    sc, _, _ = gs.play_game(rng)
                    pts += list(sc.values())
                sims[k].append(float(np.mean(pts)))
        print(f"week {w}: {len(actual)} team-games", flush=True)
    act = float(np.mean(actual))
    res = {str(k): round(float(np.mean(v)) * 1.0, 2) for k, v in sims.items()}
    best = min(grid, key=lambda k: abs(np.mean(sims[k]) - act))
    return {"weeks": list(weeks), "features": list(features), "actual_pts_per_team": round(act, 2), "sim_pts_by_multiplier": res,
            "best": best, "n_sims_per_game": n}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", default="6-9")
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--out")
    ap.add_argument("--features", default="", help="comma list from sim.pbp_sim.ALL_FEATURES")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.weeks.split("-"))
    feats = tuple(f for f in a.features.split(",") if f)
    res = run(range(lo, hi + 1), [1.1, 1.15, 1.2, 1.25, 1.3], a.n, feats)
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
