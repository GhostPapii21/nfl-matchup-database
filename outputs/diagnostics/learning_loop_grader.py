"""Evidence-gated learning-loop readiness and theory review utilities.

This module reports readiness; it never mutates production weights, lesson status,
or ``projection_ready``. Missing evidence remains unknown and cannot earn a pass.
Input is an evidence manifest, not a source of invented football data.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path
import argparse
from typing import Any


GATES = (
    ("G1", "Deduplicated and durable ingestion"),
    ("G2", "Chronology safeguards and paired-draw integrity"),
    ("G3", "Quarantine triage with walk-forward OOS evidence"),
    ("G4", "Universal recall across production entry points"),
    ("G5", "Per-engine and per-market residual and bias diagnostics"),
    ("G6", "Hosted persistence and state recovery"),
)
DOMAINS = {
    "games_players": 0.30,
    "game_script": 0.25,
    "environments": 0.20,
    "matchup_off_def": 0.25,
}
LESSON_STATES = {"quarantined", "shadow", "active", "retired"}
MARKETS = {
    "passing_yards", "rushing_yards", "receiving_yards", "receptions",
    "combined_yards", "touchdowns",
}


def _aware(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be an ISO-8601 timestamp")
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    if stamp.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return stamp.astimezone(timezone.utc)


def validate_lesson(lesson: dict[str, Any], *, kickoff_timestamp: str | None = None) -> list[str]:
    """Return schema/chronology defects; never repairs or activates the lesson.

    ``created_at_utc`` is the time the candidate claim was authored. For an
    outcome-derived lesson this may be after its source game's kickoff; such a
    lesson is valid research memory but cannot be used for that game's forecast.
    Activation is separately bounded by evidence, training, validation, approval,
    and activation timestamps.
    """
    errors: list[str] = []
    required = ("lesson_id", "created_at_utc", "domain", "target_engines",
                "target_markets", "rule_type", "sample_size", "oos_delta",
                "bias_certified", "status")
    for field in required:
        if field not in lesson:
            errors.append(f"missing:{field}")
    if "lesson_id" in lesson and (not isinstance(lesson["lesson_id"], str) or not lesson["lesson_id"].strip()):
        errors.append("invalid:lesson_id")
    legacy = lesson.get("legacy_unverified") is True
    if "domain" in lesson and lesson["domain"] not in DOMAINS and not (legacy and lesson["domain"] is None):
        errors.append("invalid:domain")
    if "status" in lesson and lesson["status"] not in LESSON_STATES:
        errors.append("invalid:status")
    if "target_engines" in lesson and (not isinstance(lesson["target_engines"], list) or
                                       (not lesson["target_engines"] and not legacy)):
        errors.append("invalid:target_engines")
    target_markets = lesson.get("target_markets")
    if ("target_markets" in lesson and
            (not isinstance(target_markets, list) or (not target_markets and not legacy) or
             any(not isinstance(item, str) for item in target_markets) or
             not set(target_markets).issubset(MARKETS))):
        errors.append("invalid:target_markets")
    if "rule_type" in lesson and (not isinstance(lesson["rule_type"], str) or not lesson["rule_type"].strip()):
        errors.append("invalid:rule_type")
    n = lesson.get("sample_size")
    if "sample_size" in lesson and (isinstance(n, bool) or not isinstance(n, int) or n < 0):
        errors.append("invalid:sample_size")
    delta = lesson.get("oos_delta")
    if "oos_delta" in lesson and delta is not None and (isinstance(delta, bool) or not isinstance(delta, (int, float))
                              or not math.isfinite(float(delta))):
        errors.append("invalid:oos_delta")
    if "bias_certified" in lesson and lesson["bias_certified"] not in (True, False, None):
        errors.append("invalid:bias_certified")
    try:
        created = _aware(lesson.get("created_at_utc"), "created_at_utc")
        if kickoff_timestamp and created >= _aware(kickoff_timestamp, "kickoff_timestamp"):
            errors.append("created_after_or_at_kickoff")
    except ValueError as exc:
        if "created_at_utc" in lesson and not (legacy and lesson.get("created_at_utc") is None):
            errors.append(f"invalid_timestamp:{exc}")
    chronology = ("evidence_available_at", "training_cutoff", "validation_cutoff",
                  "approved_at", "activated_at", "memory_version", "evidence_refs")
    present = [field in lesson and lesson[field] not in (None, "") for field in chronology]
    if lesson.get("status") == "active" or any(present):
        if not all(present):
            errors.append("activation_chronology_incomplete")
        else:
            try:
                time_fields = chronology[:5]
                times = [_aware(lesson[field], field) for field in time_fields]
                if not times[0] <= times[1] <= times[2] < times[3] <= times[4]:
                    errors.append("activation_chronology_invalid")
                if "created_at_utc" in lesson and _aware(lesson["created_at_utc"], "created_at_utc") > times[4]:
                    errors.append("lesson_created_after_activation")
                if not isinstance(lesson["memory_version"], str) or not lesson["memory_version"].strip():
                    errors.append("invalid:memory_version")
                if not isinstance(lesson["evidence_refs"], list) or not lesson["evidence_refs"]:
                    errors.append("invalid:evidence_refs")
            except ValueError as exc:
                errors.append(f"invalid_timestamp:{exc}")
    return errors


def _gate_result(key: str, value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {"id": key, "status": "BLOCKED", "reason": "evidence_missing"}
    status = value.get("status")
    evidence = value.get("evidence")
    if status == "PASS" and isinstance(evidence, list) and evidence:
        return {"id": key, "status": "PASS", "evidence": evidence}
    reason = value.get("reason") or ("pass_requires_evidence_references" if status == "PASS"
                                      else "gate_not_passed_or_unverified")
    return {"id": key, "status": status if status in {"FAIL", "PARTIAL", "BLOCKED"} else "BLOCKED",
            "reason": reason, "evidence": evidence if isinstance(evidence, list) else []}


def domain_score(domain: str, evidence: dict[str, Any], *, tau: float) -> dict[str, Any]:
    """Apply the requested 30/40/30 formula; missing terms yield unknown score."""
    if domain not in DOMAINS:
        raise ValueError(f"unknown domain: {domain}")
    if not math.isfinite(tau) or tau <= 0:
        raise ValueError("tau must be a finite positive target-improvement scale")
    active = evidence.get("active_wired_valid_lessons")
    eligible = evidence.get("eligible_valid_lessons")
    delta = evidence.get("delta_skill")
    bias = evidence.get("bias_certification")
    missing = []
    if (not isinstance(active, int) or isinstance(active, bool) or
            not isinstance(eligible, int) or isinstance(eligible, bool) or eligible <= 0
            or active < 0 or active > eligible):
        missing.append("wired_activation_ratio")
    if isinstance(delta, bool) or not isinstance(delta, (int, float)) or not math.isfinite(float(delta)):
        missing.append("chronological_oos_skill_delta")
    if bias not in (0.0, 1.0, 0, 1):
        missing.append("bias_certification")
    if missing:
        return {"domain": domain, "weight": DOMAINS[domain], "score_percent": None,
                "status": "UNAVAILABLE", "missing": missing, "tau": tau}
    activation = active / eligible
    skill = min(1.0, max(0.0, float(delta) / tau))
    score = 100.0 * (0.30 * activation + 0.40 * skill + 0.30 * float(bias))
    return {"domain": domain, "weight": DOMAINS[domain], "score_percent": round(score, 4),
            "status": "SCORED", "activation_ratio": activation,
            "delta_skill": float(delta), "target_improvement": tau,
            "skill_component": skill, "bias_certification": float(bias)}


def readiness_report(manifest: dict[str, Any], *, tau_by_domain: dict[str, float] | None = None) -> dict[str, Any]:
    """Build a fail-closed 7-gate and intelligence score report."""
    tau_by_domain = tau_by_domain or {name: 1.0 for name in DOMAINS}
    supplied = manifest.get("gates") or {}
    gates = [_gate_result(key, supplied.get(key)) for key, _ in GATES]
    for row, (_, label) in zip(gates, GATES):
        row["label"] = label
    gates_pass = all(row["status"] == "PASS" for row in gates)
    scores = []
    domain_inputs = manifest.get("domains") or {}
    for domain in DOMAINS:
        scores.append(domain_score(domain, domain_inputs.get(domain, {}),
                                   tau=tau_by_domain.get(domain, 1.0)))
    available = [s for s in scores if s["score_percent"] is not None]
    overall = (sum(s["score_percent"] * s["weight"] for s in available)
               if len(available) == len(scores) else None)
    return {
        "schema": "learning-loop-grader/1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "gates": gates,
        "gate_7": {"id": "G7", "label": "projection_ready gate",
                   "status": "PASS" if gates_pass else "BLOCKED",
                   "projection_ready_eligible": gates_pass,
                   "projection_ready": bool(manifest.get("projection_ready")) and gates_pass,
                   "reason": None if gates_pass else "gates_1_to_6_not_all_pass"},
        "domains": scores,
        "intelligence_percent": round(overall, 4) if overall is not None else None,
        "intelligence_status": "SCORED" if overall is not None else "UNAVAILABLE_INCOMPLETE_DOMAIN_EVIDENCE",
        "lesson_audit": audit_lessons(manifest.get("lessons", [])),
        "inventory_snapshot": manifest.get("inventory_snapshot"),
        "adapter_audit": manifest.get("adapter_audit", []),
        "independent_oos_audit": manifest.get("independent_oos_audit", {}),
        "projection_ready": bool(manifest.get("projection_ready")) and gates_pass,
    }


def audit_lessons(lessons: list[dict[str, Any]]) -> dict[str, Any]:
    states: dict[str, int] = {}
    reasons: dict[str, int] = {}
    defects = []
    provenance_states: dict[str, int] = {}
    performance_states: dict[str, int] = {}
    rows = []
    seen = set()
    for lesson in lessons:
        lesson_id = lesson.get("lesson_id") if isinstance(lesson, dict) else None
        if lesson_id in seen:
            defects.append({"lesson_id": lesson_id, "errors": ["duplicate_lesson_id"]})
        seen.add(lesson_id)
        if not isinstance(lesson, dict):
            defects.append({"lesson_id": None, "errors": ["lesson_not_object"]})
            continue
        state = lesson.get("status", "missing")
        states[state] = states.get(state, 0) + 1
        reason = str(lesson.get("reason") or "unspecified")
        reasons[reason] = reasons.get(reason, 0) + 1
        errors = validate_lesson(lesson)
        legacy = lesson.get("legacy_unverified") is True
        provenance_status = ("LEGACY_INVALID" if legacy and errors else
                             "LEGACY_UNVERIFIED" if legacy else
                             "VALID" if not errors else "INVALID")
        baseline = lesson.get("holdout_brier_baseline")
        candidate = lesson.get("holdout_brier_candidate")
        delta = (float(baseline) - float(candidate)
                 if isinstance(baseline, (int, float)) and isinstance(candidate, (int, float))
                 and math.isfinite(float(baseline)) and math.isfinite(float(candidate)) else None)
        if lesson.get("walk_forward_status"):
            performance_status = lesson["walk_forward_status"]
        elif lesson.get("holdout_n") is not None and delta is not None:
            performance_status = "RECORDED_NOT_REPRODUCED"
        else:
            performance_status = "NOT_EVALUATED"
        provenance_states[provenance_status] = provenance_states.get(provenance_status, 0) + 1
        performance_states[performance_status] = performance_states.get(performance_status, 0) + 1
        rows.append({"lesson_id": lesson_id, "signal_id": lesson.get("signal_id"),
                     "engine": lesson.get("engine"), "status": state,
                     "schema_provenance_status": provenance_status,
                     "walk_forward_performance_status": performance_status,
                     "result": lesson.get("result"), "reason": reason,
                     "holdout_n": lesson.get("holdout_n"),
                     "recorded_holdout_brier_improvement": delta,
                     "recorded_holdout_improved": lesson.get("holdout_improved"),
                     "schema_or_chronology_errors": errors})
        if errors:
            defects.append({"lesson_id": lesson_id, "status": state, "errors": errors})
    return {"count": len(lessons), "states": states,
            "schema_provenance_states": provenance_states,
            "walk_forward_performance_states": performance_states,
            "schema_or_chronology_defects": defects,
            "recorded_reason_counts": reasons, "lesson_rows": rows,
            "activations_recommended": 0}


def normalize_legacy_lesson(lesson: dict[str, Any]) -> dict[str, Any]:
    """Map only semantically equivalent legacy fields and flag non-derivable data.

    Legacy ``evidence_as_of`` is not relabeled as creation/availability time.
    The old ``engine`` field is retained as a legacy market label, not renamed
    into an inference engine or domain. Support/oppose counts form the recorded
    training evidence sample; holdout_n stays separately identified.
    """
    holdout_base = lesson.get("holdout_brier_baseline")
    holdout_candidate = lesson.get("holdout_brier_candidate")
    delta = None
    if (isinstance(holdout_base, (int, float)) and isinstance(holdout_candidate, (int, float))
            and math.isfinite(float(holdout_base)) and math.isfinite(float(holdout_candidate))):
        delta = float(holdout_base) - float(holdout_candidate)
    support, oppose = lesson.get("support_n"), lesson.get("oppose_n")
    sample_size = (support + oppose if isinstance(support, int) and not isinstance(support, bool)
                   and isinstance(oppose, int) and not isinstance(oppose, bool)
                   and support >= 0 and oppose >= 0 else None)
    raw_status = lesson.get("status")
    active_has_timeline = all(lesson.get(key) not in (None, "") for key in
        ("created_at_utc", "domain", "target_engines", "target_markets", "rule_type",
         "evidence_available_at", "training_cutoff", "validation_cutoff", "approved_at",
         "activated_at", "memory_version", "evidence_refs"))
    effective_status = ("quarantined" if raw_status == "active" and not active_has_timeline
                        else raw_status)
    market = lesson.get("engine")
    return {
        "lesson_id": lesson.get("lesson_id"),
        "created_at_utc": lesson.get("created_at_utc"),
        "domain": lesson.get("domain"),
        "target_engines": lesson.get("target_engines"),
        "target_markets": lesson.get("target_markets"),
        "rule_type": lesson.get("rule_type"),
        "sample_size": sample_size,
        "oos_delta": delta,
        "oos_sample_size": lesson.get("holdout_n"),
        "bias_certified": lesson.get("bias_certified"),
        "status": effective_status,
        "legacy_status": raw_status,
        "legacy_market_label": market,
        "legacy_signal_id": lesson.get("signal_id"),
        "legacy_evidence_as_of": lesson.get("evidence_as_of"),
        "normalization_notes": [
            "created_at_utc/domain/target engines/target markets/rule type/bias certification are not derivable from the legacy chronology",
            "evidence_as_of is preserved and is not treated as created_at_utc",
            "active status is downgraded in this report-only view when activation chronology is absent",
        ],
        "recorded_reason": lesson.get("reason"),
    }


def bayesian_update(prior: float, log_likelihood_ratio: float, *, complexity_cost: float = 0.0) -> float:
    """Update hypothesis credence from independent OOS log evidence with MDL cost."""
    if not 0 < prior < 1 or not math.isfinite(log_likelihood_ratio) or not math.isfinite(complexity_cost) or complexity_cost < 0:
        raise ValueError("invalid Bayesian update inputs")
    logit = math.log(prior / (1.0 - prior)) + log_likelihood_ratio - complexity_cost
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    e = math.exp(logit)
    return e / (1.0 + e)


def mdl_bic_cost(parameter_count: int, sample_size: int) -> float:
    if parameter_count < 0 or sample_size < 1:
        raise ValueError("parameter_count must be >= 0 and sample_size >= 1")
    return 0.5 * parameter_count * math.log(sample_size)


def bernoulli_kl(posterior: float, prior: float) -> float:
    """Information gain in nats for Bernoulli credences."""
    if not 0 < posterior < 1 or not 0 < prior < 1:
        raise ValueError("credences must be strictly between zero and one")
    return posterior * math.log(posterior / prior) + (1 - posterior) * math.log((1 - posterior) / (1 - prior))


def make_falsification_record(*, hypothesis: str, null_hypothesis: str,
                              confounders: list[str], regimes: dict[str, Any]) -> dict[str, Any]:
    if not hypothesis.strip() or not null_hypothesis.strip() or not confounders:
        raise ValueError("hypothesis, explicit null and at least one confounder are required")
    return {"hypothesis": hypothesis, "null_hypothesis": null_hypothesis,
            "confounders": list(confounders), "regimes": regimes,
            "promotion_status": "UNASSESSED",
            "promotion_blockers": ["requires preregistered walk-forward OOS and regime replication"]}


def cognitive_digest(*, facts: dict[str, Any], mechanism: str,
                     null_hypothesis: str, confounders: list[str],
                     regime_results: dict[str, dict[str, Any]],
                     validation: dict[str, Any]) -> dict[str, Any]:
    """Four-pass theory digestion; recommendation only, never an activation write."""
    if not mechanism.strip() or not null_hypothesis.strip() or not confounders:
        raise ValueError("mechanism, null hypothesis, and confounder checks are required")
    pass1 = {"name": "fact_context", "facts": facts,
             "missingness": facts.get("missingness", [])}
    pass2 = {"name": "mechanism", "causal_claim": mechanism,
             "null_hypothesis": null_hypothesis}
    pass3 = {"name": "adversarial_falsification", "confounders": confounders,
             "regime_results": regime_results}
    replicated = bool(regime_results) and all(
        isinstance(row, dict) and row.get("independent_games", 0) > 0
        and isinstance(row.get("delta_skill"), (int, float))
        and math.isfinite(float(row["delta_skill"])) and float(row["delta_skill"]) > 0
        for row in regime_results.values())
    chronology_ok = validation.get("chronology_valid") is True
    preregistered = validation.get("preregistered_before_evaluation") is True
    sample_ok = validation.get("sample_size", 0) >= validation.get("minimum_sample_size", 1)
    oos_ok = validation.get("oos_improved") is True
    bias_ok = validation.get("bias_certified") is True
    if all((replicated, chronology_ok, preregistered, sample_ok, oos_ok, bias_ok)):
        recommendation = "active"
        blockers = []
    elif chronology_ok and preregistered and validation.get("oos_improved") is not False:
        recommendation = "shadow"
        blockers = [name for name, passed in (
            ("regime_replication", replicated), ("sample_threshold", sample_ok),
            ("oos_improvement", oos_ok), ("bias_certification", bias_ok)) if not passed]
    else:
        recommendation = "quarantined"
        blockers = [name for name, passed in (
            ("chronology", chronology_ok), ("preregistered", preregistered),
            ("regime_replication", replicated), ("sample_threshold", sample_ok),
            ("oos_improvement", oos_ok), ("bias_certification", bias_ok)) if not passed]
    pass4 = {"name": "calibration_promotion_decision", "recommendation": recommendation,
             "blockers": blockers, "lesson_status_mutated": False,
             "projection_ready_mutated": False}
    return {"passes": [pass1, pass2, pass3, pass4],
            "promotion_recommendation": recommendation,
            "promotion_blockers": blockers}


def render_markdown(report: dict[str, Any]) -> str:
    lines = ["# Learning Loop Readiness", "",
             f"Generated: `{report['generated_at_utc']}`", "",
             f"**Intelligence score:** {report['intelligence_percent'] if report['intelligence_percent'] is not None else 'UNAVAILABLE'}",
             f"**projection_ready:** `{str(report['projection_ready']).lower()}`", "",
             "## Seven gates", "", "| Gate | Status | Evidence / reason |", "|---|---|---|"]
    for row in report["gates"]:
        lines.append(f"| {row['id']} {row['label']} | {row['status']} | "
                     f"{', '.join(row.get('evidence', [])) or row.get('reason', '')} |")
    row = report["gate_7"]
    lines.append(f"| G7 {row['label']} | {row['status']} | {row['reason'] or 'eligible'} |")
    lines += ["", "## Domain scores", "", "| Domain | Weight | Score | Status | Missing evidence |", "|---|---:|---:|---|---|"]
    for s in report["domains"]:
        score = s["score_percent"] if s["score_percent"] is not None else "UNAVAILABLE"
        lines.append(f"| {s['domain']} | {s['weight']:.0%} | {score} | {s['status']} | {', '.join(s.get('missing', []))} |")
    la = report["lesson_audit"]
    inventory = report.get("inventory_snapshot") or {}
    lines += ["", "## Lesson audit", "", f"- Records: {la['count']}",
              f"- States: `{json.dumps(la['states'], sort_keys=True)}`",
              f"- Schema/provenance states: `{json.dumps(la.get('schema_provenance_states', {}), sort_keys=True)}`",
              f"- Walk-forward performance states: `{json.dumps(la.get('walk_forward_performance_states', {}), sort_keys=True)}`",
              f"- Recorded disposition reasons: `{json.dumps(la['recorded_reason_counts'], sort_keys=True)}`",
              f"- Schema/chronology defects: {len(la['schema_or_chronology_defects'])}",
              "- The grader never activates lessons; promotion remains a separately governed decision.", ""]
    if la.get("lesson_rows"):
        lines += ["| Lesson | Engine | State | Recorded result/reason | Holdout n | Baseline minus candidate Brier | Schema/chronology |",
                  "|---|---|---|---|---:|---:|---|"]
        for lesson in la["lesson_rows"]:
            delta = lesson["recorded_holdout_brier_improvement"]
            lines.append(f"| {lesson.get('signal_id') or lesson['lesson_id'][:12]} | "
                         f"{lesson.get('engine') or 'unknown'} | {lesson['status']} | "
                         f"{lesson.get('result') or 'unknown'} / {lesson['reason']} | "
                         f"{lesson.get('holdout_n') if lesson.get('holdout_n') is not None else 'unknown'} | "
                         f"{delta if delta is not None else 'unknown'} | "
                         f"{', '.join(lesson['schema_or_chronology_errors']) or 'none'} |")
        lines.append("")
    if inventory:
        lines[-1:-1] = ["## Source inventory snapshot", "",
                        f"- Revision: `{inventory.get('revision', 'unknown')}`",
                        f"- Total lessons: {inventory.get('total_lessons', 'unknown')}",
                        f"- Status counts: `{json.dumps(inventory.get('status_counts', {}), sort_keys=True)}`",
                        f"- Week 14 research lessons: {inventory.get('week14_research_lessons', 'unknown')}",
                        f"- Source: {inventory.get('source_url', 'unknown')}", ""]
    if report.get("adapter_audit"):
        lines += ["## Active lesson adapter audit", "", "| Signal | Status | Reason |", "|---|---|---|"]
        for row in report["adapter_audit"]:
            lines.append(f"| {row.get('signal_id', 'unknown')} | {row.get('status', 'unknown')} | {row.get('reason', '')} |")
        lines.append("")
    oos = report.get("independent_oos_audit") or {}
    if oos:
        lines += ["## Independent walk-forward evaluation audit", "",
                  f"- Status: `{oos.get('status', 'unknown')}`",
                  f"- Independently admitted pairs: `{oos.get('admitted_pair_count', 'unknown')}`",
                  f"- Historical quarantined: `{oos.get('historical_quarantined_count', 'unknown')}`; recorded holdout metrics not reproduced: `{oos.get('historical_quarantined_with_recorded_holdout_metrics', 'unknown')}`; no holdout metric: `{oos.get('historical_quarantined_without_holdout_metrics', 'unknown')}`",
                  f"- Decision: `{oos.get('decision', 'unknown')}`",
                  f"- Reason: {oos.get('reason', '')}", ""]
        if oos.get("week14_lessons"):
            lines += ["| Week 14 lesson | OOS status | n | Decision |",
                      "|---|---|---:|---|"]
            for row in oos["week14_lessons"]:
                lines.append(f"| {row.get('id')} | {row.get('oos_status')} | "
                             f"{row.get('sample_count')} | {row.get('decision')} |")
            lines.append("")
    return "\n".join(lines)


def write_report(manifest_path: str | Path, json_path: str | Path, markdown_path: str | Path) -> dict[str, Any]:
    manifest = json.loads(Path(manifest_path).read_text())
    report = readiness_report(manifest, tau_by_domain=manifest.get("tau_by_domain"))
    Path(json_path).write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    Path(markdown_path).write_text(render_markdown(report))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="Evidence manifest JSON")
    parser.add_argument("--json", required=True, help="Output machine-readable report")
    parser.add_argument("--markdown", required=True, help="Output human-readable report")
    args = parser.parse_args(argv)
    report = write_report(args.manifest, args.json, args.markdown)
    print(json.dumps({"gates": {g["id"]: g["status"] for g in report["gates"]},
                      "intelligence_percent": report["intelligence_percent"],
                      "projection_ready": report["projection_ready"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
