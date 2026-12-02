"""One shared dropback ledger: pbp + FTN charting + nflverse participation (NGS coverage/route/pressure).

Every row is one QB dropback (or designed QB run, kept in a separate frame). Outcomes are mutually exclusive:

    sack | scramble | throwaway | target (identified receiver) | untargeted (pass with no receiver, not a throwaway)

Field provenance (what is MEASURED vs PROXY vs UNKNOWN) is carried per row, never silently filled:

  pressure      : `was_pressure` from participation (NGS-derived) for 2023-2025 -> pressure_src="ngs".
                  2026 has no public pressure charting; we expose `pressure_proxy` = sack | qb_hit (pbp) for every
                  season and leave `pressure` = NaN in 2026 (pressure_src="unknown").
  blitz/rushers : FTN n_blitzers / n_pass_rushers, 2023-2026.
  coverage      : participation defense_man_zone_type / defense_coverage_type, 2023-2025 only (2026 = unknown).
  route         : participation `route` is the TARGETED receiver's route only. It says nothing about routes run by
                  untargeted players, so route frequency here is "targeted-route frequency", never route participation.
  time_to_throw : participation (NGS), 2023-2025.
  quick/late pressure: time-to-pressure is not published anywhere free -> not computed (see SOURCES in RESULTS).
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from .data import REPO, PBP_FILES
from .zones import zone_index, ZONES

PBP_2023_URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_2023.parquet"
PBP_2023_LOCAL = os.environ.get("PBP_2023", os.path.join(REPO, "pregame/.cache/pbp_2023.parquet"))
CH = "data/historical/nflverse/charting"
PART = {y: f"{CH}/participation_{y}.parquet" for y in (2023, 2024, 2025)}
FTN = {y: f"{CH}/ftn_charting_{y}.parquet" for y in (2023, 2024, 2025, 2026)}

COLS = ["game_id", "play_id", "season", "week", "game_date", "season_type", "posteam", "defteam", "home_team",
        "away_team", "down", "ydstogo", "yardline_100", "score_differential", "qtr", "half_seconds_remaining",
        "play_type", "pass_attempt", "rush_attempt", "sack", "qb_dropback", "qb_scramble", "qb_kneel", "qb_spike",
        "two_point_attempt", "complete_pass", "interception", "passer_player_id", "passer_player_name",
        "receiver_player_id", "receiver_player_name", "rusher_player_id", "rusher_player_name", "pass_location",
        "air_yards", "yards_after_catch", "receiving_yards", "rushing_yards", "yards_gained", "pass_touchdown",
        "rush_touchdown", "td_player_id", "epa", "success", "qb_hit", "cpoe", "xpass", "pass_defense_1_player_id",
        "pass_defense_2_player_id", "interception_player_id", "roof", "surface", "temp", "wind", "shotgun",
        "fixed_drive", "drive_inside20", "id", "name"]

DB_POS = ("CB", "FS", "SS", "S", "DB")
SHELL = {"COVER_0": "zero", "COVER_1": "single_high", "COVER_3": "single_high", "COVER_2": "split",
         "2_MAN": "split", "COVER_4": "split", "COVER_6": "split"}   # COVER_9 / COMBO / BLOWN -> "other"
ROUTE_MAP = {"SCREEN": "screen", "SWING": "flat", "QUICK OUT": "out", "DEEP OUT": "out", "SLANT": "slant",
             "SHALLOW CROSS/DRAG": "crosser", "IN/DIG": "in_dig", "HITCH/CURL": "hitch_curl", "CORNER": "corner",
             "POST": "post", "GO": "go_fade", "TEXAS/ANGLE": "angle_texas", "WHEEL": "wheel"}
ROUTE_FAMILIES = ("screen", "flat", "slant", "crosser", "out", "in_dig", "hitch_curl", "corner", "post", "go_fade",
                  "angle_texas", "wheel", "seam", "option", "other", "unknown")
# Taxonomy note: NGS/nflverse publishes no separate SEAM or OPTION label; vertical seams are inside GO and option
# routes inside the break they resolve to. Those two families therefore stay structurally empty, not zero-by-fact.

_C: dict = {}


def _read(rel, cols=None):
    return pd.read_parquet(rel if os.path.isabs(rel) else os.path.join(REPO, rel), columns=cols)


def pbp_ext(seasons=(2023, 2024, 2025, 2026)) -> pd.DataFrame:
    key = ("pbp", tuple(seasons))
    if key in _C:
        return _C[key]
    fr = []
    for s in seasons:
        path = PBP_FILES.get(s) if s != 2023 else PBP_2023_LOCAL
        if s == 2023 and not os.path.exists(path):
            continue                      # optional training-only season; fetch with `python -m engines.spatial.charting fetch`
        import pyarrow.parquet as pq
        have = set(pq.read_schema(path if os.path.isabs(path) else os.path.join(REPO, path)).names)
        x = _read(path, [c for c in COLS if c in have])
        fr.append(x[(x.season_type == "REG") & (x.season == s)])
    p = pd.concat(fr, ignore_index=True)
    p["game_date"] = p["game_date"].astype(str)
    p["play_id"] = p["play_id"].astype(float)
    _C[key] = p
    return p


def ftn_all() -> pd.DataFrame:
    if "ftn" not in _C:
        fr = []
        for y, rel in FTN.items():
            if os.path.exists(os.path.join(REPO, rel)):
                fr.append(_read(rel))
        f = pd.concat(fr, ignore_index=True).rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
        f["play_id"] = f["play_id"].astype(float)
        keep = ["game_id", "play_id", "n_blitzers", "n_pass_rushers", "n_defense_box", "is_qb_out_of_pocket",
                "is_play_action", "is_screen_pass", "is_motion", "is_throw_away", "is_catchable_ball", "is_contested_ball",
                "is_drop", "is_interception_worthy", "is_created_reception", "read_thrown", "qb_location", "is_rpo"]
        _C["ftn"] = f[[c for c in keep if c in f]].drop_duplicates(["game_id", "play_id"])
    return _C["ftn"]


def participation() -> pd.DataFrame:
    if "part" not in _C:
        fr = []
        for y, rel in PART.items():
            x = _read(rel)
            x["season"] = y
            fr.append(x)
        p = pd.concat(fr, ignore_index=True).rename(columns={"nflverse_game_id": "game_id"})
        p["play_id"] = p["play_id"].astype(float)
        dp = p.defense_personnel.fillna("")
        def _n(s, pos):
            tot = 0
            for part in s.split(","):
                part = part.strip()
                if not part:
                    continue
                k, _, name = part.partition(" ")
                if name in pos and k.isdigit():
                    tot += int(k)
            return tot
        p["n_db"] = [(_n(s, DB_POS) if s else np.nan) for s in dp]
        p["n_cb"] = [(_n(s, ("CB",)) if s else np.nan) for s in dp]
        p["def_package"] = np.select([p.n_db >= 6, p.n_db == 5, p.n_db <= 4], ["dime", "nickel", "base"], "unknown")
        p.loc[p.n_db.isna(), "def_package"] = "unknown"
        _C["part"] = p[["game_id", "play_id", "offense_formation", "offense_personnel", "defense_personnel", "def_package",
                        "n_db", "n_cb", "defenders_in_box", "number_of_pass_rushers", "time_to_throw", "was_pressure",
                        "route", "defense_man_zone_type", "defense_coverage_type", "defense_players", "defense_positions",
                        "offense_players", "offense_positions", "ngs_air_yards"]]
    return _C["part"]


def positions() -> dict:
    if "pos" not in _C:
        pos = {}
        pl = os.path.join(REPO, "fixtures/players.parquet")
        if os.path.exists(pl):
            x = pd.read_parquet(pl)
            if "gsis_id" in x and "position" in x:
                pos.update(dict(zip(x.gsis_id, x.position)))
        from .data import roster_2026
        r = roster_2026()
        pos.update(dict(zip(r.gsis_id, r.position)))
        _C["pos"] = pos
    return _C["pos"]


def ledger(cutoff: str | None = None, since: str | None = None, seasons=(2023, 2024, 2025, 2026)) -> pd.DataFrame:
    """Dropback ledger with mutually exclusive outcomes and provenance-tagged charting fields."""
    key = ("ledger", tuple(seasons))
    if key not in _C:
        p = pbp_ext(seasons)
        db = p[(p.qb_dropback == 1) & (p.two_point_attempt != 1) & (p.qb_spike != 1)].copy()
        db = db.merge(ftn_all(), on=["game_id", "play_id"], how="left")
        db = db.merge(participation(), on=["game_id", "play_id"], how="left")
        db["def_package"] = db.def_package.fillna("unknown")
        thr = db.is_throw_away.fillna(False).astype(bool)
        tgt = (db.pass_attempt == 1) & (db.sack != 1) & db.receiver_player_id.notna()
        outcome = np.select([db.sack == 1, db.qb_scramble == 1, tgt, thr & (db.pass_attempt == 1),
                             db.pass_attempt == 1], ["sack", "scramble", "target", "throwaway", "untargeted"], "other")
        db["outcome"] = outcome
        # QB identity: passer on passes/sacks, rusher on scrambles (nflverse `id` is the dropback QB when present)
        qb = db["id"] if "id" in db else db.passer_player_id
        db["qb_id"] = qb.where(qb.notna(), db.passer_player_id.where(db.passer_player_id.notna(), db.rusher_player_id))
        nm = db["name"] if "name" in db else db.passer_player_name
        db["qb_name"] = nm.where(nm.notna(), db.passer_player_name.where(db.passer_player_name.notna(), db.rusher_player_name))
        # pressure: measured (NGS, <=2025) vs proxy (sack | qb_hit, all seasons)
        db["pressure_proxy"] = ((db.sack == 1) | (db.qb_hit == 1)).astype(int)
        db["pressure"] = db.was_pressure.map({True: 1.0, False: 0.0}) if "was_pressure" in db else np.nan
        db["pressure_src"] = np.where(db.pressure.notna(), "ngs", "unknown")
        db["blitz"] = np.where(db.n_blitzers.notna(), (db.n_blitzers >= 1).astype(float), np.nan)
        db["four_man"] = np.where(db.n_pass_rushers.notna(), (db.n_pass_rushers == 4).astype(float), np.nan)
        db["oop"] = db.is_qb_out_of_pocket.astype(float)
        db["play_action"] = db.is_play_action.astype(float)
        mz = db.defense_man_zone_type.replace("", np.nan)
        db["man_zone"] = mz.map({"MAN_COVERAGE": "man", "ZONE_COVERAGE": "zone"}).fillna("unknown")
        cov = db.defense_coverage_type.replace("", np.nan)
        db["coverage"] = cov.fillna("UNKNOWN")
        db["shell"] = cov.map(SHELL).where(cov.notna(), "unknown").fillna("other")
        db.loc[cov.notna() & ~cov.isin(list(SHELL)), "shell"] = "other"
        rt = db.route.replace("", np.nan)
        fam = rt.map(ROUTE_MAP)
        db["route_family"] = np.where(db.outcome != "target", "n/a", np.where(rt.isna(), "unknown", fam.fillna("other")))
        db["zone"] = np.where(db.outcome == "target", zone_index(db.pass_location.values, db.air_yards.values), -1)
        db["zone_name"] = [ZONES[z] if z >= 0 else "n/a" for z in db.zone]
        pos = positions()
        g = db.receiver_player_id.map(pos)
        db["rec_pos"] = g.map(lambda v: {"FB": "RB", "HB": "RB"}.get(v, v) if isinstance(v, str) else "UNK")
        db["cmp"] = (db.complete_pass == 1).astype(int)
        db["rec_yds"] = np.where(db.cmp == 1, db.receiving_yards.fillna(0.0), 0.0)
        db["yac"] = np.where(db.cmp == 1, db.yards_after_catch, np.nan)
        db["explosive"] = ((db.outcome == "target") & (db.rec_yds >= 20)).astype(int)
        db["rec_td"] = ((db.pass_touchdown == 1) & (db.outcome == "target")).astype(int)
        db["red_zone"] = (db.yardline_100 <= 20).astype(int)
        db["end_zone_tgt"] = ((db.outcome == "target") & (db.air_yards >= db.yardline_100)).astype(int)
        db["scr_yds"] = np.where(db.outcome == "scramble", db.rushing_yards.fillna(0.0), 0.0)
        db["sack_yds"] = np.where(db.outcome == "sack", db.yards_gained.fillna(0.0), 0.0)
        _C[key] = db
    db = _C[key]
    m = np.ones(len(db), bool)
    if cutoff:
        m &= (db.game_date < cutoff).values
    if since:
        m &= (db.game_date >= since).values
    return db.loc[m]


def designed_qb_runs(cutoff=None, seasons=(2023, 2024, 2025, 2026)) -> pd.DataFrame:
    p = pbp_ext(seasons)
    pos = positions()
    r = p[(p.rush_attempt == 1) & (p.qb_scramble != 1) & (p.qb_kneel != 1) & (p.two_point_attempt != 1)]
    r = r[r.rusher_player_id.map(pos) == "QB"].copy()
    if cutoff:
        r = r[r.game_date < cutoff]
    r["yds"] = r.rushing_yards.fillna(0.0)
    return r


def main(argv=None):
    import argparse
    import subprocess
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "summary"])
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        os.makedirs(os.path.dirname(PBP_2023_LOCAL), exist_ok=True)
        subprocess.check_call(["curl", "-sSL", "-o", PBP_2023_LOCAL, PBP_2023_URL])
        print("wrote", PBP_2023_LOCAL)
    else:
        L = ledger()
        print(L.groupby(["season", "outcome"]).size().unstack(fill_value=0))
        print(L.groupby("season")[["pressure", "blitz", "play_action"]].apply(lambda d: d.notna().mean()))
        print(L[L.outcome == "target"].groupby("season").route_family.apply(lambda s: (s != "unknown").mean()))


if __name__ == "__main__":
    main()
