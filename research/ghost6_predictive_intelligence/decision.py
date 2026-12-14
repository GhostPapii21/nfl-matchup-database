"""Ghost6 predictive decision layer.

Consumes documented outputs from the existing engines and slips.joint.
Does not refit those engines, invent prices, or emit confidence percents.
"""
from __future__ import annotations

import math

BANNED = ("guaranteed", "risk-free", "certain winner")
MARKETS = (
    "passing_yards", "rushing_yards", "receiving_yards", "receptions",
    "rushing_plus_receiving", "anytime_touchdown", "multiple_touchdowns", "other",
)
BLOCKED = {"missing", "incomplete", "stale"}
SHARED_MAX_TILT = 0.08


def assert_safe(text: str) -> None:
    low = text.lower()
    for phrase in BANNED:
        if phrase in low:
            raise ValueError(f"banned phrase in: {text}")


def is_pregame(forecast_at: str, kickoff_at: str) -> bool:
    return forecast_at < kickoff_at


def american_implied(american: float) -> float:
    if american == 0 or not math.isfinite(american):
        raise ValueError("odds must be a non-zero finite American price")
    if american < 0:
        return abs(american) / (abs(american) + 100)
    return 100 / (american + 100)


def expected_value(probability: float, american: float) -> float:
    if not 0 <= probability <= 1:
        raise ValueError("probability out of range")
    profit = (1 + 100 / abs(american)) - 1 if american < 0 else american / 100
    return probability * profit - (1 - probability)


def devig_multiplicative(first: float, second: float):
    if first <= 0 or second <= 0:
        return None
    total = first + second
    return (first / total, second / total)


def judge_market(market, probability):
    empty = dict(invented=False, american=None, implied=None, no_vig=None, break_even=None, ev_at_point=None, ev_at_low=None)
    if not market:
        return {**empty, "status": "missing", "detail": "No price on file. None was invented."}
    if not market.get("identity_matched"):
        return {**empty, "status": "mismatched", "american": market["american"], "detail": "Quote identity does not match this player, market, and line."}
    age = _minutes(market["as_of"], market["snapshot_at"])
    if age is None or age > market["max_age_minutes"] or age < 0:
        return {**empty, "status": "stale", "american": market["american"], "detail": "Price is stale or its timestamp is unusable."}
    implied = american_implied(market["american"])
    no_vig = None
    if market.get("opposite_american") is not None:
        pair = devig_multiplicative(implied, american_implied(market["opposite_american"]))
        no_vig = None if pair is None else pair[0]
    if not probability:
        return {**empty, "status": "no_model_band", "american": market["american"], "implied": implied, "no_vig": no_vig, "break_even": implied,
                "detail": "Break-even is the price. No model band was supplied, so expected value is not computed."}
    clears = probability["low"] > implied
    return {
        "invented": False, "status": "value_survives_uncertainty" if clears else "does_not_clear_uncertainty",
        "american": market["american"], "implied": implied, "no_vig": no_vig, "break_even": implied,
        "ev_at_point": expected_value(probability["point"], market["american"]),
        "ev_at_low": expected_value(probability["low"], market["american"]),
        "detail": "The low end of the supplied band still beats the break-even price." if clears else "The low end of the supplied band does not beat the break-even price.",
    }


def _minutes(later: str, earlier: str):
    from datetime import datetime
    try:
        return (datetime.fromisoformat(later.replace("Z", "+00:00")) - datetime.fromisoformat(earlier.replace("Z", "+00:00"))).total_seconds() / 60
    except ValueError:
        return None


def simulation_families(engines):
    groups = {}
    for engine in engines:
        if engine["role"] != "simulation" or not engine["pregame"]:
            continue
        groups.setdefault(engine["family"], []).append(engine)
    agreeing, disagreeing = [], []
    for family, rows in groups.items():
        (agreeing if all(row["agrees"] for row in rows) else disagreeing).append(family)
    return agreeing, disagreeing


def _bool_gate(gate_id, value, quality, ok, bad):
    if value is None or quality in BLOCKED:
        return {"id": gate_id, "state": "missing", "quality": quality, "detail": "Evidence is missing, incomplete, or stale."}
    return {"id": gate_id, "state": "pass" if value else "fail", "quality": quality, "detail": ok if value else bad}


