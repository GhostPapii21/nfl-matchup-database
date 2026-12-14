"""Native learning-ledger ingestion and per-lesson integrity verification.

The authoritative native ledger is ``research/learning_memory/ledger.json`` written by
``engines.learning_memory`` (append-only, flock, duplicate rejection since PR #286). Ghost6
does not replace it. It indexes every lesson as a versioned, point-in-time record keyed by a
stable mechanism identity and verifies each lesson against the 14 fields the mission asks for.

Lesson identity
* ``lesson_key`` (stable across versions) = hash(engine, subject_role, subject_id, signal_id):
  the same mechanism about the same subject.
* ``lesson_id`` / ``evidence_hash`` (native) = one version of that mechanism's evidence.
* A version's ``available_at`` = the latest of created_at, evidence_as_of and
  evidence_available_at. Queries ``as_of`` a time only see versions available before it.
"""
from __future__ import annotations

import json
from pathlib import Path

from ghost6.core import ROOT, content_hash, file_sha256, iso, later, parse_ts

NATIVE_LEDGER = ROOT / "research" / "learning_memory" / "ledger.json"

REQUIRED_FIELDS = (
    "stable_identity", "evidence_hash", "source_game", "source_plays", "availability_timestamp",
    "original_forecast", "mechanism", "outcome", "counterexamples", "applicability",
    "validation_status", "numerical_weight", "recall_status", "application_history",
)


def lesson_key(lesson: dict) -> str:
    return content_hash({"engine": lesson.get("engine"), "subject_role": lesson.get("subject_role"),
                         "subject_id": lesson.get("subject_id"), "signal_id": lesson.get("signal_id")})


def availability(lesson: dict) -> str | None:
    t = later(lesson.get("created_at"), lesson.get("evidence_as_of"), lesson.get("evidence_available_at"))
    return iso(t) if t else None


def load_native(path: Path = NATIVE_LEDGER) -> dict:
    from engines import learning_memory as LM  # the native loader enforces schema + duplicate rejection
    return LM.load(path)


def recall_index(doc: dict) -> dict:
    """lesson_id -> {recalled, applied, held, rejected, reasons{}, first/last recalled_at}"""
    idx: dict[str, dict] = {}
    for rc in doc.get("recalls", []):
        for row in rc.get("lessons", []):
            s = idx.setdefault(row["lesson_id"], {"recalled": 0, "applied": 0, "held": 0, "rejected": 0,
                                                  "reasons": {}, "first_recalled_at": None, "last_recalled_at": None,
                                                  "applied_to": []})
            s["recalled"] += 1
            s[row["disposition"]] = s.get(row["disposition"], 0) + 1
            s["reasons"][row["reason"]] = s["reasons"].get(row["reason"], 0) + 1
            at = rc.get("recalled_at")
            s["first_recalled_at"] = min(filter(None, [s["first_recalled_at"], at]), default=None)
            s["last_recalled_at"] = max(filter(None, [s["last_recalled_at"], at]), default=None)
            if row["disposition"] == "applied" and len(s["applied_to"]) < 25:
                s["applied_to"].append({"recall_id": rc["recall_id"], "subject_id": rc["subject_id"],
                                        "forecast_at": rc["forecast_at"], "kickoff": rc["kickoff"]})
    return idx


