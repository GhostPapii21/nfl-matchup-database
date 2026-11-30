"""Assemble DOOE game inputs (TeamIn) from the spatial Context (player allocation structures) and DOOE Params."""
from __future__ import annotations

import numpy as np

from engines.spatial import data as SD
from engines.spatial.build import Context, VARIANTS, team_spec
from engines.spatial.validate import actives_for

from . import data as D
from .engine import TeamIn
from .models import share_history, vacated

SP_VARIANT = "V3_plus_def_completion"   # the spatial configuration used for the frozen Week 12 sp runs


def coach_of(game_id, team):
    """Head coach (pregame-knowable). Uses the team's most recent earlier game, so no row of the game itself
    is read (and games missing from play-by-play, e.g. LV_CLE, still resolve)."""
    p = D.raw()
    g = p.loc[p.game_id == game_id, "game_date"]
    date = g.iloc[0] if len(g) else "9999"
    h = p[((p.home_team == team) | (p.away_team == team)) & (p.game_date < date)].sort_values("game_date")
    if not len(h):
        return None
    r = h.iloc[-1]
    return r.home_coach if team == r.home_team else r.away_coach


def teams_wf(ctx: Context, gm, shares_pre, snaps, T, R, pos, sp_variant=SP_VARIANT):
    """Walk-forward game: snap-based active sets (same rule as engines.spatial.validate)."""
    act = {tm: actives_for(gm.game_id, tm, T, R, snaps, pos) for tm in (gm.home, gm.away)}
    if any(a[0] is None for a in act.values()):
        return None
    on = set(snaps[(snaps.game_id == gm.game_id) & (snaps.offense_snaps > 0)].gsis_id.dropna())
    out = {}
    for tm in (gm.home, gm.away):
        opp = gm.away if tm == gm.home else gm.home
        qb, rec, rush = act[tm]
        spec = team_spec(ctx, tm, opp, qb, rec, rush, VARIANTS[sp_variant])
        e = shares_pre.get((gm.game_id, tm), {"rush": {}, "tgt": {}})
        active = on if on else set(rec) | set(rush)
        out[tm] = TeamIn(team=tm, opp=opp, season=int(gm.season), coach=coach_of(gm.game_id, tm), qb=qb, spec=spec,
                         vac_rush=vacated(e["rush"], active), vac_tgt=vacated(e["tgt"], active))
    return out


def teams_slate(ctx: Context, gid, fz_meta, cutoff, season=2026, sp_variant=SP_VARIANT):
    """Live slate game from a frozen sim_v7 JSON meta block: the SAME census/active logic as engines.spatial.slate."""
    from engines.spatial.census import census
    from engines.spatial.fit import POS_GROUP
    g = fz_meta["game"]
    home, away = g["home"], g["away"]
    exclude = set(g.get("exclude", []))
    pos = SD.positions()
    week = int(gid.split("_")[1])
    _, state = share_history(cutoff)
    out = {}
    for tm, op in ((home, away), (away, home)):
        plist = fz_meta["players"][tm]
        base = {p["gsis"] for p in plist if p.get("role") == "SKILL"}
        qb = next((p["gsis"] for p in plist if p.get("role") == "QB"), None)
        c = census(tm, season, week, cutoff, base, exclude)
        if c.empty or c.player_id.duplicated().any():
            raise ValueError(f"{tm}: missing or duplicate roster census")
        rejected = set(c.loc[c.reason.str.startswith("EXCLUDED"), "player_id"]) | exclude
        if base - set(c.player_id) - exclude:
            raise ValueError(f"{tm}: base players missing from roster census")
        rec = sorted(set(c.loc[c.reason.str.startswith("PROJECTED"), "player_id"]) - rejected)
        if not qb or qb in exclude:
            raise ValueError(f"{tm}: missing or excluded starting QB")
        rush = sorted({p for p in rec if POS_GROUP.get(pos.get(p, "WR")) == "RB"} | ({qb} if qb else set()))
        spec = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS[sp_variant])
        e = state.get(tm, {"rush": {}, "tgt": {}})
        active = set(rec) | set(rush)
        out[tm] = TeamIn(team=tm, opp=op, season=season, coach=coach_of(gid, tm), qb=qb, spec=spec,
                         vac_rush=vacated(e["rush"], active), vac_tgt=vacated(e["tgt"], active))
    return out, home, away