def classify(inp: dict) -> dict:
    market = judge_market(inp.get("market"), inp.get("probability"))
    agreeing, disagreeing = simulation_families(inp.get("engines") or [])
    pregame = is_pregame(inp["forecast_at"], inp["kickoff_at"])
    injury = inp["injury_status"]
    gates = [
        {"id": "pregame", "state": "pass" if pregame else "fail", "quality": "n/a", "detail": "Forecast timestamp is before kickoff." if pregame else "Forecast is not an authentic pregame read."},
        {"id": "verified_player", "state": "pass" if inp["verified_player"] else "fail", "quality": "n/a", "detail": "Player identity is verified." if inp["verified_player"] else "Player is unverified."},
        {"id": "memory_recall", "state": "pass" if inp["memory_recall_present"] else "missing", "quality": "measured" if inp["memory_recall_present"] else "missing", "detail": "Memory recall is present." if inp["memory_recall_present"] else "Memory recall is required and absent."},
        {"id": "injury", "state": "fail" if injury == "out" else "pass" if injury == "refreshed_active" else "missing", "quality": "measured" if injury == "refreshed_active" else "incomplete", "detail": "Injury status was refreshed and the player is active." if injury == "refreshed_active" else "Player is out." if injury == "out" else "Injury status is not a refreshed active clearance."},
        _bool_gate("mechanism", inp["mechanism_compatible"], inp["mechanism_quality"], "Production mechanism overlaps a measured defensive weakness.", "Production mechanism does not overlap the defensive weakness."),
        _bool_gate("opportunity", inp["opportunity_stable"], inp["opportunity_quality"], "Workload, targets, routes, or carries are stable.", "Opportunity is not stable."),
        _bool_gate("quarterback", inp["qb_compatible"], inp["qb_quality"], "Quarterback creates this opportunity in the relevant situations.", "Quarterback compatibility is not supported."),
        _bool_gate("situational_trust", inp["situational_trust"], inp["situational_quality"], "Player is trusted on third down, late, or in the red zone as measured.", "Situational trust is not supported."),
        _bool_gate("personnel", inp["personnel_stable"], inp["personnel_quality"], "Quarterback, line, coordinator, and role are stable.", "Personnel or role is not stable."),
        _bool_gate("game_script", inp["script_robust"], inp["script_quality"], "Production holds across scripts with historical rates.", "Production is script-sensitive."),
        _bool_gate("countermeasure", None if inp["countermeasure_removes_mechanism"] is None else not inp["countermeasure_removes_mechanism"], inp["countermeasure_quality"], "Opponent cannot remove the primary mechanism.", "Opponent can remove the primary mechanism."),
        {"id": "distinct_simulations", "state": "fail" if disagreeing else "pass" if len(agreeing) >= 2 else "missing", "quality": "n/a", "detail": "Simulation families disagree. Recalibrations are not extra votes." if disagreeing else f"Distinct simulations agree: {', '.join(agreeing)}." if len(agreeing) >= 2 else "Fewer than two distinct pregame simulation families agree."},
        {"id": "market", "state": "pass" if market["status"] == "value_survives_uncertainty" else "missing" if market["status"] == "missing" else "fail", "quality": "n/a", "detail": market["detail"]},
        {"id": "explosive_dependency", "state": "fail" if inp["explosive_dependent"] else "pass", "quality": "n/a", "detail": "Production depends on an explosive-play mechanism." if inp["explosive_dependent"] else "Production is not marked explosive-dependent."},
        {"id": "deployment", "state": "pass" if inp["deployment"] == "primary" else "fail", "quality": "n/a", "detail": "Pregame role is the primary beneficiary." if inp["deployment"] == "primary" else "Pregame role is a secondary beneficiary."},
    ]
    by_id = {gate["id"]: gate for gate in gates}

    def strong():
        required = ["quarterback", "situational_trust", "personnel", "game_script", "countermeasure", "explosive_dependency", "deployment", "mechanism", "opportunity"]
        return all(by_id[key]["state"] == "pass" and by_id[key]["quality"] in {"measured", "n/a"} for key in required)

    reasons = []
    if by_id["pregame"]["state"] == "fail":
        classification, reasons = "reject", ["Post-kickoff forecasts are not authentic pregame reads."]
    elif by_id["verified_player"]["state"] == "fail":
        classification, reasons = "reject", ["Unverified player."]
    elif injury == "out":
        classification, reasons = "reject", ["Player is out."]
    elif by_id["memory_recall"]["state"] != "pass" or by_id["injury"]["state"] == "missing":
        classification = "insufficient_evidence"
        reasons = [by_id["memory_recall"]["detail"] if by_id["memory_recall"]["state"] != "pass" else by_id["injury"]["detail"]]
    elif by_id["mechanism"]["state"] == "missing" or by_id["opportunity"]["state"] == "missing":
        classification, reasons = "insufficient_evidence", ["Mechanism or opportunity evidence is not usable."]
    elif by_id["countermeasure"]["state"] == "fail":
        classification, reasons = "suppression_risk", [by_id["countermeasure"]["detail"]]
    elif by_id["mechanism"]["state"] == "fail":
        classification, reasons = "reject", [by_id["mechanism"]["detail"]]
    elif inp["explosive_dependent"]:
        classification, reasons = "volatile_ceiling_candidate", ["Ceiling depends on explosive plays. That is not a stable read."]
    elif inp["deployment"] == "secondary" and by_id["mechanism"]["state"] == "pass":
        classification, reasons = "secondary_beneficiary", ["Mechanism fits, but this is not the primary pregame beneficiary."]
    elif strong() and by_id["market"]["state"] == "pass" and by_id["distinct_simulations"]["state"] == "pass":
        classification, reasons = "high_confidence_supported_read", ["Football gates are measured, two simulations agree, and the price still clears the low band."]
    elif by_id["mechanism"]["state"] == "pass" and by_id["opportunity"]["state"] == "pass":
        classification = "conditional_read"
        watched = ["quarterback", "situational_trust", "personnel", "game_script", "distinct_simulations", "market", "deployment", "explosive_dependency"]
        reasons = [gate["detail"] for gate in gates if gate["id"] in watched and gate["state"] != "pass"]
        reasons += [f"{gate['id']} is inferred, not measured." for gate in gates if gate["id"] in {"mechanism", "opportunity", "quarterback", "situational_trust", "personnel", "game_script"} and gate["quality"] == "inferred"]
        if not reasons:
            reasons = ["A supporting condition is unresolved."]
    else:
        classification, reasons = "insufficient_evidence", ["The remaining evidence does not support a read."]
    return {
        "player_name": inp["player_name"], "classification": classification, "reasons": reasons, "gates": gates,
        "market": market, "agreeing_simulation_families": agreeing, "disagreeing_simulation_families": disagreeing,
    }


