"""Season data for the 12-zone matchup engine. Every table is keyed by week so callers can cut strictly before a week.

Sources (all already stored in the repo, nothing is fetched here):
  play-by-play      postgame_review.pbp_log.load_season (2026 = per-game nflverse files, wk1-14 final)
  FTN charting      blitzers, pass rushers, box count, play action, screen (2023-2026, per play)
  NGS weekly        time to throw (passing), separation / cushion / YAC over expected (receiving), RYOE (rushing)
  snap counts       offense snap share (pfr ids, joined to gsis through the weekly roster)
  weekly roster     position (WR/TE/RB/FB) and the pfr<->gsis id map
  Sharp tables      2026 season snapshots only (coverage shells, offensive personnel). These are NOT week-stamped, so
                    they are used in the live pre-game report only and never inside a walk-forward backtest.

What the data does NOT have (stated, never filled):
  * routes run by untargeted players, route participation, YPRR      -> no free 2026 source
  * pre-snap alignment (wide / slot / inline / backfield) per player  -> no free 2026 source
  * per-play coverage shell, man/zone, time to throw (2026)          -> nflverse participation 2026 is not published
The "route profile" of a player is therefore his TARGET-location profile (where his targets landed), and "alignment"
is his roster position plus NGS cushion/intended air yards.
"""
from __future__ import annotations

import glob
import json
import os
from functools import lru_cache

import numpy as np
import pandas as pd

from postgame_review import pbp_log

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
NV = os.path.join(REPO, "data/historical/nflverse")
SKILL = ("WR", "TE", "RB")

PBP_COLS = ["game_id", "play_id", "season", "week", "season_type", "posteam", "defteam", "home_team", "away_team",
            "play_type", "pass_attempt", "rush_attempt", "sack", "qb_dropback", "qb_scramble", "qb_kneel", "qb_spike",
            "two_point_attempt", "complete_pass", "interception", "fumble_lost", "passer_player_id",
            "passer_player_name", "receiver_player_id", "receiver_player_name", "rusher_player_id",
            "rusher_player_name", "pass_location", "air_yards", "yards_after_catch", "receiving_yards",
            "rushing_yards", "yardline_100", "pass_touchdown", "rush_touchdown", "td_player_id", "epa", "cp",
            "roof", "wind", "temp", "weather", "game_date"]


def _newest(pattern):
    files = sorted(glob.glob(os.path.join(NV, pattern)))
    return files[-1] if files else None


@lru_cache(maxsize=4)
def pbp(season: int) -> pd.DataFrame:
    d = pbp_log.load_season(season, columns=PBP_COLS)
    d = d[d.season_type.eq("REG")].copy()
    for c in ("pass_attempt", "rush_attempt", "sack", "qb_scramble", "qb_kneel", "qb_spike", "two_point_attempt",
              "complete_pass", "interception", "fumble_lost", "pass_touchdown", "rush_touchdown"):
        d[c] = d[c].fillna(0).astype(int)
    d["week"] = d.week.astype(int)
    return d.reset_index(drop=True)


@lru_cache(maxsize=4)
def ftn(season: int) -> pd.DataFrame:
    f = pbp_log.side_file("ftn_charting", season)
    x = pd.read_parquet(f, columns=["nflverse_game_id", "nflverse_play_id", "week", "n_defense_box", "n_blitzers",
                                    "n_pass_rushers", "is_play_action", "is_screen_pass", "n_offense_backfield"])
    return x.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})


def _ngs(kind: str) -> pd.DataFrame:
    f = _newest(f"charting/ngs_{kind}_pulled_*.parquet") or os.path.join(NV, f"charting/ngs_{kind}.parquet")
    x = pd.read_parquet(f)
    return x[(x.season_type == "REG") & (x.week > 0)]   # week 0 = season-to-date row, not as-of safe


@lru_cache(maxsize=1)
def ngs_passing():
    return _ngs("passing")


@lru_cache(maxsize=1)
def ngs_receiving():
    return _ngs("receiving")


@lru_cache(maxsize=1)
def ngs_rushing():
    return _ngs("rushing")


@lru_cache(maxsize=4)
def roster(season: int) -> pd.DataFrame:
    f = pbp_log.side_file("roster_weekly", season) or os.path.join(NV, f"ros_{season}.parquet")
    r = pd.read_parquet(f, columns=["season", "week", "team", "position", "gsis_id", "pfr_id", "full_name"])
    r = r[r.gsis_id.notna()]
    r["position"] = r.position.replace({"FB": "RB", "HB": "RB"})
    return r


@lru_cache(maxsize=4)
def positions(season: int) -> dict:
    r = roster(season)
    return r.sort_values("week").groupby("gsis_id").position.last().to_dict()


@lru_cache(maxsize=4)
def snaps(season: int) -> pd.DataFrame:
    f = pbp_log.side_file("snaps", season)
    s = pd.read_parquet(f, columns=["season", "game_type", "week", "pfr_player_id", "team", "offense_snaps",
                                    "offense_pct"])
    s = s[s.game_type.eq("REG")]
    idmap = roster(season).dropna(subset=["pfr_id"]).drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    s["gsis_id"] = s.pfr_player_id.map(idmap)
    return s.dropna(subset=["gsis_id"])


def sharp_coverage(season: int = 2026) -> pd.DataFrame | None:
    f = os.path.join(REPO, "data/coverage/sharp_coverage_2026.csv")
    if season != 2026 or not os.path.exists(f):
        return None
    return pd.read_csv(f).set_index("team")


def sharp_personnel(season: int = 2026) -> dict:
    f = os.path.join(REPO, "data/coverage/sharp_public_team_scouting_2026.json")
    if season != 2026 or not os.path.exists(f):
        return {}
    d = json.load(open(f))
    out = {}
    for team, v in d.get("teams", {}).items():
        pk = (v.get("personnel") or {}).get("packages") or {}
        if "11" in pk:
            out[team] = float(pk["11"])
    return out


def games(season: int) -> pd.DataFrame:
    g = pd.read_csv(os.path.join(NV, "games.csv"))
    g = g[(g.season == season) & (g.game_type == "REG")]
    return g[["game_id", "week", "gameday", "gametime", "home_team", "away_team", "roof", "spread_line", "total_line"]]


def team_games(season: int) -> pd.DataFrame:
    """One row per team per game played (from pbp), with week. Used for last-N-game windows."""
    p = pbp(season)
    g = p.groupby(["game_id", "week", "posteam"]).size().reset_index()[["game_id", "week", "posteam"]]
    return g.rename(columns={"posteam": "team"}).sort_values(["team", "week"]).reset_index(drop=True)


def last_n_weeks(season: int, team: str, before_week: int, n: int) -> list[int]:
    tg = team_games(season)
    w = tg[(tg.team == team) & (tg.week < before_week)].week.sort_values()
    return list(w.iloc[-n:])


def schedule_week(season: int, week: int) -> pd.DataFrame:
    g = games(season)
    return g[g.week == week].reset_index(drop=True)


def finite(x, default=np.nan):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return default
    return x if np.isfinite(x) else default


def last_complete_week(season: int) -> int | None:
    """Newest week whose every scheduled game is in the play-by-play."""
    sched = games(season).groupby("week").size()
    played = team_games(season).groupby("week").game_id.nunique()
    done = [int(w) for w, n in played.items() if n >= sched.get(w, 99)]
    return max(done) if done else None
