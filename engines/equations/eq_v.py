"""Equation V: evidence-conditioned returning-player workload scenarios.

Two separate questions, never merged into one number:
  A  medical availability   P(active | report status, final practice status, games missed, position)
  B  workload given active  ratio r = (return-game usage) / (pre-absence baseline usage) for
                            snaps (offense snap share), carries (share of team designed runs), targets (share of team
                            targets), 3rd-down usage (share of team 3rd-down pass/run plays with the player as
                            target or ball carrier) and goal-line work (same, plays snapped inside the 5).
     Scenario distribution for r: empirical-Bayes mixture of the evidence cell's observed ratios (weight n/(n+k)) and
     the pooled ratios. Evidence cell = games missed (1 / 2-3 / 4+) x final practice status (Full / Limited / DNP /
     not listed) x position group (RB / pass catcher).
Routes run are NOT modelled: per-player routes need participation data, and nflverse has not published 2026
participation (HTTP 404, PR #188), so routes fail closed as UNAVAILABLE. OPT-IN only.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from . import common as CM

SNAPS = {2024: "data/historical/nflverse/snap_counts_2024.parquet",
         2025: "data/historical/nflverse/snaps_2025.parquet",
         2026: "data/historical/nflverse/snaps_2026_w1_12_pulled_20261201T1507Z.parquet"}
INJ = {2024: "data/historical/nflverse/injuries/injuries_2024_pulled_20261113T0717Z.parquet",
       2025: "data/historical/nflverse/injuries_2025.parquet",
       2026: "data/historical/nflverse/injuries/injuries_2026_pulled_20261113T0526Z.parquet"}
INJ_MAX_WEEK = {2024: 18, 2025: 18, 2026: 10}   # 2026 report file stops at week 10; later weeks fail closed
METRICS = ("snap", "carry", "target", "third", "goal")
MIN_BASE = {"snap": 0.25, "carry": 0.15, "target": 0.10, "third": 0.08, "goal": 0.15}
PRACTICE = {"Full Participation in Practice": "FP", "Limited Participation in Practice": "LP",
            "Did Not Participate In Practice": "DNP"}


def _usage(season: int) -> pd.DataFrame:
    """Per player x team-game usage: snap share and the four play shares, for skill players."""
    s = pd.read_parquet(os.path.join(CM.REPO, SNAPS[season]))
    s = s[(s.game_type == "REG") & s.position.isin(["WR", "TE", "RB", "FB"])]
    m = CM.pfr_to_gsis()
    s["player_id"] = s.pfr_player_id.map(m)
    s = s.dropna(subset=["player_id"])
    s = s[["season", "week", "game_id", "team", "player_id", "position", "offense_pct"]].rename(columns={"offense_pct": "snap"})
    p = CM.load_pbp()
    p = p[p.season == season]
    plays = p[((p.pass_attempt == 1) & (p.sack != 1)) | ((p.rush_attempt == 1) & (p.qb_scramble.fillna(0) == 0))].copy()
    plays["who"] = plays.receiver_player_id.where(plays.pass_attempt == 1, plays.rusher_player_id)
    plays["is_run"] = (plays.rush_attempt == 1).astype(int)
    plays["is_tgt"] = (plays.pass_attempt == 1).astype(int)
    plays["is_3rd"] = (plays.down == 3).astype(int)
    plays["is_gl"] = (plays.yardline_100 <= 5).astype(int)
    team = plays.groupby(["game_id", "posteam"]).agg(T_run=("is_run", "sum"), T_tgt=("is_tgt", "sum"),
                                                      T_3rd=("is_3rd", "sum"), T_gl=("is_gl", "sum")).reset_index()
    pl = plays.dropna(subset=["who"]).groupby(["game_id", "posteam", "who"]).agg(
        run=("is_run", "sum"), tgt=("is_tgt", "sum"), third=("is_3rd", "sum"), gl=("is_gl", "sum")).reset_index()
    s = s.merge(team, left_on=["game_id", "team"], right_on=["game_id", "posteam"], how="left").drop(columns="posteam")
    s = s.merge(pl, left_on=["game_id", "team", "player_id"], right_on=["game_id", "posteam", "who"], how="left").drop(columns=["posteam", "who"])
    for c in ("run", "tgt", "third", "gl"):
        s[c] = s[c].fillna(0)
    s["carry"] = s.run / s.T_run.clip(lower=1)
    s["target"] = s.tgt / s.T_tgt.clip(lower=1)
    s["third"] = s.third / s.T_3rd.clip(lower=1)
    s["goal"] = np.where(s.T_gl > 0, s.gl / s.T_gl.clip(lower=1), np.nan)
    return s


def _team_games(season: int) -> pd.DataFrame:
    g = CM.load_games()
    g = g[(g.season == season) & (g.game_type == "REG") & g.result.notna()]
    a = pd.concat([g[["game_id", "week", "home_team"]].rename(columns={"home_team": "team"}),
                   g[["game_id", "week", "away_team"]].rename(columns={"away_team": "team"})])
    return a.sort_values(["team", "week"])


def _inj(season: int) -> pd.DataFrame:
    i = pd.read_parquet(os.path.join(CM.REPO, INJ[season]))
    i = i[i.game_type == "REG"][["week", "team", "gsis_id", "report_status", "practice_status", "report_primary_injury"]]
    i["prac"] = i.practice_status.map(PRACTICE).fillna("NL")
    i["status"] = i.report_status.fillna("None")
    i = i.drop_duplicates(["week", "gsis_id"], keep="last").rename(columns={"gsis_id": "player_id"})
    return i


def return_events(season: int) -> pd.DataFrame:
    """Return games: the player missed >= 1 consecutive team games after >= 2 played games with a baseline snap share
    >= MIN_BASE['snap'], and is active again. Baseline = mean of the last up-to-4 played games before the absence."""
    u = _usage(season)
    tg = _team_games(season)
    inj = _inj(season)
    out = []
    for (pid, team), x in u.groupby(["player_id", "team"]):
        sched = tg[tg.team == team].reset_index(drop=True)
        played = set(x.game_id)
        x = x.set_index("game_id")
        hist = []
        miss = 0
        for gi, row in sched.iterrows():
            if row.game_id in played:
                if miss > 0 and len(hist) >= 2:
                    base = pd.DataFrame(hist[-4:])
                    ev = {"season": season, "week": int(row.week), "game_id": row.game_id, "team": team,
                          "player_id": pid, "pos": "RB" if x.loc[row.game_id, "position"] in ("RB", "FB") else "PC",
                          "missed": miss}
                    for mtr in METRICS:
                        ev[f"base_{mtr}"] = float(base[mtr].mean())
                        ev[f"y_{mtr}"] = float(x.loc[row.game_id, mtr]) if x.loc[row.game_id, mtr] == x.loc[row.game_id, mtr] else np.nan
                    out.append(ev)
                hist.append(x.loc[row.game_id, list(METRICS)].to_dict())
                miss = 0
            elif hist:
                miss += 1
    ev = pd.DataFrame(out)
    if ev.empty:
        return ev
    ev = ev[ev.base_snap >= MIN_BASE["snap"]]
    ev = ev.merge(inj[["week", "player_id", "prac", "status", "report_primary_injury"]], on=["week", "player_id"], how="left")
    ev["prac"] = ev.prac.fillna("NL")
    ev["status"] = ev.status.fillna("None")
    ev["evidence_ok"] = ev.week <= INJ_MAX_WEEK[season]
    ev["miss_b"] = pd.cut(ev.missed, [0, 1, 3, 99], labels=["1", "2-3", "4+"]).astype(str)
    ev["cell"] = ev.miss_b + "|" + ev.prac + "|" + ev.pos
    return ev.reset_index(drop=True)


def availability_rows(season: int) -> pd.DataFrame:
    """Medical availability: skill players on the week's report with a game status; outcome = played (any offense snap)."""
    u = _usage(season)
    inj = _inj(season)
    inj = inj[inj.status.isin(["Questionable", "Doubtful", "Out"]) & (inj.week <= INJ_MAX_WEEK[season])]
    pos = CM.positions()
    inj = inj[inj.player_id.map(pos).isin(["WR", "TE", "RB", "FB"])]
    played = set(zip(u.week, u.player_id))
    inj["y"] = [int((w, p) in played) for w, p in zip(inj.week, inj.player_id)]
    # games already missed in a row before this week (team schedule)
    tg = _team_games(season)
    up = u.groupby("player_id").week.apply(set).to_dict()
    def streak(pid, team, wk):
        wks = tg[(tg.team == team) & (tg.week < wk)].week.tolist()[::-1]
        s = 0
        for w in wks:
            if w in up.get(pid, set()):
                break
            s += 1
        return s if up.get(pid) and min(up[pid]) < wk else -1   # -1: no earlier game this season
    inj["streak"] = [streak(p, t, w) for p, t, w in zip(inj.player_id, inj.team, inj.week)]
    inj["streak_b"] = pd.cut(inj.streak, [-2, -1, 0, 1, 99], labels=["none", "0", "1", "2+"]).astype(str)
    inj["game_id"] = [f"{season}_{w:02d}_{t}" for w, t in zip(inj.week, inj.team)]
    inj["season"] = season
    return inj


