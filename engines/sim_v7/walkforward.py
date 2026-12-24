"""Walk-forward benchmark on the live code path: run_cells, every scenario, mixed exactly as the CLI mixes them.

  python engines/sim_v7/walkforward.py --root <checkout> --season 2026 --weeks 1-15 --out DIR [--boards DIR]
  python engines/sim_v7/walkforward_score.py ...          (scores the saved forecasts)

--root may be any checkout, so the same file runs "before" and "after". Each game sees only play-by-play from games
finished before kickoff. --boards holds <game_id>.json boards committed before kickoff; without one the game runs
with the quarterback pressure layer but no opponent-defense, opportunity or coverage inputs.

Retrospective, not a live record: it uses the closing spread and total, the official game-day inactives, and the
team's most recent active quarterback.
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from multiprocessing import Pool

import numpy as np

LEVELS = (np.arange(200) + 0.5) / 200
PBP_2026 = "data/historical/nflverse/pbp_2026_w1_15_pulled_20261222T1406ET.parquet"
ROSTER_2026 = "data/historical/nflverse/roster_weekly_2026_pulled_20261223T1756Z.parquet"
SEED = 20261223


def told_script(draws, margin, actual_margin: float, need: int = 150) -> float | None:
    """Median of the draws whose margin landed closest to the real one."""
    gap = np.abs(np.asarray(margin) - actual_margin)
    keep = gap <= max(3.0, np.partition(gap, min(need, len(gap) - 1))[min(need, len(gap) - 1)])
    return float(np.median(np.asarray(draws)[keep]))


def mixture(cli, result, home, away, ctxs) -> dict:
    """The CLI's unconditional mixture for every player market plus points, margin, total, rush+rec yards and anytime touchdown."""
    def series(X):
        out = {("points", home): X[f"{home}|pts"], ("points", away): X[f"{away}|pts"],
               ("margin", home): X[f"{home}|pts"] - X[f"{away}|pts"],
               ("total", home): X[f"{home}|pts"] + X[f"{away}|pts"]}
        for ctx in ctxs.values():
            out.update(cli._player_series(X, ctx))
            for pid, role in zip(ctx.players.gsis, ctx.players.role):
                rush = X[f"{pid}|rushtd"]
                if role != "QB":   # same draw, so the pair stays joint
                    out[(pid, "rush_rec_yds")] = X[f"{pid}|rushyds"] + X[f"{pid}|recyds"]
                out[(pid, "any_td")] = ((rush + (0 if role == "QB" else X[f"{pid}|rectd"])) > 0).astype(float)
        return out
    rows = cli._unconditional_from_cells(result, series)
    return {(r["player_id"], r["market"]): np.asarray(r["draws"], dtype=np.float32) for r in rows}


def forecast(gid: str, cfg: dict) -> dict:
    from engines.sim_v7 import bias_repair as B, cli, data as D, defensive as DEF, engine as E
    from engines.sim_v7 import scramble as SC
    season, week = int(gid[:4]), int(gid[5:7])
    P, sched = D.load_pbp(), B._schedule()
    row = sched[sched.game_id == gid].iloc[0]
    home, away = (D.NV.get(t, t) for t in (row.home_team, row.away_team))
    catalog = list(zip(sched.game_id.astype(str), sched.gameday.astype(str), sched.gametime))
    ids, verified = B.completed_before(catalog, row.gameday, row.gametime)
    if not verified:
        return {"game_id": gid, "status": "SKIPPED_CUTOFF_NOT_VERIFIED"}
    cutoff = str(row.gameday)
    roster = B._inactives(season, week)
    history = B._team_history_ids(P, home, away, cutoff)
    out_by = {t: (history[t] - (roster.get(t) or {}).get("active", set())) | (roster.get(t) or {}).get("inactive", set())
              for t in (home, away)}
    real = getattr(D, "_real_team_context", D.team_context)
    D._real_team_context = real

    def context(team, when, exclude=None, **kw):   # exclusions are per team, so a traded player stays with his new team
        kw["before_game_ids"] = frozenset(ids)
        return real(team, when, exclude=set(exclude or ()) | out_by[team], **kw)
    D.team_context = context
    spread, total = float(row.spread_line), float(row.total_line)
    game = {"game_id": gid, "home": home, "away": away, "cutoff": cutoff, "exclude": (), "season": season, "week": week,
            "fav": home if spread >= 0 else away,
            "implied": {home: (total + spread) / 2, away: (total - spread) / 2}}
    board_file = os.path.join(cfg["boards"] or "", f"{gid}.json")
    has_board = bool(cfg["boards"]) and os.path.exists(board_file)
    if has_board:
        with open(board_file) as f:
            board = json.load(f)
        profiles = DEF.profiles(board, cutoff=cutoff)
        game["defensive_profiles"] = {D.NV.get(t, t): p for t, p in profiles.items()}
        if cfg["neutral_coverage"]:
            for p in game["defensive_profiles"].values():
                for r in ((p.get("coverage_allocation") or {}).get("receivers") or {}).values():
                    r["target_share_multiplier"] = 1.0
    else:
        game["defensive_profiles"] = {}
        for t in (home, away):
            qb = str(context(t, cutoff).players.gsis.iloc[0])
            game["defensive_profiles"][t] = {"qb_id": qb, "scramble": SC.qb_scramble_profile(qb, cutoff)}
    calib = None
    if "bias" in cfg["methods"]:
        with open(cli.CALIB_FILE) as f:
            calib = json.load(f)
    run = E.run_cells(game, methods=tuple(cfg["methods"]), n=cfg["n"], batch=cfg["batch"], seed=SEED, calib=calib,
                      log=lambda *_: None)
    actual, final, snaps = D.actual_player_stats(gid), D.actual_game(gid), cfg["snaps"]
    real_margin = float(final["home_pts"] - final["away_pts"])
    rows, seen = [], set()
    for method in cfg["methods"]:
        mix = mixture(cli, run["results"][method], home, away, run["ctxs"])
        margin = mix.pop(("margin", home))
        rows.append(dict(method=method, market="margin", pid=home, role="TEAM", actual=real_margin, played=True,
                         q=np.quantile(margin, LEVELS)))
        rows.append(dict(method=method, market="total", pid=home, role="TEAM", actual=float(final["home_pts"] + final["away_pts"]),
                         played=True, q=np.quantile(mix.pop(("total", home)), LEVELS)))
        for t in (home, away):
            pts = float(final["home_pts"] if t == home else final["away_pts"])
            rows.append(dict(method=method, market="points", pid=t, role="TEAM", actual=pts, played=True,
                             q=np.quantile(mix.pop(("points", t)), LEVELS)))
        for t, ctx in run["ctxs"].items():
            for pid, name, role, pos in zip(ctx.players.gsis, ctx.players.name, ctx.players.role, ctx.players.pos):
                seen.add(pid)
                did = pid in actual.index
                got = {s: float(actual.loc[pid, s]) if did else 0.0 for s in D.STATS}
                stat_of = {E.MARKET[s]: s for s in (E.QB_STATS if role == "QB" else E.SK_STATS)}
                for market in [m for p, m in mix if p == pid]:
                    x = mix[(pid, market)]
                    if market == "any_td":
                        a = float(got["rushtd"] + (0 if role == "QB" else got["rectd"]) > 0)
                    elif market == "rush_rec_yds":
                        a = got["rushyds"] + got["recyds"]
                    elif market in stat_of:
                        a = got[stat_of[market]]
                    else:
                        continue
                    yards = market in ("pass_yds", "rec_yds", "rush_yds", "rush_rec_yds")
                    rows.append(dict(method=method, market=market, pid=pid, name=name, team=t, role=role, pos=pos, actual=a,
                                     played=did or (gid, pid) in snaps, q=np.quantile(x, LEVELS), mean=float(x.mean()),
                                     told=told_script(x, margin, real_margin) if yards else None))
    recent = getattr(D, "recent_games", None)
    last = {(pid, m): recent(pid, s, cutoff) for pid in seen
            for m, s in (("rec_yds", "recyds"), ("rush_yds", "rushyds"))} if recent else {}
    return {"game_id": gid, "week": week, "season": season, "status": "OK", "engine": E.ENGINE_VERSION, "board": has_board,
            "rows": rows, "last_ten": last,
            "cells": {m: {s: c["execution_status"] for s, c in run["results"][m]["cells"].items()} for m in cfg["methods"]}}


