"""Strict last-five-team-game opportunity window from SIM V7 pregame context.

Zero-target games remain in the denominator. Every stat originates from
pregame nflverse play-by-play through ctx.cutoff; no box scores after kickoff.
"""
from __future__ import annotations

import math


def _number(value):
    try:
        x=float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def window(ctx, *, n_games: int = 5) -> dict:
    gids=list(ctx.game_ids)[-n_games:]
    games=ctx.games[ctx.games.game_id.isin(gids)]
    pgame=ctx.pgame[ctx.pgame.game_id.isin(gids)]
    pa=float(games.pa.sum()) if "pa" in games else 0.0
    ra=float(games.ra.sum()) if "ra" in games else 0.0
    rows={}
    for person in ctx.players.itertuples(index=False):
        pid=str(person.gsis)
        own=pgame[pgame.gsis==pid]
        values={k:float(own[k].sum()) if k in own else 0.0
                for k in ("tgt","rec","recyds","car","rushyds")}
        tg,rec,ry,car,ru=(
            values[k] for k in ("tgt","rec","recyds","car","rushyds")
        )
        observed=set(own.game_id)
        by_game=[]
        for gid in gids:
            x=own[own.game_id==gid]
            by_game.append({"game_id":gid,
                            "targets":int(x.tgt.sum()) if "tgt" in x else 0,
                            "receptions":int(x.rec.sum()) if "rec" in x else 0,
                            "receiving_yards":round(float(x.recyds.sum()),2) if "recyds" in x else 0.,
                            "carries":int(x.car.sum()) if "car" in x else 0,
                            "rushing_yards":round(float(x.rushyds.sum()),2) if "rushyds" in x else 0.,
                            "recorded_in_pbp":gid in observed})
        rows[pid]={
            "player_id":pid,"player":str(person.name),"position":str(person.pos),
            "team_games":len(gids),
            "targets":int(tg),"receptions":int(rec),"receiving_yards":round(ry,2),
            "carries":int(car),"rushing_yards":round(ru,2),
            "targets_per_team_game":round(tg/len(gids),3) if gids else None,
            "carries_per_team_game":round(car/len(gids),3) if gids else None,
            "target_share":round(tg/pa,5) if pa else None,
            "carry_share":round(car/ra,5) if ra else None,
            "catch_rate":round(rec/tg,5) if tg else None,
            "yards_per_catch":round(ry/rec,3) if rec else None,
            "yards_per_target":round(ry/tg,3) if tg else None,
            "rushing_yards_per_carry":round(ru/car,3) if car else None,
            "zero_target_games":sum(x["targets"]==0 for x in by_game),
            "games":by_game,
            "evidence":"MEASURED_PREGAME_PLAY_BY_PLAY",
            "source_cutoff":ctx.cutoff,
        }
    return {"team":ctx.team,"source_cutoff":ctx.cutoff,
            "game_ids":gids,"team_games":len(gids),
            "team_pass_attempts":round(pa,2),"team_rush_attempts":round(ra,2),
            "players":rows}


def shares(ctx, ids: list, market: str) -> dict:
    """GSIS -> five-game observed share, used upstream of MC/Bias draws."""
    if market not in ("target","carry"):
        raise ValueError("market must be target/carry")
    summary=window(ctx)
    key="target_share" if market=="target" else "carry_share"
    return {pid: {"share":p[key],"team_games":p["team_games"],
                  "source":"nflverse last five team games; includes zero stat games"}
            for pid in ids if (p:=summary["players"].get(pid)) and p[key] is not None
            and summary["team_games"] >= 3}


def target_requirement(yards: float, catch_rate: float | None,
                       yards_per_catch: float | None) -> dict:
    """Arithmetic feasibility, not an estimated probability."""
    cr=_number(catch_rate); ypr=_number(yards_per_catch)
    if cr is None or ypr is None or cr<=0 or ypr<=0:
        return {"status":"UNAVAILABLE","yards":yards,
                "required_catches":None,"required_targets":None}
    catches=math.ceil(yards/ypr)
    targets=math.ceil(catches/cr)
    return {"status":"ILLUSTRATIVE_ONLY","yards":yards,"required_catches":catches,
            "required_targets":targets,
            "note":"Based on last-five aggregated catch rate and yards/reception, not a simulated hit probability; rounded to whole catches/targets."}
