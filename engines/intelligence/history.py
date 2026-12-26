"""Finished-game tables for the intelligence stages, from pinned play-by-play. Read-only.

Every reader asks for games strictly before a (season, week), so a forecast can never see its own week. The backtest
and the live pipeline use these same functions.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NFLVERSE = "data/historical/nflverse"
COLS = ["game_id", "season", "week", "season_type", "home_team", "away_team", "posteam", "defteam", "home_coach", "away_coach",
        "spread_line", "total_line", "result", "roof", "wind", "temp", "weather", "drive", "down", "ydstogo", "yardline_100", "qtr",
        "score_differential", "game_seconds_remaining", "half_seconds_remaining", "pass_attempt", "rush_attempt", "sack", "qb_dropback",
        "qb_scramble", "qb_kneel", "qb_hit", "two_point_attempt", "complete_pass", "interception", "fumble_lost", "yards_gained", "receiving_yards",
        "rushing_yards", "passing_yards", "air_yards", "pass_location", "run_location", "run_gap", "pass_oe", "xpass", "epa", "success",
        "first_down", "third_down_converted", "fourth_down_converted", "touchdown", "pass_touchdown", "rush_touchdown",
        "return_touchdown", "fixed_drive_result", "drive_play_count", "drive_time_of_possession", "receiver_player_id",
        "receiver_player_name", "rusher_player_id", "rusher_player_name", "passer_player_id", "passer_player_name", "no_huddle", "shotgun"]
STATES = ("lead_14_plus", "lead_8_13", "lead_1_7", "tied", "trail_1_7", "trail_8_13", "trail_14_plus")


def state(margin):
    """Score state from the team's own side. One and only one state per margin."""
    m = np.asarray(margin, float)
    return np.select([m >= 14, m >= 8, m >= 1, m == 0, m > -8, m > -14], STATES[:6], STATES[6])


def pbp_files(root=ROOT):
    """Pinned files only (engines/current_inputs.json), plus the finished 2023 season."""
    pins = json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]
    return {2023: f"{NFLVERSE}/pbp_2023.parquet", 2024: pins["pbp_2024"]["path"], 2025: pins["pbp_2025_full"]["path"], 2026: pins["pbp_2026"]["path"]}


def positions(root=ROOT):
    out = {}
    base = Path(root) / NFLVERSE
    pins = json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]
    for f, i, p in (("stats_player_week_2024.parquet", "player_id", "position"), ("stats_player_week_2025.parquet", "player_id", "position"),
                    ("ros_2025.parquet", "gsis_id", "position"), (Path(pins["roster_2026"]["path"]).name, "gsis_id", "position")):
        if (base / f).is_file():
            d = pd.read_parquet(base / f, columns=[i, p]).dropna()
            out.update(zip(d[i], d[p]))
    fix = {"FB": "RB", "HB": "RB"}
    return {k: fix.get(v, v) for k, v in out.items()}


class History:
    def __init__(self, plays, pos):
        self.pos, self.plays = pos, plays
        self.teams, self.players = team_games(plays), player_games(plays, pos)
        self.key = self.teams.season * 100 + self.teams.week

    def before(self, season, week):
        """(team games, player games) finished before this week."""
        k = season * 100 + week
        t, p = self.teams, self.players
        return t[t.season * 100 + t.week < k], p[p.season * 100 + p.week < k]

    def plays_before(self, season, week):
        d = self.plays
        return d[d.season * 100 + d.week < season * 100 + week]


@lru_cache(maxsize=1)
def load(root=ROOT):
    frames = [pd.read_parquet(Path(root) / f, columns=COLS) for f in pbp_files(root).values()]
    d = pd.concat(frames, ignore_index=True)
    d = d[d.posteam.notna() & ((d.pass_attempt == 1) | (d.rush_attempt == 1)) & (d.two_point_attempt != 1)].reset_index(drop=True)
    return History(d, positions(root))


def rain(text):
    return bool(re.search(r"rain|shower|drizzle|storm", str(text or ""), re.I))


