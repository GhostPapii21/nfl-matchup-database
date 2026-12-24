"""The slip eligibility gate, and the only door into a slip.

A pick is ELIGIBLE only when every hard gate passes. Hard gates come first; the decision score never overrides one.
`authorize` is what slip generators call: it needs a stored run whose full receipt chain verifies, and returns only
picks that run marked ELIGIBLE. No run, a changed file or no eligible pick all mean no slip.
"""
from __future__ import annotations

from pathlib import Path

VERSION = "slip-eligibility/1"
STATUSES = ("ELIGIBLE", "REVIEW_REQUIRED", "REJECTED", "BLOCKED")
BLOCK = {"MISSING_EVIDENCE", "UNVALIDATED_PROBABILITY", "STALE_PRICE", "PROJECTION_NOT_CERTIFIED", "MISSING_SIMULATION", "PLAYER_UNAVAILABLE", "EXPOSURE_NOT_ASSESSED"}
REJECT = {"INSUFFICIENT_OPPORTUNITY", "UNREALISTIC_PRODUCTION_REQUIREMENT", "UNSUPPORTED_EFFICIENCY", "FRAGILE_GAME_SCRIPT", "ENGINE_DISAGREEMENT", "PRICE_WORSE_THAN_ESTIMATE", "CONFLICTING_GAME_SCRIPT"}
REVIEW = {"COACHING_CONFLICT", "CONFLICTING_OPPORTUNITY", "REPEATED_PLAYER_EXPOSURE", "SHARED_OPPORTUNITY_EXPOSURE", "CORRELATED_FAILURE_RISK", "UNSUPPORTED_JOINT_PROBABILITY", "HISTORICAL_CONTRADICTION"}
REQUIRED = ("certification", "opportunity", "requirement", "resilience", "pricing", "exposure", "simulations", "coaching", "history")
STALE_HOURS = 6


def evaluate(e):
    """e: the evidence for one pick, one entry per REQUIRED input. Returns status, reason codes and passed gates."""
    codes = []
    add = lambda c, bad: codes.append(c) if bad else None
    gone = [k for k in REQUIRED if not e.get(k) and k != "exposure"]
    add("EXPOSURE_NOT_ASSESSED", not e.get("exposure"))
    add("MISSING_EVIDENCE", bool(gone) or bool((e.get("certification") or {}).get("critical")))
    c, o, r, s, p, x, m = (e.get(k) or {} for k in ("certification", "opportunity", "requirement", "resilience", "pricing", "exposure", "simulations"))
    add("PLAYER_UNAVAILABLE", c.get("available") is False)
    add("PROJECTION_NOT_CERTIFIED", c.get("status") != "CERTIFIED")
    add("UNVALIDATED_PROBABILITY", p.get("calibration_status") != "VALIDATED")
    add("STALE_PRICE", p.get("age_hours") is None or p["age_hours"] > STALE_HOURS)
    add("MISSING_SIMULATION", m.get("independent_methods") != 3)
    add("INSUFFICIENT_OPPORTUNITY", o.get("sufficient") is False)
    add("UNREALISTIC_PRODUCTION_REQUIREMENT", r.get("realistic") is False)
    add("UNSUPPORTED_EFFICIENCY", (r.get("efficiency_vs_usual") or 0) > 1.15 and e.get("side") == "over")
    add("FRAGILE_GAME_SCRIPT", s.get("fragile") is True)
    add("ENGINE_DISAGREEMENT", m.get("agree") is False)
    add("PRICE_WORSE_THAN_ESTIMATE", (p.get("estimate_minus_break_even") if p.get("estimate_minus_break_even") is not None else -1) <= 0)
    add("COACHING_CONFLICT", (e.get("coaching") or {}).get("conflict") is True)
    add("HISTORICAL_CONTRADICTION", (e.get("history") or {}).get("contradicts") is True)
    codes += [k for k in x.get("reason_codes") or [] if k not in codes]
    status = "BLOCKED" if BLOCK & set(codes) else "REJECTED" if REJECT & set(codes) else "REVIEW_REQUIRED" if REVIEW & set(codes) else "ELIGIBLE"
    every = sorted(BLOCK | REJECT | REVIEW)
    return {"status": status, "reason_codes": codes, "missing_inputs": gone, "failed_gates": codes, "passed_gates": [k for k in every if k not in codes], "score_considered": False}


