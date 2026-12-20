"""Player opportunity intelligence (P1), point-in-time, rebuilt from nflverse play-by-play.

Per player and window (last 5 / last 10 team games, season): targets, receptions, receiving yards,
carries, rushing yards, combined yards, pass attempts/completions/yards, snap share, target share,
carry share, red-zone and third-down opportunities, stability (coefficient of variation) and
explosive-play dependence, plus a descriptive driver label (opportunity vs efficiency vs explosive).

Route participation is not available for 2026 (no free source); snap share is the stand-in and is
labeled as such. The driver label is descriptive and has NOT been validated as predictive.
"""
from __future__ import annotations

import glob
import os

import numpy as np
import pandas as pd

from analytics import pit_data

EXPLOSIVE_REC = 20
EXPLOSIVE_RUSH = 15
UNAVAILABLE = {"RES", "INA", "CUT", "RET", "TRD", "TRC", "EXE", "DEV"}


def _latest_roster():
    f = pit_data.latest("data/historical/nflverse/roster_weekly_2026_pulled_*.parquet")
    return pd.read_parquet(f, columns=["season", "week", "team", "position", "status", "full_name", "gsis_id", "pfr_id"]), f


def _latest_snaps():
    f = pit_data.latest("data/historical/nflverse/snaps_2026_pulled_*.parquet")
    return pd.read_parquet(f), f


def player_games(p: pd.DataFrame) -> pd.DataFrame:
    """One row per player x game with volume, yards, red-zone and third-down opportunities."""
    p = p[(p.get("two_point_attempt", 0).fillna(0) == 0)].copy() if "two_point_attempt" in p else p.copy()
    rz = p.yardline_100 <= 20
    third = p.down == 3
    tgt = p[(p["pass"].fillna(0) == 1) & p.receiver_player_id.notna()].copy()
    tgt["rec"] = tgt.complete_pass.fillna(0)
    tgt["ryd"] = tgt.receiving_yards.fillna(0)
    tgt["rz_t"] = rz[tgt.index]
    tgt["third_t"] = third[tgt.index]
    tgt["exp_rec_yds"] = np.where(tgt.ryd >= EXPLOSIVE_REC, tgt.ryd, 0)
    tgt["air"] = tgt.air_yards.fillna(0)
    r = tgt.groupby(["game_id", "posteam", "receiver_player_id"]).agg(
        targets=("rec", "size"), receptions=("rec", "sum"), rec_yds=("ryd", "sum"), rz_targets=("rz_t", "sum"),
        third_targets=("third_t", "sum"), exp_rec_yds=("exp_rec_yds", "sum"), air_yards=("air", "sum"),
        name=("receiver_player_name", "first")).reset_index().rename(columns={"receiver_player_id": "player_id"})
    ru = p[((p["rush"].fillna(0) == 1) | (p.qb_scramble.fillna(0) == 1)) & p.rusher_player_id.notna() & (p.qb_kneel.fillna(0) == 0)].copy()
    ru["yd"] = ru.rushing_yards.fillna(ru.yards_gained).fillna(0)
    ru["rz_c"] = rz[ru.index]
    ru["third_c"] = third[ru.index]
    ru["inside10"] = (ru.yardline_100 <= 10)
    ru["exp_rush_yds"] = np.where(ru.yd >= EXPLOSIVE_RUSH, ru.yd, 0)
    c = ru.groupby(["game_id", "posteam", "rusher_player_id"]).agg(
        carries=("yd", "size"), rush_yds=("yd", "sum"), rz_carries=("rz_c", "sum"), third_carries=("third_c", "sum"),
        inside10_carries=("inside10", "sum"), exp_rush_yds=("exp_rush_yds", "sum"),
        name_r=("rusher_player_name", "first")).reset_index().rename(columns={"rusher_player_id": "player_id"})
    pa = p[p.is_att & p.passer_player_id.notna()].copy()
    pa["cmp"] = pa.complete_pass.fillna(0)
    pa["pyd"] = pa.passing_yards.fillna(0)
    q = pa.groupby(["game_id", "posteam", "passer_player_id"]).agg(
        pass_att=("cmp", "size"), completions=("cmp", "sum"), pass_yds=("pyd", "sum"),
        name_p=("passer_player_name", "first")).reset_index().rename(columns={"passer_player_id": "player_id"})
    keys = ["game_id", "posteam", "player_id"]
    pg = r.merge(c, on=keys, how="outer").merge(q, on=keys, how="outer")
    pg["name"] = pg["name"].fillna(pg.pop("name_r")).fillna(pg.pop("name_p"))
    num = [x for x in pg.columns if x not in keys + ["name"]]
    pg[num] = pg[num].fillna(0)
    pg["combined_yds"] = pg.rec_yds + pg.rush_yds
    pg["opportunities"] = pg.targets + pg.carries
    team_t = pg.groupby(["game_id", "posteam"]).targets.transform("sum")
    team_c = pg.groupby(["game_id", "posteam"]).carries.transform("sum")
    team_rz = (pg.groupby(["game_id", "posteam"]).rz_targets.transform("sum")
               + pg.groupby(["game_id", "posteam"]).rz_carries.transform("sum"))
    pg["team_targets"], pg["team_carries"] = team_t, team_c
    pg["target_share"] = pg.targets / team_t.replace(0, np.nan)
    pg["carry_share"] = pg.carries / team_c.replace(0, np.nan)
    pg["rz_share"] = (pg.rz_targets + pg.rz_carries) / team_rz.replace(0, np.nan)
    meta = p.drop_duplicates("game_id")[["game_id", "kickoff_ts", "avail_ts", "season", "week"]]
    return pg.rename(columns={"posteam": "team"}).merge(meta, on="game_id", how="left")


