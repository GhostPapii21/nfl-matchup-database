"""Permanent, research-only lesson memory.

Lessons, grades, diagnoses, and recall receipts are append-only. A revision is a
new row that names the row it supersedes. Nothing here writes production
weights or can set projection_ready.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from engines.autonomous_learning import digest, grade, stamp

SCHEMA = "learning-memory/1"
ENGINES = (
    "passing_yards",
    "receiving_yards",
    "receptions",
    "rushing_yards",
    "combined_yards",
    "touchdowns",
)
# This track registers quarterback passing and quarterback touchdowns only.
# Rushing, receiving, tight end, and defensive lessons are a separate track.
REGISTERED_WRITERS = {"quarterback": {"passing_yards", "touchdowns"}}
QB_SIGNALS = {
    "prior_sack_rate_above_league": {
        "engine": "passing_yards",
        "direction": -1,
        "claim": "A quarterback with an above-league prior sack rate finishes under his own trailing passing-yard mean more often than a coin flip.",
    },
    "prior_td_rate_above_league": {
        "engine": "touchdowns",
        "direction": 1,
        "claim": "A quarterback with an above-league prior touchdown rate finishes over his own trailing touchdown mean more often than a coin flip.",
    },
}
SHRINK_K = 8.0
MIN_SUPPORT = 8
MIN_WEEKS = 3
MIN_HOLDOUT = 4
MAX_SHIFT = 0.03
HOLDOUT_FRACTION = 0.2


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def execution_target():
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return "github_actions"
    if os.environ.get("RENDER_SERVICE_ID") or os.environ.get("RENDER") == "true":
        return "render"
    return "local"


def empty_ledger():
    return {
        "schema": SCHEMA,
        "projection_ready": False,
        "lessons": [],
        "grades": [],
        "diagnoses": [],
        "recalls": [],
    }


def load(path):
    path = Path(path)
    if not path.exists():
        return empty_ledger()
    doc = json.loads(path.read_text())
    if doc.get("schema") != SCHEMA or doc.get("projection_ready") is not False:
        raise ValueError("refusing unfamiliar or production-flagged lesson ledger")
    _reject_duplicates(doc)
    return doc


def _reject_duplicates(doc):
    for key, field in (("lessons", "lesson_id"), ("grades", "forecast_hash"), ("recalls", "recall_id"), ("diagnoses", "forecast_hash")):
        seen = set()
        for row in doc.get(key, []):
            ident = row[field]
            if ident in seen:
                raise ValueError(f"duplicate {field}")
            seen.add(ident)


def save(path, doc):
    path = Path(path)
    doc["schema"] = SCHEMA
    doc["projection_ready"] = False
    _reject_duplicates(doc)
    if path.exists():
        old = json.loads(path.read_text())
        for key, field in (("lessons", "lesson_id"), ("grades", "forecast_hash"), ("recalls", "recall_id"), ("diagnoses", "forecast_hash")):
            previous = {row[field]: row for row in old.get(key, [])}
            for row in doc.get(key, []):
                prior = previous.get(row[field])
                if prior is not None and prior != row:
                    raise ValueError(f"immutable {field} mutation")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n")
    os.replace(tmp, path)
    return doc


def current_lessons(doc):
    superseded = {row.get("supersedes") for row in doc["lessons"] if row.get("supersedes")}
    return [row for row in doc["lessons"] if row["lesson_id"] not in superseded]


def memory_hash(doc):
    rows = sorted(current_lessons(doc), key=lambda row: row["lesson_id"])
    return digest(rows)


def assert_writer(role, engine):
    allowed = REGISTERED_WRITERS.get(role)
    if not allowed or engine not in allowed:
        raise PermissionError(
            f"{role}/{engine} is not registered on this track; "
            "rushing, receiving, tight end, and defense stay on their own track"
        )
    if engine not in ENGINES:
        raise ValueError("unknown engine")


def _clamp(value, limit=MAX_SHIFT):
    return max(-limit, min(limit, value))


def authorized_shift(lesson, features):
    spec = QB_SIGNALS.get(lesson.get("signal_id"))
    if spec is None or lesson.get("engine") != spec["engine"]:
        raise ValueError("unregistered or mismatched signal")
    if features.get("signal_id") != lesson["signal_id"]:
        raise ValueError("feature signal does not match lesson")
    n = features["prior_n"]
    if n < 1:
        raise ValueError("shift without prior games")
    shrink = n / (n + float(lesson["shrink_k"]))
    signal = float(features["prior_rate"]) - float(features["league_rate"])
    return _clamp(shrink * spec["direction"] * signal)


def research_probability(baseline, recall, features):
    if recall is None or recall.get("silent_bypass") is not False:
        raise ValueError("mandatory pregame lesson recall missing")
    applied = [lesson for lesson in recall.get("lessons") or [] if lesson["disposition"] == "applied"]
    specific = [lesson for lesson in applied if lesson["subject_id"] != "LEAGUE"]
    shift = 0.0
    for lesson in specific or applied:
        if lesson["status"] != "active":
            raise ValueError("inactive lesson applied")
        shift += authorized_shift(lesson, features)
    shift = _clamp(shift)
    return min(0.98, max(0.02, float(baseline) + shift)), shift


def recall(doc, *, engine, subject_role, subject_id, situation, forecast_at, kickoff, features):
    if engine not in ENGINES:
        raise ValueError("unknown engine")
    if stamp(forecast_at) >= stamp(kickoff):
        raise ValueError("late forecast")
    feature_signal = features.get("signal_id") if features else None
    chosen = []
    for lesson in current_lessons(doc):
        if lesson["engine"] != engine or lesson["subject_role"] != subject_role:
            continue
        if lesson["subject_id"] not in (subject_id, "LEAGUE"):
            continue
        if situation is not None and lesson["signal_id"] != situation:
            continue
        evidence_at = lesson["evidence_as_of"]
        if stamp(evidence_at) > stamp(forecast_at):
            disposition, reason = "rejected", "evidence_after_lock"
        elif lesson["status"] != "active":
            disposition, reason = "rejected", "not_active"
        elif not features or feature_signal != lesson["signal_id"]:
            disposition, reason = "held", "not_applicable"
        elif float(features["prior_rate"]) <= float(features["league_rate"]):
            disposition, reason = "held", "not_applicable"
        else:
            disposition, reason = "applied", "active_and_applicable"
        chosen.append({
            "lesson_id": lesson["lesson_id"],
            "signal_id": lesson["signal_id"],
            "engine": lesson["engine"],
            "status": lesson["status"],
            "subject_id": lesson["subject_id"],
            "source_game_count": len(lesson["source_game_ids"]),
            "evidence_as_of": evidence_at,
            "confidence": lesson["weight"],
            "shrink_k": lesson["shrink_k"],
            "disposition": disposition,
            "reason": reason,
            "production_weight_changed": False,
        })
    body = {
        "engine": engine,
        "subject_role": subject_role,
        "subject_id": subject_id,
        "situation": situation,
        "forecast_at": forecast_at,
        "kickoff": kickoff,
        "memory_hash": memory_hash(doc),
        "lessons": chosen,
        "empty": not chosen,
        "empty_reason": None if chosen else "no_lesson_at_or_before_lock",
        "silent_bypass": False,
        "recalled_at": forecast_at,
        "projection_ready": False,
    }
    body["recall_id"] = digest({k: v for k, v in body.items() if k != "recall_id"})
    for existing in doc.setdefault("recalls", []):
        if existing["recall_id"] == body["recall_id"]:
            return existing
    doc["recalls"].append(body)
    return body


def require_recall(forecast):
    rec = forecast.get("lesson_recall")
    if not rec or rec.get("silent_bypass") is not False or not rec.get("recall_id") or not rec.get("memory_hash"):
        raise ValueError("mandatory pregame lesson recall missing")
    if stamp(rec["recalled_at"]) > stamp(forecast["forecast_at"]):
        raise ValueError("recall after forecast")
    if stamp(forecast["forecast_at"]) >= stamp(forecast["kickoff"]):
        raise ValueError("late forecast")
    return rec


def diagnose(graded):
    y = graded["outcome"] if "outcome" in graded else None
    # grade() stores residual = y - p and brier_delta.
    delta = graded["brier_delta"]
    p = graded["p"]
    outcome = graded["y"]
    if delta < 0:
        kind = "success_pattern"
    elif delta == 0:
        kind = "baseline_tie"
    elif p > 0.5 and outcome == 0:
        kind = "overconfident"
    elif p < 0.5 and outcome == 1:
        kind = "underconfident"
    else:
        kind = "miss"
    return {
        "forecast_hash": graded["forecast_hash"],
        "engine": graded["engine"],
        "subject_id": graded["subject_id"],
        "error_class": kind,
        "brier_delta": delta,
        "projection_ready": False,
    }


def closed_loop(doc, forecast, result):
    from engines.autonomous_learning import freeze
    rec = require_recall(forecast)
    if rec["memory_hash"] != memory_hash(doc):
        raise ValueError("recall is not bound to the current lesson memory")
    features = forecast["features"][0]
    p, shift = research_probability(forecast["baseline_p"], rec, features)
    forecast = dict(forecast)
    forecast["p"] = p
    forecast["research_shift"] = shift
    result = dict(result)
    result["forecast_hash"] = freeze(forecast)
    for existing in doc.get("grades", []):
        if existing["forecast_hash"] == result["forecast_hash"]:
            if existing["outcome"] != result["outcome"]:
                raise ValueError("immutable grade mutation")
            diagnosis = next(item for item in doc["diagnoses"] if item["forecast_hash"] == result["forecast_hash"])
            return {"grade": existing, "diagnosis": diagnosis, "shift": shift, "projection_ready": False}
    graded = grade(forecast, result)
    graded["p"] = p
    graded["y"] = result["outcome"]
    graded["engine"] = forecast["engine"]
    graded["subject_id"] = forecast["subject_id"]
    diagnosis = diagnose(graded)
    doc.setdefault("grades", []).append({
        "forecast_hash": graded["forecast_hash"],
        "recall_id": rec["recall_id"],
        "game_id": forecast["game_id"],
        "engine": forecast["engine"],
        "subject_id": forecast["subject_id"],
        "p": p,
        "baseline_p": forecast["baseline_p"],
        "outcome": result["outcome"],
        "brier_delta": graded["brier_delta"],
        "logloss_delta": graded["logloss_delta"],
        "residual": graded["residual"],
        "shift": shift,
        "projection_ready": False,
    })
    doc.setdefault("diagnoses", []).append(diagnosis)
    return {"grade": graded, "diagnosis": diagnosis, "shift": shift, "projection_ready": False}


def recurring(doc, minimum=3):
    counts = {}
    for row in doc.get("diagnoses", []):
        key = (row["engine"], row["subject_id"], row["error_class"])
        counts[key] = counts.get(key, 0) + 1
    return [
        {"engine": engine, "subject_id": subject, "error_class": kind, "n": n, "projection_ready": False}
        for (engine, subject, kind), n in sorted(counts.items())
        if n >= minimum
    ]


def append_lesson(doc, lesson):
    assert_writer(lesson["subject_role"], lesson["engine"])
    spec = QB_SIGNALS.get(lesson["signal_id"])
    if spec is None or spec["engine"] != lesson["engine"]:
        raise ValueError("signal is not pre-registered for this engine")
    if lesson.get("projection_ready") is not False:
        raise ValueError("lesson cannot be projection ready")
    if abs(float(lesson["weight"])) > MAX_SHIFT:
        raise ValueError("lesson weight exceeds cap")
    if lesson["status"] == "active":
        if lesson["support_n"] + lesson["oppose_n"] < MIN_SUPPORT or lesson["week_span"] < MIN_WEEKS:
            raise ValueError("active lesson failed sample gate")
        if not lesson["holdout_improved"]:
            raise ValueError("active lesson failed holdout gate")
    existing = {row["evidence_hash"]: row for row in doc["lessons"]}
    prior = existing.get(lesson["evidence_hash"])
    if prior is not None:
        return prior
    if lesson["lesson_id"] in {row["lesson_id"] for row in doc["lessons"]}:
        raise ValueError("duplicate lesson id")
    doc["lessons"].append(lesson)
    return lesson


def revise(doc, lesson_id, *, status, reason, holdout_improved):
    current = {row["lesson_id"]: row for row in current_lessons(doc)}
    prior = current.get(lesson_id)
    if prior is None:
        raise ValueError("unknown lesson")
    if status == "active":
        raise ValueError("revisions cannot promote; the holdout gate owns promotion")
    body = dict(prior)
    body["status"] = status
    body["holdout_improved"] = holdout_improved
    body["revision_reason"] = reason
    body["supersedes"] = prior["lesson_id"]
    body["created_at"] = now_iso()
    body["lesson_id"] = digest({"supersedes": prior["lesson_id"], "status": status, "reason": reason, "evidence_hash": prior["evidence_hash"]})
    body["evidence_hash"] = digest({"prior": prior["evidence_hash"], "status": status, "reason": reason})
    return append_lesson(doc, body)


def constraint_checklist(doc, meta):
    lessons = doc["lessons"]
    active = [row for row in current_lessons(doc) if row["status"] == "active"]
    evidence_hashes = [row["evidence_hash"] for row in current_lessons(doc)]
    checks = {
        "pre_registered_signals_only": all(row["signal_id"] in QB_SIGNALS for row in lessons),
        "walk_forward_only": meta.get("used_future_weeks") is False,
        "shrinkage_applied": all(row["shrink_k"] == SHRINK_K for row in lessons),
        "sample_gate": all(row["support_n"] + row["oppose_n"] >= MIN_SUPPORT and row["week_span"] >= MIN_WEEKS for row in active),
        "holdout_gate": all(row["holdout_improved"] is True for row in active),
        "production_weights_locked": meta.get("calibration_unchanged") is True and meta.get("projection_ready") is False,
        "pre_kickoff_only": meta.get("leakage_violations", 1) == 0,
        "recall_not_silent": meta.get("silent_bypass_count", 1) == 0 and meta.get("unrecalled_forecasts", 1) == 0,
        "deduplicated": len(evidence_hashes) == len(set(evidence_hashes)),
        "shift_capped": all(abs(float(row["weight"])) <= MAX_SHIFT for row in lessons),
        "quarterback_track_only": all(row["subject_role"] == "quarterback" for row in lessons),
        "immutable_linkage": len({row["forecast_hash"] for row in doc["grades"]}) == len(doc["grades"]),
    }
    checks["passed"] = all(checks.values())
    checks["projection_ready"] = False
    return checks


def file_sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
