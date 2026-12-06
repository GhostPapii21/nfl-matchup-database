"""Walk-forward run of OUR game engine (engines/sim_v7 `gr` possession engine) over 2021-2026.

For each regular-season game, both teams' drive pools are built from their last 8 games played BEFORE game day
(engines.sim_v7.data.team_context with cutoff = gameday), then engine.gr_batch simulates the game. The engine
never sees a betting line, so its projection is independent of the market.

Play-by-play for 2021 and 2023 is not in the repo; pass the folder holding nflverse's
play_by_play_2021.parquet and play_by_play_2023.parquet (public release files):
    python3 simulate.py /path/to/pbp_dir [n_sims]
Writes sims.csv.gz: per game, mean points and the simulated margin and total histograms.
"""
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

N = 20_000
MARGIN_LO, MARGIN_HI = -80, 80


def _init(pbp_dir):
    from engines.sim_v7 import data as D
    D.PBP_FILES = {2020: "data/historical/nflverse/pbp_2020.parquet",
                   2021: f"{pbp_dir}/play_by_play_2021.parquet",
                   2022: "data/historical/nflverse/pbp_2022.parquet",
                   2023: f"{pbp_dir}/play_by_play_2023.parquet", **D.PBP_FILES}
    D.load_pbp()


def _one(args):
    from engines.sim_v7 import data as D, engine as E
    gid, day, home, away, n = args
    try:
        ctx = {home: D.team_context(home, day), away: D.team_context(away, day)}
        rng = np.random.default_rng(abs(hash(gid)) % (2 ** 32))
        out = E.gr_batch(ctx, n, rng)
    except Exception as e:  # noqa: BLE001 - recorded per game
        return {"game_id": gid, "error": f"{type(e).__name__}: {e}"[:200]}
    h, a = out[f"{home}|pts"].round().astype(int), out[f"{away}|pts"].round().astype(int)
    m = np.clip(h - a, MARGIN_LO, MARGIN_HI)
    t = np.clip(h + a, 0, 120)
    mh = np.bincount(m - MARGIN_LO, minlength=MARGIN_HI - MARGIN_LO + 1)
    th = np.bincount(t, minlength=121)
    return {"game_id": gid, "home_pts": float(h.mean()), "away_pts": float(a.mean()),
            "margin_mean": float((h - a).mean()), "margin_sd": float((h - a).std()),
            "p_home_win": float(((h - a) > 0).mean() + 0.5 * ((h - a) == 0).mean()),
            "margin_hist": json.dumps(mh.tolist()), "total_hist": json.dumps(th.tolist()), "n": n}


def main(pbp_dir, n=N):
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
    g = g[(g.game_type == "REG") & (g.season >= 2021) & g.result.notna()].sort_values(["gameday", "game_id"])
    jobs = [(r.game_id, r.gameday, r.home_team, r.away_team, n) for r in g.itertuples()]
    t0 = time.time()
    with Pool(4, initializer=_init, initargs=(pbp_dir,)) as pool:
        rows = []
        for i, r in enumerate(pool.imap(_one, jobs, chunksize=8), 1):
            rows.append(r)
            if i % 100 == 0:
                print(f"{i}/{len(jobs)} games, {time.time() - t0:.0f}s", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "sims.csv.gz", index=False)
    print("done", len(out), "games;", int(out.get("error", pd.Series(dtype=str)).notna().sum()), "errors;",
          f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else N)