def prepare(plays: pd.DataFrame, season: int) -> dict:
    pg = player_games(plays)
    roster, rfile = _latest_roster()
    snaps, sfile = _latest_snaps()
    pos = roster.sort_values("week").drop_duplicates("gsis_id", keep="last").set_index("gsis_id")
    pg["position"] = pg.player_id.map(pos["position"])
    pg["full_name"] = pg.player_id.map(pos["full_name"]).fillna(pg["name"])
    pg["pfr_id"] = pg.player_id.map(pos["pfr_id"])
    sn = snaps[["game_id", "pfr_player_id", "team", "offense_snaps", "offense_pct"]].rename(columns={"pfr_player_id": "pfr_id"})
    pg = pg.merge(sn.drop(columns=["team"]), on=["game_id", "pfr_id"], how="left")
    return {"player_games": pg, "roster": roster, "snaps": snaps,
            "team_games": plays.drop_duplicates(["game_id", "posteam"])[["game_id", "posteam", "kickoff_ts", "avail_ts", "season"]]
            .dropna(subset=["posteam"]).rename(columns={"posteam": "team"}),
            "sources": {"plays": "analytics.pit_data.plays_season", "roster_weekly": os.path.relpath(rfile, pit_data.REPO),
                        "snaps": os.path.relpath(sfile, pit_data.REPO)}}


def _window_stats(d: pd.DataFrame, team_games_n: int) -> dict:
    if d.empty:
        return {"games_played": 0}
    s = lambda c: round(float(d[c].mean()), 2)
    comb = d.combined_yds
    tot_yds = float(d.rec_yds.sum() + d.rush_yds.sum())
    exp_yds = float(d.exp_rec_yds.sum() + d.exp_rush_yds.sum())
    opp = float(d.opportunities.sum())
    out = {
        "games_played": int(len(d)), "team_games_in_window": int(team_games_n),
        "targets_pg": s("targets"), "receptions_pg": s("receptions"), "rec_yds_pg": s("rec_yds"),
        "carries_pg": s("carries"), "rush_yds_pg": s("rush_yds"), "combined_yds_pg": s("combined_yds"),
        "combined_yds_median": float(comb.median()),
        "pass_att_pg": s("pass_att"), "completions_pg": s("completions"), "pass_yds_pg": s("pass_yds"),
        "target_share": round(float(d.targets.sum() / d.team_targets.sum()), 3) if d.team_targets.sum() > 0 else None,
        "carry_share": round(float(d.carries.sum() / d.team_carries.sum()), 3) if d.team_carries.sum() > 0 else None,
        "rz_opps_pg": round(float((d.rz_targets + d.rz_carries).mean()), 2),
        "rz_share": round(float(d.rz_share.mean()), 3) if d.rz_share.notna().any() else None,
        "third_down_opps_pg": round(float((d.third_targets + d.third_carries).mean()), 2),
        "inside10_carries_pg": s("inside10_carries"),
        "air_yards_pg": s("air_yards"),
        "snap_share": round(float(d.offense_pct.mean()), 3) if d.offense_pct.notna().any() else None,
        "snap_share_kind": "offense snap % (nflverse/PFR); routes run not available for 2026",
        "yards_per_opportunity": round(tot_yds / opp, 2) if opp else None,
        "explosive_yards_share": round(exp_yds / tot_yds, 3) if tot_yds > 0 else None,
        "combined_yds_cv": round(float(comb.std(ddof=0) / comb.mean()), 3) if comb.mean() > 0 and len(d) >= 3 else None,
    }
    return out


