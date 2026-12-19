"""Receiver production redistribution: who gets the ball, why, and whether it is predictable.

Research module (projection_ready = False). Built for the 2026-12-15 Evans/Samuel "seesaw" mission
(research/receiver_seesaw_2026-12-15/). It reuses the repo's data loaders and does not project games:
projections stay in sim_v7 (with ``--personnel`` scenarios). What it adds:

* ``receiver_game_ledger``: per receiver per game usage from nflverse pbp + FTN charting
  (first read, catchable, screen, motion, play action, blitz), with routes ESTIMATED from snaps.
* ``defense_profile``: what a defense allowed BEFORE a given week, by receiver position, throw depth and
  throw side, raw and opponent-adjusted (EPA/target relative to what the same offenses did elsewhere).
* ``compatibility``: a receiver's prior target mix (depth x side) dotted with the defense's adjusted
  EPA/target in those cells. This is the only measurable stand-in for "alignment/route vulnerability":
  2026 has no alignment or route data (nflverse participation 2026 is not published).
* league-wide tests of the competing hypotheses with a chronological holdout (dev 2024-2025, held-out 2026).

Every pregame quantity uses only weeks strictly before the game. Throw side (pass_location) is where the
ball went, NOT where the receiver lined up; nothing here claims alignment.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NFLV = ROOT / "data" / "historical" / "nflverse"

DEPTHS = ("behind", "short", "inter", "deep")       # air yards <0, 0-9, 10-19, 20+
SIDES = ("left", "middle", "right")
SHRINK_TARGETS = 30.0                                # pseudo-targets of league-average (0 adjusted EPA) per cell


def depth_bucket(air):
    if air is None or (isinstance(air, float) and math.isnan(air)):
        return None
    if air < 0:
        return "behind"
    if air < 10:
        return "short"
    if air < 20:
        return "inter"
    return "deep"


# --------------------------------------------------------------------------------------------- loading
def _pbp_path(season: int) -> Path | None:
    if season == 2024:
        return NFLV / "play_by_play_2024.parquet"
    p = NFLV / f"pbp_{season}.parquet"
    return p if p.exists() else None


def load_pbp(season: int) -> pd.DataFrame:
    if season >= 2026:
        from postgame_review.pbp_log import load_season
        p = load_season(season)
    else:
        p = pd.read_parquet(_pbp_path(season))
    if "season_type" in p.columns:
        p = p[p.season_type == "REG"]
    return p


def _ftn(season: int) -> pd.DataFrame | None:
    if season == 2026:
        cands = sorted(NFLV.glob("ftn_charting_2026_pulled_*.parquet"))
        f = cands[-1] if cands else NFLV / "charting" / "ftn_charting_2026.parquet"
    else:
        f = NFLV / "charting" / f"ftn_charting_{season}.parquet"
    if not f.exists():
        return None
    x = pd.read_parquet(f)
    keep = ["nflverse_game_id", "nflverse_play_id", "read_thrown", "is_catchable_ball", "is_contested_ball", "is_drop",
            "is_screen_pass", "is_motion", "is_play_action", "n_blitzers", "n_pass_rushers", "is_qb_out_of_pocket"]
    x = x[[c for c in keep if c in x.columns]].rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
    x["play_id"] = x.play_id.astype(float)
    return x.drop_duplicates(["game_id", "play_id"])


def positions() -> dict:
    """gsis -> position from every roster file we have (newest wins)."""
    pos = {}
    for f in ["ros_2025.parquet", "ros_2026.parquet", "roster_weekly_2026.parquet"]:
        p = NFLV / f
        if p.exists():
            r = pd.read_parquet(p, columns=["gsis_id", "position"]).dropna()
            pos.update(dict(zip(r.gsis_id, r.position)))
    return pos


def targets(season: int, pbp: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per targeted pass (sacks/spikes excluded, two-point tries excluded), FTN joined."""
    p = load_pbp(season) if pbp is None else pbp
    t = p[(p.pass_attempt == 1) & (p.sack != 1) & p.receiver_player_id.notna()
          & (p.get("two_point_attempt", 0).fillna(0) != 1)].copy()
    t["play_id"] = t.play_id.astype(float)
    f = _ftn(season)
    if f is not None:
        t = t.merge(f, on=["game_id", "play_id"], how="left")
    t["depth"] = t.air_yards.map(depth_bucket)
    t["side"] = t.pass_location
    t["yds"] = t.receiving_yards.fillna(0.0) if "receiving_yards" in t else t.yards_gained.where(t.complete_pass == 1, 0)
    t["pos"] = t.receiver_player_id.map(positions()).fillna("UNK")
    t.loc[t.pos.isin(["FB"]), "pos"] = "RB"
    t["season"] = season
    t["explosive"] = (t.yds >= 20).astype(int)
    t["success"] = (t.epa > 0).astype(int)
    t["fd"] = ((t.complete_pass == 1) & (t.first_down == 1)).astype(int)
    return t


