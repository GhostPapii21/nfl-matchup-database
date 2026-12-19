"""12-zone grid: defensive vulnerability box, rolling QB spray chart, player target-location profile, overlap score.

Zones (offense's view, same taxonomy as engines.spatial.zones): lanes L / M / R (nflverse `pass_location`) x depth
bands by `air_yards`: 0 = behind LOS (< 0), 1 = short (0-9), 2 = intermediate (10-19), 3 = deep (20+). Zone name
"L2" = left, 10-19 air yards. Direction and depth are the charted TARGET point, not the route path.

Every function takes `before_week` and uses plays from weeks strictly earlier. Nothing from the game being scored.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from engines.spatial.zones import zone_index

from . import data

LANES = ("L", "M", "R")
DEPTHS = ("<0", "0-9", "10-19", "20+")
ZONES = tuple(f"{l}{d}" for d in range(4) for l in LANES)     # L0 M0 R0 L1 ... R3 (index = depth*3 + lane)
NZ = 12
DEPTH_OF = np.array([z // 3 for z in range(NZ)])
K_DEF = 25.0       # pseudo-targets pulling a defense's zone rate to the league zone rate
K_QB = 40.0        # pseudo-targets pulling an offense's zone share to the league share
K_PLAYER = 8.0     # pseudo-targets pulling a player's zone profile to his position's profile


def targets(season: int) -> pd.DataFrame:
    p = data.pbp(season)
    t = p[(p.pass_attempt == 1) & (p.sack == 0) & (p.two_point_attempt == 0) & p.receiver_player_id.notna()].copy()
    t["zone"] = zone_index(t.pass_location.values, t.air_yards.values)
    t = t[t.zone < NZ].copy()                       # UNK (no direction or depth charted) dropped from the grid
    t["yds"] = np.where(t.complete_pass == 1, t.receiving_yards.fillna(0), 0.0)
    t["expl"] = ((t.complete_pass == 1) & (t.yds >= 20)).astype(int)
    t["epa"] = t.epa.fillna(0.0)
    return t


_T: dict = {}


def _t(season):
    if season not in _T:
        _T[season] = targets(season)
    return _T[season]


def league_zones(season: int, before_week: int) -> pd.DataFrame:
    t = _t(season)
    t = t[t.week < before_week]
    g = t.groupby("zone").agg(n=("yds", "size"), comp=("complete_pass", "sum"), yds=("yds", "sum"),
                              expl=("expl", "sum"), epa=("epa", "sum")).reindex(range(NZ), fill_value=0)
    out = pd.DataFrame({"zone": ZONES, "n": g.n.values, "share": g.n.values / max(g.n.sum(), 1),
                        "comp_pct": g.comp.values / np.maximum(g.n.values, 1),
                        "ypa": g.yds.values / np.maximum(g.n.values, 1),
                        "expl_rate": g.expl.values / np.maximum(g.n.values, 1),
                        "epa_per": g.epa.values / np.maximum(g.n.values, 1)})
    return out


def defense_grid(season: int, before_week: int, defteam: str | None = None) -> pd.DataFrame:
    """Per defense x zone: targets, completion %, YPA, explosive (20+ yd catch) rate, EPA per target allowed, all
    shrunk toward the league zone value with K_DEF pseudo-targets, plus a weakness index (1.0 = league average)."""
    t = _t(season)
    t = t[t.week < before_week]
    if defteam is not None:
        t = t[t.defteam == defteam]
    lg = league_zones(season, before_week)
    g = t.groupby(["defteam", "zone"]).agg(n=("yds", "size"), comp=("complete_pass", "sum"), yds=("yds", "sum"),
                                           expl=("expl", "sum"), epa=("epa", "sum"))
    teams = sorted(t.defteam.unique())
    idx = pd.MultiIndex.from_product([teams, range(NZ)], names=["defteam", "zone"])
    g = g.reindex(idx, fill_value=0).reset_index()
    L = lg.set_index(pd.Index(range(NZ)))
    z = g.zone.values
    n = g.n.values.astype(float)
    g["zone_name"] = [ZONES[i] for i in z]
    g["comp_pct"] = g.comp / np.maximum(n, 1)
    g["ypa"] = g.yds / np.maximum(n, 1)
    g["expl_rate"] = g.expl / np.maximum(n, 1)
    g["epa_per"] = g.epa / np.maximum(n, 1)
    for col, src in (("comp_s", "comp"), ("ypa_s", "yds"), ("expl_s", "expl"), ("epa_s", "epa")):
        lgv = {"comp": L.comp_pct, "yds": L.ypa, "expl": L.expl_rate, "epa": L.epa_per}[src].values[z]
        g[col] = (g[src].values + K_DEF * lgv) / (n + K_DEF)
    ypa_r = g.ypa_s.values / np.maximum(L.ypa.values[z], 0.1)
    lg_ex = L.expl_rate.values[z]
    ex_r = np.where(lg_ex >= 0.02, g.expl_s.values / np.maximum(lg_ex, 1e-6), ypa_r)
    g["weakness"] = 0.5 * ypa_r + 0.5 * ex_r
    g["weak_flag"] = (g.weakness >= 1.15) & (g.n >= 12)
    return g


def _window_targets(season, team, before_week, n_games):
    weeks = data.last_n_weeks(season, team, before_week, n_games)
    t = _t(season)
    return t[(t.posteam == team) & t.week.isin(weeks)], weeks


def qb_spray(season: int, team: str, before_week: int, n_games: int = 7, qb_id: str | None = None,
             min_qb_att: int = 100) -> dict:
    """Offense's last-N-game zone target share and EPA/target. If `qb_id` (expected starter) has min_qb_att targets
    in the window, only his throws are used; otherwise the whole team (QB change -> say so)."""
    w, weeks = _window_targets(season, team, before_week, n_games)
    used = "team"
    if qb_id is not None:
        mine = w[w.passer_player_id == qb_id]
        if len(mine) >= min_qb_att:
            w, used = mine, "qb"
    lg = league_zones(season, before_week)
    cnt = w.groupby("zone").size().reindex(range(NZ), fill_value=0).values.astype(float)
    epa = w.groupby("zone").epa.sum().reindex(range(NZ), fill_value=0).values
    yds = w.groupby("zone").yds.sum().reindex(range(NZ), fill_value=0).values
    share = (cnt + K_QB * lg.share.values) / (cnt.sum() + K_QB)
    return {"team": team, "weeks": weeks, "source": used, "n": int(cnt.sum()), "count": cnt, "share": share,
            "rel": share / np.maximum(lg.share.values, 1e-6),
            "epa_per": (epa + 10 * lg.epa_per.values) / (cnt + 10), "ypa": (yds + 10 * lg.ypa.values) / (cnt + 10)}


def expected_qb(season: int, team: str, before_week: int) -> str | None:
    """Passer with the most attempts in the team's most recent game (live: override with --qb when it changes)."""
    weeks = data.last_n_weeks(season, team, before_week, 1)
    if not weeks:
        return None
    t = _t(season)
    t = t[(t.posteam == team) & (t.week == weeks[-1])]
    return None if t.empty else t.passer_player_id.value_counts().index[0]


