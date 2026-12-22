"""Zone tables and the matchup pointer behind the coverage map.

Depth bands are air yards from the line of scrimmage: behind (<0), short (0-14), intermediate (15-24), deep (25+).
Left / middle / right are the offense's left / middle / right, as nflverse records them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEPTHS = ["behind", "short", "intermediate", "deep"]
SIDES = ["left", "middle", "right"]
ZONES = [f"{d}_{s}" for d in DEPTHS for s in SIDES]
POS = ["WR", "TE", "RB"]
PRIOR_GAMES = 4.0      # a defense's rates are pulled toward the league by this many average games
MIN_EDGE_TGT = 3.5     # targets a game (last 5) to be the strong edge
MIN_BREAK_TGT = 2.5    # targets a game (last 5) to be the breakout candidate
MIN_SNAPS = 0.35       # share of offensive snaps over his last 2 games, so a back who lost the job is not picked
MIN_MULT = 1.01        # below this the defense gives him nothing worth naming

PBP_COLS = ["season_type", "week", "game_id", "posteam", "defteam", "pass_attempt", "sack", "air_yards", "pass_location",
            "receiver_player_id", "receiving_yards", "complete_pass", "touchdown", "rush_attempt", "rusher_player_id",
            "rushing_yards", "two_point_attempt"]


def position_group(pos: str) -> str | None:
    return {"FB": "RB", "HB": "RB"}.get(pos, pos) if pos in ("WR", "TE", "RB", "FB", "HB") else None


def targets(pbp: pd.DataFrame, pos_by_id: dict) -> pd.DataFrame:
    """One row per target with its zone and the receiver's position."""
    q = pbp[(pbp.season_type == "REG") & (pbp.pass_attempt == 1) & (pbp.sack != 1) & (pbp.two_point_attempt != 1)
            & pbp.receiver_player_id.notna() & pbp.air_yards.notna() & pbp.pass_location.isin(SIDES)].copy()
    q["depth"] = pd.cut(q.air_yards, [-99, -1, 14, 24, 99], labels=DEPTHS).astype(str)
    q["zone"] = q.depth + "_" + q.pass_location
    q["yds"] = q.receiving_yards.fillna(0.0)
    q["pos"] = q.receiver_player_id.map(pos_by_id).map(position_group)
    q["td"] = ((q.touchdown == 1) & (q.complete_pass == 1)).astype(int)
    return q


def games_played(pbp: pd.DataFrame) -> pd.Series:
    return pbp[pbp.season_type == "REG"].groupby("defteam").game_id.nunique()


def defense_zones(q: pd.DataFrame, games: pd.Series) -> pd.DataFrame:
    """Per defense, position (ALL/WR/TE/RB) and zone: yards, catches, targets per game, league mean and rank.
    Rank 1 = fewest yards allowed, 32 = most."""
    parts = [q.assign(p="ALL"), q[q.pos.notna()].assign(p=lambda d: d.pos)]
    a = pd.concat(parts).groupby(["defteam", "p", "zone"]).agg(
        yds=("yds", "sum"), rec=("complete_pass", "sum"), tgt=("yds", "size"), td=("td", "sum"))
    idx = pd.MultiIndex.from_product([sorted(games.index), ["ALL"] + POS, ZONES], names=["defteam", "p", "zone"])
    a = a.reindex(idx, fill_value=0).reset_index()
    g = a.defteam.map(games)
    for c in ("yds", "rec", "tgt"):
        a[c + "_pg"] = a[c] / g
    k = a.groupby(["p", "zone"]).yds_pg
    a["lg_yds_pg"] = k.transform("mean")
    a["rank"] = k.rank(method="min").astype(int)
    a["share"] = a.yds / a.groupby(["defteam", "p"]).yds.transform("sum")
    # how far above the league, shrunk so a few long plays in a thin zone do not light it up
    a["ratio"] = (a.yds_pg * g + a.lg_yds_pg * PRIOR_GAMES) / (a.lg_yds_pg * (g + PRIOR_GAMES))
    # what the map colors: the same comparison with a yardage floor, so a zone worth 2 yards a game cannot glow red
    floor = 0.4 * a.groupby("p").lg_yds_pg.transform("mean")
    shrunk = (a.yds_pg * g + a.lg_yds_pg * PRIOR_GAMES) / (g + PRIOR_GAMES)
    a["heat"] = (shrunk + floor) / (a.lg_yds_pg + floor)
    a["ratio"] = a.ratio.fillna(1.0)          # a zone nobody in the league has gained a yard in
    return a


def defense_positions(q: pd.DataFrame, games: pd.Series) -> pd.DataFrame:
    a = q[q.pos.notna()].groupby(["defteam", "pos"]).agg(yds=("yds", "sum"), rec=("complete_pass", "sum"), td=("td", "sum"))
    a = a.reindex(pd.MultiIndex.from_product([sorted(games.index), POS], names=["defteam", "pos"]), fill_value=0).reset_index()
    g = a.defteam.map(games)
    a["yds_pg"], a["rec_pg"] = a.yds / g, a.rec / g
    for c in ("yds_pg", "rec_pg"):
        a[c + "_rank"] = a.groupby("pos")[c].rank(method="min").astype(int)
    lg = a.groupby("pos").yds_pg.transform("mean")
    a["lg_yds_pg"] = lg
    a["ratio"] = (a.yds_pg * g + lg * PRIOR_GAMES) / (lg * (g + PRIOR_GAMES))
    return a