def wind_mph(text):
    """Wind from the weather text ("Wind: NE 8 mph"). The wind column is empty for most outdoor 2026 games; empty is not calm."""
    m = re.search(r"Wind:[^,]*?(\d+)(?:\s*-\s*\d+)?\s*mph", str(text or ""), re.I)
    return float(m[1]) if m else np.nan


def team_games(d):
    d = d.assign(att=(d.pass_attempt == 1) & (d.sack != 1), tgt=(d.pass_attempt == 1) & (d.sack != 1) & d.receiver_player_id.notna(),
                 car=(d.rush_attempt == 1), sk=d.sack == 1, home=d.posteam == d.home_team)
    g = d.groupby(["game_id", "posteam"], sort=False)
    t = g.agg(season=("season", "first"), week=("week", "first"), opp=("defteam", "first"), home=("home", "first"), spread_line=("spread_line", "first"),
              total=("total_line", "first"), result=("result", "first"), roof=("roof", "first"), wind=("wind", "first"), weather=("weather", "first"),
              hc=("home_coach", "first"), ac=("away_coach", "first"), att=("att", "sum"), tgt=("tgt", "sum"), car=("car", "sum"), sacks=("sk", "sum"),
              drives=("drive", "nunique"), pass_yds=("passing_yards", "sum"), rush_yds=("rushing_yards", "sum"), proe=("pass_oe", "mean")).reset_index()
    t = t.rename(columns={"posteam": "team"})
    sign = np.where(t.home, 1, -1)
    t["spread"], t["margin"] = sign * t.spread_line, sign * t.result              # the team's own side; + = favoured / won by
    t["coach"] = np.where(t.home, t.hc, t.ac)
    t["plays"] = t.att + t.car + t.sacks
    t["indoor"] = t.roof.isin(["dome", "closed"])
    t["wet"] = t.weather.map(rain) & ~t.indoor
    t["wind"] = np.where(t.indoor, 0, t.wind.fillna(t.weather.map(wind_mph)).fillna(0))
    return t.drop(columns=["spread_line", "result", "hc", "ac", "weather"]).sort_values(["season", "week", "game_id", "team"]).reset_index(drop=True)


def player_games(d, pos):
    a = (d.pass_attempt == 1) & (d.sack != 1)
    keep = ["game_id", "season", "week", "posteam", "defteam"]
    r = d[a & d.receiver_player_id.notna()].groupby(["game_id", "posteam", "receiver_player_id"], sort=False).agg(
        name=("receiver_player_name", "first"), targets=("pass_attempt", "sum"), receptions=("complete_pass", "sum"), rec_yds=("receiving_yards", "sum"))
    c = d[(d.rush_attempt == 1) & d.rusher_player_id.notna()].groupby(["game_id", "posteam", "rusher_player_id"], sort=False).agg(
        name_c=("rusher_player_name", "first"), carries=("rush_attempt", "sum"), rush_yds=("rushing_yards", "sum"))
    q = d[a & d.passer_player_id.notna()].groupby(["game_id", "posteam", "passer_player_id"], sort=False).agg(
        name_q=("passer_player_name", "first"), pass_att=("pass_attempt", "sum"), pass_yds=("passing_yards", "sum"))
    for x in (r, c, q):
        x.index.names = ["game_id", "team", "player_id"]
    p = r.join(c, how="outer").join(q, how="outer").reset_index()
    p["name"] = p.name.fillna(p.name_c).fillna(p.name_q)
    num = ["targets", "receptions", "rec_yds", "carries", "rush_yds", "pass_att", "pass_yds"]
    p[num] = p[num].fillna(0.0)
    ids = d.drop_duplicates(["game_id", "posteam"])[keep].rename(columns={"posteam": "team", "defteam": "opp"})
    p = p.drop(columns=["name_c", "name_q"]).merge(ids, on=["game_id", "team"])
    p["pos"] = p.player_id.map(pos).fillna(pd.Series(np.where(p.pass_att > 5, "QB", np.where(p.carries > p.targets, "RB", "WR")), index=p.index))
    p["rush_rec_yds"] = p.rush_yds + p.rec_yds
    return p.sort_values(["season", "week", "game_id"]).reset_index(drop=True)
