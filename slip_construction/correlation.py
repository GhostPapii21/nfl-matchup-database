"""Pluggable correlation hook for the slip generator.

The SGP correlation study (branch research/sgp-correlation-20261211, path research/sgp_correlation/)
can drop in its rules without touching generator.py:

  python -m slip_construction.generator ... \
      --joint-fn research.sgp_correlation.rules:joint_probability \
      --conflicts-fn research.sgp_correlation.rules:conflicts

Contracts
  joint_probability(legs: list[dict], context: dict) -> tuple[float, str]
      legs carry player, team, position, game, market, side, line, p_hit. Return (probability, note).
  conflicts(legs: list[dict], context: dict) -> list[str]
      Return human-readable reasons the set of legs must not share a slip. Empty list = OK.

Defaults below are deliberately simple: independence, plus a short list of obvious conflicts.
"""
from __future__ import annotations

import importlib
import math
from typing import Callable

JointFn = Callable[[list, dict], tuple]
ConflictFn = Callable[[list, dict], list]


def default_joint_probability(legs: list, context: dict) -> tuple:
    p = math.prod(l["p_hit"] for l in legs)
    same_game = len({l.get("game") for l in legs}) == 1 and len(legs) > 1
    note = "independence assumed (product of leg probabilities)"
    if same_game:
        note += "; same-game correlation NOT modeled yet (pending research/sgp_correlation rules)"
    return p, note


# Each rule: (name, fn(legs, context) -> str | None)
def _opposite_sides(legs, _c):
    seen = {}
    for l in legs:
        k = (l.get("player"), l.get("market"))
        if k in seen and seen[k] != l.get("side"):
            return f"{l.get('player')} {l.get('market')}: over and under on the same slip"
        seen[k] = l.get("side")
    return None


def _same_player_market(legs, _c):
    keys = [(l.get("player"), l.get("market")) for l in legs]
    dup = {k for k in keys if keys.count(k) > 1}
    return f"same player+market twice: {sorted(dup)}" if dup else None


def _under_with_overs(legs, c):
    by = {}
    for l in legs:
        by.setdefault(l.get("game"), []).append(l)
    for g, ls in by.items():
        if any(l.get("market") == "game_total" and l.get("side") == "under" for l in ls) and \
                sum(l.get("side") == "over" and l.get("market") != "game_total" for l in ls) >= 2:
            return f"{g}: game under stacked with 2+ player overs"
    return None


def _two_rb_rush_overs_same_team(legs, _c):
    teams = [l.get("team") for l in legs if l.get("position") == "RB" and l.get("market") == "rush_yds" and l.get("side") == "over"]
    dup = {t for t in teams if teams.count(t) > 1}
    return f"two RB rushing overs on {sorted(dup)} split the same carries" if dup else None


DEFAULT_CONFLICT_RULES = [
    ("opposite_sides", _opposite_sides),
    ("same_player_market", _same_player_market),
    ("under_with_overs", _under_with_overs),
    ("two_rb_rush_overs_same_team", _two_rb_rush_overs_same_team),
]


def default_conflicts(legs: list, context: dict) -> list:
    out = []
    for name, fn in DEFAULT_CONFLICT_RULES:
        r = fn(legs, context)
        if r:
            out.append(f"{name}: {r}")
    return out


def load_hook(spec: str | None, default):
    """'package.module:function' -> callable; None -> default."""
    if not spec:
        return default
    mod, _, fn = spec.partition(":")
    return getattr(importlib.import_module(mod), fn)
