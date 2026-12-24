"""GHOST6 Portfolio Exposure Intelligence V1: what a set of picks has in common, and what one wrong assumption costs.

Each pick is linked to the football assumptions it needs: the player, his opportunity pool, his quarterback, a game
script, an efficiency level, a defensive weakness, a touchdown. Two picks that share an assumption can fail together
even when the names differ. Where joint draws exist, the shared failure is measured instead of guessed. Nothing here
changes a player's forecast.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import numpy as np

VERSION = "portfolio-exposure/1"
RECEIVING, RUSHING = {"targets", "receptions", "rec_yds"}, {"carries", "rush_yds"}
KIND = {"player": "PLAYER", "volume": "OPPORTUNITY", "workload": "OPPORTUNITY", "quarterback": "QUARTERBACK", "script": "GAME_SCRIPT", "efficiency": "EFFICIENCY", "defense": "DEFENSE", "touchdown": "TOUCHDOWN"}
JOINT_EXCESS = .03           # joint failure this far above independence is called correlated failure
MAX_PER_ASSUMPTION = 1       # picks allowed on one volume assumption before review


def assumptions(p):
    """{(kind, key): True if the pick needs it high, False if low} for one pick."""
    up, m, g, t = p["side"] == "over", p["market"], p["game_id"], p["team"]
    out = {("player", p["player_id"]): up}
    if m in RECEIVING or m in ("pass_yds", "pass_att"):
        out[("volume", f"{g}:{t}:passing volume")] = up
        if p.get("quarterback"):
            out[("quarterback", f"{g}:{t}:{p['quarterback']}")] = up
        if m in RECEIVING:
            out[("workload", f"{g}:{p['player_id']}:targets")] = up
    if m in RUSHING or m == "rush_rec_yds":
        out[("volume", f"{g}:{t}:rushing volume")] = up
        out[("workload", f"{g}:{p['player_id']}:carries")] = up
    if m == "anytime_td":
        out[("touchdown", f"{g}:{t}:red-zone touchdowns")] = up
    if p.get("needs_script"):
        out[("script", f"{g}:{p['needs_script']}")] = True
    if (p.get("efficiency_vs_usual") or 0) > 1.1 and up:
        out[("efficiency", f"{g}:{t}:{'receiving' if m in RECEIVING else 'passing' if m.startswith('pass') else 'rushing'} efficiency above usual")] = True
    for d in p.get("defense_assumptions") or []:
        out[("defense", f"{g}:{d}")] = up
    return out


def opposite(a, b):
    """Scripts that cannot both happen, for example HOU leading by 8 and PHI leading by 8."""
    ka, kb = a.split(":", 1), b.split(":", 1)
    return ka[0] == kb[0] and ka[1] != kb[1]


def joint(a, b):
    """Measured joint failure from paired draws of the same game (hit arrays), else None."""
    x, y = a.get("_hits"), b.get("_hits")
    if x is None or y is None or a["game_id"] != b["game_id"] or len(x) != len(y):
        return None
    fa, fb = 1 - np.mean(x), 1 - np.mean(y)
    both = float(np.mean(~(np.asarray(x, bool) | np.asarray(y, bool))))
    return {"both_fail": round(both, 4), "if_independent": round(float(fa * fb), 4), "excess": round(both - float(fa * fb), 4), "draws": len(x), "basis": "stress draws with the game script switched on; uncalibrated"}


def analyze(picks, tickets=None, peers=None):
    """picks: dicts with pick_id, game_id, team, player_id, player, market, side, line, best first. tickets: {name: [pick_id]}.

    Everything shared is reported. A reason code goes to a pick only when an earlier pick already carries the same
    assumption, so the first use of an assumption is not punished. `peers` limits which earlier picks count.
    """
    place = {p["pick_id"]: n for n, p in enumerate(picks)}
    count = set(place) if peers is None else set(peers)
    later = lambda i, group: any(j in count and place[j] < place[i] for j in group)
    by, graph = {p["pick_id"]: p for p in picks}, defaultdict(list)
    needs = {i: assumptions(p) for i, p in by.items()}
    for i, a in needs.items():
        for k, high in a.items():
            graph[k].append((i, high))
    codes, shared, conflicts = defaultdict(set), [], []
    for (kind, key), uses in sorted(graph.items()):
        ids = [i for i, _ in uses]
        if len(ids) < 2:
            continue
        same = defaultdict(list)
        for i, high in uses:
            same[high].append(i)
        for high, group in same.items():
            if len(group) < 2:
                continue
            people = sorted({by[i]["player"] for i in group})
            shared.append({"kind": KIND[kind], "assumption": key, "needs": "high" if high else "low", "picks": group, "players": people, "different_players": len(people) > 1,
                           "tickets": sorted(t for t, legs in (tickets or {}).items() if set(legs) & set(group)), "if_wrong": f"{len(group)} picks lose their main support at once"})
            for i in (i for i in group if later(i, group)):
                if kind == "player":
                    codes[i].add("REPEATED_PLAYER_EXPOSURE")
                elif kind in ("volume", "workload", "quarterback") and len(group) > MAX_PER_ASSUMPTION:
                    codes[i].add("SHARED_OPPORTUNITY_EXPOSURE")
                elif kind in ("script", "efficiency", "defense", "touchdown"):
                    codes[i].add("CORRELATED_FAILURE_RISK")
        if kind != "player" and len(same) == 2:
            conflicts.append({"kind": KIND[kind], "assumption": key, "needs_high": same[True], "needs_low": same[False]})
            for i in (i for high in same for i in same[high] if later(i, same[not high])):
                codes[i].add("CONFLICTING_GAME_SCRIPT" if kind == "script" else "CONFLICTING_OPPORTUNITY")
    scripts = [(k[1], i) for k, uses in graph.items() if k[0] == "script" for i, _ in uses]
    for (sa, a), (sb, b) in combinations(scripts, 2):
        if a != b and opposite(sa, sb):
            conflicts.append({"kind": "GAME_SCRIPT", "assumption": f"{sa} against {sb}", "needs_high": [a], "needs_low": [b]})
            for x, y in ((a, b), (b, a)):
                if later(x, [y]):
                    codes[x].add("CONFLICTING_GAME_SCRIPT")
    pairs = []
    for a, b in combinations(picks, 2):
        common = sorted(f"{k}: {v}" for k, v in set(needs[a["pick_id"]]) & set(needs[b["pick_id"]]) if needs[a["pick_id"]][k, v] == needs[b["pick_id"]][k, v])
        j = joint(a, b)
        if common or (j and j["excess"] >= JOINT_EXCESS):
            pairs.append({"picks": [a["pick_id"], b["pick_id"]], "shared_assumptions": common, "joint_failure": j or {"status": "UNSUPPORTED_JOINT_PROBABILITY", "why": "no paired draws for these two picks"}})
            if j and j["excess"] >= JOINT_EXCESS:
                if a["pick_id"] in count:
                    codes[b["pick_id"]].add("CORRELATED_FAILURE_RISK")
    players = defaultdict(list)
    for p in picks:
        players[p["player_id"]].append(p)
    who = [{"player_id": k, "player": v[0]["player"], "picks": len(v), "markets": sorted({p["market"] for p in v}), "thresholds": sorted({p["line"] for p in v}),
            "tickets": sorted(t for t, legs in (tickets or {}).items() if {p["pick_id"] for p in v} & set(legs))} for k, v in players.items()]
    top = max((len({i for i, _ in u}) for k, u in graph.items() if k[0] != "player"), default=0)
    return {"version": VERSION, "picks": len(picks), "tickets": {t: len(v) for t, v in (tickets or {}).items()}, "players": sorted(who, key=lambda r: -r["picks"]), "shared_assumptions": shared, "conflicts": conflicts, "pairs": pairs,
            "concentration": {"largest_shared_assumption": top, "share_of_picks": round(top / len(picks), 3) if picks else 0.0}, "reason_codes": {i: sorted(c) for i, c in codes.items()},
            "graph": {"picks": sorted(by), "links": [{"pick": i, "kind": KIND[k], "assumption": key, "needs": "high" if h else "low"} for (k, key), u in sorted(graph.items()) for i, h in u]},
            "limit": "Links between picks come from the listed football assumptions. Not every correlation is known."}


def same_failure(a, b):
    """What two picks would still share if one replaced the other. An empty list means the old risk is gone."""
    x, y = assumptions(a), assumptions(b)
    return sorted(f"{KIND[k[0]]}: {k[1]}" for k in set(x) & set(y) if k[0] != "player" and x[k] == y[k])
