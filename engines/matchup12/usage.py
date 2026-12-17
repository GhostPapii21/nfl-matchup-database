"""Player-game box lines from play-by-play, rolling usage (last N games vs season), defense allowed + ranks.

PPR = receptions + 0.1 x (rec yds + rush yds) + 6 x (rec TD + rush TD) - 2 x fumbles lost (no 2-pt, no return TDs).
Ranks: 1 = FEWEST allowed per game (stingiest), 32 = MOST allowed (softest). A defense that has played fewer games
is ranked on per-game values.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from . import data, grid

BREAKOUT = {"QB": "pass yds > 300 and total TD >= 3, or > 26 pts (4-pt pass TD)",
            "RB": "scrimmage yds > 130 and TD >= 1, or PPR > 22",
            "WR": "rec yds > 110 or PPR > 22", "TE": "rec yds > 110 or PPR > 22"}


def is_breakout(pos, rec_yds, rush_yds, tds, ppr):
    pos = np.asarray(pos)
    scrim = np.asarray(rec_yds) + np.asarray(rush_yds)
    rb = ((scrim > 130) & (np.asarray(tds) >= 1)) | (np.asarray(ppr) > 22)
    rec = (np.asarray(rec_yds) > 110) | (np.asarray(ppr) > 22)
    return np.where(pos == "RB", rb, rec).astype(int)


@lru_cache(maxsize=4)
def player_games(season: int) -> pd.DataFrame:
    """One row per player per game (WR/TE/RB with a target, carry or offensive snap), with team totals."""
    p = data.pbp(season)
    pos = data.positions(season)
    tg = grid._t(season)                                   # zone-located targets (for zone counts)
    allt = p[(p.pass_attempt == 1) & (p.sack == 0) & (p.two_point_attempt == 0) & p.receiver_player_id.notna()].copy()
    allt["rec_yds"] = np.where(allt.complete_pass == 1, allt.receiving_yards.fillna(0), 0.0)
    allt["air"] = allt.air_yards.fillna(0).clip(lower=-10)
    allt["xc"] = allt.cp
    allt["comp_xc"] = np.where(allt.cp.notna(), allt.complete_pass, 0)
    allt["expl"] = ((allt.complete_pass == 1) & (allt.rec_yds >= 20)).astype(int)
    allt["chk"] = (allt.air_yards < 0).astype(int)
    allt["rz"] = (allt.yardline_100 <= 20).astype(int)
    allt["ez"] = (allt.air_yards >= allt.yardline_100).astype(int)
    allt["short"] = ((allt.air_yards < 10)).astype(int)
    allt["deep"] = (allt.air_yards >= 20).astype(int)
    rec = allt.groupby(["game_id", "week", "posteam", "receiver_player_id"]).agg(
        targets=("rec_yds", "size"), rec=("complete_pass", "sum"), rec_yds=("rec_yds", "sum"),
        rec_td=("pass_touchdown", "sum"), air=("air", "sum"), xc=("xc", "sum"), xc_n=("xc", "count"),
        comp_xc=("comp_xc", "sum"),
        expl=("expl", "sum"), chk=("chk", "sum"), rz_t=("rz", "sum"), ez_t=("ez", "sum"), short_t=("short", "sum"),
        deep_t=("deep", "sum")).reset_index().rename(columns={"receiver_player_id": "player_id", "posteam": "team"})
    ru = p[(p.rush_attempt == 1) & p.rusher_player_id.notna() & (p.two_point_attempt == 0)].copy()
    ru["rz"] = (ru.yardline_100 <= 20).astype(int)
    rush = ru.groupby(["game_id", "week", "posteam", "rusher_player_id"]).agg(
        carries=("rush_attempt", "size"), rush_yds=("rushing_yards", "sum"), rush_td=("rush_touchdown", "sum"),
        rz_c=("rz", "sum")).reset_index().rename(columns={"rusher_player_id": "player_id", "posteam": "team"})
    fum = p[p.fumble_lost == 1]
    fl = pd.concat([fum[["game_id", "rusher_player_id"]].rename(columns={"rusher_player_id": "player_id"}),
                    fum[fum.complete_pass == 1][["game_id", "receiver_player_id"]].rename(
                        columns={"receiver_player_id": "player_id"})]).dropna().value_counts().rename("fum_lost")
    pg = rec.merge(rush, on=["game_id", "week", "team", "player_id"], how="outer")
    sn = data.snaps(season)
    sn = sn.rename(columns={"gsis_id": "player_id"})
    gid = data.team_games(season)[["game_id", "week", "team"]]
    sn = sn.merge(gid, on=["week", "team"], how="inner")[["game_id", "week", "team", "player_id", "offense_snaps",
                                                          "offense_pct"]]
    sn = sn[sn.offense_snaps > 0]
    pg = pg.merge(sn, on=["game_id", "week", "team", "player_id"], how="outer")
    pg = pg.merge(fl.reset_index(), on=["game_id", "player_id"], how="left")
    num = [c for c in pg.columns if c not in ("game_id", "week", "team", "player_id", "offense_pct")]
    pg[num] = pg[num].fillna(0)
    pg["pos"] = pg.player_id.map(pos)
    pg = pg[pg.pos.isin(data.SKILL)].copy()
    pg["tds"] = pg.rec_td + pg.rush_td
    pg["ppr"] = pg.rec + 0.1 * (pg.rec_yds + pg.rush_yds) + 6 * pg.tds - 2 * pg.fum_lost
    pg["breakout"] = is_breakout(pg.pos.values, pg.rec_yds.values, pg.rush_yds.values, pg.tds.values, pg.ppr.values)
    # team totals per game
    tt = allt.groupby(["game_id", "posteam"]).agg(team_targets=("rec_yds", "size"), team_air=("air", "sum"),
                                                  team_rz_t=("rz", "sum"), team_ez_t=("ez", "sum")).reset_index()
    tr = ru.groupby(["game_id", "posteam"]).agg(team_carries=("rush_attempt", "size"), team_rz_c=("rz", "sum")).reset_index()
    tt = tt.merge(tr, on=["game_id", "posteam"], how="outer").fillna(0).rename(columns={"posteam": "team"})
    pg = pg.merge(tt, on=["game_id", "team"], how="left")
    # zone-located target counts per player-game (for zone-shift tagging)
    zc = tg.groupby(["game_id", "receiver_player_id", "zone"]).size().unstack(fill_value=0).reindex(
        columns=range(grid.NZ), fill_value=0)
    zc.columns = [f"z{z}" for z in range(grid.NZ)]
    zc = zc.reset_index().rename(columns={"receiver_player_id": "player_id"})
    pg = pg.merge(zc, on=["game_id", "player_id"], how="left")
    pg[[f"z{z}" for z in range(grid.NZ)]] = pg[[f"z{z}" for z in range(grid.NZ)]].fillna(0)
    return pg.sort_values(["player_id", "week"]).reset_index(drop=True)


def _ratio(a, b):
    return float(a) / float(b) if b else np.nan


def rolling_usage(pg_player: pd.DataFrame, before_week: int, n_games: int = 7, recency: float = 1.0) -> dict:
    """Rolling usage for one player from his game rows (any team). `recency` > 1 up-weights his last 3 games (used
    for weeks 15-18: recent snap/route role matters more late in the season)."""
    h = pg_player[pg_player.week < before_week].sort_values("week")
    out = {}
    for tag, x in (("l7", h.tail(n_games)), ("szn", h)):
        if x.empty:
            continue
        w = np.ones(len(x))
        if tag == "l7" and recency != 1.0:
            w[-3:] = recency
        s = lambda c: float((x[c].values * w).sum())
        out.update({
            f"g_{tag}": len(x), f"tgt_share_{tag}": _ratio(s("targets"), s("team_targets")),
            f"air_share_{tag}": _ratio(s("air"), s("team_air")),
            f"catch_rate_{tag}": _ratio(s("rec"), s("targets")),
            f"croe_{tag}": _ratio(s("comp_xc") - s("xc"), s("xc_n")),
            f"expl_rate_{tag}": _ratio(s("expl"), s("targets")),
            f"checkdown_rate_{tag}": _ratio(s("chk"), s("targets")),
            f"rz_tgt_share_{tag}": _ratio(s("rz_t"), s("team_rz_t")),
            f"ez_tgt_share_{tag}": _ratio(s("ez_t"), s("team_ez_t")),
            f"carry_share_{tag}": _ratio(s("carries"), s("team_carries")),
            f"rz_carry_share_{tag}": _ratio(s("rz_c"), s("team_rz_c")),
            f"short_share_{tag}": _ratio(s("short_t"), s("targets")),
            f"deep_share_{tag}": _ratio(s("deep_t"), s("targets")),
            f"ppr_{tag}": _ratio(s("ppr"), w.sum()), f"tgt_pg_{tag}": _ratio(s("targets"), w.sum()),
            f"car_pg_{tag}": _ratio(s("carries"), w.sum()),
            f"snap_pct_{tag}": float(np.nanmean(x.offense_pct.values)) if x.offense_pct.notna().any() else np.nan,
        })
    if not h.empty:
        out["snap_pct_l3"] = float(np.nanmean(h.tail(3).offense_pct.values)) if h.tail(3).offense_pct.notna().any() else np.nan
        out["ppr_max_l7"] = float(h.tail(n_games).ppr.max())
        out["breakouts_szn"] = int(h.breakout.sum())
    return out


def defense_allowed(season: int, before_week: int) -> pd.DataFrame:
    """Per defense, per game allowed (weeks < before_week) and rank 1-32 (1 = fewest allowed):
    passing yds, rushing yds, receiving yds; and to WR / TE / RB: targets, receptions, receiving yds, TDs, PPR."""
    p = data.pbp(season)
    p = p[(p.week < before_week) & (p.two_point_attempt == 0)]
    gp = p.groupby("defteam").game_id.nunique()
    pas = p[(p.pass_attempt == 1) & (p.sack == 0)]
    team = pd.DataFrame({
        "games": gp,
        "pass_yds_pg": pas.groupby("defteam").receiving_yards.sum() / gp,
        "rush_yds_pg": p[p.rush_attempt == 1].groupby("defteam").rushing_yards.sum() / gp,
        "rec_yds_pg": pas.groupby("defteam").receiving_yards.sum() / gp,
    })
    pg = player_games(season)
    pg = pg[pg.week < before_week]
    opp = data.pbp(season).groupby(["game_id", "posteam"]).defteam.first().rename("opp").reset_index()
    pg = pg.merge(opp.rename(columns={"posteam": "team"}), on=["game_id", "team"], how="left")
    for pos in data.SKILL:
        x = pg[pg.pos == pos].groupby("opp")
        for col, src in (("tgt", "targets"), ("rec", "rec"), ("yds", "rec_yds"), ("td", "tds"), ("ppr", "ppr")):
            team[f"{pos}_{col}_pg"] = x[src].sum() / gp
    team = team.fillna(0)
    for c in [c for c in team.columns if c.endswith("_pg")]:
        team[c.replace("_pg", "_rank")] = team[c].rank(method="min").astype(int)
    return team


def league_pos_ppr(allowed: pd.DataFrame) -> dict:
    return {pos: float(allowed[f"{pos}_ppr_pg"].mean()) for pos in data.SKILL}