def project_receiver(inp: dict) -> dict:
    keys = ("dropbacks", "route_participation", "targets_per_route", "catch_probability", "air_yards_per_catch", "yards_after_catch")
    if any(inp.get(key) is None for key in keys):
        return {"status": "incomplete", "mean": None, "targets": None, "receptions": None, "note": "A required opportunity or efficiency input is missing. No average was substituted."}
    targets = inp["dropbacks"] * inp["route_participation"] * inp["targets_per_route"]
    receptions = targets * inp["catch_probability"]
    return {"status": "projected", "mean": receptions * (inp["air_yards_per_catch"] + inp["yards_after_catch"]), "targets": targets, "receptions": receptions, "note": "Mean is opportunity times efficiency. Explosive and red-zone rates are not folded into this mean."}


def paired_rush_receiving(paired):
    if not paired:
        return {"status": "rejected", "mean": None, "p50": None, "reason": "Paired rush and receiving outcomes are required. Marginal percentiles are not added."}
    sums = [row["rush"] + row["rec"] for row in paired]
    return {"status": "ok", "mean": sum(sums) / len(sums), "p50": _median(sums), "reason": "Distribution is the trial-level sum, not the sum of marginal percentiles."}


def script_robustness(scenarios, min_sample: int) -> dict:
    if not scenarios or any(row["historical_rate"] is None or row["source"] is None for row in scenarios):
        return {"status": "refused", "stable": None, "weighted_cv": None, "reason": "Scenario rates must come from a named historical source. No default weights were assigned."}
    if any((row["sample_size"] or 0) < min_sample or row["conditional_mean"] is None for row in scenarios):
        return {"status": "refused", "stable": None, "weighted_cv": None, "reason": "A scenario is under-sampled or has no conditional mean."}
    weights = [row["historical_rate"] for row in scenarios]
    if not 0.98 <= sum(weights) <= 1.02:
        return {"status": "refused", "stable": None, "weighted_cv": None, "reason": "Historical scenario rates do not sum to one."}
    means = [row["conditional_mean"] for row in scenarios]
    weighted = sum(mean * weight for mean, weight in zip(means, weights))
    if weighted == 0:
        return {"status": "refused", "stable": None, "weighted_cv": None, "reason": "Weighted mean is zero."}
    variance = sum(weight * (mean - weighted) ** 2 for mean, weight in zip(means, weights))
    cv = math.sqrt(variance) / abs(weighted)
    return {"status": "estimated", "stable": cv <= 0.25, "weighted_cv": cv, "reason": "Conditional production stays inside the stability band." if cv <= 0.25 else "Conditional production moves too far across historical scripts."}


