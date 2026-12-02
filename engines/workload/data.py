"""Per player-game usage table and return-from-absence events (Equation V inputs).

Sources (all nflverse, provenance next to each file):
  snaps     2023 data/historical/nflverse/workload/snap_counts_2023, 2024 snap_counts_2024, 2025 snaps_2025,
            2026 snaps_2026_w1_12_pulled_20261201T1507Z           (pfr ids -> gsis via weekly rosters)
  usage     play-by-play 2023 (pregame/.cache/pbp_2023.parquet, `python -m engines.spatial.charting fetch`), 2024-2026 via
            engines.spatial.data.PBP_FILES: targets, carries, 3rd/4th-down touches, goal-line (inside 5) carries
  injuries  nflverse injuries 2023-2026: final weekly report status (Out/Doubtful/Questionable) and practice status
  rosters   nflverse weekly rosters 2023-2026: status (ACT/RES/INA/...) and position
Only regular season.
"""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W = "data/historical/nflverse/workload"
SNAPS = {2023: f"{W}/snap_counts_2023.parquet", 2024: "data/historical/nflverse/snap_counts_2024.parquet",
         2025: "data/historical/nflverse/snaps_2025.parquet",
         2026: "data/historical/nflverse/snaps_2026_w1_12_pulled_20261201T1507Z.parquet"}
ROSTERS = {2023: f"{W}/roster_weekly_2023.parquet", 2024: f"{W}/roster_weekly_2024.parquet",
           2025: f"{W}/roster_weekly_2025.parquet",
           2026: "data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261201T1507Z.parquet"}
INJ = {2023: f"{W}/injuries_2023.parquet", 2024: f"{W}/injuries_2024.parquet", 2025: f"{W}/injuries_2025.parquet",
       2026: f"{W}/injuries_2026_pulled_20261202T1149Z.parquet"}
PBP_2023 = "pregame/.cache/pbp_2023.parquet"
SKILL = {"RB", "WR", "TE", "FB"}
PRACTICE = {"Full Participation in Practice": "FP", "Limited Participation in Practice": "LP",
            "Did Not Participate In Practice": "DNP"}
P_COLS = ["game_id", "season", "week", "game_date", "season_type", "posteam", "down", "yardline_100", "rush_attempt",
          "pass_attempt", "sack", "qb_scramble", "qb_kneel", "two_point_attempt", "rusher_player_id", "receiver_player_id"]


def _p(rel):
    return os.path.join(REPO, rel)


@lru_cache(None)
def rosters() -> pd.DataFrame:
    fr = []
    for s, f in ROSTERS.items():
        r = pd.read_parquet(_p(f), columns=["season", "week", "team", "gsis_id", "pfr_id", "full_name", "position",
                                             "status", "game_type"])
        fr.append(r[r.game_type.isin(["REG"]) | r.game_type.isna()])
    return pd.concat(fr, ignore_index=True)


@lru_cache(None)
def pbp() -> pd.DataFrame:
    from engines.spatial import data as SD
    fr = [pd.read_parquet(_p(PBP_2023), columns=P_COLS)]
    for s, f in SD.PBP_FILES.items():
        fr.append(pd.read_parquet(_p(f), columns=P_COLS))
    p = pd.concat(fr, ignore_index=True)
    p = p[(p.season_type == "REG") & (p.two_point_attempt != 1)]
    p["game_date"] = p.game_date.astype(str)
    return p


@lru_cache(None)
def team_games() -> pd.DataFrame:
    p = pbp()
    g = p.groupby(["game_id", "posteam"]).agg(season=("season", "first"), week=("week", "first"),
                                              game_date=("game_date", "first")).reset_index()
    g = g.rename(columns={"posteam": "team"}).sort_values(["team", "season", "game_date"])
    g["team_game_no"] = g.groupby(["team", "season"]).cumcount()
    return g.reset_index(drop=True)


