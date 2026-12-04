"""Opt-in opponent evidence from dated public PBP. No tilt or assignments."""
from collections import Counter, defaultdict
from datetime import date
from math import ceil, isfinite
from fractions import Fraction
from zoneinfo import ZoneInfo

from .breakout_proxies import _cutoff


def _depth(x):
    if type(x) not in (int, float) or not isfinite(x):
        return None
    return "short" if x < 10 else "middle" if x < 20 else "deep"


def _pressure(row):
    a, b = row.get("qb_hit"), row.get("sack")
    return True if a is True or b is True else False if a is False and b is False else None


def _role_aggregates(games):
    """Compute actual target counts for fixed prior-three-game leaders once."""
    days = defaultdict(list)
    for (_, off), records in games:
        days[records[0]["game_date"]].append((off, records))
    history, result = defaultdict(list), {"WR1":defaultdict(Counter), "TE1":defaultdict(Counter)}
    for _, group in sorted(days.items()):
        per_team = Counter(t for t,_ in group)
        updates = {}
        for off, rows in group:
            if per_team[off] > 1:
                continue
            named = [r for r in rows if isinstance(r["player_id"], str) and r["player_id"]]
            if not named:
                continue
            updates[off] = {pos:Counter(r["player_id"] for r in named if r["position"] == pos)
                            for pos in ("WR","TE")}
            if len(history[off]) < 3:
                continue
            targets = Counter(r["player_id"] for r in named)
            for pos in ("WR","TE"):
                previous = sum((m[pos] for m in history[off][-3:]), Counter())
                if previous:
                    leader = min(previous, key=lambda pid: (-previous[pid],pid))
                    result[pos+"1"][rows[0]["defense"]].update(games=1, n=targets[leader], d=len(named))
        for off, m in updates.items():
            history[off].append(m)
    return result


def defense_reports(rows, *, as_of_utc, min_games=3, league_min_teams=24, _include_defense=None):
    """Aggregate all defenses at a cutoff once; cache per date in a replay.

    Required identity: game_id, play_id, game_date, offense, defense.
    Optional: player_id/position (null if no named target), air_yards, pass_location,
    qb_hit/sack (real booleans or null, never imputed). Exclude cutoff Eastern
    date itself. Caller pins PBP and verifies source-publication provenance.
    """
    cutoff = _cutoff(as_of_utc).astimezone(ZoneInfo("America/New_York")).date()
    if any(type(n) is not int or n < 1 for n in (min_games, league_min_teams)):
        raise ValueError("positive integer minima required")
    groups, conflicts = defaultdict(dict), set()
    for row in rows:
        keys = ("game_id", "offense", "defense", "play_id")
        if any(not isinstance(row.get(k), str) or not row[k].strip() for k in keys):
            continue
        try:
            day = date.fromisoformat(row.get("game_date"))
        except (ValueError, TypeError):
            continue
        if day >= cutoff or row["offense"] == row["defense"]:
            continue
        game, play = (row["game_id"], row["offense"]), row["play_id"]
        saved = {k:row.get(k) for k in (*keys, "game_date","player_id","position","air_yards","pass_location","qb_hit","sack")}
        if play in groups[game] and saved != groups[game][play]:
            conflicts.add(game)
        groups[game][play] = saved
    valid = []
    teams = defaultdict(list)
    for game, plays in groups.items():
        if len({(p["defense"], p["game_date"]) for p in plays.values()}) != 1:
            conflicts.add(game)
        if game not in conflicts:
            records = list(plays.values())
            valid.append((game, records))
            teams[records[0]["defense"]].extend(records)
    totals = _role_aggregates(valid)
    names = {*teams, *([_include_defense] if _include_defense else [])}
    return {d:_team_report(d, teams[d], totals, as_of_utc, cutoff, min_games, league_min_teams, len(conflicts))
            for d in sorted(names)}


