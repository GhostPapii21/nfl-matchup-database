"""Shared simulated realizations for the pod backtest: DOOE V4_full trials per game, walk-forward.

For each 2026 week W the fits use only games before W's first kickoff (same machinery as engines.dooe.walkforward).
Each game is simulated ONCE; every player's yards come from the same trial index, so any two legs from one game
share game script, volume and clock. Saved per game: runs/slip_pods_trials/<game>.npz (not committed, ~1 MB/game).

    PYTHONPATH=. python research/slip_pods_2026-12-21/build_trials.py --weeks 8 9 10 11 12 --n 2000 --procs 3
"""
from __future__ import annotations

import argparse
import os
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

OUT = "runs/slip_pods_trials"


def run_week(args):
    season, week, n, games, seed = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    from engines.spatial import data as SD
    from engines.spatial.build import Context
    from engines.spatial.validate import week_games
    from engines.dooe import models as M
    from engines.dooe.build import teams_wf
    from engines.dooe.engine import simulate, Variant
    g = week_games(season, week)
    g = g[g.game_id.isin(games)] if games else g
    if g.empty:
        return None
    cutoff = g.game_date.min()
    t0 = time.time()
    ctx = Context(cutoff)
    fit = M.fit(cutoff, coach_mode="coach")
    lat = M.latent_cov(cutoff, fit)
    T, R = SD.targets(), SD.rushes()
    snaps, pos = SD.snaps(), SD.positions()
    pre, _ = M.share_history(cutoff, games=list(g.game_id))
    done = 0
    for gm in g.itertuples(index=False):
        tins = teams_wf(ctx, gm, pre, snaps, T, R, pos)
        if tins is None:
            continue
        gs = seed + (int.from_bytes(gm.game_id.encode(), "little") % 100_000)
        s = simulate(fit, lat, tins[gm.home], tins[gm.away], n, gs, Variant(name="V4_full", latent="corr", personnel=True))
        arrs = {}
        for tm in (gm.home, gm.away):
            o, ti = s[tm], tins[tm]
            sp = ti.spec
            arrs[f"{tm}|players"] = np.array(sp.players[:-1])
            arrs[f"{tm}|rec_yds"] = o["p_rec_yds"][:, : len(sp.players) - 1].astype(np.float32)
            arrs[f"{tm}|rec"] = o["p_rec"][:, : len(sp.players) - 1].astype(np.float32)
            ry = o["p_rush_yds"][:, : len(sp.rushers) - 1].astype(np.float32).copy()
            if ti.qb in sp.rushers[:-1]:
                ry[:, sp.rushers.index(ti.qb)] += o["scr_yds"].astype(np.float32)
            arrs[f"{tm}|rushers"] = np.array(sp.rushers[:-1])
            arrs[f"{tm}|rush_yds"] = ry
            arrs[f"{tm}|points"] = o["points"].astype(np.float32)
        np.savez_compressed(os.path.join(OUT, f"{gm.game_id}.npz"), cutoff=cutoff, **arrs)
        done += 1
    print(dict(week=week, cutoff=cutoff, games=done, seconds=round(time.time() - t0, 1)), flush=True)
    return done


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--weeks", type=int, nargs="+", default=[8, 9, 10, 11, 12])
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--seed", type=int, default=20261221)
    ap.add_argument("--legs", default="research/parlay_reads_2026-12-05/legs.csv")
    a = ap.parse_args(argv)
    os.makedirs(OUT, exist_ok=True)
    games = set(pd.read_csv(a.legs).game_id)
    jobs = [(a.season, w, a.n, games, a.seed) for w in a.weeks]
    with Pool(min(a.procs, len(jobs))) as p:
        print(sum(x or 0 for x in p.map(run_week, jobs)), "games")


if __name__ == "__main__":
    main()