# --------------------------------------------------------------------------------------------- model
def fit_workload(ev: pd.DataFrame, k: float) -> dict:
    """Cell tables of observed ratios (per metric) + pooled ratios; k = shrinkage pseudo-count."""
    model = {"k": k, "pooled": {}, "cells": {}}
    for mtr in METRICS:
        e = ev[(ev[f"base_{mtr}"] >= MIN_BASE[mtr]) & ev[f"y_{mtr}"].notna()]
        r = (e[f"y_{mtr}"] / e[f"base_{mtr}"]).clip(0, 3)
        model["pooled"][mtr] = r.values.tolist()
        model["cells"][mtr] = {c: v.values.tolist() for c, v in r.groupby(e.cell)}
    return model


def predict_ratio(model: dict, mtr: str, cell: str, n: int, rng) -> np.ndarray:
    pooled = np.asarray(model["pooled"][mtr])
    cv = np.asarray(model["cells"][mtr].get(cell, []))
    w = len(cv) / (len(cv) + model["k"])
    draws = pooled[rng.integers(0, len(pooled), n)]
    if len(cv):
        draws = np.where(rng.random(n) < w, cv[rng.integers(0, len(cv), n)], draws)
    return draws


def fit_availability(av: pd.DataFrame, k: float) -> dict:
    st = av.groupby("status").y.agg(["sum", "size"])
    base = {s: float((r["sum"] + 1) / (r["size"] + 2)) for s, r in st.iterrows()}
    av = av.assign(cell=av.status + "|" + av.prac + "|" + av.streak_b)
    ce = av.groupby("cell").agg(s=("y", "sum"), n=("y", "size"), status=("status", "first"))
    cells = {c: float((r.s + k * base[r.status]) / (r.n + k)) for c, r in ce.iterrows()}
    return {"k": k, "status": base, "cells": cells}


def p_active(model: dict, status: str, prac: str, streak_b: str) -> float:
    return model["cells"].get(f"{status}|{prac}|{streak_b}", model["status"].get(status, 0.5))