def snaps(season: int) -> pd.DataFrame:
    """Offensive snaps keyed by gsis where the pfr id maps, else by name."""
    if season == 2026:
        cands = sorted(NFLV.glob("snaps_2026_pulled_*.parquet"))
        f = cands[-1] if cands else NFLV / "snaps_2026.parquet"
    elif season == 2024:
        f = NFLV / "snap_counts_2024.parquet"
    else:
        f = NFLV / f"snaps_{season}.parquet"
    s = pd.read_parquet(f)
    s = s[s.game_type == "REG"]
    idmap = {}
    for rf in ["ros_2025.parquet", "ros_2026.parquet", "roster_weekly_2026.parquet"]:
        p = NFLV / rf
        if p.exists():
            r = pd.read_parquet(p, columns=["gsis_id", "pfr_id"]).dropna()
            idmap.update(dict(zip(r.pfr_id, r.gsis_id)))
    s["gsis"] = s.pfr_player_id.map(idmap)
    return s[["game_id", "week", "team", "player", "gsis", "position", "offense_snaps", "offense_pct"]]


# --------------------------------------------------------------------------------------------- ledger
def _first_read(x):
    return x.astype(str).eq("1")


def receiver_game_ledger(t: pd.DataFrame, p: pd.DataFrame, sn: pd.DataFrame, team: str, game_ids) -> pd.DataFrame:
    """Per receiver per game usage for ``team``. Routes are an ESTIMATE: snap share x team dropbacks."""
    rows = []
    for gid in game_ids:
        g = t[(t.game_id == gid) & (t.posteam == team)]
        plays = p[(p.game_id == gid) & (p.posteam == team)]
        dropbacks = int((plays.qb_dropback == 1).sum())
        team_tgt = len(g)
        team_yds = float(g.yds.sum())
        team_air = float(g.air_yards.clip(lower=-99).fillna(0).sum())
        fr_team = int(_first_read(g.read_thrown).sum()) if "read_thrown" in g else None
        sg = sn[(sn.game_id == gid) & (sn.team == team)]
        for rid, r in g.groupby("receiver_player_id"):
            name = r.receiver_player_name.iloc[0]
            srow = sg[sg.gsis == rid]
            pct = float(srow.offense_pct.iloc[0]) if len(srow) else None
            snaps_n = int(srow.offense_snaps.iloc[0]) if len(srow) else None
            routes_est = round(pct * dropbacks, 1) if pct is not None else None
            comp = r[r.complete_pass == 1]
            yds = float(r.yds.sum())
            lg = float(comp.yds.max()) if len(comp) else 0.0
            air = float(r.air_yards.fillna(0).sum())
            fr = int(_first_read(r.read_thrown).sum()) if "read_thrown" in r else None
            lead = r.score_differential
            rows.append(dict(
                game_id=gid, week=int(r.week.iloc[0]), player_id=rid, player=name, pos=r.pos.iloc[0],
                snaps=snaps_n, snap_pct=pct, team_dropbacks=dropbacks, routes_est=routes_est,
                targets=len(r), target_share=round(len(r) / team_tgt, 3) if team_tgt else None,
                first_read_targets=fr, first_read_share=round(fr / fr_team, 3) if fr_team else None,
                tprr_est=round(len(r) / routes_est, 3) if routes_est else None,
                rec=int(len(comp)), yds=yds, yds_share=round(yds / team_yds, 3) if team_yds else None,
                air_yards=air, air_share=round(air / team_air, 3) if team_air else None,
                adot=round(float(r.air_yards.mean()), 1) if r.air_yards.notna().any() else None,
                yac=float(comp.yards_after_catch.fillna(0).sum()),
                yprr_est=round(yds / routes_est, 2) if routes_est else None,
                ypt=round(yds / len(r), 2),
                catchable_pct=round(float(r.is_catchable_ball.fillna(False).astype(bool).mean()), 3) if "is_catchable_ball" in r else None,
                contested=int(r.is_contested_ball.fillna(False).astype(bool).sum()) if "is_contested_ball" in r else None,
                drops=int(r.is_drop.fillna(False).astype(bool).sum()) if "is_drop" in r else None,
                long=lg, yds_ex_long=yds - lg,
                first_downs=int(r.fd.sum()),
                third_down_tgts=int((r.down == 3).sum()),
                rz_tgts=int((r.yardline_100 <= 20).sum()),
                tgts_q1=int((r.qtr == 1).sum()), tgts_q2=int((r.qtr == 2).sum()),
                tgts_q3=int((r.qtr == 3).sum()), tgts_q4=int((r.qtr >= 4).sum()),
                tgts_leading=int((lead > 0).sum()), tgts_tied=int((lead == 0).sum()), tgts_trailing=int((lead < 0).sum()),
                screen_tgts=int(r.is_screen_pass.fillna(False).astype(bool).sum()) if "is_screen_pass" in r else None,
                motion_tgts=int(r.is_motion.fillna(False).astype(bool).sum()) if "is_motion" in r else None,
                pa_tgts=int(r.is_play_action.fillna(False).astype(bool).sum()) if "is_play_action" in r else None,
                blitz_tgts=int((r.n_blitzers.fillna(0) > 0).sum()) if "n_blitzers" in r else None,
                deep_tgts=int((r.depth == "deep").sum()), inter_tgts=int((r.depth == "inter").sum()),
                short_tgts=int((r.depth == "short").sum()), behind_tgts=int((r.depth == "behind").sum()),
                left_tgts=int((r.side == "left").sum()), middle_tgts=int((r.side == "middle").sum()),
                right_tgts=int((r.side == "right").sum()),
                designed_tgts=int(r.read_thrown.astype(str).eq("DES").sum()) if "read_thrown" in r else None,
                second_plus_read_tgts=int(r.read_thrown.astype(str).isin(["2", "3", "4", "5"]).sum()) if "read_thrown" in r else None,
                checkdown_tgts=int(r.read_thrown.astype(str).eq("CHK").sum()) if "read_thrown" in r else None,
                scramble_drill_tgts=int(r.read_thrown.astype(str).eq("SD").sum()) if "read_thrown" in r else None,
                passers=",".join(sorted(r.passer_player_name.dropna().unique())),
            ))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------------- defense
