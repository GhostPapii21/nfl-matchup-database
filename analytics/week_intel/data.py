"""Sources for week intelligence, each row dated by when it could have been known.

Source hierarchy (every derived row names the source it came from):
- Schedule, scores and lines: newest ``games_2026_pulled_*.csv`` (2026) + ``games.csv`` (1999-2025),
  both nflverse nfldata. ``spread_line`` / ``total_line`` are nflverse's reported closing lines; the
  sportsbook and quote time behind them are NOT verified (see data/historical/period_w1_8 ledger).
- Quarter scores: official NFL gamebooks (``data/gamebooks/2026/combined/quarter_scores.csv``) first,
  then quarter ends rebuilt from nflverse play-by-play (2018-2026 + pbp_log per-game files).
- Plays: nflverse play-by-play (2026 newest pull + pbp_log), FTN charting joined by play id.

A completed game is usable for a target game only if ``kickoff + 4.5 h <= as_of`` (``avail_ts``),
so a result or a play from the same day's earlier window is never used before it was final.
Raw files are only read.
"""
from __future__ import annotations

import glob
import json
import os
from datetime import timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

from analytics import pit_data

REPO = pit_data.REPO
NFLV = pit_data.NFLV
GAMEBOOK_Q = os.path.join(REPO, "data", "gamebooks", "2026", "combined", "quarter_scores.csv")
GAME_LENGTH = timedelta(hours=4, minutes=30)
GSIS_TO_NFLVERSE = {"ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU"}
TEAM_ALIAS = pit_data.TEAM_ALIAS

LINE_SOURCE = "nflverse_nfldata_reported_close"
LINE_CAVEAT = ("nflverse reported closing line; sportsbook and quote time not verified. "
               "Not a sharp (Pinnacle/Circa) close.")


def _rel(path: str) -> str:
    return os.path.relpath(path, REPO)


def _provenance(path: str) -> dict:
    meta = {"path": _rel(path)}
    prov = os.path.splitext(path)[0] + ".provenance.json"
    if os.path.exists(prov):
        try:
            d = json.load(open(prov))
            meta.update({k: d.get(k) for k in ("source_url", "pulled_utc", "sha256", "publisher") if d.get(k)})
        except (OSError, ValueError):
            pass
    return meta


@lru_cache(maxsize=1)
def games() -> pd.DataFrame:
    """All games 1999-2026 with kickoff_ts and avail_ts (UTC). Lines carry their source label."""
    g = pit_data.games().copy()
    for c in ("home_team", "away_team"):
        g[c] = g[c].replace(TEAM_ALIAS)
    g["avail_ts"] = g["kickoff_ts"] + GAME_LENGTH
    g["final"] = g["home_score"].notna() & g["away_score"].notna()
    g["line_source"] = LINE_SOURCE
    return g


def games_sources() -> list[dict]:
    newest = pit_data.latest("data/historical/nflverse/games_2026_pulled_*.csv")
    return [_provenance(newest), _provenance(os.path.join(NFLV, "games.csv"))]


def team_games(as_of, seasons=None) -> pd.DataFrame:
    """One row per team per final game known before ``as_of`` (two rows per game)."""
    g = games()
    g = g[g["final"] & (g["avail_ts"] <= pd.Timestamp(as_of))]
    if seasons is not None:
        g = g[g["season"].isin(list(seasons))]
    base = ["game_id", "season", "week", "game_type", "gameday", "kickoff_ts", "avail_ts", "spread_line",
            "total_line", "div_game", "roof", "line_source", "home_coach", "away_coach"]
    h = g[base].copy()
    h["team"], h["opp"], h["is_home"] = g["home_team"], g["away_team"], True
    h["pf"], h["pa"] = g["home_score"], g["away_score"]
    h["team_spread"] = -g["spread_line"]          # nflverse: positive spread_line = home favored
    h["coach"] = g["home_coach"]
    a = g[base].copy()
    a["team"], a["opp"], a["is_home"] = g["away_team"], g["home_team"], False
    a["pf"], a["pa"] = g["away_score"], g["home_score"]
    a["team_spread"] = g["spread_line"]
    a["coach"] = g["away_coach"]
    t = pd.concat([h, a], ignore_index=True)
    t["margin"] = t["pf"] - t["pa"]
    t["game_total"] = t["pf"] + t["pa"]
    return t.sort_values(["kickoff_ts", "game_id", "is_home"]).reset_index(drop=True)


# ---------------------------------------------------------------- quarter scores
_PBP_Q_COLS = ["game_id", "season", "season_type", "home_team", "away_team", "qtr", "total_home_score",
               "total_away_score"]


def _pbp_files() -> list[tuple[int, str]]:
    files = [(s, f) for s, f in pit_data._hist_paths().items()]
    files.append((2026, pit_data.latest("data/historical/nflverse/pbp_2026_w1_*_pulled_*.parquet")))
    files += [(2026, f) for f in sorted(glob.glob(os.path.join(pit_data.PBP_LOG, "2026", "wk*", "*.nflverse.parquet")))]
    return files


