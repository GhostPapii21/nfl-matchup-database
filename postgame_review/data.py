"""Loaders for the post-game review loop.

Everything here is read-only over raw data already in the repo (or the
nflverse 2025 pbp download, which the RB audit also uses). Nothing in this
package writes into data/ or changes a production engine.

Sources
- engine projections: runs/simv7_wf/bt25.parquet (2025 wk10-18) and
  bt26_fresh.parquet (2026 wk4-12). Walk-forward: each row was simulated with
  a cutoff before that week's first kickoff.
- spatial engine: runs/spatial_wf/rows_hinge.parquet (same weeks).
- play-by-play: data/historical/nflverse/pbp_2026_w1_12_*.parquet and the
  nflverse 2025 release file (NFLVERSE_PBP_DIR, default /tmp/nfldata).
- FTN charting 2025/2026, snaps 2025/2026, games (closing spread/total, roof,
  wind, temp), point-in-time QB1 depth snapshots.
- book lines: data/odds_history/clean/quotes_props.csv.gz from the odds
  history build (PR #214 branch). If it is not in the working tree we read it
  with `git show origin/<branch>:path` into a cache, so this package never
  touches the files that branch owns.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NV = ROOT / "data/historical/nflverse"
CACHE = Path(os.environ.get("POSTGAME_CACHE", "/tmp/postgame_cache"))
ODDS_BRANCH = os.environ.get("ODDS_HISTORY_BRANCH", "origin/claude/project-thread-4huwmz")
PBP_DIR = Path(os.environ.get("NFLVERSE_PBP_DIR", "/tmp/nfldata"))   # only a fallback now: every season is in the repo
GAMES_LEGACY = ROOT / "runs/simv7_wf/games_fresh_20261201.csv"
PAIRED_DRAWS_DEFAULT = ROOT / "runs/simv7_wf/paired_player_draws.parquet"

PBP_COLS = [
    "game_id", "season", "week", "season_type", "posteam", "defteam", "home_team", "away_team",
    "play_type", "pass_attempt", "rush_attempt", "sack", "qb_scramble", "qb_dropback",
    "receiver_player_id", "rusher_player_id", "passer_player_id", "td_player_id",
    "yards_gained", "complete_pass", "touchdown", "pass_touchdown", "rush_touchdown",
    "interception", "fumble_lost", "two_point_attempt", "epa", "yardline_100",
    "air_yards", "pass_location", "pass_oe", "score_differential", "posteam_score_post",
    "defteam_score_post", "weather", "roof", "wind", "temp", "play_id",
    "qtr", "wp", "game_seconds_remaining", "source",
]


def norm_name(s) -> str:
    s = str(s or "").lower().replace("-", " ").replace(".", " ")
    s = re.sub(r"[^a-z ]", "", s)
    return " ".join(w for w in s.split() if w not in {"jr", "sr", "ii", "iii", "iv", "v"})


@lru_cache(None)
def pbp(season: int) -> pd.DataFrame:
    """Every logged play of the season (postgame_review.pbp_log): the full nflverse file for past seasons; for the
    current season every game nflverse has posted plus ESPN same-night plays (source='espn_provisional') for the rest."""
    from . import pbp_log
    try:
        p = pbp_log.load_season(season, columns=PBP_COLS)
    except FileNotFoundError:
        f = PBP_DIR / f"play_by_play_{season}.parquet"
        if not f.exists():
            raise
        p = pd.read_parquet(f, columns=[c for c in PBP_COLS if c != "source"]).assign(source="nflverse")
    for c in PBP_COLS:
        if c not in p:
            p[c] = np.nan
    p = p[p.season_type == "REG"]
    return p[~p.game_id.isin(_after_asof())].copy()


@lru_cache(None)
def _after_asof() -> frozenset:
    """POSTGAME_ASOF=YYYY-MM-DD hides every game played on or after that date (retroactive pre-game runs)."""
    asof = os.environ.get("POSTGAME_ASOF")
    if not asof:
        return frozenset()
    from . import pbp_log
    g = pbp_log.games()
    return frozenset(g[g.gameday.astype(str) >= asof].game_id)


@lru_cache(None)
def ftn(season: int) -> pd.DataFrame:
    from . import pbp_log
    f = pbp_log.side_file("ftn_charting", season)
    return pd.read_parquet(f, columns=["nflverse_game_id", "nflverse_play_id", "is_drop", "is_catchable_ball",
                                       "n_blitzers", "is_play_action", "is_screen_pass"])


@lru_cache(None)
def snaps(season: int) -> pd.DataFrame:
    from . import pbp_log
    s = pd.read_parquet(pbp_log.side_file("snaps", season))
    s = s[~s.game_id.isin(_after_asof())]
    return s[s.game_type == "REG"] if "game_type" in s else s


@lru_cache(None)
def roster(season: int) -> pd.DataFrame:
    return pd.read_parquet(NV / f"ros_{season}.parquet")


@lru_cache(None)
def games() -> pd.DataFrame:
    from . import pbp_log
    g = pbp_log.games()                       # committed games.csv + newest current-season pull (scores, lines, weather)
    return g[(g.game_type == "REG") & g.season.isin([2025, 2026])].copy()


@lru_cache(None)
def qb1_snapshots() -> pd.DataFrame:
    q = pd.read_csv(NV / "derived_pit/depth_qb1_snapshots_2025_2026.csv")
    q["dt"] = pd.to_datetime(q.dt, utc=True)
    return q.sort_values("dt")


@lru_cache(None)
def engines() -> pd.DataFrame:
    """sim_v7 walk-forward rows, both seasons. mc_q / gr_q parsed to arrays."""
    a = pd.read_parquet(ROOT / "runs/simv7_wf/bt25.parquet").assign(season=2025)
    b = pd.read_parquet(ROOT / "runs/simv7_wf/bt26_fresh.parquet")
    e = pd.concat([a, b], ignore_index=True)
    for c in ("mc_q", "gr_q"):
        e[c] = [np.asarray(json.loads(x), float) if isinstance(x, str) else np.asarray(x, float) for x in e[c]]
    return e


@lru_cache(None)
def paired_player_draws() -> pd.DataFrame:
    """Optional immutable long-form trial archive for joint yardage grading.

    Set POSTGAME_PAIRED_DRAWS to a parquet file with the schema enforced by
    postgame_review.combined_yards.validate_archive. Missing archive means
    combined forecasts are unavailable; marginal quantiles are never added.
    """
    path = Path(os.environ.get("POSTGAME_PAIRED_DRAWS", PAIRED_DRAWS_DEFAULT))
    if not path.exists():
        return pd.DataFrame()
    return pd.read_parquet(path, filters=[("method", "==", "mc"), ("scenario", "==", "unconditional")])


@lru_cache(None)
def spatial() -> pd.DataFrame:
    return pd.read_parquet(ROOT / "runs/spatial_wf/rows_hinge.parquet")


def _cached_from_branch(rel: str) -> Path:
    local = ROOT / rel
    if local.exists():
        return local
    out = CACHE / rel.replace("/", "__")
    if not out.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{ODDS_BRANCH}:{rel}"],
                              capture_output=True, check=True).stdout
        out.write_bytes(blob)
    return out


@lru_cache(None)
def prop_quotes() -> pd.DataFrame:
    return pd.read_csv(_cached_from_branch("data/odds_history/clean/quotes_props.csv.gz"))


# Book market names -> loop market. The last three are not saved yet (12-06: Rico asked to save them going
# forward; the odds-history thread owns the pulls). Any of these names showing up in quotes_props is graded
# automatically. Anytime TD is stored as line 0.5, selection over = "yes".
MARKET_KEYS = {"player_receiving_yards": "rec_yds", "player_receptions": "receptions", "player_rushing_yards": "rush_yds",
               "player_passing_yards": "pass_yds", "player_pass_yds": "pass_yds",
               "player_rush_rec_yards": "combined_yds", "player_rush_reception_yds": "combined_yds",
               "player_anytime_td": "anytime_td", "player_anytime_touchdown": "anytime_td", "player_td_anytime": "anytime_td"}


def fd_main_lines() -> pd.DataFrame:
    """FanDuel main (non-alt) line per game/player/market: last pre-kickoff quote.

    Returns line, over/under american prices and the no-vig P(over) when both
    sides were captured at the same snapshot.
    """
    q = prop_quotes()
    q = q[(q.book == "fanduel") & (~q.alt.astype(bool)) & (q.pregame.astype(bool))].copy()
    q["snapshot_utc"] = pd.to_datetime(q.snapshot_utc, utc=True)
    q = q.sort_values("snapshot_utc")
    last = q.groupby(["game_id", "player", "market"]).snapshot_utc.transform("max")
    q = q[q.snapshot_utc == last]
    piv = q.pivot_table(index=["game_id", "season", "week", "player", "market", "line"], columns="selection",
                        values="american", aggfunc="last").reset_index()
    # two lines at one snapshot (seen 12-06): keep the one with the closest-to-even prices
    for s in ("over", "under"):
        if s not in piv:
            piv[s] = np.nan
    piv["_pen"] = (piv.over.fillna(-110).abs() - 110).abs() + (piv.under.fillna(-110).abs() - 110).abs()
    piv = piv.sort_values("_pen").drop_duplicates(["game_id", "player", "market"]).drop(columns="_pen")

    def be(a):
        a = np.asarray(a, float)
        return np.where(a > 0, 100 / (np.abs(a) + 100), np.abs(a) / (np.abs(a) + 100))
    po, pu = be(piv.over.fillna(-110).values), be(piv.under.fillna(-110).values)
    piv["nv_over"] = np.where(piv.over.notna() & piv.under.notna(), po / (po + pu), np.nan)
    piv["mk"] = piv.market.map(MARKET_KEYS)
    piv["nkey"] = piv.player.map(norm_name)
    return piv


def fd_alt_ladders() -> pd.DataFrame:
    """FanDuel alt rungs (over side only; FanDuel lists 'X+' rungs)."""
    q = prop_quotes()
    q = q[(q.book == "fanduel") & (q.alt.astype(bool)) & (q.pregame.astype(bool)) & (q.selection == "over")].copy()
    q["snapshot_utc"] = pd.to_datetime(q.snapshot_utc, utc=True)
    last = q.groupby(["game_id", "player", "market"]).snapshot_utc.transform("max")
    q = q[q.snapshot_utc == last].drop_duplicates(["game_id", "player", "market", "line"], keep="last")
    q["mk"] = q.market.map(MARKET_KEYS)
    q["nkey"] = q.player.map(norm_name)
    return q[["game_id", "season", "week", "player", "nkey", "mk", "line", "american"]]


@lru_cache(None)
def name_to_id() -> dict:
    """(season, team, normalized name) -> gsis id, plus (season, name) fallback."""
    m = {}
    for s in (2025, 2026):
        r = roster(s)
        for team, nm, fn, gid in zip(r.team, r.full_name, r.football_name, r.gsis_id):
            if not isinstance(gid, str):
                continue
            for n in {norm_name(nm), norm_name(f"{fn} {str(nm).split(' ', 1)[-1]}")}:
                m.setdefault((s, n), gid)
    return m