def _offense_expectation(t: pd.DataFrame, before_week: int) -> pd.DataFrame:
    """Per offense x cell EPA/target and YPT over prior weeks (used to opponent-adjust a defense)."""
    prior = t[t.week < before_week]
    return prior.groupby(["posteam", "depth", "side"]).agg(o_epa=("epa", "mean"), o_ypt=("yds", "mean"), o_n=("epa", "size")).reset_index()


def defense_cells(t: pd.DataFrame, defense: str, before_week: int, last_n: int | None = None,
                  pos: tuple = ("WR", "TE", "RB")) -> pd.DataFrame:
    """Adjusted EPA/target allowed by ``defense`` in each depth x side cell, prior weeks only.

    Adjustment: each target's EPA minus the same offense's EPA/target in that cell in its OTHER prior games
    (games not against this defense). Shrunk toward 0 with SHRINK_TARGETS pseudo-targets.
    """
    prior = t[(t.week < before_week)]
    d = prior[(prior.defteam == defense) & prior.pos.isin(pos) & prior.depth.notna() & prior.side.notna()]
    if last_n:
        wk = sorted(d.week.unique())[-last_n:]
        d = d[d.week.isin(wk)]
    other = prior[prior.defteam != defense]
    oe = other.groupby(["posteam", "depth", "side"]).epa.mean().rename("o_epa").reset_index()
    lg = other.groupby(["depth", "side"]).epa.mean().rename("lg_epa").reset_index()
    d = d.merge(oe, on=["posteam", "depth", "side"], how="left").merge(lg, on=["depth", "side"], how="left")
    d["o_epa"] = d.o_epa.fillna(d.lg_epa)
    d["adj"] = d.epa - d.o_epa
    g = d.groupby(["depth", "side"]).agg(n=("adj", "size"), adj_sum=("adj", "sum"), epa=("epa", "mean"), ypt=("yds", "mean")).reset_index()
    g["adj_epa"] = g.adj_sum / (g.n + SHRINK_TARGETS)
    return g.drop(columns="adj_sum")


