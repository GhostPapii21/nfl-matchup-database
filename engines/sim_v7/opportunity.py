"""Pregame opportunity priors for SIM V7.

Targets and carries are sampled *before* receptions/yards/TDs. This adapter only
consumes documented pregame board opportunity shares, by GSIS ID; missing snap,
route and personnel assignment evidence stays missing rather than fabricated.
Team totals remain determined by the possession/pace/script engine.
"""
from __future__ import annotations

import math

from . import data as D

def _number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError):
        return None

def _share(row: dict, kind: str):
    inputs = row.get("inputs") or {}
    for field in (f"{kind}_share_used", f"{kind}_share_window"):
        value = _number(inputs.get(field))
        if value is not None and 0 <= value <= 1:
            return value, field
    return None, None

def opportunity_profiles(board: dict, cutoff: str) -> dict:
    """Team -> opportunity priors; raw data preserves provenance for audit."""
    out = {}
    for side in (board.get("sides") or {}).values():
        team = side.get("offense")
        if not team:
            continue
        opportunity = side.get("opportunity") or {}
        roles = {}
        for section, market in (("receivers", "target"), ("rushers", "carry")):
            for row in opportunity.get(section) or []:
                pid = row.get("player_id")
                if not pid:
                    continue
                share, field = _share(row, market)
                if share is None:
                    continue
                role = roles.setdefault(pid, {"player_id": pid, "position": row.get("pos")})
                role[market] = {"share": share, "source": f"board.opportunity.{section}.inputs.{field}",
                                "status": "MEASURED_PREGAME_BOARD"}
        out[D.NV.get(team, team)] = {
            "status": "EXPERIMENTAL_UNVALIDATED_OPPORTUNITY",
            "source_cutoff": cutoff,
            "receivers": {pid: v["target"] for pid, v in roles.items() if "target" in v},
            "rushers": {pid: v["carry"] for pid, v in roles.items() if "carry" in v},
            "team_pass_attempts_reference": _number(opportunity.get("team_pass_attempts")),
            "team_rush_attempts_reference": _number(opportunity.get("team_rush_attempts")),
            "unavailable": ["player_routes_run", "personnel_snaps", "play_level_coverage_assignments"],
            "note": "Team volume is independently simulated by pace/script. Shares only allocate opportunity; no weather/script applied twice.",
        }
    return out

def blended_share(history: float, observed: float | None, *, weight: float = .50) -> float:
    """Preserve recent game-level variance while integrating pregame expected role."""
    h = float(history)
    if observed is None or not math.isfinite(float(observed)):
        return h
    return max(0., min(.85, (1-weight)*h + weight*float(observed)))

def allocate_means(history: list, ids: list, priors: dict, *,
                   reserve: float = .03, weight: float = .50,
                   recent_five: dict | None = None, recent_weight: float = .25,
                   fill_reserve: bool = False, cap: float = .95) -> list:
    """Blend player opportunity priors while preserving an explicit other-player bucket.

    fill_reserve=True (used for carries): when the modelled active players' shares sum to LESS than
    1-reserve, scale them UP to 1-reserve. Each share is measured in games the player was active, so a
    shortfall is mass that belonged to players who are now out or gone. Without this it fell into the
    generic other bucket and lead backs were under-projected when a teammate was out (Week 12 forensics,
    engines/spatial/RESULTS.md). The other bucket keeps exactly `reserve`.
    """
    means = []
    for pid, (mu, var) in zip(ids, history):
        val = (priors.get(pid) or {}).get("share")
        blended=blended_share(mu, val, weight=weight)
        # Last-five observed opportunity is a distinct, partial-weight prior.
        # Do not add it when fewer than three team games are available.
        five=(recent_five or {}).get(pid) or {}
        obs=_number(five.get("share"))
        if obs is not None and 0 <= obs <= 1 and five.get("team_games",0)>=3:
            blended=blended_share(blended,obs,weight=recent_weight)
        means.append([blended,var])
    s = sum(x[0] for x in means)
    if s > 0 and (s > 1-reserve or fill_reserve):
        scale = (1-reserve)/s
        for x in means:
            x[0] = min(x[0]*scale, cap)
    return [(float(m), float(v)) for m,v in means]


def apply_workload(means: list, ids: list, workload: dict | None, kind: str) -> list:
    """Opt-in returning-player workload scenario (Equation V evidence). Empty/None -> means returned unchanged
    (production default). workload = {gsis: {"carry": r, "target": r}}: the player's mean share is multiplied by r
    and the share he gives up (or takes) is redistributed to the OTHER modelled players of the same list in proportion
    to their means, so team opportunity is conserved and the OTHER bucket is untouched. r = 0 means inactive.
    {"carry_share": s, "target_share": s} sets the expected share to the pre-absence baseline share x ratio directly
    (Equation V defines the ratio against the pre-absence baseline; the blended engine mean of a player back from a
    multi-week absence is diluted by the missed games through the board/last-five priors)."""
    if not workload:
        return means
    out = [[float(m), float(v)] for m, v in means]
    for i, pid in enumerate(ids):
        w = workload.get(pid) or {}
        r, absval = w.get(kind), w.get(f"{kind}_share")
        if r is None and absval is None:
            continue
        old = out[i][0]
        if absval is not None:
            new = max(min(float(absval), .85), 1e-4)
            r = new / max(old, 1e-9)
        else:
            r = max(0.0, float(r))
            new = max(min(old * r, .85), 1e-4)
        delta = old - new
        rest = [j for j in range(len(out)) if j != i and ids[j] not in workload]
        tot = sum(out[j][0] for j in rest)
        out[i][0] = new
        out[i][1] = max(min(out[i][1] * (r * r if r < 1 else 1.0), new * (1 - new) * 0.9), 1e-8)
        if tot > 0:
            for j in rest:
                out[j][0] = min(out[j][0] + delta * out[j][0] / tot, .85)
    return [(float(m), float(v)) for m, v in out]


def blend_recent_catch_rate(baseline: float, recent: dict | None,
                            weight: float = .20, min_targets: int = 10) -> float:
    """Shrink the last-five catch rate toward the league/season posterior.

    This only changes conditional conversion *after* targets have been drawn;
    a missing/small last-five sample cannot create efficiency.
    """
    base=float(baseline)
    r=recent or {}
    rate=_number(r.get("catch_rate"))
    targets=_number(r.get("targets"))
    if rate is None or targets is None or targets < min_targets or not 0<=rate<=1:
        return base
    return max(.01,min(.99,(1-weight)*base+weight*rate))
