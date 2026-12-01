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
                   fill_reserve: bool = False, cap: float = .95,
                   max_vacancy_uplift: float | None = None) -> list:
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
        if max_vacancy_uplift is not None:
            # A vacated teammate share is NOT proof that a single available runner inherits it.
            # Keep unresolved volume in OTHER until audited role/availability evidence exists.
            if not math.isfinite(max_vacancy_uplift) or not 0 <= max_vacancy_uplift <= 1:
                raise ValueError("max_vacancy_uplift must be within [0,1]")
        for x in means:
            proposed = x[0] * scale
            if max_vacancy_uplift is not None and fill_reserve and scale > 1:
                proposed = min(proposed, x[0] + max_vacancy_uplift)
            x[0] = min(proposed, cap)
    return [(float(m), float(v)) for m,v in means]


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

def bounded_matchup_multiplier(value, max_abs_tilt=.15):
    """Conservative uncertainty guard for observational WR/CB matchup multipliers.

    This is an engineering bound, NOT a fitted predictive calibration.
    """
    x=_number(value)
    if x is None or x<=0 or not 0<=max_abs_tilt<1:
        raise ValueError("invalid matchup target share multiplier")
    return min(1+max_abs_tilt, max(1-max_abs_tilt, x))
