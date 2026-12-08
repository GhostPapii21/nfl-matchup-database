"""Pregame features for the opportunity fixes, each built only from games before the one being projected.

  snap_w / snap_l3     offensive snap share over the window (8 team games) and the last 3 (snap counts, 2023-2026)
  tps_w                targets per offensive snap over the window (a route-rate proxy available every season)
  rp_w / tprr_w        true route participation: on the field for his team's dropbacks, and targets per route
                       (nflverse participation; posted only through 2025, so these are tested, not used live)
  d_blitz / d_press    the defense's blitz rate (FTN: 5+ rushers or any blitzer) and pressure rate (QB hit or sack)
                       over its last 8 games
  q_blitz / q_press    the offense's yards per dropback against the blitz (under pressure) minus without, shrunk,
                       over its last 16 games (crosses the season boundary)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

CACHE = Path(__file__).resolve().parents[2] / "pregame" / ".cache"
WINDOW = 8


def _pbp(season):
    cols = ["game_id", "play_id", "week", "season_type", "posteam", "defteam", "qb_dropback", "qb_hit", "sack", "yards_gained",
            "pass_attempt", "receiver_player_id", "two_point_attempt"]
    p = pd.read_parquet(CACHE / f"play_by_play_{season}.parquet", columns=cols)
    p = p[(p.season_type == "REG") & (p.two_point_attempt != 1)].copy()
    p["season"] = season
    return p


def team_games(seasons):
    """One row per (season, week, team) with an ordinal so windows can run across seasons."""
    frames = []
    for s in seasons:
        p = _pbp(s)
        try:
            f = pd.read_parquet(CACHE / f"ftn_charting_{s}.parquet", columns=["nflverse_game_id", "nflverse_play_id", "n_blitzers", "n_pass_rushers"])
            f = f.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
            f["play_id"] = f.play_id.astype(float)
            p = p.merge(f, on=["game_id", "play_id"], how="left")
        except FileNotFoundError:
            p["n_blitzers"], p["n_pass_rushers"] = np.nan, np.nan
        db = p[p.qb_dropback == 1].copy()
        db["blitz"] = np.where(db.n_pass_rushers.notna(), ((db.n_pass_rushers >= 5) | (db.n_blitzers.fillna(0) > 0)).astype(float), np.nan)
        db["press"] = ((db.qb_hit == 1) | (db.sack == 1)).astype(float)
        db["y"] = db.yards_gained.fillna(0)
        for side, key in (("off", "posteam"), ("def", "defteam")):
            g = db.groupby(["season", "week", key])
            t = pd.DataFrame({"n": g.size(), "blitz_n": g.blitz.sum(min_count=1), "charted": g.blitz.count(), "press_n": g.press.sum(),
                              "y_blitz": g.apply(lambda x: x.y[x.blitz == 1].sum(), include_groups=False),
                              "y_noblitz": g.apply(lambda x: x.y[x.blitz == 0].sum(), include_groups=False),
                              "y_press": g.apply(lambda x: x.y[x.press == 1].sum(), include_groups=False),
                              "y_clean": g.apply(lambda x: x.y[x.press == 0].sum(), include_groups=False)}).reset_index().rename(columns={key: "team"})
            t["side"] = side
            frames.append(t)
    return pd.concat(frames, ignore_index=True)


def qb_def_features(tg: pd.DataFrame, season: int, week: int, off: str, dfn: str) -> dict:
    key = lambda d: d.season * 100 + d.week
    now = season * 100 + week
    o = tg[(tg.side == "off") & (tg.team == off) & (key(tg) < now)].sort_values(["season", "week"]).tail(16)
    d = tg[(tg.side == "def") & (tg.team == dfn) & (key(tg) < now) & (tg.season == season)].sort_values("week").tail(WINDOW)
    lg = tg[(tg.side == "def") & (key(tg) < now) & (tg.season == season)]
    out = {}
    if len(d) >= 3 and d.charted.sum() > 50 and lg.charted.sum() > 0:
        out["d_blitz"] = float(d.blitz_n.sum() / d.charted.sum() - lg.blitz_n.sum() / lg.charted.sum())
    if len(d) >= 3:
        out["d_press"] = float(d.press_n.sum() / d.n.sum() - lg.press_n.sum() / lg.n.sum())
    if len(o) >= 4:
        nb, nn = o.blitz_n.sum(), o.charted.sum() - o.blitz_n.sum()
        if nb > 30 and nn > 30:
            K = 60.0                                     # shrink each split toward the QB's overall rate
            allr = (o.y_blitz.sum() + o.y_noblitz.sum()) / (nb + nn)
            out["q_blitz"] = float((o.y_blitz.sum() + K * allr) / (nb + K) - (o.y_noblitz.sum() + K * allr) / (nn + K))
        npr, ncl = o.press_n.sum(), o.n.sum() - o.press_n.sum()
        if npr > 20 and ncl > 30:
            K = 40.0
            allr = (o.y_press.sum() + o.y_clean.sum()) / (npr + ncl)
            out["q_press"] = float((o.y_press.sum() + K * allr) / (npr + K) - (o.y_clean.sum() + K * allr) / (ncl + K))
    return out


def snap_table(seasons):
    """(season, week, team, gsis_id) -> offense_pct, joined through the weekly roster's pfr_id."""
    out = []
    for s in seasons:
        sc = pd.read_parquet(CACHE / f"snap_counts_{s}.parquet")
        sc = sc[sc.game_type == "REG"][["season", "week", "team", "pfr_player_id", "offense_snaps", "offense_pct"]]
        r = pd.read_parquet(CACHE / f"roster_weekly_{s}.parquet", columns=["gsis_id", "pfr_id"]).dropna().drop_duplicates("pfr_id")
        sc = sc.merge(r, left_on="pfr_player_id", right_on="pfr_id", how="inner")
        out.append(sc[["season", "week", "team", "gsis_id", "offense_snaps", "offense_pct"]])
    return pd.concat(out, ignore_index=True)