def player_profiles(season: int, before_week: int, player_weeks: dict | None = None, n_games: int = 7) -> pd.DataFrame:
    """Each receiver's zone target distribution over his last N games played before `before_week`, shrunk to his
    position's league profile. Returns a frame indexed by receiver id with columns p0..p11 and n_targets."""
    t = _t(season)
    t = t[t.week < before_week]
    pos = data.positions(season)
    t = t.assign(pos=t.receiver_player_id.map(pos))
    # last N weeks in which the player was targeted OR played: use targeted weeks (snaps-only weeks add no zone info)
    wk = t.groupby("receiver_player_id").week.apply(lambda s: set(sorted(s.unique())[-n_games:]))
    keep = t.week.values == t.week.values  # all True
    if len(wk):
        allowed = t.receiver_player_id.map(wk)
        keep = np.array([w in a for w, a in zip(t.week.values, allowed.values)])
    t = t[keep]
    cnt = t.groupby(["receiver_player_id", "zone"]).size().unstack(fill_value=0).reindex(columns=range(NZ),
                                                                                        fill_value=0)
    pos_prof = t.groupby(["pos", "zone"]).size().unstack(fill_value=0).reindex(columns=range(NZ), fill_value=0)
    pos_prof = pos_prof.div(pos_prof.sum(axis=1).clip(lower=1), axis=0)
    league = cnt.sum(axis=0) / max(cnt.values.sum(), 1)
    prior = np.vstack([pos_prof.loc[pos.get(pid)].values if pos.get(pid) in pos_prof.index else league.values
                       for pid in cnt.index])
    n = cnt.sum(axis=1).values[:, None].astype(float)
    prof = (cnt.values + K_PLAYER * prior) / (n + K_PLAYER)
    out = pd.DataFrame(prof, index=cnt.index, columns=[f"p{z}" for z in range(NZ)])
    out["n_targets"] = n[:, 0]
    return out


def weather_factor(wind_mph: float | None, freezing_precip: bool, params: dict) -> np.ndarray:
    """Per-zone multiplier on the defense weakness term (1.0 = no change). Factors are measured, see params."""
    f = np.ones(NZ)
    w = params.get("weather", {})
    if wind_mph is not None and np.isfinite(wind_mph) and wind_mph >= w.get("wind_mph", 15):
        f *= np.array(w["wind_by_depth"])[DEPTH_OF]
    if freezing_precip:
        f *= np.array(w["freeze_by_depth"])[DEPTH_OF]
    return f


def overlap(profile: np.ndarray, qb_rel: np.ndarray, weakness: np.ndarray, wfac: np.ndarray | None = None) -> dict:
    """Zone Overlap & Mismatch Score = sum_z player_share_z x QB_rel_z x weakness_z (1.0 = league-neutral).
    qb_fit = sum_z player_share_z x QB_rel_z (does this QB throw where this player catches?);
    def_fit = the target-weighted weakness the player will meet; deep_part = share of the score from 10+ yd zones."""
    wk = weakness * (wfac if wfac is not None else 1.0)
    terms = profile * qb_rel * wk
    qb_fit = float((profile * qb_rel).sum())
    score = float(terms.sum())
    top = int(np.argmax(terms))
    return {"mismatch": score, "qb_fit": qb_fit, "def_fit": score / max(qb_fit, 1e-6),
            "deep_part": float(terms[DEPTH_OF >= 2].sum() / max(score, 1e-6)), "top_zone": ZONES[top],
            "terms": terms}