@lru_cache(maxsize=1)
def pbp_quarter_scores() -> pd.DataFrame:
    """Per game, per team, per period points rebuilt from nflverse cumulative scores."""
    import pyarrow.parquet as pq
    parts, seen = [], set()
    for season, f in _pbp_files():
        have = set(pq.ParquetFile(f).schema.names)
        if not {"total_home_score", "qtr"} <= have:
            continue
        d = pd.read_parquet(f, columns=[c for c in _PBP_Q_COLS if c in have])
        d = d[~d.game_id.isin(seen)]
        if d.empty:
            continue
        seen |= set(d.game_id.unique())
        d["src_file"] = _rel(f)
        parts.append(d)
    p = pd.concat(parts, ignore_index=True)
    for c in ("home_team", "away_team"):
        p[c] = p[c].replace(TEAM_ALIAS)
    p = p.dropna(subset=["qtr"])
    p["qtr"] = p["qtr"].astype(int)
    rows = []
    for gid, d in p.groupby("game_id", sort=False):
        home, away = d.home_team.iloc[0], d.away_team.iloc[0]
        ch = ca = 0.0
        last_q = int(d.qtr.max())
        for q in range(1, max(4, last_q) + 1):
            dq = d[d.qtr <= q]
            nh = float(np.nanmax(dq.total_home_score)) if len(dq) else ch
            na = float(np.nanmax(dq.total_away_score)) if len(dq) else ca
            nh, na = max(nh, ch), max(na, ca)
            period = f"Q{q}" if q <= 4 else "OT"
            rows.append((gid, home, period, nh - ch, d.src_file.iloc[0]))
            rows.append((gid, away, period, na - ca, d.src_file.iloc[0]))
            ch, ca = nh, na
    out = pd.DataFrame(rows, columns=["game_id", "team", "period", "points", "source_ref"])
    out = out.groupby(["game_id", "team", "period", "source_ref"], as_index=False)["points"].sum()
    out["source"] = "nflverse_pbp_cumulative_score"
    return out


@lru_cache(maxsize=1)
def gamebook_quarter_scores() -> pd.DataFrame:
    if not os.path.exists(GAMEBOOK_Q):
        return pd.DataFrame(columns=["game_id", "team", "period", "points", "source", "source_ref"])
    q = pd.read_csv(GAMEBOOK_Q)
    q = q[q["quarter"].astype(str) != "Total"]
    q["team"] = q["team_abbr"].replace(GSIS_TO_NFLVERSE).replace(TEAM_ALIAS)
    q["period"] = q["quarter"].astype(str).map(lambda x: f"Q{int(x)}" if x.isdigit() and int(x) <= 4 else "OT")
    q = q.rename(columns={"nflverse_game_id": "game_id"})
    q = q.groupby(["game_id", "team", "period"], as_index=False)["points"].sum()
    q["source"] = "nfl_official_gamebook"
    q["source_ref"] = _rel(GAMEBOOK_Q)
    return q


@lru_cache(maxsize=1)
def quarter_scores() -> pd.DataFrame:
    """Official gamebook periods where present, nflverse pbp otherwise. Wide: one row per game x team."""
    gb = gamebook_quarter_scores()
    pb = pbp_quarter_scores()
    gb_games = set(gb.game_id)
    q = pd.concat([gb, pb[~pb.game_id.isin(gb_games)]], ignore_index=True)
    w = q.pivot_table(index=["game_id", "team"], columns="period", values="points", aggfunc="sum").reset_index()
    for c in ("Q1", "Q2", "Q3", "Q4", "OT"):
        if c not in w:
            w[c] = 0.0
    w = w.fillna({"OT": 0.0})
    src = q.drop_duplicates(["game_id", "team"])[["game_id", "team", "source", "source_ref"]]
    return w.merge(src, on=["game_id", "team"], how="left")


def quarter_crosscheck() -> dict:
    """Agreement between gamebook and pbp period scores where both exist, and vs final scores."""
    gb, pb = gamebook_quarter_scores(), pbp_quarter_scores()
    m = gb.merge(pb, on=["game_id", "team", "period"], how="inner", suffixes=("_gb", "_pbp"))
    agree = float((m.points_gb == m.points_pbp).mean()) if len(m) else None
    qs = quarter_scores()
    qs["sum"] = qs[["Q1", "Q2", "Q3", "Q4", "OT"]].sum(axis=1)
    tg = team_games(pd.Timestamp("2100-01-01", tz="UTC"))
    j = qs.merge(tg[["game_id", "team", "pf"]], on=["game_id", "team"], how="inner")
    bad = j[j["sum"] != j["pf"]]
    return {"gamebook_vs_pbp_period_rows": int(len(m)), "gamebook_vs_pbp_agree_rate": agree,
            "disagreeing_games": sorted(m.loc[m.points_gb != m.points_pbp, "game_id"].unique().tolist())[:50],
            "period_sum_vs_final_rows": int(len(j)), "period_sum_mismatch_rows": int(len(bad)),
            "period_sum_mismatch_games": sorted(bad.game_id.unique().tolist())[:50]}


# ---------------------------------------------------------------- plays (2026 + history)
@lru_cache(maxsize=4)
def plays(season: int) -> pd.DataFrame:
    """Regular-season plays for one season with avail_ts, via analytics.pit_data (FTN joined for 2026)."""
    if season >= 2026:
        return pit_data.plays_season(season)
    p = pit_data.plays_hist()
    return p[p.season == season].copy()
