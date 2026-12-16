"""Miss taxonomy for graded weeks.

Ceiling call  = a player in the week's top `k_call` by P(breakout) (default 20; Precision@K uses the top 10).
False negative = a breakout that was not a ceiling call.  False positive = a top-10 call that did not break out.

Two labels per miss:
  driver (Phase 2):  "volume"      opportunities (targets + carries) >= 1.5x his rolling rate and +3, or snap share
                                   +15 pts over his last 3 (role change, injury ahead of him);
                     "efficiency"  everything else that broke out (zone mismatch / YAC / explosive plays)
                     For a false positive, "volume" = opportunities <= 0.6x rolling or snaps -20 pts (left early,
                     benched), else "efficiency" (got the work, did nothing with it).
  cause (Phase 4, first match wins):
     injury_role   the volume rule above
     weather       game wind >= 15 mph or freezing precipitation
     turnover_luck own team gave the ball away >= 3 times (FP) or the defense took it away >= 3 times (FN)
     scheme_zone   his zone mix this game moved away from his profile (total variation >= 0.35 on >= 5 located
                   targets), or the defense gave up a zone it had held (the player's top game zone had defensive
                   weakness < 0.9 before the game)
     variance      none of the above (TD luck, one long play) - not a reason to change weights
Only scheme_zone misses feed the weekly weight proposal.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data, grid

TV_SHIFT = 0.35


def giveaways(season: int) -> dict:
    p = data.pbp(season)
    g = p.groupby(["game_id", "posteam"]).apply(lambda x: int(x.interception.sum() + x.fumble_lost.sum()),
                                                include_groups=False)
    return g.to_dict()


def _tv(row, prof_cols):
    z = np.array([row[f"z{i}"] for i in range(grid.NZ)], dtype=float)
    if z.sum() < 5:
        return np.nan
    p = np.array([row[c] for c in prof_cols], dtype=float)
    if not np.isfinite(p).all() or p.sum() <= 0:
        return np.nan
    return 0.5 * np.abs(z / z.sum() - p / p.sum()).sum()


def tag(df: pd.DataFrame, season: int, k=10, k_call=20, profiles: pd.DataFrame | None = None,
        weak: pd.DataFrame | None = None) -> pd.DataFrame:
    """df = one week's feature rows + labels + p_breakout. Returns the misses with driver/cause tags."""
    d = df.copy()
    d["rank"] = d.p_breakout.rank(ascending=False, method="first")
    fn = d[(d.breakout == 1) & (d["rank"] > k_call)].assign(miss="FN")
    fp = d[(d.breakout == 0) & (d["rank"] <= k)].assign(miss="FP")
    m = pd.concat([fn, fp])
    if m.empty:
        return m
    gv = giveaways(season)
    opp_roll = m.tgt_pg_l7.fillna(0) + m.car_pg_l7.fillna(0)
    opp_game = m.targets_game.fillna(0) + m.carries_game.fillna(0)
    dsnap = m.snap_pct_game.astype(float) - m.snap_pct_l3.astype(float)
    vol_up = ((opp_game >= 1.5 * opp_roll) & (opp_game >= opp_roll + 3)) | (dsnap >= 0.15)
    vol_dn = (opp_game <= 0.6 * opp_roll) | (dsnap <= -0.20)
    m["driver"] = np.where(m.miss.eq("FN"), np.where(vol_up, "volume", "efficiency"),
                           np.where(vol_dn, "volume", "efficiency"))
    prof_cols = [f"p{i}" for i in range(grid.NZ)]
    if profiles is not None:
        m = m.join(profiles[prof_cols], on="player_id")
        m["zone_tv"] = [_tv(r, prof_cols) for _, r in m.iterrows()]
    else:
        m["zone_tv"] = np.nan
    if weak is not None:
        w = weak.set_index(["defteam", "zone"]).weakness
        top = m[[f"z{i}" for i in range(grid.NZ)]].values.argmax(axis=1)
        has = m[[f"z{i}" for i in range(grid.NZ)]].values.sum(axis=1) > 0
        m["top_game_zone"] = [grid.ZONES[t] if h else None for t, h in zip(top, has)]
        m["def_weak_top_game_zone"] = [w.get((o, t), np.nan) if h else np.nan for o, t, h in zip(m.opp, top, has)]
    else:
        m["top_game_zone"], m["def_weak_top_game_zone"] = None, np.nan
    own = np.array([gv.get((g, t), 0) for g, t in zip(m.game_id, m.team)])
    take = np.array([gv.get((g, o), 0) for g, o in zip(m.game_id, m.opp)])
    weather = (m.wind.astype(float).fillna(0) >= 15) | m.freeze.fillna(False).astype(bool)
    turnover = np.where(m.miss.eq("FP"), own >= 3, take >= 3)
    scheme = (m.zone_tv >= TV_SHIFT) | (m.def_weak_top_game_zone < 0.9)
    vol = np.where(m.miss.eq("FN"), vol_up, vol_dn)
    m["cause"] = np.select([vol, weather, turnover, scheme], ["injury_role", "weather", "turnover_luck", "scheme_zone"],
                           default="variance")
    keep = ["season", "week", "game_id", "team", "opp", "player_id", "name", "pos", "miss", "rank", "p_breakout",
            "ppr", "rec_yds", "rush_yds", "tds", "targets_game", "carries_game", "tgt_pg_l7", "car_pg_l7",
            "snap_pct_game", "snap_pct_l3", "mismatch", "top_zone", "top_game_zone", "zone_tv",
            "def_weak_top_game_zone", "wind", "freeze", "driver", "cause"]
    return m[[c for c in keep if c in m.columns]].sort_values(["miss", "rank"])
