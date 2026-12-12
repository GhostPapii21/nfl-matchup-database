"""Point-in-time data access for the learning blueprint.

Every row returned here carries ``avail_ts``: the earliest UTC time the row
could have been known. A consumer building anything for a game must keep only
rows with ``avail_ts < kickoff_ts`` of that game (see ``asof_filter``).

Availability rules (conservative on purpose):
- play-by-play / FTN charting rows: game kickoff + 4.5 h (game over, incl. OT).
- NGS weekly rows: kickoff of the LAST game of that week + 1 day.
- 2023-25 participation (per-play coverage, pressure, time to throw): treated
  as known once that season ended (Feb 15 of the next year). Prior only.
- Sharp 2026 team coverage rates: the pulled_utc stamp in the file. That file
  is a season-to-date snapshot, so for games before the pull it is LEAKY; the
  blueprint only uses it when as_of > pulled_utc and labels it a snapshot.

Raw files are read, never written.
"""
from __future__ import annotations

import glob
import os
import re
from datetime import timedelta
from functools import lru_cache

import pandas as pd

from engines.asof import kickoff_utc

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NFLV = os.path.join(REPO, "data", "historical", "nflverse")
PBP_LOG = os.path.join(REPO, "data", "historical", "pbp_log")
GAME_LENGTH = timedelta(hours=4, minutes=30)

PBP_COLS = [
    "game_id", "play_id", "season", "week", "season_type", "posteam", "defteam", "home_team", "away_team",
    "down", "ydstogo", "yardline_100", "qtr", "game_seconds_remaining", "score_differential", "wp",
    "play_type", "pass", "rush", "qb_dropback", "sack", "qb_hit", "qb_scramble", "complete_pass",
    "incomplete_pass", "interception", "fumble_lost", "epa", "cpoe", "air_yards", "yards_after_catch",
    "pass_location", "run_location", "receiver_player_id", "receiver_player_name", "rusher_player_id",
    "rusher_player_name", "passer_player_id", "passer_player_name", "yards_gained", "drive", "series",
    "series_result", "first_down", "fixed_drive", "fixed_drive_result", "touchdown", "pass_touchdown",
    "rush_touchdown", "receiving_yards", "rushing_yards", "passing_yards", "qb_kneel", "qb_spike",
    "two_point_attempt", "drive_start_transition", "penalty", "penalty_team", "penalty_yards",
    "first_down_penalty", "weather", "roof", "surface", "temp", "wind", "spread_line", "total_line",
]
FTN_COLS = ["nflverse_game_id", "nflverse_play_id", "n_blitzers", "n_pass_rushers", "is_qb_out_of_pocket",
            "is_interception_worthy", "is_throw_away", "is_screen_pass", "is_play_action", "qb_location",
            "is_catchable_ball", "is_drop"]
TEAM_ALIAS = {"WSH": "WAS", "LAR": "LA", "OAK": "LV", "SD": "LAC", "STL": "LA"}


def latest(pattern: str) -> str:
    files = sorted(glob.glob(os.path.join(REPO, pattern)))
    if not files:
        raise FileNotFoundError(pattern)
    return files[-1]


def asof_filter(df: pd.DataFrame, as_of) -> pd.DataFrame:
    """Rows strictly known before ``as_of`` (UTC timestamp)."""
    as_of = pd.Timestamp(as_of)
    as_of = as_of.tz_localize("UTC") if as_of.tzinfo is None else as_of.tz_convert("UTC")
    return df[df["avail_ts"] < as_of]


def _kick(row) -> pd.Timestamp | None:
    k = kickoff_utc(row.get("gameday"), row.get("gametime"))
    return pd.Timestamp(k) if k is not None else pd.NaT


@lru_cache(maxsize=1)
def games() -> pd.DataFrame:
    """2026 schedule from the newest pull plus older seasons from games.csv, with kickoff_ts (UTC)."""
    g26 = pd.read_csv(latest("data/historical/nflverse/games_2026_pulled_*.csv"))
    hist = pd.read_csv(os.path.join(NFLV, "games.csv"))
    hist = hist[hist.season < 2026]
    g = pd.concat([hist, g26], ignore_index=True)
    g["kickoff_ts"] = pd.to_datetime([_kick(r) for r in g.to_dict("records")], utc=True)
    return g


def kickoff_of(game_id: str) -> pd.Timestamp:
    g = games()
    row = g[g.game_id == game_id]
    if row.empty or pd.isna(row.kickoff_ts.iloc[0]):
        raise KeyError(f"no kickoff time for {game_id}")
    return row.kickoff_ts.iloc[0]


_WIND = re.compile(r"Wind:\s*[A-Z]*\s*(\d+)\s*mph", re.I)
_TEMP = re.compile(r"Temp:\s*(-?\d+)", re.I)


