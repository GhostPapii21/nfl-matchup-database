"""Walk-forward check of the play-by-play sim against what happened.

For each week the blueprint is rebuilt one minute before the week's first
kickoff, every game is simulated, and the result is compared with the box
score. Benchmarks, so the sim is judged against something real:
- team points: the market's implied team total (total/2 -/+ spread/2).
- player yards: the player's own trailing season mean from the same blueprint.
Also reported: P25-P75 band coverage (should be ~50% if the spread is honest).

Players are graded only if they recorded a stat in the game (no inactive
penalty), with the schedule's listed QB. Weather uses the game-time string.

    python -m sim.backtest --weeks 6-13 --n 300 --out runs/blueprint_sim_backtest.json
"""
from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict

import numpy as np
import pandas as pd

from analytics import pit_data as D
from analytics.learning_blueprint import Blueprint, player_games
from reasoning.edge_backtest import game_ctx
from reasoning.matchup_reasoner import reason_game
from sim.pbp_sim import Pools
from sim.sunday_slate_engine import _simulate

STAT_OF = {"QB": "pass_yds", "RB": "rush_yds", "WR": "rec_yds", "TE": "rec_yds"}


def run(weeks, n=300, seed=3):
    plays = D.plays_2026()
    g = D.games()
    g = g[(g.season == 2026) & (g.game_type == "REG")]
    team_rows, player_rows = [], []
    weather = None
    for w in weeks:
        wk = g[g.week == w]
        as_of = wk.kickoff_ts.min() - pd.Timedelta(minutes=1)
        bp = Blueprint.build(as_of, with_weather=weather is None)
        weather = weather or bp.layers["weather"]
        bp.layers["weather"] = weather
        pools = Pools(bp.as_of)
        pw = plays[plays.week == w]
        pg = player_games(pw)
        for i, row in enumerate(wk.to_dict("records")):
            pgm = pw[pw.game_id == row["game_id"]]
            if pgm.empty:
                continue
            ctx = game_ctx(row, bp, pgm)
            ctx["absent"] = set()
            edges = reason_game(bp, ctx, rel={})
            gs, box, team = _simulate(bp, ctx, edges, pools, n, seed + i)
            score = {row["home_team"]: row["home_score"], row["away_team"]: row["away_score"]}
            for t in (ctx["home"], ctx["away"]):
                raw = t if t in score else {v: k for k, v in D.TEAM_ALIAS.items()}.get(t, t)
                act = score.get(t, score.get(raw))
                sp = ctx["spread_for"].get(t)
                imp = row["total_line"] / 2 - sp / 2 if sp is not None and pd.notna(row["total_line"]) else None
                team_rows.append({"week": w, "game_id": row["game_id"], "team": t, "actual": act,
                                  "sim_mean": float(np.mean(team[t]["points"])), "market": imp})
            gpg = pg[pg.game_id == row["game_id"]]
            for pid, b in box.items():
                if pid == "OTHER":
                    continue
                meta = bp.layers["players"].get(pid) or {}
                pos = meta.get("pos")
                stat = STAT_OF.get(pos)
                if stat is None:
                    continue
                r = gpg[gpg.gsis == pid]
                if not len(r):
                    continue
                arr = np.asarray(b[stat])
                act = float(r[stat].iloc[0])
                p25, p50, p75 = np.percentile(arr, [25, 50, 75])
                player_rows.append({"week": w, "game_id": row["game_id"], "gsis": pid, "pos": pos, "stat": stat,
                                    "actual": act, "sim_mean": float(arr.mean()), "sim_p50": float(p50),
                                    "p25": float(p25), "p75": float(p75),
                                    "trailing_mean": (meta.get("mean") or {}).get(stat)})
        print(f"week {w} done: {len(team_rows)} team rows, {len(player_rows)} player rows", flush=True)
    return summarize(pd.DataFrame(team_rows), pd.DataFrame(player_rows))


def summarize(t: pd.DataFrame, p: pd.DataFrame) -> dict:
    t = t.dropna(subset=["actual"])
    out = {"teams": {"n": int(len(t)), "sim_bias": round(float((t.sim_mean - t.actual).mean()), 2),
                     "sim_mae": round(float((t.sim_mean - t.actual).abs().mean()), 2)}}
    m = t.dropna(subset=["market"])
    out["teams"].update({"market_n": int(len(m)), "market_mae": round(float((m.market - m.actual).abs().mean()), 2),
                         "sim_mae_same_rows": round(float((m.sim_mean - m.actual).abs().mean()), 2),
                         "market_bias": round(float((m.market - m.actual).mean()), 2),
                         "corr_sim_market": round(float(np.corrcoef(m.sim_mean, m.market)[0, 1]), 3)
                         if len(m) > 2 else None})
    out["players"] = {}
    for (pos, stat), g in p.groupby(["pos", "stat"]):
        g = g.dropna(subset=["trailing_mean"])
        if not len(g):
            continue
        out["players"][f"{pos}_{stat}"] = {
            "n": int(len(g)), "sim_median_mae": round(float((g.sim_p50 - g.actual).abs().mean()), 2),
            "trailing_mean_mae": round(float((g.trailing_mean - g.actual).abs().mean()), 2),
            "sim_bias": round(float((g.sim_mean - g.actual).mean()), 2),
            "band_coverage_p25_p75": round(float(((g.actual >= g.p25) & (g.actual <= g.p75)).mean()), 3)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", default="6-13")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.weeks.split("-"))
    res = run(range(lo, hi + 1), n=a.n)
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