@lru_cache(None)
def usage() -> pd.DataFrame:
    """One row per (game, team, skill player who was on the 53 that week or recorded a snap)."""
    p = pbp()
    run = p[(p.rush_attempt == 1) & (p.qb_kneel != 1) & (p.qb_scramble != 1) & p.rusher_player_id.notna()]
    tgt = p[(p.pass_attempt == 1) & (p.sack != 1) & p.receiver_player_id.notna()]
    late = lambda d: d.down.isin([3, 4])
    c = run.groupby(["game_id", "posteam", "rusher_player_id"]).agg(car=("down", "size"),
                                                                    car_3d=("down", lambda d: d.isin([3, 4]).sum()))
    c["gl_car"] = run[run.yardline_100 <= 5].groupby(["game_id", "posteam", "rusher_player_id"]).size()
    c.index.names = ["game_id", "team", "gsis_id"]
    t = tgt.groupby(["game_id", "posteam", "receiver_player_id"]).agg(tgt=("down", "size"),
                                                                     tgt_3d=("down", lambda d: d.isin([3, 4]).sum()))
    t.index.names = ["game_id", "team", "gsis_id"]
    u = c.join(t, how="outer").fillna(0.0).reset_index()
    tot = pd.DataFrame({
        "team_car": run.groupby(["game_id", "posteam"]).size(),
        "team_tgt": tgt.groupby(["game_id", "posteam"]).size(),
        "team_3d": run[late(run)].groupby(["game_id", "posteam"]).size().add(
            tgt[late(tgt)].groupby(["game_id", "posteam"]).size(), fill_value=0),
        "team_gl": run[run.yardline_100 <= 5].groupby(["game_id", "posteam"]).size()}).fillna(0.0)
    tot.index.names = ["game_id", "team"]
    # snaps
    fr = []
    for s, f in SNAPS.items():
        sn = pd.read_parquet(_p(f), columns=["game_id", "season", "week", "game_type", "pfr_player_id", "team",
                                             "offense_snaps", "offense_pct", "position"])
        fr.append(sn[sn.game_type == "REG"])
    sn = pd.concat(fr, ignore_index=True)
    ids = rosters()[["pfr_id", "gsis_id"]].dropna().drop_duplicates("pfr_id")
    sn = sn.merge(ids, left_on="pfr_player_id", right_on="pfr_id", how="left")
    sn = sn[sn.gsis_id.notna()].groupby(["game_id", "team", "gsis_id"]).agg(
        offense_snaps=("offense_snaps", "sum"), offense_pct=("offense_pct", "max")).reset_index()
    out = sn.merge(u, on=["game_id", "team", "gsis_id"], how="outer")
    out[["offense_snaps", "offense_pct", "car", "car_3d", "gl_car", "tgt", "tgt_3d"]] = out[
        ["offense_snaps", "offense_pct", "car", "car_3d", "gl_car", "tgt", "tgt_3d"]].fillna(0.0)
    out = out.merge(tot.reset_index(), on=["game_id", "team"], how="left")
    tg = team_games()
    out = out.merge(tg, on=["game_id", "team"], how="inner")
    for a, b in (("car", "team_car"), ("tgt", "team_tgt"), ("gl_car", "team_gl")):
        out[f"{a}_sh"] = np.where(out[b] > 0, out[a] / out[b].clip(lower=1), np.nan)
    out["late_sh"] = np.where(out.team_3d > 0, (out.car_3d + out.tgt_3d) / out.team_3d.clip(lower=1), np.nan)
    out["snap_sh"] = out.offense_pct
    return out


@lru_cache(None)
def injuries() -> pd.DataFrame:
    fr = []
    for s, f in INJ.items():
        d = pd.read_parquet(_p(f), columns=["season", "week", "team", "gsis_id", "report_status", "practice_status",
                                            "report_primary_injury", "game_type"])
        fr.append(d[d.game_type == "REG"])
    d = pd.concat(fr, ignore_index=True)
    d["practice"] = d.practice_status.map(PRACTICE)
    return d.drop_duplicates(["season", "week", "team", "gsis_id"], keep="last")


METRICS = ("snap_sh", "car_sh", "tgt_sh", "late_sh", "gl_car_sh")


