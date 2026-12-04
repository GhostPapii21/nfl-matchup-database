"""Point-in-time grinder environment diagnostics; no production weight overrides."""
from datetime import datetime
from math import isfinite

TAG = "GRINDER_ENV: Fade TDs / Target Underneath Volume"

def number(x):
    if isinstance(x, bool):
        return None
    try:
        x = float(x)
        return x if isfinite(x) else None
    except (TypeError, ValueError):
        return None

def stamp(x):
    try:
        t = datetime.fromisoformat(x.replace("Z", "+00:00"))
        return t if t.utcoffset() is not None else None
    except (AttributeError, TypeError, ValueError):
        return None

def all_known(*values):
    return False if False in values else None if None in values else True

def any_known(*values):
    return True if True in values else None if None in values else False

def le(x, limit):
    return None if x is None else x <= limit

def ge(x, limit):
    return None if x is None else x >= limit

def rank_le(x, limit):
    x = number(x)
    return None if x is None or x < 1 or x > 32 or not x.is_integer() else x <= limit

def evaluate(inputs, *, as_of, kickoff):
    """Accept sourced pregame snapshots. Unknown inputs never become false evidence.

    market: same-book opening/latest totals and spread with quote timestamps.
    teams: exactly two keyed offense/defense profiles, each with source and as_of.
    Rankings are supplied by the upstream opponent-adjusted league-wide estimator.
    light_box_percentile is 0..1; >= .75 is a provisional research definition.
    """
    inputs = inputs or {}
    cutoff, ko = stamp(as_of), stamp(kickoff)
    def valid_time(x):
        t = stamp(x)
        return bool(t and cutoff and ko and cutoff < ko and t <= cutoff and t < ko)
    market = inputs.get("market") or {}
    latest_ok = bool(market.get("source") and market.get("book") and valid_time(market.get("latest_at")))
    opening_ok = bool(latest_ok and market.get("opening_book") == market.get("book")
                      and valid_time(market.get("opening_at"))
                      and stamp(market["opening_at"]) <= stamp(market["latest_at"]))
    closing = number(market.get("closing_total")) if latest_ok else None
    opening = number(market.get("opening_total")) if opening_ok else None
    spread = number(market.get("spread")) if latest_ok else None
    closing = closing if closing is not None and closing > 0 else None
    opening = opening if opening is not None and opening > 0 else None
    delta = closing - opening if closing is not None and opening is not None else None
    teams = inputs.get("teams") or {}
    profiles = {}
    if len(teams) == 2:
        for team, row in teams.items():
            profiles[team] = row if row.get("source") and valid_time(row.get("as_of")) else {}
    def strong(row):
        return any_known(rank_le(row.get("epa_per_play_allowed_rank"), 12),
                         rank_le(row.get("explosive_play_rate_allowed_rank"), 12))
    def light(row):
        x = number(row.get("light_box_percentile"))
        return ge(x, .75) if x is not None and 0 <= x <= 1 else None
    defensive = all_known(*(strong(r) for r in profiles.values())) if profiles else None
    matches = {}
    for team, row in profiles.items():
        opp = next(r for k, r in profiles.items() if k != team)
        matches[team] = all_known(rank_le(row.get("neutral_script_run_rate_rank"), 10), light(opp))
    reasons = {
        "market_drop": le(delta, -2.5),
        "defensive_suppression": all_known(le(closing, 43), defensive),
        "run_light_box": all_known(le(closing, 43.5), le(abs(spread) if spread is not None else None, 4.5),
                                   any_known(*matches.values()) if matches else None),
    }
    flag = any_known(*reasons.values())
    return {"schema": "grinder-env/1", "grinder_game_flag": flag, "trigger_conditions": reasons,
            "opening_total": opening, "closing_total": closing, "total_delta": delta,
            "abs_spread": abs(spread) if spread is not None else None, "team_run_match": matches,
            "tag": TAG if flag is True else None, "research_only": True,
            "projection_ready": False, "adjustments_applied": False,
            "input_evidence": {"market": market if latest_ok else None, "teams": profiles,
                               "as_of": as_of, "kickoff": kickoff},
            "adjustment_status": "UNFITTED_HISTORICAL_VALIDATION_REQUIRED"}

def redistribute(weights, outlet_scores, beta):
    """Research candidate: preserve allocated mass, including unassigned residual."""
    from math import exp
    if not isfinite(beta) or not 0 <= beta <= 5:
        raise ValueError("invalid research coefficient")
    if any(not isfinite(w) or w < 0 for w in weights):
        raise ValueError("invalid weights")
    if len(weights) != len(outlet_scores) or sum(weights) > 1 + 1e-9:
        raise ValueError("invalid target shares")
    if any(s is not None and (not isfinite(s) or not 0 <= s <= 1) for s in outlet_scores):
        raise ValueError("invalid outlet scores")
    mass = sum(weights)
    tilted = [w * exp(beta * (s if s is not None else 0)) for w,s in zip(weights,outlet_scores)]
    total = sum(tilted)
    return [w * mass / total for w in tilted] if total else list(weights)
