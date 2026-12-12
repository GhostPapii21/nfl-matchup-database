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
import os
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


MARKET_OF = {"pass_yds": "player_passing_yards", "rush_yds": "player_rushing_yards", "rec_yds": "player_receiving_yards"}


def fanduel_lines(season=2026) -> pd.DataFrame:
    """Last pre-kickoff FanDuel main line (over side) per game / player / market, with gsis ids."""
    q = pd.read_csv(os.path.join(D.REPO, "data", "odds_history", "clean", "quotes_props.csv.gz"))
    q = q[(q.season == season) & (q.book == "fanduel") & (~q.alt.astype(bool)) & (q.selection == "over")
          & q.pregame.astype(bool) & q.market.isin(MARKET_OF.values())]
    q = q[pd.to_datetime(q.snapshot_utc, utc=True) < pd.to_datetime(q.kickoff_utc, utc=True)]
    q = q.sort_values("snapshot_utc").groupby(["game_id", "player", "market"]).tail(1)
    r = pd.read_parquet(D.latest(f"data/historical/nflverse/roster_weekly_{season}_pulled_*.parquet"),
                        columns=["gsis_id", "full_name", "team", "week"])
    r["team"] = r["team"].replace(D.TEAM_ALIAS)
    r["key"] = r.full_name.str.lower().str.replace(r"[^a-z]", "", regex=True)
    q["key"] = q.player.str.lower().str.replace(r"[^a-z]", "", regex=True)
    q["teams"] = q.game_id.str.split("_").str[2:]
    m = q.merge(r[["key", "gsis_id", "team", "week"]], on=["key", "week"], how="left")
    m = m[[t in ts for t, ts in zip(m.team.fillna(""), m.teams)]]
    return m[["game_id", "gsis_id", "market", "line"]].drop_duplicates(["game_id", "gsis_id", "market"])


def run(weeks, n=300, seed=3, features=(), efficiency=None, active_set=False):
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
            ctx["absent"] = D.gameday_inactives(2026, w) if active_set else set()
            edges = reason_game(bp, ctx, rel={})
            gs, box, team = _simulate(bp, ctx, edges, pools, n, seed + i, features=features, efficiency=efficiency)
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
                                    "trailing_mean": (meta.get("mean") or {}).get(stat),
                                    "draws": arr})
        print(f"week {w} done: {len(team_rows)} team rows, {len(player_rows)} player rows", flush=True)
    pr = pd.DataFrame(player_rows)
    fd = fanduel_lines()
    fd["stat"] = fd.market.map({v: k for k, v in MARKET_OF.items()})
    pr = pr.merge(fd[["game_id", "gsis_id", "stat", "line"]], left_on=["game_id", "gsis", "stat"],
                  right_on=["game_id", "gsis_id", "stat"], how="left").drop(columns=["gsis_id"])
    pr["p_over"] = [float((d > l).mean()) if pd.notna(l) else None for d, l in zip(pr.draws, pr.line)]
    pr = pr.drop(columns=["draws"])
    return summarize(pd.DataFrame(team_rows), pr), pr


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
    b = p.dropna(subset=["line"])
    b = b[b.actual != b.line]
    out["vs_fanduel"] = {}
    for (pos, stat), g in b.groupby(["pos", "stat"]):
        if len(g) < 10:
            continue
        over = g.actual > g.line
        pick_over = g.sim_p50 > g.line
        conf = (g.p_over - 0.5).abs() >= 0.1
        out["vs_fanduel"][f"{pos}_{stat}"] = {
            "n": int(len(g)), "line_mae": round(float((g.line - g.actual).abs().mean()), 2),
            "sim_median_mae": round(float((g.sim_p50 - g.actual).abs().mean()), 2),
            "trailing_mean_mae": round(float((g.trailing_mean - g.actual).abs().mean()), 2),
            "sim_side_hit_rate": round(float((pick_over == over).mean()), 3),
            "sim_side_hit_rate_confident": round(float((pick_over[conf] == over[conf]).mean()), 3) if conf.any() else None,
            "confident_n": int(conf.sum()), "over_rate": round(float(over.mean()), 3)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", default="6-13")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--out", required=True)
    ap.add_argument("--features", default="")
    ap.add_argument("--efficiency", type=float)
    ap.add_argument("--active-set", action="store_true", help="drop game-day inactives (known ~90 min pre-kickoff)")
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.weeks.split("-"))
    feats = tuple(f for f in a.features.split(",") if f)
    res, rows = run(range(lo, hi + 1), n=a.n, features=feats, efficiency=a.efficiency, active_set=a.active_set)
    res["config"] = {"features": list(feats), "efficiency": a.efficiency, "active_set": a.active_set, "n": a.n}
    json.dump(res, open(a.out, "w"), indent=1)
    rows.to_csv(a.out.replace(".json", "_rows.csv"), index=False)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