def offense_snaps(snaps: pd.DataFrame, gsis_by_pfr: dict) -> pd.DataFrame:
    s = snaps[(snaps.game_type == "REG") & (snaps.offense_snaps > 0)]
    s = s.assign(receiver_player_id=s.pfr_player_id.map(gsis_by_pfr)).dropna(subset=["receiver_player_id"])
    return s[["receiver_player_id", "week", "offense_pct"]].drop_duplicates(["receiver_player_id", "week"])


def receivers(q: pd.DataFrame, snaps: pd.DataFrame) -> pd.DataFrame:
    """Per player: season and last-5 per-game targets, catches, yards and his own zone mix (all teams he played for).
    A game he played without a target counts as zero."""
    q = q[q.pos.notna()]
    pg = q.groupby(["receiver_player_id", "week"]).agg(
        tgt=("yds", "size"), rec=("complete_pass", "sum"), yds=("yds", "sum")).reset_index()
    pg = pg.merge(snaps[snaps.receiver_player_id.isin(pg.receiver_player_id)], how="outer", on=["receiver_player_id", "week"])
    pg[["tgt", "rec", "yds"]] = pg[["tgt", "rec", "yds"]].fillna(0)
    pg["pos"] = pg.receiver_player_id.map(q.groupby("receiver_player_id").pos.last())
    pg = pg.sort_values("week")
    rows = []
    for (pid, pos), d in pg.groupby(["receiver_player_id", "pos"]):
        l5, l3 = d.tail(5), d.tail(3)
        rows.append({"pid": pid, "pos": pos, "g": len(d), "tgt": d.tgt.mean(), "rec": d.rec.mean(), "yds": d.yds.mean(),
                     "tgt5": l5.tgt.mean(), "rec5": l5.rec.mean(), "yds5": l5.yds.mean(), "tgt3": l3.tgt.mean(),
                     "snap2": d.tail(2).offense_pct.mean(), "last_week": int(d.week.max())})
    r = pd.DataFrame(rows).set_index("pid")
    mix = q.groupby(["receiver_player_id", "zone"]).size().unstack(fill_value=0).reindex(columns=ZONES, fill_value=0)
    r["adot"] = q.groupby("receiver_player_id").air_yards.mean()
    lg = q.groupby(["pos", "zone"]).size().unstack(fill_value=0).reindex(columns=ZONES, fill_value=0)
    lg = lg.div(lg.sum(axis=1), axis=0)
    n = mix.reindex(r.index).to_numpy(float)              # 10 league-average targets of prior on the zone mix
    r[ZONES] = (n + 10 * lg.loc[r.pos].to_numpy()) / (n.sum(axis=1, keepdims=True) + 10)
    return r


def score(r: pd.DataFrame, dz: pd.DataFrame, dp: pd.DataFrame, defteam: str) -> pd.DataFrame:
    """Matchup multiplier for each receiver against one defense: half his zones, half his position."""
    dz = dz[(dz.defteam == defteam) & (dz.p == "ALL")].set_index("zone").reindex(ZONES)
    z = dz.ratio.to_numpy()
    p = dp[dp.defteam == defteam].set_index("pos").ratio
    o = r.copy()
    m = o[ZONES].to_numpy(float) * z
    o["zone_fit"] = m.sum(axis=1)
    o["pos_fit"] = o.pos.map(p).astype(float)      # an empty lineup would otherwise come back as text
    o["mult"] = (o.zone_fit + o.pos_fit) / 2
    o["base"] = (o.yds5 + o.yds) / 2
    o["gain"] = o.base * (o.mult - 1)
    soft = o[ZONES].to_numpy(float) * np.clip(dz.heat.to_numpy() - 1, 0, None)
    o["best_zone"] = [ZONES[i] for i in soft.argmax(axis=1)]
    return o


def picks(s: pd.DataFrame) -> tuple[str | None, str | None]:
    """(strong edge, breakout candidate) player ids. Either is None when the defense gives nobody a real plus."""
    s = s[(s.snap2 >= MIN_SNAPS) & (s.mult >= MIN_MULT)]
    e = s[s.tgt5 >= MIN_EDGE_TGT].sort_values("gain", ascending=False)
    edge = e.index[0] if len(e) else None
    trend = 1 + 0.5 * np.clip(s.tgt3 / s.tgt - 1, -0.5, 0.5)
    b = s.assign(b=s.mult * trend)[(s.tgt5 >= MIN_BREAK_TGT) & (s.index != edge)]
    b = b.sort_values("b", ascending=False)
    return edge, (b.index[0] if len(b) else None)