def script_lesson_labels(profile: dict) -> list:
    if profile["position"] != "RB":
        return []
    if profile["route_rate"] is None:
        return ["unresolved_receiving_retention"]
    leading, trailing = profile["yards_when_leading"], profile["yards_when_trailing"]
    if leading is None or trailing is None or leading <= 0:
        return ["script_conditional_means_missing"]
    if profile["route_rate"] < 0.15 and trailing < 0.6 * leading:
        return ["henry_pattern_script_fragile"]
    if profile["route_rate"] >= 0.35 and trailing >= 0.75 * leading:
        return ["cook_pattern_possible_retention"]
    return ["rb_script_mixed"]


def allocate_beneficiaries(candidates) -> dict:
    shares, measured = {}, []
    for candidate in candidates:
        if candidate["route_participation"] is None or candidate["targets_per_route"] is None:
            shares[candidate["id"]] = None
            continue
        measured.append((candidate["id"], candidate["route_participation"] * candidate["targets_per_route"]))
    total = sum(weight for _, weight in measured)
    if total <= 0:
        return {"shares": shares, "note": "No measured route participation. Production was not given to the highest-profile name."}
    for cid, weight in measured:
        shares[cid] = weight / total
    withheld = sum(share is None for share in shares.values())
    note = "Unmeasured roles are withheld. Their production is not dumped onto a measured teammate." if withheld else "Shares follow measured route participation times targets per route."
    return {"shares": shares, "note": note}


def evaluate_experiment(experiment: dict, result: dict) -> dict:
    out = dict(experiment)
    if experiment["evaluated"]:
        out["recommendation"] = "reject"
        out["rejection_reason"] = "repeat_holdout: this holdout was already used."
        return out
    overlap = [gid for gid in experiment["holdout_game_ids"] if gid in experiment["train_game_ids"]]
    if not experiment["holdout_game_ids"] or overlap:
        out.update(evaluated=True, recommendation="reject", rejection_reason="holdout overlaps training" if overlap else "empty holdout")
        return out
    beats_base = result["holdout_metric"] < result["baseline_holdout_metric"]
    beats_market = result["market_baseline_metric"] is not None and result["holdout_metric"] < result["market_baseline_metric"]
    if result["ablation_done"] and beats_base and beats_market and not result["unrelated_regression"]:
        out.update(evaluated=True, recommendation="promote", rejection_reason=None)
        return out
    why = "ablation missing" if not result["ablation_done"] else "does not beat the frozen baseline" if not beats_base else "market baseline missing or not beaten" if not beats_market else "regression in an unrelated market"
    out.update(evaluated=True, recommendation="reject", rejection_reason=why)
    return out


def verify_simulation_protocol(inp: dict) -> dict:
    reasons = []
    if inp["accepted_trials"] != inp["requested_trials"]:
        reasons.append(f"Accepted {inp['accepted_trials']} trials, not the requested {inp['requested_trials']}.")
    if inp["seed"] is None or not inp["reproducible"]:
        reasons.append("Seed or reproducibility is missing.")
    if inp["combined_from_marginal_percentiles"]:
        reasons.append("Combined yards were built from marginal percentiles.")
    if not inp["paired_rush_receiving"]:
        reasons.append("Rushing and receiving are not paired on the same trials.")
    if not inp["integer_scores"]:
        reasons.append("Scoring is not integer-valued.")
    if not inp["probabilities_valid"]:
        reasons.append("A probability distribution is invalid.")
    if not inp["memory_recall"]:
        reasons.append("Memory recall receipt is missing.")
    if not inp["provenance"]:
        reasons.append("Input provenance is missing.")
    if any(engine["role"] == "recalibration" and engine["family"] == "bias" for engine in inp["engines"]):
        reasons.append("Bias is a recalibration and is not an independent simulation.")
    return {
        "execution_valid": not reasons,
        "predictive_valid": None,
        "accepted_trials": inp["accepted_trials"],
        "requested_trials": inp["requested_trials"],
        "reasons": reasons or ["Execution checks passed. Trial count does not certify predictive accuracy."],
    }


