"""Play-by-play -> player-game, team-game and defense-game box tables.

These are the OUTCOME side of the review (what actually happened). They are
also the raw material for features, but features for week w may only read
rows from weeks before w (see features.py).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from . import data as D

ZONES = [f"{loc}_{d}" for loc in ("left", "middle", "right") for d in ("short", "deep")]


def _plays(season: int) -> pd.DataFrame:
    p = D.pbp(season)
    p = p[p.play_type.isin(["pass", "run"]) & (p.two_point_attempt.fillna(0) == 0)].copy()
    try:
        f = D.ftn(season)
        p = p.merge(f, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "nflverse_play_id"], how="left")
    except Exception:
        for c in ("is_drop", "is_catchable_ball", "n_blitzers", "is_play_action", "is_screen_pass"):
            p[c] = np.nan
    # game state at the snap (pre-snap score from the offense's view; win prob where logged)
    sd = p.score_differential
    p["lead9"] = (sd >= 9).astype(int)
    p["trail9"] = (sd <= -9).astype(int)
    wp = pd.to_numeric(p.get("wp"), errors="coerce")
    late = pd.to_numeric(p.get("qtr"), errors="coerce").fillna(1) >= 3
    p["garbage"] = (late & ((wp <= 0.10) | (wp >= 0.90) | (wp.isna() & (sd.abs() >= 17)))).astype(int)
    p["zone"] = np.where(p.pass_location.notna(),
                         p.pass_location.astype(str) + "_" + np.where(p.air_yards.fillna(0) >= 15, "deep", "short"), None)
    return p


@lru_cache(None)
def player_games(season: int) -> pd.DataFrame:
    p = _plays(season)
    key = ["season", "week", "game_id"]
    tg = p[(p.pass_attempt == 1) & (p.sack == 0) & p.receiver_player_id.notna()].copy()
    tg["rec_y"] = np.where(tg.complete_pass == 1, tg.yards_gained, 0.0)
    tg["rz"] = (tg.yardline_100 <= 20).astype(int)
    tg["deep"] = (tg.air_yards.fillna(0) >= 15).astype(int)
    rec = tg.groupby(key + ["posteam", "defteam", "receiver_player_id"]).agg(
        targets=("play_id", "size"), receptions=("complete_pass", "sum"), rec_yds=("rec_y", "sum"),
        rec_td=("pass_touchdown", "sum"), rec_long=("rec_y", "max"), air_yards=("air_yards", "sum"),
        rz_targets=("rz", "sum"), deep_targets=("deep", "sum"), drops=("is_drop", "sum"),
        catchable=("is_catchable_ball", "mean")).reset_index().rename(columns={"receiver_player_id": "player_id"})
    zc = tg.pivot_table(index=key + ["receiver_player_id"], columns="zone", values="play_id", aggfunc="size",
                        fill_value=0).reset_index().rename(columns={"receiver_player_id": "player_id"})
    for z in ZONES:
        if z not in zc:
            zc[z] = 0
    rec = rec.merge(zc[key + ["player_id"] + ZONES].rename(columns={z: f"tz_{z}" for z in ZONES}), on=key + ["player_id"], how="left")

    ru = p[(p.rush_attempt == 1) & p.rusher_player_id.notna()].copy()
    ru["rz"] = (ru.yardline_100 <= 10).astype(int)
    rush = ru.groupby(key + ["posteam", "defteam", "rusher_player_id"]).agg(
        carries=("play_id", "size"), rush_yds=("yards_gained", "sum"), rush_td=("rush_touchdown", "sum"),
        rush_long=("yards_gained", "max"), rz_carries=("rz", "sum")).reset_index().rename(columns={"rusher_player_id": "player_id"})

    pa = p[(p.qb_dropback == 1) & p.passer_player_id.notna()].copy()
    pa["att"] = ((pa.pass_attempt == 1) & (pa.sack == 0)).astype(int)
    pa["py"] = np.where((pa.complete_pass == 1), pa.yards_gained, 0.0)
    pas = pa.groupby(key + ["posteam", "defteam", "passer_player_id"]).agg(
        pass_att=("att", "sum"), pass_yds=("py", "sum"), pass_td=("pass_touchdown", "sum"),
        ints=("interception", "sum"), dropbacks=("play_id", "size")).reset_index().rename(columns={"passer_player_id": "player_id"})

    # how much of the player's volume came in garbage time or while trailing big (why a line got padded or capped)
    opp = pd.concat([tg[key + ["posteam", "defteam", "receiver_player_id", "garbage", "trail9", "lead9"]].rename(columns={"receiver_player_id": "player_id"}),
                     ru[key + ["posteam", "defteam", "rusher_player_id", "garbage", "trail9", "lead9"]].rename(columns={"rusher_player_id": "player_id"})])
    gs = opp.groupby(key + ["posteam", "defteam", "player_id"]).agg(garbage_opp_share=("garbage", "mean"), trail9_opp_share=("trail9", "mean"),
                                                                    lead9_opp_share=("lead9", "mean")).reset_index()
    out = rec.merge(rush, on=key + ["posteam", "defteam", "player_id"], how="outer")
    out = out.merge(pas, on=key + ["posteam", "defteam", "player_id"], how="outer")
    num = [c for c in out.columns if c not in key + ["posteam", "defteam", "player_id", "catchable"]]
    out[num] = out[num].fillna(0)
    out = out.merge(gs, on=key + ["posteam", "defteam", "player_id"], how="left")
    out["any_td"] = ((out.rec_td + out.rush_td) > 0).astype(int)
    out["combined_yds"] = out.rec_yds + out.rush_yds
    out = out.rename(columns={"posteam": "team", "defteam": "opp"})
    # role: offensive snap share (pfr ids -> gsis)
    out = out.merge(snap_share(season), on=["season", "week", "player_id"], how="left")
    return out


@lru_cache(None)
def snap_share(season: int) -> pd.DataFrame:
    s = D.snaps(season)
    r = D.roster(season)[["pfr_id", "gsis_id"]].dropna().drop_duplicates("pfr_id")
    s = s.merge(r, left_on="pfr_player_id", right_on="pfr_id", how="inner")
    return s.rename(columns={"gsis_id": "player_id", "offense_pct": "snap_pct"})[
        ["season", "week", "player_id", "snap_pct", "team", "position"]].rename(columns={"team": "snap_team", "position": "snap_pos"})


@lru_cache(None)
def team_games(season: int) -> pd.DataFrame:
    p = _plays(season)
    key = ["season", "week", "game_id", "posteam"]
    p["to"] = p.interception.fillna(0) + p.fumble_lost.fillna(0)
    p["db"] = p.qb_dropback.fillna(0)
    t = p.groupby(key).agg(plays=("play_id", "size"), dropbacks=("db", "sum"), rush_att=("rush_attempt", "sum"),
                           pass_oe=("pass_oe", "mean"), turnovers=("to", "sum"), score_diff_avg=("score_differential", "mean"),
                           opp=("defteam", "first"), epa_play=("epa", "mean"), lead9_share=("lead9", "mean"),
                           trail9_share=("trail9", "mean"), garbage_share=("garbage", "mean"),
                           provisional=("source", lambda x: int((x == "espn_provisional").any()))).reset_index()
    h1 = p[pd.to_numeric(p.qtr, errors="coerce") <= 2].groupby(key).agg(h1_pts=("posteam_score_post", "max"), h1_opp=("defteam_score_post", "max"))
    t = t.merge((h1.h1_pts.fillna(0) - h1.h1_opp.fillna(0)).rename("halftime_margin").reset_index(), on=key, how="left")
    # primary passer = most dropbacks
    pp = p[p.passer_player_id.notna()].groupby(key + ["passer_player_id"]).size().reset_index(name="n")
    pp = pp.sort_values("n")
    second = pp.groupby(key).n.apply(lambda x: x.iloc[-2] if len(x) > 1 else 0).rename("qb2_dropbacks").reset_index()
    pp = pp.drop_duplicates(key, keep="last").rename(columns={"passer_player_id": "qb_id"})
    t = t.merge(pp[key + ["qb_id"]], on=key, how="left").merge(second, on=key, how="left")
    first = p[p.passer_player_id.notna()].sort_values(["game_id", "play_id"]).groupby(key).passer_player_id.first().rename("qb_first").reset_index()
    t = t.merge(first, on=key, how="left")
    # starter knocked out / benched mid-game: the QB who took the first dropback is not the main passer, or a 2nd QB got 8+
    t["qb_in_game_change"] = ((t.qb2_dropbacks.fillna(0) >= 8) | (t.qb_first.notna() & (t.qb_first != t.qb_id))).astype(int)
    g = D.games()
    g = g[g.season == season]
    rows = []
    for r in g.itertuples():
        if pd.isna(r.home_score):
            continue
        for team, opp, pts, opts, home in ((r.home_team, r.away_team, r.home_score, r.away_score, 1),
                                           (r.away_team, r.home_team, r.away_score, r.home_score, 0)):
            exp_margin = r.spread_line if home else -r.spread_line
            rows.append(dict(game_id=r.game_id, posteam=team, points=pts, opp_points=opts, margin=pts - opts,
                             exp_margin=exp_margin, total_line=r.total_line, spread_line=r.spread_line, home=home,
                             roof=r.roof, wind=r.wind, temp=r.temp, gameday=r.gameday, gametime=r.gametime))
    t = t.merge(pd.DataFrame(rows), on=["game_id", "posteam"], how="left")
    w = p.groupby("game_id").weather.first()
    t["weather_txt"] = t.game_id.map(w)
    t["precip"] = t.weather_txt.fillna("").str.contains("rain|snow|shower|sleet", case=False).astype(int)
    t.loc[t.roof.isin(["dome", "closed"]), ["precip", "wind"]] = [0, 0]
    t["script_resid"] = t.margin - t.exp_margin
    return t.rename(columns={"posteam": "team"})


@lru_cache(None)
def defense_games(season: int) -> pd.DataFrame:
    """What each defense allowed per game: pass/rush yards, EPA, and yards per target by zone."""
    p = _plays(season)
    key = ["season", "week", "game_id", "defteam"]
    pa = p[(p.pass_attempt == 1) & (p.sack == 0)]
    pa = pa.assign(py=np.where(pa.complete_pass == 1, pa.yards_gained, 0.0))
    d = pa.groupby(key).agg(pass_yds_allowed=("py", "sum"), pass_epa_allowed=("epa", "mean"), tgts_allowed=("play_id", "size")).reset_index()
    ru = p[p.rush_attempt == 1].groupby(key).agg(rush_yds_allowed=("yards_gained", "sum"), rush_epa_allowed=("epa", "mean"),
                                                 carries_allowed=("play_id", "size")).reset_index()
    d = d.merge(ru, on=key, how="outer")
    blz = p[p.qb_dropback == 1].assign(bl=lambda x: (x.n_blitzers.fillna(0) > 0).astype(float)).groupby(key).bl.mean().rename("blitz_rate").reset_index()
    d = d.merge(blz, on=key, how="left")
    z = pa[pa.zone.notna()].groupby(key + ["zone"]).agg(n=("play_id", "size"), y=("py", "sum")).reset_index()
    zy = z.pivot_table(index=key, columns="zone", values="y", fill_value=0)
    zn = z.pivot_table(index=key, columns="zone", values="n", fill_value=0)
    zz = pd.concat([zy.add_prefix("zy_"), zn.add_prefix("zn_")], axis=1).reset_index()
    d = d.merge(zz, on=key, how="left")
    return d.rename(columns={"defteam": "team"})
