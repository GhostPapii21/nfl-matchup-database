"""As-of data layer for the spatial engine. Every builder takes a strict `cutoff` (ISO date, exclusive)."""
from __future__ import annotations

import hashlib
import json
import os

import numpy as np
import pandas as pd

from .zones import zone_index, rush_lane_index

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PBP_FILES = {
    2024: "data/historical/nflverse/play_by_play_2024.parquet",
    2025: "data/historical/nflverse/pbp_2025.parquet",
    2026: "data/historical/nflverse/pbp_2026_w1_13_pulled_20261208T1827ET.parquet",
}
FTN_FILES = {2025: "data/historical/nflverse/charting/ftn_charting_2025.parquet",
             2026: "data/historical/nflverse/ftn_charting_2026_pulled_20261210T0428Z.parquet"}
NGS_REC = "data/historical/nflverse/charting/ngs_receiving_pulled_20261210T0509Z.parquet"
NGS_PASS = "data/historical/nflverse/charting/ngs_passing_pulled_20261210T0509Z.parquet"
SNAPS = {2024: "data/historical/nflverse/snap_counts_2024.parquet",
         2025: "data/historical/nflverse/snaps_2025.parquet",
         2026: "data/historical/nflverse/snaps_2026_pulled_20261208T1550Z.parquet"}
ROSTER_2026 = "data/historical/nflverse/roster_weekly_2026_pulled_20261210T0428Z.parquet"
PLAYERS = "fixtures/players.parquet"

COLS = ["game_id", "play_id", "season", "week", "game_date", "season_type", "posteam", "defteam", "home_team",
        "away_team", "down", "ydstogo", "yardline_100", "score_differential", "game_seconds_remaining", "qtr",
        "play_type", "pass_attempt", "rush_attempt", "sack", "qb_dropback", "qb_scramble", "qb_kneel", "qb_spike",
        "two_point_attempt", "complete_pass", "interception", "passer_player_id", "passer_player_name",
        "receiver_player_id", "receiver_player_name", "rusher_player_id", "rusher_player_name", "pass_location",
        "air_yards", "yards_after_catch", "receiving_yards", "rushing_yards", "run_location", "run_gap",
        "pass_touchdown", "rush_touchdown", "td_player_id", "xyac_mean_yardage", "epa", "fumble_lost",
        "total_home_score", "total_away_score", "spread_line", "total_line"]
_C: dict = {}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def provenance() -> dict:
    files = list(PBP_FILES.values()) + list(FTN_FILES.values()) + [NGS_REC, NGS_PASS, ROSTER_2026] + list(SNAPS.values())
    return {f: sha256(os.path.join(REPO, f)) for f in files if os.path.exists(os.path.join(REPO, f))}


def pbp() -> pd.DataFrame:
    if "pbp" not in _C:
        fr = []
        for s, rel in PBP_FILES.items():
            p = pd.read_parquet(os.path.join(REPO, rel), columns=COLS)
            fr.append(p[p.season_type == "REG"])
        p = pd.concat(fr, ignore_index=True)
        p["game_date"] = p["game_date"].astype(str)
        _C["pbp"] = p
    return _C["pbp"]


def ftn() -> pd.DataFrame:
    if "ftn" not in _C:
        f = pd.concat([pd.read_parquet(os.path.join(REPO, r)) for r in FTN_FILES.values()], ignore_index=True)
        f = f.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
        f["play_id"] = f["play_id"].astype(float)
        _C["ftn"] = f[["game_id", "play_id", "is_catchable_ball", "is_contested_ball", "is_drop", "read_thrown",
                       "is_throw_away", "is_screen_pass", "is_play_action", "n_blitzers", "n_pass_rushers",
                       "is_qb_out_of_pocket", "is_interception_worthy", "n_defense_box"]]
    return _C["ftn"]


def targets(cutoff: str | None = None, since: str | None = None, with_ftn: bool = False) -> pd.DataFrame:
    """Targetable passes: pass attempts (no sacks, no 2pt, no spikes) with an identified intended receiver.
    Columns added: zone (0..12, 12=UNK), cmp, yds, air, yac, td."""
    p = pbp()
    m = (p.pass_attempt == 1) & (p.sack != 1) & (p.two_point_attempt != 1) & (p.qb_spike != 1) & p.receiver_player_id.notna()
    if cutoff:
        m &= p.game_date < cutoff
    if since:
        m &= p.game_date >= since
    t = p.loc[m].copy()
    t["zone"] = zone_index(t.pass_location.values, t.air_yards.values)
    t["cmp"] = (t.complete_pass == 1).astype(int)
    t["yds"] = np.where(t.cmp == 1, t.receiving_yards.fillna(0.0), 0.0)
    t["air"] = t.air_yards
    t["yac"] = np.where(t.cmp == 1, t.yards_after_catch, np.nan)
    t["td"] = ((t.pass_touchdown == 1) & (t.td_player_id == t.receiver_player_id)).astype(int)
    if with_ftn:
        t = t.merge(ftn(), on=["game_id", "play_id"], how="left")
    return t