def _team_report(defense, team, totals, as_of_utc, cutoff, min_games, league_min_teams, conflicts):
    roles = {}
    for role, data in totals.items():
        m = data.get(defense, Counter())
        peer = sum((z for name,z in data.items() if name != defense), Counter())
        summary = lambda c: {"games":c["games"], "role_targets":c["n"], "all_targets":c["d"],
                             "target_share":c["n"]/c["d"] if c["games"] >= min_games and c["d"] else None}
        own, league = summary(m), summary(peer)
        distributions = {d:Fraction(v["n"],v["d"]) for d,v in data.items() if v["games"] >= min_games and v["d"]}
        score = distributions.get(defense)
        rankable = score is not None and len(distributions) >= league_min_teams
        below = sum(x < score for x in distributions.values()) if rankable else None
        tied = sum(x == score for x in distributions.values()) if rankable else None
        quartile = below+tied <= ceil(len(distributions)/4) if rankable else None
        a,b = own["target_share"],league["target_share"]
        delta = b-a if a is not None and b is not None else None
        roles[role] = {"opponents_facing_defense":own,"league_excluding_defense":league,
                       "league_minus_defense_share":delta,"eligible_defenses":len(distributions),
                       "ascending_allowed_share_rank":below+1 if rankable else None,"tied_at_rank":tied,
                       "top_quartile":quartile,"trigger":quartile is True and delta is not None and delta > 0}
    named = [r for r in team if isinstance(r["player_id"], str) and r["player_id"]]
    pressure = Counter(_pressure(r) for r in team)
    n = pressure[True]+pressure[False]
    keys = ("short","middle","deep")
    depth_counts = Counter(_depth(r["air_yards"]) for r in named)
    locations = ("left", "middle", "right")
    def location(row):
        value = row.get("pass_location")
        return value if value in locations else "unknown"
    zone_counts = Counter((location(r), _depth(r["air_yards"]) or "unknown") for r in named)
    by_location = {side: {band:zone_counts[side,band] for band in (*keys,"unknown")}
                   for side in (*locations,"unknown")}

    mix = {}
    for label, status in (("hit_or_sack",True),("neither_logged",False),("unknown",None)):
        counts = Counter(_depth(r["air_yards"]) for r in named if _pressure(r) is status)
        mix[label] = {**{key:counts[key] for key in keys},"unknown_depth":counts[None]}
    return {"status": "retrospective_descriptive_pbp" if team else "no_defense_data", "defense": defense,
            "as_of_utc": as_of_utc, "date_exclusive_eastern": cutoff.isoformat(),
            "roles": roles, "trigger_roles": [role for role in roles if roles[role]["trigger"]],
            "dropbacks": len(team), "named_targets": len(named), "unknown_depth_targets": depth_counts[None],
            "depth_target_counts": {key:depth_counts[key] for key in keys},
            "location_depth_target_counts": by_location,
            "unknown_location_targets": sum(by_location["unknown"].values()),
            "depth_definition": "short <10 including behind LOS; middle 10 to <20; deep >=20 air yards",
            "pressure_proxy": {"numerator":pressure[True], "denominator":n,
                               "rate":pressure[True]/n if n else None},
            "unknown_pressure_proxy_dropbacks":pressure[None], "target_depth_by_pressure_proxy":mix,
            "measured_pressure":None,"coverage_shell":None,"individual_assignment":None,
            "applied_multiplier":None,"point_in_time_verified":False,"conflicting_game_keys":conflicts,
            "projection_ready":False}



def opponent_defense_trigger(rows, *, defense, as_of_utc, min_games=3, league_min_teams=24):
    """Compatibility wrapper for one requested team; batch callers use defense_reports."""
    if not isinstance(defense, str) or not defense:
        raise ValueError("valid defense required")
    return defense_reports(rows, as_of_utc=as_of_utc, min_games=min_games,
                           league_min_teams=league_min_teams, _include_defense=defense)[defense]