def route_table(seasons):
    """(season, week, team, gsis_id) -> dropbacks on the field (routes proxy) and team dropbacks. Participation exists
    only where nflverse posted it (through 2025)."""
    out = []
    for s in seasons:
        f = CACHE / f"pbp_participation_{s}.parquet"
        if not f.exists():
            continue
        pa = pd.read_parquet(f, columns=["nflverse_game_id", "play_id", "offense_players"]).rename(columns={"nflverse_game_id": "game_id"})
        p = _pbp(s)
        p = p[p.qb_dropback == 1][["game_id", "play_id", "week", "posteam"]]
        pa["play_id"] = pa.play_id.astype(float)
        m = p.merge(pa, on=["game_id", "play_id"], how="inner")
        tot = m.groupby(["week", "posteam"]).size().rename("team_db")
        m = m.assign(pid=m.offense_players.str.split(";")).explode("pid")
        r = m.groupby(["week", "posteam", "pid"]).size().rename("routes").reset_index().merge(tot.reset_index(), on=["week", "posteam"])
        r["season"] = s
        out.append(r.rename(columns={"posteam": "team", "pid": "gsis_id"}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["season", "week", "team", "gsis_id", "routes", "team_db"])


def player_usage(rows: pd.DataFrame, snaps: pd.DataFrame, routes: pd.DataFrame, seasons) -> pd.DataFrame:
    """Adds snap_w, snap_l3, tps_w, rp_w, tprr_w to each backtest/board row (season, week, team, player)."""
    tg = []
    for s in seasons:
        p = _pbp(s)
        t = p[(p.pass_attempt == 1) & p.receiver_player_id.notna()].groupby(["week", "posteam", "receiver_player_id"]).size().rename("tg").reset_index()
        t["season"] = s
        tg.append(t.rename(columns={"posteam": "team", "receiver_player_id": "gsis_id"}))
    tg = pd.concat(tg, ignore_index=True)
    sn = snaps.merge(tg, on=["season", "week", "team", "gsis_id"], how="left").fillna({"tg": 0})
    ro = routes.merge(tg, on=["season", "week", "team", "gsis_id"], how="left").fillna({"tg": 0})
    sn_g, ro_g = {k: v for k, v in sn.groupby(["season", "team", "gsis_id"])}, {k: v for k, v in ro.groupby(["season", "team", "gsis_id"])}
    # team games per week (so missed games count as zero snaps only when he was healthy is not knowable: we use games he played)
    feats = []
    for r in rows.itertuples():
        f = {}
        h = sn_g.get((r.season, r.team, r.player))
        if h is not None:
            h = h[h.week < r.week].sort_values("week").tail(WINDOW)
            if len(h) >= 3:
                f["snap_w"] = float(h.offense_pct.mean())
                f["snap_l3"] = float(h.tail(3).offense_pct.mean())
                f["tps_w"] = float(h.tg.sum() / max(h.offense_snaps.sum(), 1))
        h = ro_g.get((r.season, r.team, r.player))
        if h is not None:
            h = h[h.week < r.week].sort_values("week").tail(WINDOW)
            if len(h) >= 3:
                f["rp_w"] = float(h.routes.sum() / max(h.team_db.sum(), 1))
                f["tprr_w"] = float(h.tg.sum() / max(h.routes.sum(), 1))
        feats.append(f)
    return pd.concat([rows.reset_index(drop=True), pd.DataFrame(feats)], axis=1)