def parse_weather(text) -> tuple[float | None, float | None, bool]:
    """(wind_mph, temp_f, precip) from the nflverse weather string."""
    if not isinstance(text, str):
        return None, None, False
    w = _WIND.search(text)
    t = _TEMP.search(text)
    precip = bool(re.search(r"rain|snow|shower|drizzle|sleet|flurr", text, re.I))
    return (float(w.group(1)) if w else None, float(t.group(1)) if t else None, precip)


def _attach_weather(p: pd.DataFrame) -> pd.DataFrame:
    parsed = p.groupby("game_id")["weather"].first().map(parse_weather)
    w = pd.DataFrame(parsed.tolist(), index=parsed.index, columns=["wx_wind", "wx_temp", "wx_precip"])
    p = p.merge(w, left_on="game_id", right_index=True, how="left")
    indoor = p["roof"].isin(["dome", "closed"])
    # nflverse numeric wind/temp when present beats the string; indoors = calm.
    p["wx_wind"] = pd.to_numeric(p["wind"], errors="coerce").fillna(p["wx_wind"])
    p["wx_temp"] = pd.to_numeric(p["temp"], errors="coerce").fillna(p["wx_temp"])
    p.loc[indoor, ["wx_wind"]] = 0.0
    p.loc[indoor, ["wx_precip"]] = False
    p["indoor"] = indoor
    return p


def _norm_teams(p: pd.DataFrame) -> pd.DataFrame:
    for c in ("posteam", "defteam", "home_team", "away_team"):
        if c in p:
            p[c] = p[c].replace(TEAM_ALIAS)
    return p


def _with_avail(p: pd.DataFrame) -> pd.DataFrame:
    k = games()[["game_id", "kickoff_ts"]]
    p = p.merge(k, on="game_id", how="left")
    if p["kickoff_ts"].isna().any():
        missing = p.loc[p.kickoff_ts.isna(), "game_id"].unique()[:5]
        raise ValueError(f"plays without a kickoff time cannot be dated: {list(missing)}")
    p["avail_ts"] = p["kickoff_ts"] + GAME_LENGTH
    return p


def plays_2026() -> pd.DataFrame:
    return plays_season(2026)


@lru_cache(maxsize=4)
def plays_season(season: int = 2026) -> pd.DataFrame:
    """Regular-season plays with FTN charting. 2026 = newest nflverse pull + later per-game pbp_log files;
    2025 (and 2023-24) = the stored season file + its FTN charting file."""
    if season == 2026:
        base = pd.read_parquet(latest("data/historical/nflverse/pbp_2026_w1_*_pulled_*.parquet"))
        ftn_file = latest("data/historical/nflverse/ftn_charting_2026_pulled_*.parquet")
    else:
        base = pd.read_parquet(_hist_paths()[season])
        ftn_file = os.path.join(NFLV, "charting", f"ftn_charting_{season}.parquet")
    cols = [c for c in PBP_COLS if c in base.columns]
    parts = [base[cols]]
    seen = set(base.game_id.unique())
    log_files = sorted(glob.glob(os.path.join(PBP_LOG, "2026", "wk*", "*.nflverse.parquet"))) if season == 2026 else []
    for f in log_files:
        extra = pd.read_parquet(f)
        extra = extra[~extra.game_id.isin(seen)]
        if len(extra):
            parts.append(extra[[c for c in cols if c in extra.columns]])
            seen |= set(extra.game_id.unique())
    p = pd.concat(parts, ignore_index=True)
    p = p[p.season_type == "REG"] if "season_type" in p else p
    ftn = pd.read_parquet(ftn_file, columns=FTN_COLS)
    ftn = ftn.drop_duplicates(["nflverse_game_id", "nflverse_play_id"])
    p = p.merge(ftn, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "nflverse_play_id"], how="left")
    p["charted"] = p["n_pass_rushers"].notna() & (p["n_pass_rushers"] > 0)
    p = _attach_weather(_norm_teams(p))
    return _with_avail(add_derived(p))


