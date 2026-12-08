"""Play-level data layer for the Dynamic Offensive Opportunity Engine (DOOE).

Every builder accepts a strict `cutoff` (ISO date, exclusive): rows with game_date >= cutoff never reach a fit.

Official counting definitions used everywhere in DOOE (nflverse fields; documented because the Week 12 diagnostic
mixed them):
  dropback        qb_dropback == 1 (pass plays incl. sacks, plus scrambles; spikes excluded; no_play rows excluded)
  pass attempt    pass_attempt == 1 & sack == 0 (official attempts: includes throwaways and spikes)
  targetable pass pass_attempt & !sack & !spike & receiver identified            (== "target" in every market)
  untargeted      pass_attempt & !sack & !spike & receiver missing               (throwaways, batted, no receiver)
  sack            sack == 1;  scramble  qb_scramble == 1 & qb_dropback == 1
  designed rush   rush_attempt & !qb_scramble & !qb_kneel                        (official rushing attempts minus
                                                                                  scrambles and kneels)
  official rush   designed rush + scrambles + kneels (box-score CAR)
  offensive play  dropbacks + designed rushes + kneels + spikes (no penalties, no special teams)
  possession      a fixed_drive with >= 1 offensive play or a punt/FG attempt (kneel-only drives count)
Two-point tries are excluded from every count above.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PBP = {
    2024: "data/historical/nflverse/play_by_play_2024.parquet",
    2025: "fixtures/week8/phase_walk/src/pbp25.parquet",
    2026: "data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet",
}
COLS = ["game_id", "play_id", "season", "week", "game_date", "season_type", "posteam", "defteam", "home_team",
        "away_team", "down", "ydstogo", "yardline_100", "score_differential", "game_seconds_remaining",
        "half_seconds_remaining", "qtr", "game_half", "play_type", "pass_attempt", "rush_attempt", "sack", "qb_dropback",
        "qb_scramble", "qb_kneel", "qb_spike", "two_point_attempt", "complete_pass", "interception", "fumble_lost",
        "passer_player_id", "receiver_player_id", "rusher_player_id", "yards_gained", "penalty", "penalty_team",
        "first_down_penalty", "penalty_yards", "touchdown", "td_team", "field_goal_attempt", "field_goal_result", "kick_distance",
        "punt_attempt", "kickoff_attempt", "extra_point_attempt", "extra_point_result", "two_point_conv_result",
        "fixed_drive", "fixed_drive_result", "drive_start_transition", "posteam_timeouts_remaining",
        "defteam_timeouts_remaining", "no_huddle", "out_of_bounds", "safety", "home_coach", "away_coach",
        "total_home_score", "total_away_score", "spread_line", "total_line", "third_down_converted",
        "third_down_failed", "fourth_down_converted", "fourth_down_failed", "return_touchdown", "timeout",
        "result", "roof", "temp", "wind", "posteam_score", "defteam_score", "drive_time_of_possession"]
_C: dict = {}

CLASSES = ("run", "pass", "punt", "fg", "kneel", "spike")          # play-selection classes (index order)
DB_OUT = ("target", "untargeted", "sack", "scramble")              # mutually exclusive dropback outcomes


def raw() -> pd.DataFrame:
    if "raw" not in _C:
        fr = []
        for s, rel in PBP.items():
            p = pd.read_parquet(os.path.join(REPO, rel), columns=COLS)
            fr.append(p[p.season_type == "REG"])
        p = pd.concat(fr, ignore_index=True)
        p["game_date"] = p["game_date"].astype(str)
        p = p.sort_values(["game_id", "play_id"]).reset_index(drop=True)
        _C["raw"] = p
    return _C["raw"]


def _f(x):
    return x.fillna(0).astype(float)


def plays() -> pd.DataFrame:
    """Scrimmage + special-teams plays with derived classes, elapsed clock, next state and possession transitions."""
    if "plays" in _C:
        return _C["plays"]
    p = raw().copy()
    two = _f(p.two_point_attempt) == 1
    db = (_f(p.qb_dropback) == 1) & ~two
    spike = (_f(p.qb_spike) == 1) & ~two
    kneel = (_f(p.qb_kneel) == 1) & ~two
    scr = db & (_f(p.qb_scramble) == 1)
    sack = db & (_f(p.sack) == 1)
    att = (_f(p.pass_attempt) == 1) & ~(_f(p.sack) == 1) & ~two & ~spike
    tgt = att & p.receiver_player_id.notna()
    des = (_f(p.rush_attempt) == 1) & ~(_f(p.qb_scramble) == 1) & ~kneel & ~two
    punt = (_f(p.punt_attempt) == 1)
    fg = (_f(p.field_goal_attempt) == 1)
    nplay = (p.play_type == "no_play") & (_f(p.penalty) == 1) & (_f(p.timeout) != 1)
    cls = np.full(len(p), "", dtype=object)
    cls[des.values] = "run"
    cls[db.values] = "pass"
    cls[punt.values] = "punt"
    cls[fg.values] = "fg"
    cls[kneel.values] = "kneel"
    cls[spike.values] = "spike"
    cls[(nplay & (cls == "")).values] = "nplay"
    p["cls"] = cls
    out = np.full(len(p), "", dtype=object)
    out[tgt.values] = "target"
    out[(att & ~tgt).values] = "untargeted"
    out[sack.values] = "sack"
    out[scr.values] = "scramble"
    p["dbout"] = out
    p["is_db"], p["is_tgt"], p["is_des"], p["is_scr"], p["is_sack"] = db, tgt, des, scr, sack
    p["is_att"] = att | spike
    p["two"] = two
    p["off_play"] = db | des | kneel | spike
    # elapsed clock until the next snap in the same half (runoff included: what the engine consumes per play)
    g = p.game_seconds_remaining.astype(float)
    # next SNAP (scrimmage play or accepted no-play penalty) in the same half; timeout / quarter-end / kickoff /
    # try rows are skipped, so their clock time is charged to the snap before them
    snap = pd.Series(np.where(p.cls.values != "", g.values, np.nan), index=p.index)
    nxt = snap.groupby([p.game_id, p.game_half]).transform(lambda s: s.shift(-1).bfill())
    nxt = nxt.where(nxt.index.isin(nxt.index), np.nan)
    # bfill within the group can reach the same row only for the last snap; ensure strictly later snaps only
    last = snap.groupby([p.game_id, p.game_half]).transform(lambda s: s[::-1].notna().cumsum()[::-1] <= 1) & snap.notna()
    nxt = nxt.where(~last, np.nan).astype(float)
    hsr = p.half_seconds_remaining.astype(float)
    p["elapsed"] = np.clip(np.where(nxt.notna(), g - nxt, hsr), 0, 60)
    # offense-perspective score margin before the snap, timeouts, regime
    p["margin"] = _f(p.score_differential)
    p["regime"] = regime(p.qtr.fillna(1).values, g.fillna(1800).values, hsr.fillna(900).values, p.margin.values)
    p["coach"] = np.where(p.posteam == p.home_team, p.home_coach, p.away_coach)
    p["dcoach"] = np.where(p.posteam == p.home_team, p.away_coach, p.home_coach)
    p["yards"] = _f(p.yards_gained)
    _C["plays"] = p
    return p


def regime(qtr, gsr, hsr, margin):
    """0 normal; 1 offense trailing/tied in final 2:00 of a half or final 5:00 of the game (hurry-up);
    2 offense leading in final 5:00 of the game (clock control); 3 offense leading in final 2:00 of first half."""
    qtr, gsr, hsr, margin = map(np.asarray, (qtr, gsr, hsr, margin))
    late = (qtr >= 4) & (gsr <= 300)
    two = hsr <= 120
    r = np.zeros(len(qtr), np.int8)
    r[(two | late) & (margin <= 0)] = 1
    r[late & (margin > 0)] = 2
    r[two & ~late & (margin > 0)] = 3
    return r


def scrimmage(cutoff: str | None = None, since: str | None = None) -> pd.DataFrame:
    p = plays()
    m = p.cls.isin(CLASSES) & p.posteam.notna() & p.down.notna() & p.yardline_100.notna()
    if cutoff:
        m &= p.game_date < cutoff
    if since:
        m &= p.game_date >= since
    return p.loc[m]


def team_games(cutoff: str | None = None, since: str | None = None, games: set | None = None) -> pd.DataFrame:
    """One row per (game, offense) with every DOOE opportunity count under the definitions above."""
    p = plays()
    m = p.posteam.notna()
    if cutoff:
        m &= p.game_date < cutoff
    if since:
        m &= p.game_date >= since
    if games is not None:
        m &= p.game_id.isin(games)
    x = p.loc[m].copy()
    x["kneel"] = x.cls == "kneel"
    x["spike"] = x.cls == "spike"
    x["third"] = x.off_play & (x.down == 3)
    x["third_conv"] = x.third & (_f(x.third_down_converted) == 1)
    x["rz"] = x.off_play & (x.yardline_100 <= 20)
    x["off_td"] = (_f(x.touchdown) == 1) & (x.td_team == x.posteam) & x.off_play
    x["drv_key"] = x.game_id + "_" + x.fixed_drive.astype(str)
    has = x[x.off_play | x.cls.isin(["punt", "fg"])]
    poss = has.groupby(["game_id", "posteam"]).drv_key.nunique()
    rzp = x[x.rz].groupby(["game_id", "posteam"]).drv_key.nunique()
    top = x[x.off_play | x.cls.isin(["punt", "fg", "nplay"])].groupby(["game_id", "posteam"]).elapsed.sum()
    agg = x.groupby(["game_id", "posteam"]).agg(
        season=("season", "first"), week=("week", "first"), game_date=("game_date", "first"),
        defteam=("defteam", "first"), home=("home_team", "first"), away=("away_team", "first"),
        spread_line=("spread_line", "first"), total_line=("total_line", "first"), coach=("coach", "first"),
        plays=("off_play", "sum"), dropbacks=("is_db", "sum"), targets=("is_tgt", "sum"), pass_att=("is_att", "sum"),
        sacks=("is_sack", "sum"), scrambles=("is_scr", "sum"), designed=("is_des", "sum"), kneels=("kneel", "sum"),
        spikes=("spike", "sum"), third_att=("third", "sum"), third_conv=("third_conv", "sum"), off_td=("off_td", "sum"),
        result=("result", "first"))
    agg["possessions"] = poss
    agg["rz_poss"] = rzp
    agg["top_sec"] = top
    agg = agg.fillna({"rz_poss": 0, "possessions": 0, "top_sec": 0}).reset_index()
    # offense-perspective spread (positive = offense favoured) and final margin
    home = agg.posteam == agg.home
    agg["off_spread"] = np.where(home, agg.spread_line, -agg.spread_line)
    agg["final_margin"] = np.where(home, agg.result, -agg.result)
    for c in ("plays", "dropbacks", "targets", "pass_att", "sacks", "scrambles", "designed", "kneels", "spikes",
              "third_att", "third_conv", "off_td"):
        agg[c] = agg[c].astype(int)
    agg["official_rush"] = agg.designed + agg.scrambles + agg.kneels
    agg["plays_per_poss"] = agg.plays / agg.possessions.clip(lower=1)
    return agg.sort_values(["game_date", "game_id", "posteam"]).reset_index(drop=True)


def provenance() -> dict:
    from engines.spatial.data import sha256
    return {f: sha256(os.path.join(REPO, f)) for f in PBP.values()}