def joint_from_hits(hits) -> dict:
    if not hits or any(len(trial) != len(hits[0]) for trial in hits):
        raise ValueError("joint hits must be a non-empty rectangular matrix")
    n = len(hits)
    legs = len(hits[0])
    marginals = [sum(trial[leg] for trial in hits) / n for leg in range(legs)]
    joint_hits = sum(all(trial) for trial in hits)
    p_joint = joint_hits / n
    low, high = _wilson(joint_hits, n)
    independent = math.prod(marginals)
    return {"n_trials": n, "p_joint": p_joint, "p_joint_low": low, "p_joint_high": high, "p_independent": independent, "lift": None if independent == 0 else p_joint / independent, "marginals": marginals, "method": "empirical_joint_hit_rate_across_sim_trials"}


def _wilson(k, n, z=1.96):
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def build_slip(inp: dict) -> dict:
    eligible = [row for row in inp["candidates"] if _eligible(row)]
    cap = max(0, inp["requested_legs"])
    returned, withheld = eligible[:cap], [row["player_name"] for row in eligible[cap:]]
    contradiction = _contradictions(returned)
    over = inp["proposed_stake"] is not None and inp["spending_limit"] is not None and inp["proposed_stake"] > inp["spending_limit"]
    joint, rejection = None, None
    if over or contradiction or not returned:
        status = "no_action"
    elif len(returned) == 1:
        status, rejection = "single", "A single candidate is not a parlay."
    else:
        packed = _slice_joint(inp.get("joint_pack"), [row["id"] for row in returned])
        if packed is None:
            status, rejection = "candidates_without_joint", "No paired execution covers these legs. Marginal probabilities were not multiplied."
        else:
            joint = joint_from_hits(packed)
            status = "combination"
            if inp.get("combined_american") is None:
                rejection = "Joint probability is estimated. No combined price was on file, so parlay value is unknown."
            elif joint["p_joint_low"] <= american_implied(inp["combined_american"]):
                status, rejection = "no_action", "Combined price does not clear the joint sampling band. Positive correlation is not value."
    text = _slip_text(status, returned, withheld, over, contradiction, inp["prior_loss"], rejection)
    assert_safe(text)
    return {
        "status": status, "requested_legs": inp["requested_legs"],
        "returned": [] if status == "no_action" and (over or contradiction) else returned,
        "withheld": withheld, "forced": False, "joint": joint, "joint_rejection": rejection,
        "stake": None if status == "no_action" else inp["proposed_stake"],
        "spending_limit": inp["spending_limit"], "text": text,
    }


def _eligible(candidate) -> bool:
    read = candidate["read"]
    return read["classification"] == "high_confidence_supported_read" and read["market"]["status"] == "value_survives_uncertainty" and read["market"]["invented"] is False


def _contradictions(candidates):
    seen = set()
    for candidate in candidates:
        key = (candidate["player_name"], candidate["market"], candidate["line"])
        if key in seen:
            return "Duplicate market."
        seen.add(key)
        if any(other is not candidate and other["player_name"] == candidate["player_name"] and other["market"] == candidate["market"] and other["side"] != candidate["side"] for other in candidates):
            return "Contradictory sides on the same market."
    return None


def _slice_joint(pack, leg_ids):
    if not pack or not pack["hits"]:
        return None
    indexes = [pack["leg_ids"].index(leg) if leg in pack["leg_ids"] else -1 for leg in leg_ids]
    if any(index < 0 for index in indexes):
        return None
    return [[trial[index] for index in indexes] for trial in pack["hits"]]


def _slip_text(status, returned, withheld, over, contradiction, prior_loss, rejection):
    loss = " A prior loss does not change the stake or the rules." if prior_loss else ""
    if over:
        return f"No action. The stake is above the spending limit.{loss}"
    if contradiction:
        return f"No action. {contradiction}{loss}"
    if status == "no_action" and not returned:
        return f"No action. No candidate cleared the evidence rules.{loss}"
    if status == "no_action":
        return f"No action. {rejection or 'The combination is not offered.'}{loss}"
    names = ", ".join(row["player_name"] for row in returned)
    extra = f" Withheld by the size cap: {', '.join(withheld)}." if withheld else ""
    if status == "single":
        return f"One candidate qualifies ({names}). The request was not padded.{extra}{loss}"
    if status == "candidates_without_joint":
        return f"Candidates qualify ({names}), but there is no joint estimate, so no combination is offered.{extra}{loss}"
    price = f" {rejection}" if rejection else ""
    return f"Combination uses paired trials only ({names}).{price}{extra}{loss}"