def add_derived(p: pd.DataFrame) -> pd.DataFrame:
    p = p.copy()
    db = p["qb_dropback"].fillna(0) == 1
    p["is_db"] = db & (p["qb_kneel"].fillna(0) == 0) & (p["qb_spike"].fillna(0) == 0)
    p["is_att"] = (p["pass"].fillna(0) == 1) & (p["sack"].fillna(0) == 0) & (p["qb_scramble"].fillna(0) == 0) \
        & ((p["complete_pass"].fillna(0) == 1) | (p["incomplete_pass"].fillna(0) == 1) | (p["interception"].fillna(0) == 1))
    p["pressure"] = (p["sack"].fillna(0) == 1) | (p["qb_hit"].fillna(0) == 1)  # event proxy, not charted pressure
    p["rushers"] = p["n_pass_rushers"]
    p["blitz5"] = p["n_pass_rushers"] >= 5
    p["four_man"] = p["n_pass_rushers"] == 4
    p["sim_pressure"] = (p["n_pass_rushers"] <= 4) & (p["n_blitzers"].fillna(0) >= 1)
    p["lane"] = p["pass_location"].map({"left": "L", "middle": "M", "right": "R"})
    ay = p["air_yards"]
    p["depth"] = pd.cut(ay, [-100, -0.5, 9.5, 19.5, 200], labels=["BLOS", "SHORT", "INT", "DEEP"]).astype("object")
    p["zone"] = p["lane"].where(p["lane"].notna() & p["depth"].notna()) + "_" + p["depth"].fillna("")
    p.loc[p["lane"].isna() | p["depth"].isna(), "zone"] = None
    p["checkdown"] = p["is_att"] & (ay <= 3)
    sd = p["score_differential"]
    p["script"] = pd.cut(sd, [-100, -8.5, 8.5, 100], labels=["trailing", "neutral", "leading"]).astype("object")
    p["down_bucket"] = p["down"].map({1: "1st", 2: "2nd", 3: "3rd/4th", 4: "3rd/4th"})
    p["dist_bucket"] = pd.cut(p["ydstogo"], [0, 3, 7, 100], labels=["short", "medium", "long"]).astype("object")
    p["half"] = p["qtr"].map({1: "H1", 2: "H1", 3: "H2", 4: "H2", 5: "OT"})
    # garbage time: win prob outside 10-90% in the 4th quarter (confounder flag)
    p["garbage"] = (p["qtr"] >= 4) & ((p["wp"] < 0.1) | (p["wp"] > 0.9))
    p["designed_qb_run"] = (p["rush"].fillna(0) == 1) & (p["rusher_player_id"] == p["passer_player_id"]) \
        & (p["qb_scramble"].fillna(0) == 0)
    return p


def _hist_paths() -> dict[int, str]:
    cand = {2018: "pbp_2018.parquet", 2019: "pbp_2019.parquet", 2020: "pbp_2020.parquet", 2021: "pbp_2021.parquet",
            2022: "pbp_2022.parquet", 2023: "pbp_2023.parquet", 2024: "play_by_play_2024.parquet",
            2025: "pbp_2025.parquet"}
    return {s: os.path.join(NFLV, f) for s, f in cand.items() if os.path.exists(os.path.join(NFLV, f))}


@lru_cache(maxsize=1)
def plays_hist() -> pd.DataFrame:
    """2018-2025 regular-season plays (slim) for weather/venue curves. All known before 2026."""
    parts = []
    want = ["game_id", "season", "week", "season_type", "posteam", "defteam", "home_team", "away_team",
            "pass", "rush", "qb_dropback", "sack", "qb_hit", "qb_scramble", "complete_pass", "incomplete_pass",
            "interception", "epa", "air_yards", "pass_location", "receiver_player_id", "rusher_player_id",
            "passer_player_id", "yards_gained", "qb_kneel", "qb_spike", "weather", "roof", "surface", "temp",
            "wind", "down", "ydstogo", "score_differential", "qtr", "wp", "play_type", "yardline_100",
            "game_seconds_remaining", "drive", "series", "series_result", "fixed_drive", "fixed_drive_result",
            "first_down", "touchdown", "receiving_yards", "rushing_yards", "passing_yards", "spread_line",
            "total_line", "play_id", "cpoe", "yards_after_catch", "two_point_attempt", "run_location",
            "receiver_player_name", "rusher_player_name", "passer_player_name", "fumble_lost",
            "pass_touchdown", "rush_touchdown"]
    for s, f in _hist_paths().items():
        try:
            import pyarrow.parquet as pq
            have = set(pq.ParquetFile(f).schema.names)
            d = pd.read_parquet(f, columns=[c for c in want if c in have])
        except Exception:  # pragma: no cover - unreadable season is skipped, not guessed
            continue
        d = d[d.get("season_type", "REG") == "REG"] if "season_type" in d else d
        d["season"] = s
        parts.append(d)
    p = pd.concat(parts, ignore_index=True)
    for c in ["n_pass_rushers", "n_blitzers"]:
        p[c] = float("nan")
    p = add_derived(_attach_weather(_norm_teams(p)))
    p["avail_ts"] = pd.to_datetime((p["season"] + 1).astype(str) + "-02-15", utc=True)
    return p