def verify_lesson(lesson: dict, rindex: dict | None = None) -> dict:
    """Field-by-field verification. ``present`` is a fact about the stored row; nothing is inferred."""
    r = (rindex or {}).get(lesson.get("lesson_id"), {})
    games = lesson.get("source_game_ids") or []
    checks = {
        "stable_identity": bool(lesson.get("lesson_id")) and bool(lesson.get("evidence_hash")),
        "evidence_hash": bool(lesson.get("evidence_hash")),
        "source_game": bool(games),
        "source_plays": bool(lesson.get("source_play_ids") or lesson.get("evidence_refs")),
        "availability_timestamp": availability(lesson) is not None,
        "original_forecast": bool(lesson.get("forecast_ids") or lesson.get("original_forecast")),
        "mechanism": bool(lesson.get("claim")),
        "outcome": lesson.get("holdout_improved") is not None and lesson.get("holdout_n") is not None,
        "counterexamples": lesson.get("oppose_n") is not None,
        "applicability": bool(lesson.get("situation") or lesson.get("signal_id")) and bool(lesson.get("subject_role")),
        "validation_status": lesson.get("status") in {"active", "quarantined", "superseded", "rejected", "candidate"},
        "numerical_weight": isinstance(lesson.get("weight"), (int, float)),
        "recall_status": r.get("recalled", 0) > 0,
        "application_history": r.get("applied", 0) > 0 or lesson.get("status") != "active",
    }
    notes = []
    if not checks["source_plays"]:
        notes.append("no play-level evidence ids: lesson cites games only")
    if not checks["original_forecast"]:
        notes.append("no link to the forecasts that produced it (only aggregate holdout counts)")
    if lesson.get("counterexamples") is None and lesson.get("oppose_n") is not None:
        notes.append(f"counterexamples are a count (oppose_n={lesson['oppose_n']}), not identified cases")
    if lesson.get("time_basis", "").startswith("official_gamebook_date_17z_proxy"):
        notes.append("time basis is a 17:00Z gamebook-date proxy, not parsed kickoff (late games look available early)")
    if lesson.get("status") == "active" and not lesson.get("activated_at"):
        notes.append("active without an activation timeline (approved_at/activated_at); require_validated_activation is "
                     "False on every live caller")
    gw, w = lesson.get("gradient_weight"), lesson.get("weight")
    if isinstance(gw, (int, float)) and isinstance(w, (int, float)) and gw * w < 0:
        notes.append(f"sign conflict: weight {w} vs gradient_weight {gw}")
    dup_games = len(games) - len(set(games))
    if dup_games:
        notes.append(f"{dup_games} repeated source game ids (one row per subject-game, not distinct games)")
    return {
        "lesson_id": lesson.get("lesson_id"),
        "lesson_key": lesson_key(lesson),
        "status": lesson.get("status"),
        "checks": checks,
        "passed": sum(checks.values()),
        "of": len(checks),
        "missing": [k for k, v in checks.items() if not v],
        "notes": notes,
        "recall": {k: r.get(k, 0) for k in ("recalled", "applied", "held", "rejected")} | {"reasons": r.get("reasons", {})},
    }


def ingest_native_ledger(store, path: Path = NATIVE_LEDGER, recorded_at=None) -> dict:
    """Index every native lesson as a ``lesson_version`` record. Replay-safe: the body is the native
    row itself (immutable in the native ledger), so a re-run writes nothing new."""
    doc = load_native(path)
    rel = str(Path(path).resolve().relative_to(ROOT)) if Path(path).resolve().is_relative_to(ROOT) else str(path)
    items, refused = [], []
    for lesson in doc.get("lessons", []):
        avail = availability(lesson)
        if not avail:
            refused.append({"lesson_id": lesson.get("lesson_id"), "reason": "no availability timestamp"})
            continue
        body = {"native_lesson_id": lesson["lesson_id"], "native_ledger": rel, "lesson": lesson,
                "superseded_by": None, "source": "native_learning_ledger"}
        items.append(("lesson_version", lesson_key(lesson), body, avail))
    written = store.put_many(items, recorded_at=recorded_at) if items else []
    return {"ledger": rel, "ledger_sha256": file_sha256(path), "lessons": len(doc.get("lessons", [])),
            "created": sum(1 for w in written if w["created"]), "already_known": sum(1 for w in written if not w["created"]),
            "refused": refused}


def lessons_as_of(store, as_of, *, include_superseded=False) -> list[dict]:
    """Current lesson versions known before ``as_of``. Superseded versions (native ``supersedes``
    chain) are returned only on request and are always marked."""
    out = []
    for key in store.keys("lesson_version", as_of=as_of):
        versions = store.versions("lesson_version", key, as_of=as_of)
        native_ids = {v["body"]["native_lesson_id"] for v in versions}
        superseded = {v["body"]["lesson"].get("supersedes") for v in versions} & native_ids
        for i, v in enumerate(versions):
            is_sup = v["body"]["native_lesson_id"] in superseded or i < len(versions) - 1
            if is_sup and not include_superseded:
                continue
            out.append({**v, "superseded": is_sup, "version": i + 1, "versions": len(versions)})
    return out


def native_counts(doc: dict) -> dict:
    return {k: len(doc.get(k, [])) for k in ("lessons", "grades", "diagnoses", "recalls", "lesson_reviews")}


def verification_report(path: Path = NATIVE_LEDGER) -> dict:
    doc = load_native(path)
    ridx = recall_index(doc)
    rows = [verify_lesson(lesson, ridx) for lesson in doc["lessons"]]
    missing = {}
    for r in rows:
        for m in r["missing"]:
            missing[m] = missing.get(m, 0) + 1
    from engines import learning_memory as LM
    return {"ledger": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
            "ledger_sha256": file_sha256(path), "counts": native_counts(doc),
            "duplicates": LM.duplicate_report(doc) if hasattr(LM, "duplicate_report") else None,
            "lessons_fully_verified": sum(1 for r in rows if not r["missing"]),
            "missing_field_counts": missing, "lessons": rows}


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, default=str)


def parse_available(lesson):
    return parse_ts(availability(lesson))