class SlipGateError(RuntimeError):
    pass


def authorize(run):
    """Eligible picks from one stored run, after checking its files, its receipts and that nothing skipped a stage."""
    from engines.intelligence import contract as C, pipeline
    run = Path(run)
    bad = pipeline.audit(run)
    if bad:
        raise SlipGateError("; ".join(bad[:3]))
    receipts = C.load_receipts(run)
    if len(receipts) < C.SEQUENCE[C.After.ELIGIBILITY]:
        raise SlipGateError("decision chain is incomplete")
    doc = pipeline.stage_data(run, C.After.ELIGIBILITY)
    good = [d for d in doc["decisions"] if d["status"] == "ELIGIBLE"]
    if good:                                    # a protected result needs complete evidence, a re-run and the durable copy
        again = pipeline.audit(run, deep=True)
        if again:
            raise SlipGateError("; ".join(again[:3]))
        where = pipeline.authenticate(run)
        if where != "MATCH":
            raise SlipGateError(f"run manifest is {where}")
        r = receipts[0]
        C.require_decision_chain(receipts[:C.SEQUENCE[C.After.ELIGIBILITY]], r.game_id, r.run_id, r.evidence_cutoff, protected=True, root=run)
    return good, doc


def latest_authorized(game_id, root=None):
    """(eligible picks, reason) for a game from its newest stored full-intelligence run."""
    from tools import ghost6_game_bundle as B
    try:
        have = [r for r in B.runs(game_id, *([root] if root else [])) if (r / "intelligence/receipts.json").is_file()]
    except ValueError as exc:
        return [], f"NO_FULL_INTELLIGENCE_RUN: {exc}"
    if not have:
        return [], "NO_FULL_INTELLIGENCE_RUN: build it with python -m tools.ghost6_game_bundle --game-id " + game_id + " --full-intelligence"
    try:
        good, doc = authorize(have[-1])
    except Exception as exc:                    # any doubt closes the gate
        return [], f"{type(exc).__name__}: {exc}"
    if good:
        return good, f"run {have[-1].name}"
    top = sorted(doc["reason_counts"].items(), key=lambda kv: -kv[1])[:4]
    return [], f"NO_ELIGIBLE_PICK in run {have[-1].name}: " + ", ".join(f"{k} ({v})" for k, v in top)


def slip_section(games, root=None):
    """(markdown lines, tickets) for these games. Every generator prints this and nothing else as a slip."""
    lines, tickets = ["## Slip", ""], []
    for g in games:
        good, why = latest_authorized(g, *([root] if root else []))
        made = generate(good)["tickets"]
        by = {d["pick_id"]: d for d in good}
        for t in made:
            d = by[t["legs"][0]]
            lines.append(f"- {g}: {d['player']} {d['side']} {d['line']} {d['market']}, {d['book']} {d['american']:+.0f} ({why})")
        if not made:
            lines.append(f"- {g}: **no slip**. {why}")
        tickets += [{"game_id": g, **t} for t in made]
    return lines + [""], tickets


def generate(decisions, max_legs=4):
    """One leg per player and per shared assumption, best estimate over price first. Returns no ticket rather than force one."""
    legs, seen = [], set()
    for d in sorted((d for d in decisions if d["status"] == "ELIGIBLE"), key=lambda d: -(d.get("estimate_minus_break_even") or 0)):
        keys = {("player", d["player_id"]), *(("assumption", a) for a in d.get("assumptions") or [])}
        if keys & seen:
            continue
        legs.append(d["pick_id"])
        seen |= keys
        if len(legs) == max_legs:
            break
    if not legs:
        return {"result": "ABSTAINED", "tickets": [], "why": "no pick passed every gate"}
    return {"result": "PICKS", "tickets": [{"legs": legs[:1]}] if len(legs) < 2 else [{"legs": [x]} for x in legs], "why": "singles only: joint probabilities for multi-leg tickets are not validated"}