def setup(cfg: dict) -> None:
    os.chdir(cfg["root"])
    sys.path[:] = [cfg["root"]] + [p for p in sys.path if os.path.basename(p) != "sim_v7"]
    from engines.sim_v7 import bias_repair as B, data as D
    B.PBP_2026_REPLAY = D.PBP_FILES[2026] = PBP_2026
    B.ROSTERS[2026] = ROSTER_2026


def _job(args) -> str:
    gid, cfg = args
    path = os.path.join(cfg["out"], f"{gid}.pkl")
    if os.path.exists(path):
        return "HAVE"
    setup(cfg)
    t0 = time.time()
    try:
        rec = forecast(gid, cfg)
    except Exception as ex:   # a failed game is kept and counted, never dropped silently
        rec = {"game_id": gid, "status": f"FAILED {type(ex).__name__}: {ex}"}
    rec["seconds"] = round(time.time() - t0, 1)
    with open(path + ".tmp", "wb") as f:
        pickle.dump(rec, f)
    os.replace(path + ".tmp", path)
    return rec["status"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--weeks", default="1-15")
    ap.add_argument("--out", required=True)
    ap.add_argument("--boards", default="")
    ap.add_argument("--snaps", required=True, help="parquet of game_id, gsis with an offensive snap (who counts as having played)")
    ap.add_argument("--methods", default="mc,gr")
    ap.add_argument("--n", type=int, default=4000, help="accepted draws per scenario")
    ap.add_argument("--batch", type=int, default=8000)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--setting", action="append", default=[], metavar="NAME=VALUE",
                    help="engine switch for an ablation, set before the engine is imported, e.g. SIMV7_TARGET_GAUGE=0")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--neutral-coverage", action="store_true", help="ablation: ignore a checkout's coverage multiplier")
    a = ap.parse_args()
    for item in a.setting:
        name, _, value = item.partition("=")
        if not name.startswith("SIMV7_"):
            raise SystemExit("--setting only takes SIMV7_ switches")
        os.environ[name] = value
    import pandas as pd
    cfg = dict(vars(a), root=os.path.abspath(a.root), out=os.path.abspath(a.out), methods=a.methods.split(","),
               boards=a.boards and os.path.abspath(a.boards))
    cfg["snaps"] = frozenset(map(tuple, pd.read_parquet(a.snaps)[["game_id", "gsis"]].to_numpy()))
    os.makedirs(cfg["out"], exist_ok=True)
    setup(cfg)
    from engines.sim_v7 import data as D
    lo, hi = (int(x) for x in a.weeks.split("-"))
    P = D.load_pbp()
    D.load_players()
    games = sorted(P[(P.season == a.season) & P.week.between(lo, hi)].game_id.unique())
    games = games[: a.limit or None]
    with Pool(a.jobs, maxtasksperchild=12) as pool:
        done = list(pool.imap_unordered(_job, [(g, cfg) for g in games], chunksize=1))
    print(a.out, {s: done.count(s) for s in sorted(set(done))}, flush=True)


if __name__ == "__main__":
    main()