def driver_label(recent: dict, base: dict) -> dict:
    """Is recent production (last 5) vs the season driven by volume, efficiency or explosive plays?"""
    if not recent.get("games_played") or not base.get("games_played"):
        return {"label": "insufficient", "validated": False}
    def per_game_opps(w):
        return (w["targets_pg"] or 0) + (w["carries_pg"] or 0)
    o_r, o_b = per_game_opps(recent), per_game_opps(base)
    e_r, e_b = recent.get("yards_per_opportunity"), base.get("yards_per_opportunity")
    if not o_b or not e_b or not o_r or not e_r:
        return {"label": "insufficient", "validated": False}
    lo, le = float(np.log(o_r / o_b)), float(np.log(e_r / e_b))
    exp_share = recent.get("explosive_yards_share") or 0
    med, mean = recent.get("combined_yds_median"), recent.get("combined_yds_pg")
    if exp_share >= 0.4 and mean and med is not None and med < 0.75 * mean:
        label = "explosive_play_dependent"
    elif abs(lo) >= abs(le):
        label = "opportunity_driven"
    else:
        label = "efficiency_driven"
    return {"label": label, "log_volume_change": round(lo, 3), "log_efficiency_change": round(le, 3),
            "explosive_yards_share_last5": exp_share,
            "rule": "explosive if >=40% of last-5 yards came on 20+ rec / 15+ rush plays and median game < 75% of mean; "
                    "else the larger of log(volume l5/season) and log(yards per opportunity l5/season)",
            "validated": False}


def redistribution(team: str, as_of, ctx: dict, season: int, unavailable_ids: set) -> list[dict]:
    """For each key player unavailable this week, how team target/carry share moved in past games he missed."""
    pg = ctx["player_games"]
    mine = pg[(pg.team == team) & (pg.avail_ts <= pd.Timestamp(as_of)) & (pg.season == season)]
    team_games = ctx["team_games"]
    tg = team_games[(team_games.team == team) & (team_games.avail_ts <= pd.Timestamp(as_of)) & (team_games.season == season)].game_id
    out = []
    for pid in unavailable_ids:
        d = mine[mine.player_id == pid]
        if d.empty:
            continue
        share = d.targets.sum() / max(1, mine[mine.game_id.isin(d.game_id)].targets.sum())
        cshare = d.carries.sum() / max(1, mine[mine.game_id.isin(d.game_id)].carries.sum())
        if share < 0.10 and cshare < 0.20:
            continue
        missed = sorted(set(tg) - set(d.game_id))
        with_g = sorted(set(d.game_id))
        def shares(games):
            x = mine[mine.game_id.isin(games)]
            if x.empty:
                return pd.DataFrame()
            agg = x.groupby(["player_id", "full_name", "position"], dropna=False)[["targets", "carries"]].sum()
            agg["tshare"] = agg.targets / max(1, x.targets.sum())
            agg["cshare"] = agg.carries / max(1, x.carries.sum())
            return agg
        a, b = shares(with_g), shares(missed)
        moves = []
        if not b.empty:
            j = a.join(b, how="outer", lsuffix="_with", rsuffix="_without").fillna(0)
            j["tshare_delta"] = j.tshare_without - j.tshare_with
            j["cshare_delta"] = j.cshare_without - j.cshare_with
            j = j.drop(index=[k for k in j.index if k[0] == pid], errors="ignore")
            j = j.reindex(j[["tshare_delta", "cshare_delta"]].abs().max(axis=1).sort_values(ascending=False).index).head(6)
            for k, v in j.iterrows():
                moves.append({"player_id": k[0], "name": k[1], "position": k[2],
                              "target_share_with": round(v.tshare_with, 3), "target_share_without": round(v.tshare_without, 3),
                              "carry_share_with": round(v.cshare_with, 3), "carry_share_without": round(v.cshare_without, 3)})
        out.append({"absent_player_id": pid, "absent_name": d.full_name.iloc[0], "position": d.position.iloc[0],
                    "season_target_share": round(float(share), 3), "season_carry_share": round(float(cshare), 3),
                    "games_with": len(with_g), "games_without": len(missed), "games_without_ids": missed,
                    "share_moves": moves,
                    "caveat": "small sample; games missed this season only. Descriptive, not a validated projection."
                    if len(missed) < 4 else "descriptive, not a validated projection"})
    return out