@lru_cache(maxsize=1)
def participation() -> pd.DataFrame:
    """2023-25 per-play coverage / pressure / time to throw (prior seasons only), joined to pbp offense/defense."""
    parts = []
    for s in (2023, 2024, 2025):
        f = os.path.join(NFLV, "charting", f"participation_{s}.parquet")
        if not os.path.exists(f):
            continue
        d = pd.read_parquet(f, columns=["nflverse_game_id", "play_id", "possession_team", "number_of_pass_rushers",
                                        "time_to_throw", "was_pressure", "defense_man_zone_type",
                                        "defense_coverage_type"])
        d["season"] = s
        d["avail_ts"] = pd.Timestamp(f"{s + 1}-02-15", tz="UTC")
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d["possession_team"] = d["possession_team"].replace(TEAM_ALIAS)
    return d


@lru_cache(maxsize=1)
def ngs_passing() -> pd.DataFrame:
    n = pd.read_parquet(latest("data/historical/nflverse/charting/ngs_passing_pulled_*.parquet"))
    n = n[(n.season >= 2025) & (n.week > 0)].copy()
    g = games()
    last = g[g.season >= 2025].groupby(["season", "week"]).kickoff_ts.max()
    n["avail_ts"] = [last.get((s, w)) for s, w in zip(n.season, n.week)]
    n["avail_ts"] = pd.to_datetime(n["avail_ts"], utc=True) + timedelta(days=1)
    n["team_abbr"] = n["team_abbr"].replace(TEAM_ALIAS)
    return n.dropna(subset=["avail_ts"])


@lru_cache(maxsize=1)
def sharp_coverage() -> pd.DataFrame:
    f = os.path.join(REPO, "data", "coverage", "sharp_coverage_2026.csv")
    c = pd.read_csv(f)
    c["team"] = c["team"].replace(TEAM_ALIAS)
    c["avail_ts"] = pd.to_datetime(c["pulled_utc"], utc=True)
    return c


# --------------------------------------------------------------------------- 2026-12-12 additions: free charted metrics
# PFR advanced charting (re-published by nflverse, CC-BY): measured pressures / hurries / blitzes, bad throws,
# drops, yards before / after contact. NGS weekly receiving: separation and cushion. A per-game row is treated
# as known 48 h after kickoff (nflverse posts PFR 1-2 days after a game).
PFR_DIR = os.path.join(NFLV, "pfr_advstats")
PFR_LAG = timedelta(hours=48)


def _pfr_files(kind: str, season: int) -> str:
    if season == 2026:
        return latest(f"data/historical/nflverse/pfr_advstats/advstats_week_{kind}_2026_pulled_*.parquet")
    return os.path.join(PFR_DIR, f"advstats_week_{kind}_{season}.parquet")


@lru_cache(maxsize=1)
def pfr_gsis() -> dict:
    m = pd.read_csv(os.path.join(PFR_DIR, "pfr_gsis_map.csv"))
    return dict(zip(m.pfr_id, m.gsis_id))


@lru_cache(maxsize=16)
def pfr(kind: str, season: int = 2026) -> pd.DataFrame:
    d = pd.read_parquet(_pfr_files(kind, season))
    d = d[d.game_type == "REG"].copy() if "game_type" in d else d
    d["gsis"] = d["pfr_player_id"].map(pfr_gsis())
    for c in ("team", "opponent"):
        d[c] = d[c].replace(TEAM_ALIAS)
    k = games()[["game_id", "kickoff_ts"]]
    d = d.merge(k, on="game_id", how="left").dropna(subset=["kickoff_ts"])
    d["avail_ts"] = d["kickoff_ts"] + PFR_LAG
    return d


@lru_cache(maxsize=1)
def ngs_receiving() -> pd.DataFrame:
    n = pd.read_parquet(latest("data/historical/nflverse/charting/ngs_receiving_pulled_*.parquet"))
    n = n[(n.season >= 2025) & (n.week > 0)].copy()
    g = games()
    last = g[g.season >= 2025].groupby(["season", "week"]).kickoff_ts.max()
    n["avail_ts"] = pd.to_datetime([last.get((s, w)) for s, w in zip(n.season, n.week)], utc=True) + timedelta(days=1)
    n["team_abbr"] = n["team_abbr"].replace(TEAM_ALIAS)
    return n.dropna(subset=["avail_ts"])


def gameday_inactives(season: int, week: int) -> set:
    """Game-day INA/RES/etc. status for a past week from the newest weekly roster pull.

    Official inactives are public ~90 min before kickoff, so using them for a backtest is the same information a
    live run gets after inactives. Only valid for weeks that are already played."""
    r = pd.read_parquet(latest(f"data/historical/nflverse/roster_weekly_{season}_pulled_*.parquet"),
                        columns=["gsis_id", "week", "status"])
    r = r[r.week == week]
    return set(r.loc[r.status.isin(["INA", "RES", "CUT", "DEV", "RET", "EXE"]), "gsis_id"])