def defense_profile(t: pd.DataFrame, defense: str, before_week: int, last_n: int | None = None) -> dict:
    prior = t[t.week < before_week]
    d = prior[prior.defteam == defense]
    if last_n:
        wk = sorted(d.week.unique())[-last_n:]
        d = d[d.week.isin(wk)]
    games = d.game_id.nunique()
    other = prior[prior.defteam != defense]

    def block(x, ref):
        if len(x) == 0:
            return {"targets": 0}
        return {"targets": int(len(x)), "tgt_per_game": round(len(x) / max(games, 1), 2),
                "rec_per_game": round(float((x.complete_pass == 1).sum()) / max(games, 1), 2),
                "yds_per_game": round(float(x.yds.sum()) / max(games, 1), 1),
                "ypt": round(float(x.yds.mean()), 2), "ypt_league": round(float(ref.yds.mean()), 2) if len(ref) else None,
                "epa_per_tgt": round(float(x.epa.mean()), 3), "epa_league": round(float(ref.epa.mean()), 3) if len(ref) else None,
                "success": round(float(x.success.mean()), 3), "explosive_rate": round(float(x.explosive.mean()), 3),
                "first_down_rate": round(float(x.fd.mean()), 3)}

    out = {"defense": defense, "before_week": before_week, "window": f"last{last_n}" if last_n else "season", "games": int(games),
           "weeks": sorted(int(w) for w in d.week.unique())}
    out["by_pos"] = {ps: block(d[d.pos == ps], other[other.pos == ps]) for ps in ("WR", "TE", "RB")}
    out["by_depth"] = {dp: block(d[d.depth == dp], other[other.depth == dp]) for dp in DEPTHS}
    out["by_side_wr"] = {sd: block(d[(d.side == sd) & (d.pos == "WR")], other[(other.side == sd) & (other.pos == "WR")]) for sd in SIDES}
    if "is_screen_pass" in d:
        sc = d.is_screen_pass.fillna(False).astype(bool)
        osc = other.is_screen_pass.fillna(False).astype(bool)
        out["screens"] = block(d[sc], other[osc])
    if "n_blitzers" in d:
        db = prior[(prior.defteam == defense)]
        if last_n:
            db = db[db.week.isin(out["weeks"])]
        out["blitz_rate_on_targets"] = round(float((db.n_blitzers.fillna(0) > 0).mean()), 3)
        out["blitz_rate_league"] = round(float((other.n_blitzers.fillna(0) > 0).mean()), 3)
    cells = defense_cells(t, defense, before_week, last_n)
    out["cells_adj_epa"] = {f"{r.depth}_{r.side}": {"n": int(r.n), "adj_epa": round(float(r.adj_epa), 3), "ypt": round(float(r.ypt), 2)}
                            for r in cells.itertuples()}
    return out


# --------------------------------------------------------------------------------------------- receiver mix
def receiver_mix(t: pd.DataFrame, player_id: str, before_week: int, season: int | None = None) -> dict:
    """Prior target distribution over depth x side cells (weights sum to 1) plus profile numbers."""
    x = t[(t.receiver_player_id == player_id) & (t.week < before_week) & t.depth.notna() & t.side.notna()]
    if season is not None:
        x = x[x.season == season]
    if len(x) == 0:
        return {"n": 0, "w": {}}
    w = (x.groupby(["depth", "side"]).size() / len(x)).to_dict()
    comp = x[x.complete_pass == 1]
    prof = {"n": int(len(x)), "w": {f"{d}_{s}": round(v, 4) for (d, s), v in w.items()},
            "adot": round(float(x.air_yards.mean()), 2), "deep_share": round(float((x.depth == "deep").mean()), 3),
            "behind_share": round(float((x.depth == "behind").mean()), 3),
            "middle_share": round(float((x.side == "middle").mean()), 3),
            "yac_per_rec": round(float(comp.yards_after_catch.fillna(0).mean()), 2) if len(comp) else None,
            "ypt": round(float(x.yds.mean()), 2)}
    if "is_screen_pass" in x:
        prof["screen_share"] = round(float(x.is_screen_pass.fillna(False).astype(bool).mean()), 3)
    if "is_contested_ball" in x:
        prof["contested_share"] = round(float(x.is_contested_ball.fillna(False).astype(bool).mean()), 3)
    return prof


