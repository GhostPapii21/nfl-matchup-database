"""Conditional player- and QB-specific matchup explanations (research only)."""
from __future__ import annotations


def _f(x):
    try:
        return float(x)
    except (ValueError, TypeError):
        return None


def player_hypotheses(side: dict, passing_zones: list, rushing_lanes: list) -> list:
    """Combine pregame opportunity with measured positional allowances, without fake CB assignments."""
    allowed = side.get("defense_allowed") or {}
    ranks = side.get("defense_rank") or {}
    opportunity = side.get("opportunity") or {}
    out = []
    for section, market in (("receivers", "receiving"), ("rushers", "rushing")):
        for player in opportunity.get(section) or []:
            inp = player.get("inputs") or {}
            key = "target_share_used" if market == "receiving" else "carry_share_used"
            share = _f(inp.get(key))
            if not player.get("player_id") or share is None:
                continue
            pos = player.get("pos") or ("RB" if market == "rushing" else "WR")
            stat = ("rb_rush_yards_pg" if market == "rushing" else
                    "te_rec_yards_pg" if pos == "TE" else
                    "rb_rec_yards_pg" if pos == "RB" else "wr_rec_yards_pg")
            ypg = _f(allowed.get(stat))
            league = _f((ranks.get(stat) or {}).get("league_avg"))
            ratio = ypg / league if ypg is not None and league and league > 0 else None
            threshold = .40 if market == "rushing" else .18
            edge = ("CONDITIONAL_OPPORTUNITY_EDGE" if share >= threshold and ratio is not None and ratio >= 1.1
                    else "VOLUME_CANDIDATE" if share >= threshold else "EDGE_NOT_ESTABLISHED")
            out.append({
                "player": player.get("player"), "player_id": player["player_id"],
                "position": pos, "market": market, "opportunity_share": round(share, 4),
                "opponent_allowance_pg": ypg, "league_average_pg": league,
                "opponent_allowance_vs_league": round(ratio, 3) if ratio is not None else None,
                "signal": edge,
                "reason": "Share of pregame team opportunity combined with opponent positional yards allowed.",
                "candidate_pass_zones": [z["zone"] for z in passing_zones[:2]] if market == "receiving" else [],
                "candidate_run_lanes": [z["direction"] for z in rushing_lanes[:2]] if market == "rushing" else [],
                "specific_cb_assignment": "UNAVAILABLE",
                "specific_safety_assignment": "UNAVAILABLE",
                "run_direction_alignment": "NOT_VERIFIED",
                "confidence": "EXPERIMENTAL_NOT_CALIBRATED",
            })
    return out


def quarterback_outlook(qb: dict, coverage: dict, weather: dict) -> dict:
    reasons = []
    if qb.get("evidence_tier") == "missing":
        return {"status": "MISSING", "reasons": ["No QB profile"], "passing_distribution": None}
    zone, man = coverage.get("zone_rate"), coverage.get("man_rate")
    if zone is not None and man is not None:
        reasons.append(f"Opponent coverage rates: {zone:.1%} zone, {man:.1%} man.")
    for label, key in (("pressure", "pressure_rate"), ("blitz", "blitz_rate")):
        value = coverage.get(key)
        if value is not None:
            reasons.append(f"Opposing {label} profile: {value:.1%}; not a game-level guarantee.")
    reasons.extend(weather.get("effects") or [])
    return {"status": "CONDITIONAL_RESEARCH", "quarterback": qb.get("player"),
            "can_throw": "CHECK_SIM_V7_PASSING_ATTEMPTS_AND_YARDS",
            "reasons": reasons, "passing_distribution": None,
            "note": "Matchup diagnostics contextualize actual SIM passing distributions; no passing yards are invented."}
