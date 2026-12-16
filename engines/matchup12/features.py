"""Feature rows for one (season, week): every WR / TE / RB on a team playing that week, built from weeks < week only.

Columns fall in three groups:
  BASE     rolling usage + volume (the static baseline model uses only these)
  MATCHUP  12-zone overlap score parts, opponent positional PPR allowed
  INTERACT non-linear products: blitz x quick-game, light box x RB RYOE, weather-dampened deep overlap
Live-only context (Sharp coverage shells, Sharp 11-personnel rate) is attached as `ctx_*` columns: those tables are
season snapshots without week stamps, so they never enter a walk-forward fit (that would leak weeks 13-14 into week 9).

Backtest rows keep only players who took an offensive snap in the target week (the "after inactives" run Rico
uses ~90 min before kickoff). Live rows keep players with a snap in their team's last game.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from . import context, data, grid, usage

HERE = os.path.dirname(__file__)
PARAMS = os.path.join(HERE, "params.json")

BASE = ["tgt_share_l7", "air_share_l7", "carry_share_l7", "rz_tgt_share_l7", "rz_carry_share_l7", "ez_tgt_share_l7",
        "snap_pct_l3", "ppr_l7", "ppr_szn", "ppr_max_l7", "tgt_pg_l7", "car_pg_l7", "expl_rate_l7", "is_rb", "is_te"]
MATCHUP = ["mismatch", "qb_fit", "def_fit", "opp_pos_ppr_rel"]
INTERACT = ["mismatch_x_vol", "deep_overlap_wx", "blitz_quick", "box_rush", "croe_l7", "ryoe_att"]
CONTEXT = ["vac_tgt", "vac_tgt_same", "inherit_tgt", "inherit_car", "vac_car_same", "qb_change", "qb_epa_rel",
           "opp_qb_epa_rel", "opp_blitz_collapse", "opp_three_out_rel", "def_out_DL_pct", "def_out_LB_pct",
           "def_out_DB_pct"]
ALL = BASE + MATCHUP + INTERACT


def load_params(path=PARAMS) -> dict:
    with open(path) as f:
        return json.load(f)


def _freezing(weather_text, temp):
    t = str(weather_text or "").lower()
    cold = temp is not None and np.isfinite(temp) and temp <= 34
    return any(k in t for k in ("snow", "sleet", "freezing", "flurr")) or (cold and any(k in t for k in ("rain", "shower")))


def game_weather_from_pbp(season: int) -> dict:
    """Game-time weather as recorded in the play-by-play (observed, not a forecast: a small optimism in backtests)."""
    p = data.pbp(season)
    g = p.groupby("game_id").agg(roof=("roof", "first"), wind=("wind", "max"), temp=("temp", "max"),
                                 weather=("weather", "first"))
    out = {}
    for gid, r in g.iterrows():
        indoor = str(r.roof) in ("dome", "closed")
        out[gid] = {"wind": None if indoor else data.finite(r.wind, None),
                    "freeze": False if indoor else _freezing(r.weather, data.finite(r.temp, None))}
    return out


def _team_rates(season: int, before_week: int) -> dict:
    """Defense blitz rate on dropbacks and light-box (<=6) rate on designed runs, from FTN charting; league means."""
    p = data.pbp(season)
    p = p[p.week < before_week]
    f = data.ftn(season)
    m = p[["game_id", "play_id", "defteam", "pass_attempt", "sack", "rush_attempt", "qb_scramble"]].merge(
        f, on=["game_id", "play_id"], how="inner")
    db = m[(m.pass_attempt == 1) | (m.sack == 1)]
    ru = m[(m.rush_attempt == 1) & (m.qb_scramble == 0)]
    blitz = (db.n_blitzers.fillna(0) > 0).groupby(db.defteam).mean()
    light = (ru.n_defense_box.fillna(7) <= 6).groupby(ru.defteam).mean()
    return {"blitz": blitz.to_dict(), "light": light.to_dict(),
            "lg_blitz": float((db.n_blitzers.fillna(0) > 0).mean()), "lg_light": float((ru.n_defense_box.fillna(7) <= 6).mean())}


def _ngs_asof(season, before_week, window=7):
    pa = data.ngs_passing()
    pa = pa[(pa.season == season) & (pa.week < before_week)]
    pa = pa.sort_values("week").groupby("player_gsis_id").tail(window)
    ttt = (pa.avg_time_to_throw * pa.attempts).groupby(pa.player_gsis_id).sum() / pa.attempts.groupby(pa.player_gsis_id).sum()
    ru = data.ngs_rushing()
    ru = ru[(ru.season == season) & (ru.week < before_week)]
    ru = ru.sort_values("week").groupby("player_gsis_id").tail(window)
    ryoe = ru.rush_yards_over_expected.groupby(ru.player_gsis_id).sum() / (ru.rush_attempts.groupby(ru.player_gsis_id).sum() + 20)
    return ttt.to_dict(), ryoe.to_dict()


def matchups(season: int, week: int) -> list[tuple[str, str, str]]:
    """(game_id, offense, defense) pairs for the week from the schedule."""
    s = data.schedule_week(season, week)
    out = []
    for _, r in s.iterrows():
        out.append((r.game_id, r.home_team, r.away_team))
        out.append((r.game_id, r.away_team, r.home_team))
    return out


def build_week(season: int, week: int, params: dict | None = None, live: bool = False, weather: dict | None = None,
               qb_override: dict | None = None, out_override: dict | None = None) -> pd.DataFrame:
    """out_override (live): {team: set of gsis ids or names ruled out}; default = injury report Out/Doubtful."""
    params = params or load_params()
    pg = usage.player_games(season)
    hist = pg[pg.week < week]
    if hist.empty:
        return pd.DataFrame()
    dgrid = grid.defense_grid(season, week)
    weak = {t: g.sort_values("zone").weakness.values for t, g in dgrid.groupby("defteam")}
    prof = grid.player_profiles(season, week)
    allowed = usage.defense_allowed(season, week)
    lg_pos = usage.league_pos_ppr(allowed)
    rates = _team_rates(season, week)
    ttt, ryoe = _ngs_asof(season, week)
    wx = weather if weather is not None else (game_weather_from_pbp(season) if not live else {})
    cov = data.sharp_coverage(season) if live else None
    pers = data.sharp_personnel(season) if live else {}
    snap = {}
    if live and season == 2026:
        from . import sharp_snapshot
        sch = data.schedule_week(season, week)
        first = min(f"{d}T{t}" for d, t in zip(sch.gameday, sch.gametime)) if len(sch) else None
        snap = sharp_snapshot.asof(None if first is None else first + ":00-05:00")   # pulled before first kickoff
    sv = lambda page, team, col: (float(snap[page].loc[team, col]) if page in snap and team in snap[page].index
                                  and col in snap[page].columns else np.nan)
    if snap:
        cp = snap.get("nfl-coverage-stats-by-position")
        lg_ypt = {c: float(cp[c].mean()) for c in cp.columns if c.startswith("ypt")} if cp is not None else {}
    lg_ttt = float(np.nanmedian(list(ttt.values()))) if ttt else 2.8
    recency = params.get("recency_boost_late", 1.0) if week >= 15 else 1.0
    lg_prof = prof[[f"p{z}" for z in range(grid.NZ)]].mean().values
    names_map = data.roster(season).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name.to_dict()

    if live:
        last = hist.sort_values("week").groupby("player_id").tail(1)
        team_last = hist.groupby("team").week.max()
        cand = last[last.week.values == last.team.map(team_last).values][["player_id", "team"]]
    else:
        cand = pg[(pg.week == week) & (pg.offense_snaps > 0)][["player_id", "team", "game_id"]]
    by_player = {pid: g for pid, g in hist.groupby("player_id")}
    if live:
        inj = context.injuries(season)
        inj = inj[(inj.week == week) & inj.report_status.isin(["Out", "Doubtful"])]
        live_out = {t: set(g.gsis_id) | set(g.full_name) for t, g in inj.groupby("team")}
        for t, v in (out_override or {}).items():
            live_out[t] = live_out.get(t, set()) | set(v)
    present_wk = pg[(pg.week == week) & (pg.offense_snaps > 0)] if not live else None
    rows = []
    for gid, off, dfn in matchups(season, week):
        qb = (qb_override or {}).get(off) or grid.expected_qb(season, off, week)
        spray = grid.qb_spray(season, off, week, n_games=params.get("window", 7), qb_id=qb)
        w = wx.get(gid, {}) if wx else {}
        wfac = grid.weather_factor(w.get("wind"), bool(w.get("freeze")), params)
        weak_d = weak.get(dfn, np.ones(grid.NZ))
        qttt = ttt.get(qb, lg_ttt)
        quick = 1.0 + (lg_ttt - qttt) / 0.3          # +1 per 0.3 s faster than league median
        b_rel = rates["blitz"].get(dfn, rates["lg_blitz"]) / max(rates["lg_blitz"], 1e-6)
        shares = context.team_shares(season, off, week, hist)
        if live:
            outs = live_out.get(off, set())
            present = set(shares.index) - outs - {pid for pid in shares.index
                                                   if names_map.get(pid) in outs}
            dnames = live_out.get(dfn, set())
            tc = context.team_context(season, off, dfn, week, live=True, live_qb=qb,
                                      live_opp_qb=(qb_override or {}).get(dfn), live_opp_out=dnames)
        else:
            present = set(present_wk[present_wk.team == off].player_id)
            tc = context.team_context(season, off, dfn, week)
        l_rel = rates["light"].get(dfn, rates["lg_light"]) / max(rates["lg_light"], 1e-6)
        for pid in cand[cand.team == off].player_id.unique():
            h = by_player.get(pid)
            if h is None or len(h) < 2:
                continue
            pos = h.pos.iloc[-1]
            u = usage.rolling_usage(h, week, n_games=params.get("window", 7), recency=recency)
            p = prof.loc[pid, [f"p{z}" for z in range(grid.NZ)]].values if pid in prof.index else lg_prof
            ov = grid.overlap(p, spray["rel"], weak_d)
            ovw = grid.overlap(p, spray["rel"], weak_d, wfac)
            short = float(p[grid.DEPTH_OF <= 1].sum())
            ry = ryoe.get(pid, 0.0) if pos == "RB" else 0.0
            cs = u.get("carry_share_l7") or 0.0
            vac = context.vacated(shares, present, pos, pid)
            r = {**tc, **vac, "season": season, "week": week, "game_id": gid, "team": off, "opp": dfn, "player_id": pid,
                 "name": h.player_id.iloc[-1], "pos": pos, "qb_id": qb, "spray_source": spray["source"],
                 "is_rb": int(pos == "RB"), "is_te": int(pos == "TE"), **u,
                 "mismatch": ov["mismatch"], "qb_fit": ov["qb_fit"], "def_fit": ov["def_fit"],
                 "top_zone": ov["top_zone"], "deep_part": ov["deep_part"], "mismatch_wx": ovw["mismatch"],
                 "deep_overlap_wx": ovw["mismatch"] * ovw["deep_part"],
                 "opp_pos_ppr_rel": allowed.loc[dfn, f"{pos}_ppr_pg"] / max(lg_pos[pos], 1e-6) if dfn in allowed.index else 1.0,
                 "opp_pos_ppr_rank": int(allowed.loc[dfn, f"{pos}_ppr_rank"]) if dfn in allowed.index else np.nan,
                 "blitz_quick": b_rel * quick * short, "opp_blitz_rate": rates["blitz"].get(dfn, np.nan),
                 "qb_ttt": qttt, "box_rush": l_rel * cs * (1 + np.clip(ry, -1.5, 1.5) / 3),
                 "opp_light_box_rate": rates["light"].get(dfn, np.nan), "ryoe_att": ry,
                 "wind": w.get("wind"), "freeze": bool(w.get("freeze")), "n_targets_profile": float(prof.loc[pid, "n_targets"]) if pid in prof.index else 0.0}
            if snap:
                cs_ = "nfl-coverage-schemes"
                r["ctx_opp_man"] = sv(cs_, dfn, "man_rate") / 100
                r["ctx_opp_single_high"] = sv(cs_, dfn, "middle_closed_rate") / 100
                r["ctx_shell_x_deep"] = r["ctx_opp_single_high"] * (u.get("deep_share_l7") or 0.0)
                col = f"ypt_allowed_{pos.lower()}"
                r["ctx_opp_ypt_pos_rel"] = sv("nfl-coverage-stats-by-position", dfn, col) / lg_ypt.get(col, np.nan)
                r["ctx_opp_ypt_slot_rel"] = sv("nfl-coverage-stats-by-position", dfn, "ypt_allowed_slot") / lg_ypt.get("ypt_allowed_slot", np.nan)
                r["ctx_opp_ypt_outside_rel"] = sv("nfl-coverage-stats-by-position", dfn, "ypt_allowed_outside") / lg_ypt.get("ypt_allowed_outside", np.nan)
                mid = float(p[[1, 4, 7, 10]].sum())          # share of his targets in the middle lane (slot proxy)
                r["ctx_mid_lane_share"] = mid
                r["ctx_slot_outside_fit"] = (mid * r["ctx_opp_ypt_slot_rel"] + (1 - mid) * r["ctx_opp_ypt_outside_rel"]) if pos == "WR" else np.nan
                r["ctx_opp_pressure"] = sv("nfl-defensive-line-stats", dfn, "pressure_rate") / 100
                r["ctx_snapshot"] = snap.get("_pulled_utc")
            elif cov is not None and dfn in cov.index:
                r["ctx_opp_single_high"] = float(cov.loc[dfn, "mofc_pct"]) / 100
                r["ctx_opp_man"] = float(cov.loc[dfn, "man_pct"]) / 100
                r["ctx_shell_x_deep"] = r["ctx_opp_single_high"] * (u.get("deep_share_l7") or 0.0)
            if pers:
                r["ctx_off_11_rate"] = pers.get(off, np.nan)
                r["ctx_11_x_lightbox"] = r["ctx_off_11_rate"] * l_rel * cs if np.isfinite(r["ctx_off_11_rate"]) else np.nan
            rows.append(r)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["mismatch_x_vol"] = (df.mismatch_wx - 1.0) * df.tgt_share_l7.fillna(0)
    names = data.roster(season).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name
    df["name"] = df.player_id.map(names).fillna(df.player_id)
    if not live:
        lab = pg[pg.week == week][["player_id", "game_id", "ppr", "rec_yds", "rush_yds", "tds", "targets", "carries",
                                   "offense_pct", "breakout", "rec", "expl"] + [f"z{z}" for z in range(grid.NZ)]]
        df = df.merge(lab.rename(columns={"offense_pct": "snap_pct_game", "targets": "targets_game",
                                          "carries": "carries_game", "expl": "expl_game"}),
                      on=["player_id", "game_id"], how="left")
    return df


def build_range(season: int, weeks, params=None) -> pd.DataFrame:
    return pd.concat([build_week(season, w, params) for w in weeks], ignore_index=True)