def mae(errors):
    return None if not errors else sum(abs(error) for error in errors) / len(errors)


def crps_ensemble(samples, actual):
    if not samples:
        return None
    first = sum(abs(sample - actual) for sample in samples) / len(samples)
    pair = sum(abs(left - right) for left in samples for right in samples)
    return first - 0.5 * (pair / (len(samples) ** 2))


def brier(probability, hit):
    return (probability - (1 if hit else 0)) ** 2


def score_forecasts(rows) -> dict:
    rejected_ids = [row["id"] for row in rows if not is_pregame(row["forecast_at"], row["kickoff_at"])]
    kept_rows = [row for row in rows if is_pregame(row["forecast_at"], row["kickoff_at"])]
    by_market = {}
    for market in MARKETS:
        group = [row for row in kept_rows if row["market"] == market]
        continuous = [row for row in group if row["actual"] is not None and row["point"] is not None]
        errors = [row["point"] - row["actual"] for row in continuous]
        binary = [row for row in group if row["probability"] is not None and row["hit"] is not None]
        by_market[market] = {
            "n": len({row["id"] for row in continuous + binary}),
            "mae": mae(errors),
            "signed_bias": None if not errors else sum(errors) / len(errors),
            "brier": None if not binary else sum(brier(row["probability"], row["hit"]) for row in binary) / len(binary),
        }
    return {"kept_ids": [row["id"] for row in kept_rows], "rejected_post_kickoff_ids": rejected_ids, "by_market": by_market}


def diagnose_miss(flags: dict) -> str:
    active = [key for key, value in flags.items() if value and key != "unexplained"]
    return active[0] if len(active) == 1 else "unexplained"


def grade_leg(inp: dict) -> dict:
    if inp["won"] is None or inp["assumptions_held"] is None:
        return {"id": inp["id"], "outcome": "not_graded", "failure": None, "won": inp["won"], "note": "Result or assumption check is missing. The leg is not dropped from the ledger."}
    if inp["correlation_assumed_independent"]:
        return {"id": inp["id"], "outcome": "correlation_error", "failure": None, "won": inp["won"], "note": "The slip treated dependent outcomes as independent."}
    if inp["won"] and inp["assumptions_held"]:
        return {"id": inp["id"], "outcome": "sound_reasoning", "failure": None, "won": True, "note": "The result matched the stated mechanism."}
    if inp["won"] and not inp["assumptions_held"]:
        return {"id": inp["id"], "outcome": "favorable_variance", "failure": diagnose_miss(inp["failure_flags"]), "won": True, "note": "The leg won after a stated assumption failed."}
    if not inp["assumptions_held"]:
        return {"id": inp["id"], "outcome": "poor_selection", "failure": diagnose_miss(inp["failure_flags"]), "won": False, "note": "A stated football assumption failed."}
    if inp["probability_was_inside_band"] is False:
        return {"id": inp["id"], "outcome": "probability_error", "failure": "unexplained", "won": False, "note": "The assumption held and the result still missed the probability band."}
    return {"id": inp["id"], "outcome": "variance", "failure": None, "won": False, "note": "Assumptions held. The miss is variance, not a new weight."}


def shared_yard_factor(existing, shared, player_id, feature_key, applied: set):
    if not shared or not shared.get("enabled"):
        return existing
    player = (shared.get("players") or {}).get(player_id) or {}
    if player.get("forecast_use") != "research_adjustment":
        return existing
    key = (player_id, feature_key)
    if key in applied:
        return existing
    baseline = player.get("baseline")
    research = player.get("research_yards")
    if not baseline or research is None or baseline <= 0:
        return existing
    tilt = max(-SHARED_MAX_TILT, min(SHARED_MAX_TILT, research / baseline - 1))
    applied.add(key)
    return 1 + tilt


def _median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 0:
        return (ordered[mid - 1] + ordered[mid]) / 2
    return ordered[mid]