def _v(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else x


def events(min_base_snap=0.25, base_games=4) -> pd.DataFrame:
    """Return-from-absence candidates. For team game r of a skill player who played earlier this season (baseline
    snap share >= min_base_snap over his last <= base_games played games) and missed the previous k >= 1 team games
    with a documented reason (report Out/Doubtful, or roster RES/INA, in a missed week), and is not ruled out
    pregame for r (report != Out, roster status != RES/CUT/RET). Pregame evidence: k, practice status and report
    status for week r, whether the absence included a reserve (RES) stint, position. Outcomes: played (any offensive
    snap) and, if he played, usage ratios vs his baseline for snaps, carries, targets, 3rd/4th-down touches and
    goal-line carries."""
    U = usage()
    tg = team_games()
    R = rosters()
    pos = R.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").position
    rs = R.set_index(["season", "week", "team", "gsis_id"]).status
    rs = rs[~rs.index.duplicated(keep="last")]
    inj = injuries().set_index(["season", "week", "team", "gsis_id"])
    U = U[U.gsis_id.map(pos).isin(SKILL)]
    played = U[U.offense_snaps > 0]
    rows = []
    for (team, season), g in tg.groupby(["team", "season"]):
        g = g.sort_values("team_game_no")
        P = played[(played.team == team) & (played.season == season)].set_index(["gsis_id", "team_game_no"])
        if P.empty:
            continue
        by_p = {pid: sorted(set(d.index.get_level_values(1))) for pid, d in P.groupby(level=0)}
        weeks = g.week.tolist()
        gids = g.game_id.tolist()
        dates = g.game_date.tolist()
        n = len(g)
        for pid, games in by_p.items():
            gs = set(games)
            for r in range(1, n):
                if r in gs and (r - 1) in gs:
                    continue
                if (r - 1) in gs:
                    continue
                prev = [x for x in games if x < r]
                if not prev:
                    continue
                j = prev[-1]
                k = r - 1 - j
                if k < 1:
                    continue
                missed_weeks = weeks[j + 1:r]
                documented, res_stint = False, False
                for w in missed_weeks:
                    st = rs.get((season, w, team, pid))
                    rep = _v(inj.report_status.get((season, w, team, pid))) if (season, w, team, pid) in inj.index else None
                    if st in ("RES", "INA") or rep in ("Out", "Doubtful"):
                        documented = True
                    if st == "RES":
                        res_stint = True
                if not documented:
                    continue
                wr = weeks[r]
                st_r = rs.get((season, wr, team, pid))
                key = (season, wr, team, pid)
                rep_r = _v(inj.report_status.get(key)) if key in inj.index else None
                prac_r = _v(inj.practice.get(key)) if key in inj.index else None
                if rep_r == "Out" or st_r in ("RES", "CUT", "RET", "TRD", "TRC", None):
                    continue
                base = P.loc[pid].loc[prev[-base_games:]]
                if base.snap_sh.mean() < min_base_snap:
                    continue
                row = dict(season=season, week=wr, team=team, gsis_id=pid, game_id=gids[r], game_date=dates[r],
                           pos=pos.get(pid), k_missed=k, res_stint=res_stint, report=rep_r or "none",
                           practice=prac_r or ("none" if rep_r is None else "unknown"),
                           base_games=len(base), played=bool(r in gs), still_one_game_more=None)
                for m in METRICS:
                    row[f"base_{m}"] = float(base[m].mean()) if base[m].notna().any() else np.nan
                if r in gs:
                    a = P.loc[(pid, r)]
                    for m in METRICS:
                        row[f"act_{m}"] = float(a[m]) if pd.notna(a[m]) else np.nan
                else:
                    for m in METRICS:
                        row[f"act_{m}"] = 0.0
                rows.append(row)
    E = pd.DataFrame(rows)
    E["k_bin"] = pd.cut(E.k_missed, [0, 1, 3, 99], labels=["1", "2-3", "4+"]).astype(str)
    return E.sort_values(["game_date", "game_id"]).reset_index(drop=True)


def events_pending(season: int, week: int, min_base_snap=0.25, base_games=4) -> pd.DataFrame:
    """Same definition as events() for an upcoming week whose games are not in the play-by-play yet. A reserve-list
    player counts as a candidate only if that week's injury report lists him without an Out designation (i.e. he
    is practicing in his return window); the roster snapshot is the latest one before the week."""
    U = usage()
    tg = team_games()
    R = rosters()
    pos = R.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").position
    names = R.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name
    Rs = R[(R.season == season) & (R.week < week)]
    latest = Rs.sort_values("week").drop_duplicates(["team", "gsis_id"], keep="last").set_index(["team", "gsis_id"])
    rs = R.set_index(["season", "week", "team", "gsis_id"]).status
    rs = rs[~rs.index.duplicated(keep="last")]
    inj = injuries().set_index(["season", "week", "team", "gsis_id"])
    U = U[(U.season == season) & U.gsis_id.map(pos).isin(SKILL) & (U.offense_snaps > 0)]
    I0 = injuries()
    pub = set(map(tuple, I0[(I0.season == season) & (I0.week == week)][["season", "week", "team"]].drop_duplicates().values))
    rows = []
    for team, g in tg[tg.season == season].groupby("team"):
        g = g.sort_values("team_game_no")
        n = len(g)
        weeks = g.week.tolist()
        P = U[U.team == team].set_index(["gsis_id", "team_game_no"])
        for pid, d in P.groupby(level=0):
            games = sorted(d.index.get_level_values(1))
            j = games[-1]
            k = n - 1 - j
            if k < 1:
                continue
            documented = res_stint = False
            for w in weeks[j + 1:]:
                st = rs.get((season, w, team, pid))
                key = (season, w, team, pid)
                rep = _v(inj.report_status.get(key)) if key in inj.index else None
                documented |= st in ("RES", "INA") or rep in ("Out", "Doubtful")
                res_stint |= st == "RES"
            if not documented:
                continue
            key = (season, week, team, pid)
            rep_r = _v(inj.report_status.get(key)) if key in inj.index else None
            prac_r = _v(inj.practice.get(key)) if key in inj.index else None
            st_l = latest.status.get((team, pid)) if (team, pid) in latest.index else None
            if rep_r == "Out" or st_l in ("CUT", "RET", "TRD", "TRC", None):
                continue
            if st_l == "RES" and key not in inj.index:
                continue
            base = d.loc[pid].loc[games[-base_games:]]
            if base.snap_sh.mean() < min_base_snap:
                continue
            published = (season, week, team) in pub
            row = dict(season=season, week=week, team=team, gsis_id=pid, full_name=names.get(pid), game_id=None,
                       report_published=published,
                       game_date="9999-12-31", pos=pos.get(pid), k_missed=k, res_stint=res_stint,
                       report=rep_r or "none", practice=prac_r or ("none" if rep_r is None else "unknown"),
                       latest_roster_status=st_l, base_games=len(base), played=None)
            for m in METRICS:
                row[f"base_{m}"] = float(base[m].mean()) if base[m].notna().any() else np.nan
            rows.append(row)
    E = pd.DataFrame(rows)
    if len(E):
        E["k_bin"] = pd.cut(E.k_missed, [0, 1, 3, 99], labels=["1", "2-3", "4+"]).astype(str)
    return E