def player_block(team: str, as_of, ctx: dict, top_n: int = 12) -> dict:
    pg = ctx["player_games"]
    tgs = ctx["team_games"]
    as_of = pd.Timestamp(as_of)
    team_g = tgs[(tgs.team == team) & (tgs.avail_ts <= as_of)].sort_values("kickoff_ts")
    if team_g.empty:
        return {"players": [], "note": "no prior games"}
    season = int(team_g.season.max())
    team_g = team_g[team_g.season == season]
    windows = {"last5": team_g.game_id.tail(5).tolist(), "last10": team_g.game_id.tail(10).tolist(),
               "season": team_g.game_id.tolist()}
    mine = pg[(pg.team == team) & pg.game_id.isin(windows["season"])]
    season_tot = mine.groupby("player_id").agg(opp=("opportunities", "sum"), att=("pass_att", "sum"))
    keep = season_tot.sort_values("opp", ascending=False).head(top_n).index.tolist()
    keep += season_tot[season_tot.att >= 20].index.tolist()
    roster = ctx["roster"]
    wk = roster[(roster.team == team) & (roster.season == season)]
    target_week = int(wk.week.max()) if len(wk) else None
    status_now = wk[wk.week == target_week].set_index("gsis_id")["status"] if target_week else pd.Series(dtype=object)
    players = []
    for pid in dict.fromkeys(keep):
        d = mine[mine.player_id == pid]
        w = {k: _window_stats(d[d.game_id.isin(v)], len(v)) for k, v in windows.items()}
        players.append({"player_id": pid, "name": d.full_name.iloc[0], "position": d.position.iloc[0],
                        "roster_status_latest": status_now.get(pid), "windows": w,
                        "production_driver": driver_label(w["last5"], w["season"])})
    unavailable = {p["player_id"] for p in players if p["roster_status_latest"] in UNAVAILABLE}
    return {"season": season, "roster_week": target_week, "players": players,
            "injury_redistribution": redistribution(team, as_of, ctx, season, unavailable),
            "roster_status_source": ctx["sources"]["roster_weekly"] + " (status before game-day inactives)",
            "explosive_definition": f"rec >= {EXPLOSIVE_REC} yds, rush >= {EXPLOSIVE_RUSH} yds",
            "red_zone_definition": "yardline_100 <= 20 at the snap"}


def reconcile_gamebook(pg: pd.DataFrame) -> dict:
    """Player receiving and rushing totals vs official gamebook tables (name + team + game)."""
    from analytics.week_intel.data import GSIS_TO_NFLVERSE
    base = os.path.join(pit_data.REPO, "data", "gamebooks", "2026", "combined")
    out = {}
    for kind, f, cols in (("receiving", "receiving.csv", {"tar": "targets", "rec": "receptions", "yds": "rec_yds"}),
                          ("rushing", "rushing.csv", {"att": "carries", "yds": "rush_yds"})):
        path = os.path.join(base, f)
        if not os.path.exists(path):
            out[kind] = {"status": "missing"}
            continue
        gb = pd.read_csv(path)
        gb = gb[(gb.scope == "final") & (gb.is_total.astype(str).str.lower() != "true")]
        gb["team"] = gb.team_abbr.replace(GSIS_TO_NFLVERSE)
        gb = gb.rename(columns={"nflverse_game_id": "game_id", "player": "name"})
        mine = pg[pg.position != "QB"] if kind == "rushing" else pg
        m = gb.merge(mine, on=["game_id", "team", "name"], how="inner", suffixes=("_gb", ""))
        res = {"rows_matched": int(len(m)), "gamebook_rows": int(len(gb))}
        for gcol, pcol in cols.items():
            res[f"{pcol}_exact_rate"] = round(float((pd.to_numeric(m[gcol], errors="coerce") == m[pcol]).mean()), 3) if len(m) else None
        out[kind] = res
    out["note"] = "rushing excludes QBs (gamebooks count kneels as carries)"
    return out