def dropbacks(cutoff=None) -> pd.DataFrame:
    p = pbp()
    m = (p.qb_dropback == 1) & (p.two_point_attempt != 1)
    if cutoff:
        m &= p.game_date < cutoff
    return p.loc[m]


def rushes(cutoff: str | None = None) -> pd.DataFrame:
    """Designed rushes (no scrambles, no kneels, no 2pt). Scrambles are returned by scrambles()."""
    p = pbp()
    m = (p.rush_attempt == 1) & (p.qb_scramble != 1) & (p.qb_kneel != 1) & (p.two_point_attempt != 1) & p.rusher_player_id.notna()
    if cutoff:
        m &= p.game_date < cutoff
    r = p.loc[m].copy()
    r["lane"] = rush_lane_index(r.run_location.values, r.run_gap.values)
    r["yds"] = r.rushing_yards.fillna(0.0)
    r["td"] = ((r.rush_touchdown == 1) & (r.td_player_id == r.rusher_player_id)).astype(int)
    return r


def scrambles(cutoff=None):
    p = pbp()
    m = (p.qb_scramble == 1) & (p.two_point_attempt != 1)
    if cutoff:
        m &= p.game_date < cutoff
    return p.loc[m]


def games(cutoff=None, since=None) -> pd.DataFrame:
    p = pbp()
    g = p.groupby("game_id").agg(game_date=("game_date", "first"), season=("season", "first"), week=("week", "first"),
                                 home=("home_team", "first"), away=("away_team", "first")).reset_index()
    if cutoff:
        g = g[g.game_date < cutoff]
    if since:
        g = g[g.game_date >= since]
    return g.sort_values(["game_date", "game_id"]).reset_index(drop=True)


def player_names() -> dict:
    if "names" not in _C:
        p = pbp()
        d = {}
        for idc, nc in (("receiver_player_id", "receiver_player_name"), ("rusher_player_id", "rusher_player_name"),
                        ("passer_player_id", "passer_player_name")):
            d.update(dict(zip(p[idc].dropna(), p.loc[p[idc].notna(), nc])))
        try:
            pl = pd.read_parquet(os.path.join(REPO, PLAYERS))
            idc = "gsis_id" if "gsis_id" in pl else None
            if idc:
                nm = "display_name" if "display_name" in pl else pl.columns[1]
                d.update({k: v for k, v in zip(pl[idc], pl[nm]) if isinstance(k, str)})
            pos = "position" if "position" in pl else None
            _C["pos"] = {k: v for k, v in zip(pl[idc], pl[pos])} if idc and pos else {}
        except Exception:
            _C["pos"] = {}
        _C["names"] = d
    return _C["names"]


def positions() -> dict:
    player_names()
    pos = dict(_C.get("pos", {}))
    r = roster_2026()
    pos.update(dict(zip(r.gsis_id, r.position)))
    return pos


def roster_2026() -> pd.DataFrame:
    if "ros" not in _C:
        _C["ros"] = pd.read_parquet(os.path.join(REPO, ROSTER_2026))
    return _C["ros"]


def snaps() -> pd.DataFrame:
    """Offensive snap shares keyed by pfr id; mapped to gsis via the 2026 weekly roster and players file."""
    if "snaps" not in _C:
        fr = []
        for s, rel in SNAPS.items():
            x = pd.read_parquet(os.path.join(REPO, rel))
            x = x[x.game_type == "REG"] if "game_type" in x else x
            fr.append(x[["game_id", "season", "week", "pfr_player_id", "player", "position", "team", "offense_snaps", "offense_pct"]])
        s = pd.concat(fr, ignore_index=True)
        mp = {}
        try:
            pl = pd.read_parquet(os.path.join(REPO, PLAYERS))
            if "pfr_id" in pl and "gsis_id" in pl:
                mp.update({a: b for a, b in zip(pl.pfr_id, pl.gsis_id) if isinstance(a, str)})
        except Exception:
            pass
        r = roster_2026()
        if "pfr_id" in r:
            mp.update({a: b for a, b in zip(r.pfr_id, r.gsis_id) if isinstance(a, str)})
        s["gsis_id"] = s.pfr_player_id.map(mp)
        g = games()[["game_id", "game_date"]]
        s = s.merge(g, on="game_id", how="left")
        _C["snaps"] = s
    return _C["snaps"]
