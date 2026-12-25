"""Two claims from a public "first NFL model" guide (@carsonszeder on X, Dec 24, 2026), checked on our own data.

1. The bigger the gap between a model and the price, the more often the model is wrong.   Ours: priced player props, walk-forward chances.
2. Unders pay when the wind is 15 mph or more.   nflverse schedules, closing totals, first half of the years against the second.

    python -m research.gap_and_wind.test
Read only. Nothing here changes a forecast.
"""
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import brain as B, line_results as R

ROOT = Path(__file__).resolve().parents[2]


def props():
    d = pd.read_csv(max(glob.glob(str(ROOT / "research/learning_state/brain/scores/*.csv.gz")), key=lambda f: Path(f).stat().st_mtime), low_memory=False)
    res = pd.read_csv(ROOT / "research/learning_state/line_results/results.csv.gz", low_memory=False)
    return B.priced(d, res)


def gap(p):
    p = p.assign(points=100 * (p.said - p.needs))
    out = {}
    for season in ("both", *sorted(p.season.unique())):
        z = p if season == "both" else p[p.season == season]
        rows = []
        for lo, hi in ((0, 2), (2, 4), (4, 6), (6, 100)):
            g = z[(z.points >= lo) & (z.points < hi)]
            if len(g) < 30:
                rows.append({"gap_points": f"{lo}-{hi}", "picks": len(g)}); continue
            rows.append({"gap_points": f"{lo}-{hi}" if hi < 100 else f"{lo}+", "picks": len(g), "said": round(g.said.mean(), 3), "price_needs": round(g.needs.mean(), 3),
                         "hit": round(g.won.mean(), 3), "hit_minus_said": B.interval(g.won * 1.0 - g.said, g.game_id), "return": B.interval(g.ret, g.game_id)})
        out[str(season)] = rows
    return out


def wind():
    g = pd.read_csv(max(glob.glob(str(ROOT / "data/historical/nflverse/games_2026_pulled_*.csv"))), low_memory=False)
    old = pd.read_csv(ROOT / "data/historical/nflverse/games.csv", low_memory=False)
    g = pd.concat([old[~old.game_id.isin(g.game_id)], g], ignore_index=True)
    g = g[g.home_score.notna() & g.total_line.notna() & g.roof.isin(["outdoors", "open"]) & g.wind.notna()]
    g = g.assign(diff=g.home_score + g.away_score - g.total_line)
    g = g[g["diff"] != 0].assign(under=lambda x: (x["diff"] < 0) * 1.0)
    out = {"games_from": int(g.season.min()), "outdoor_games": len(g)}
    for name, z in (("1999-2012", g[g.season <= 2012]), ("2013-2026", g[g.season >= 2013]), ("2020-2026", g[g.season >= 2020])):
        for lab, k in (("under 10 mph", z.wind < 10), ("10-14", z.wind.between(10, 14)), ("15+", z.wind >= 15)):
            w = z[k]
            out[f"{name}, {lab}"] = {"games": len(w), "under_rate": B.interval(w.under, w.game_id), "points_minus_total": round(w["diff"].mean(), 2)}
    return out


if __name__ == "__main__":
    r = {"gap": gap(props()), "wind": wind()}
    Path(__file__).with_name("results.json").write_text(json.dumps(r, indent=1, default=float) + "\n")
    print(json.dumps(r, default=float))