def archetype(prof: dict, pos: str) -> str:
    """Depth/YAC-defined archetype. Alignment-based labels (slot/outside) are NOT available for 2026."""
    if not prof or prof.get("n", 0) < 10:
        return "insufficient_sample"
    if pos == "RB":
        return "backfield_receiver"
    if pos == "TE":
        return "seam_te" if prof["adot"] >= 8 and prof["middle_share"] >= 0.30 else "short_te"
    if (prof.get("screen_share") or 0) >= 0.15 or (prof["adot"] < 6 and (prof.get("yac_per_rec") or 0) >= 6):
        return "yac_screen"
    if prof["adot"] >= 12.5 and prof["deep_share"] >= 0.18:
        return "vertical"
    if (prof.get("contested_share") or 0) >= 0.18:
        return "contested_catch"
    return "intermediate_possession"


def compatibility(mix: dict, cells: pd.DataFrame | dict) -> float | None:
    """sum_cell w(cell) * adjusted EPA/target the defense allowed in that cell (0 where unseen)."""
    if not mix or not mix.get("w"):
        return None
    if isinstance(cells, pd.DataFrame):
        cm = {f"{r.depth}_{r.side}": float(r.adj_epa) for r in cells.itertuples()}
    else:
        cm = {k: v["adj_epa"] if isinstance(v, dict) else v for k, v in cells.items()}
    return round(sum(w * cm.get(k, 0.0) for k, w in mix["w"].items()), 4)


# --------------------------------------------------------------------------------------------- redistribution
def redistribute(base_shares: dict, removed: dict, transfer: dict | None = None) -> dict:
    """Re-allocate target share when players are out or limited, without double counting.

    base_shares: {player: share} for everyone who normally gets targets (sums to <= 1; remainder = 'other').
    removed: {player: fraction of his share that is vacated} (1.0 = inactive, 0.3 = 30% workload cut).
    transfer: optional {player: relative weight} for who absorbs vacated share (default: proportional to
    the remaining share). Returns new shares that sum to the same total as base_shares (team targets unchanged).
    """
    total = sum(base_shares.values())
    vac = sum(base_shares[p] * f for p, f in removed.items() if p in base_shares)
    kept = {p: s * (1 - removed.get(p, 0.0)) for p, s in base_shares.items()}
    recips = {p: s for p, s in kept.items() if removed.get(p, 0.0) == 0.0}
    if transfer:
        recips = {p: transfer.get(p, 0.0) * recips[p] for p in recips}
    tot_w = sum(recips.values())
    out = dict(kept)
    if tot_w > 0:
        for p, w in recips.items():
            out[p] += vac * w / tot_w
    assert abs(sum(out.values()) - total) < 1e-9 or tot_w == 0
    return {p: round(v, 4) for p, v in out.items()}


@dataclass
class FitResult:
    coef: dict
    n_dev: int
    n_eval: int
    mae_base: float
    mae_model: float
    ci_delta: tuple

    def as_dict(self):
        return {"coef": self.coef, "n_dev": self.n_dev, "n_eval": self.n_eval, "mae_base": round(self.mae_base, 4),
                "mae_model": round(self.mae_model, 4), "delta_mae": round(self.mae_model - self.mae_base, 4),
                "delta_ci95": [round(self.ci_delta[0], 4), round(self.ci_delta[1], 4)],
                "improves": bool(self.ci_delta[1] < 0)}


def ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(X, y, rcond=None)[0]


def paired_bootstrap_ci(err_a: np.ndarray, err_b: np.ndarray, groups: np.ndarray, n: int = 2000, seed: int = 7) -> tuple:
    """95% CI of mean(err_b - err_a) resampling whole games (groups)."""
    rng = np.random.default_rng(seed)
    diff = err_b - err_a
    ug = np.unique(groups)
    idx = {g: np.where(groups == g)[0] for g in ug}
    stats = []
    for _ in range(n):
        pick = rng.choice(ug, size=len(ug), replace=True)
        ii = np.concatenate([idx[g] for g in pick])
        stats.append(diff[ii].mean())
    return float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))


def dumps(obj) -> str:
    def conv(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return None if math.isnan(o) else float(o)
        if isinstance(o, (pd.Timestamp,)):
            return o.isoformat()
        raise TypeError(type(o))
    return json.dumps(obj, indent=1, default=conv, sort_keys=False)
