"""Create an auditable, non-destructive schema backfill for legacy lessons.

This writes a new migration artifact; it never edits chronology.json, the memory
ledger, or production lesson state. Unknown fields stay explicit unknowns.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any


SCHEMA = "lesson-chronology/2"
DOMAINS = {"games_players", "game_script", "environments", "matchup_off_def"}
MARKETS = {"passing_yards", "rushing_yards", "receiving_yards", "receptions",
           "combined_yards", "touchdowns"}
TIMELINE = ("evidence_available_at", "training_cutoff", "validation_cutoff",
            "approved_at", "activated_at", "memory_version", "evidence_refs")


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _valid_activation(row: dict[str, Any]) -> bool:
    if any(row.get(k) in (None, "", []) for k in TIMELINE):
        return False
    try:
        stamps = [datetime.fromisoformat(row[k].replace("Z", "+00:00"))
                  for k in TIMELINE[:5]]
    except (TypeError, ValueError):
        return False
    if any(s.tzinfo is None for s in stamps):
        return False
    return (stamps[0] <= stamps[1] <= stamps[2] < stamps[3] <= stamps[4]
            and row.get("memory_version") == SCHEMA
            and isinstance(row.get("evidence_refs"), list)
            and bool(row["evidence_refs"]))


def _migrate_row(row: dict[str, Any], *, source: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError("every lesson must be a JSON object")
    raw = dict(row)
    baseline, candidate = raw.get("holdout_brier_baseline"), raw.get("holdout_brier_candidate")
    delta = float(baseline) - float(candidate) if _finite_number(baseline) and _finite_number(candidate) else None
    support, oppose = raw.get("support_n"), raw.get("oppose_n")
    sample_n = (support + oppose if isinstance(support, int) and not isinstance(support, bool)
                and isinstance(oppose, int) and not isinstance(oppose, bool)
                and support >= 0 and oppose >= 0 else None)
    evidence_as_of = raw.get("evidence_as_of")
    lifecycle = {key: raw.get(key) for key in TIMELINE}
    lifecycle["evidence_available_at"] = raw.get("evidence_available_at")
    legacy_unverified_fields = [key for key in (
        "created_at_utc", "domain", "target_engines", "target_markets", "rule_type",
        "sample_size", "oos_delta", "bias_certified", *TIMELINE)
        if raw.get(key) in (None, "", [])]
    original_status = raw.get("status", "quarantined")
    status = original_status if original_status in {"quarantined", "shadow", "retired"} else "quarantined"
    if original_status == "active" and _valid_activation(raw):
        status = "active"
    elif original_status == "active":
        legacy_unverified_fields.extend(k for k in TIMELINE if k not in legacy_unverified_fields)
    if not legacy_unverified_fields:
        legacy_unverified_fields = []
    return {
        **raw,
        "created_at_utc": raw.get("created_at_utc"),
        "created_at_status": "VERIFIED" if raw.get("created_at_utc") else "UNKNOWN_LEGACY",
        "as_of_utc": evidence_as_of,
        "as_of_status": "SOURCE_RECORDED" if evidence_as_of else "UNKNOWN",
        "domain": raw.get("domain") if raw.get("domain") in DOMAINS else None,
        "target_engines": raw.get("target_engines") if isinstance(raw.get("target_engines"), list) else [],
        "target_markets": (raw.get("target_markets") if isinstance(raw.get("target_markets"), list)
                           and set(raw.get("target_markets", [])).issubset(MARKETS) else []),
        "rule_type": raw.get("rule_type") or "legacy_unclassified",
        "sample_size": sample_n if raw.get("sample_size") is None else raw.get("sample_size"),
        "sample_size_basis": "legacy_support_plus_oppose" if sample_n is not None else "unknown",
        "oos_delta": delta if raw.get("oos_delta") is None else raw.get("oos_delta"),
        "oos_delta_basis": "recorded_brier_baseline_minus_candidate" if delta is not None else "unknown",
        "bias_certified": raw.get("bias_certified") if isinstance(raw.get("bias_certified"), bool) else None,
        **lifecycle,
        "status": status,
        "legacy_status": original_status,
        "legacy_unverified": bool(legacy_unverified_fields),
        "legacy_unverified_fields": sorted(set(legacy_unverified_fields)),
        "schema_provenance_status": "LEGACY_UNVERIFIED" if legacy_unverified_fields else "SCHEMA_PRESENT_PROVENANCE_REVIEW_REQUIRED",
        "walk_forward_performance_status": (
            "RECORDED_NOT_REPRODUCED" if raw.get("holdout_n") is not None and delta is not None
            else "NOT_EVALUATED"),
        "source_provenance": {
            **source,
            "record_sha256": hashlib.sha256(json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
            "evidence_content_verified": False,
        },
        "migration_note": "Backfill adds explicit schema defaults only. Unknown creation time, domain, engine, market, source evidence, OOS validation, and bias certification remain unknown.",
    }


def migrate_document(document: dict[str, Any], *, source_path: str,
                     source_revision: str, retrieved_at_utc: str | None = None) -> dict[str, Any]:
    retrieved = retrieved_at_utc or document.get("retrieved_at_utc")
    if not retrieved:
        raise ValueError("retrieval timestamp is required; it is not guessed")
    source = {"source_path": source_path, "source_revision": source_revision,
              "retrieved_at_utc": retrieved}
    rows = document.get("lessons")
    if not isinstance(rows, list):
        raise ValueError("input must contain a lessons array")
    ids = [row.get("lesson_id") for row in rows if isinstance(row, dict)]
    if len(ids) != len(rows) or any(not isinstance(i, str) or not i for i in ids):
        raise ValueError("every lesson requires a non-empty lesson_id")
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate lesson_id in source; migration refuses to deduplicate silently")
    raw_bytes_hash = document.get("input_sha256")
    return {
        "schema": SCHEMA,
        "projection_ready": False,
        "migration_mode": "non_destructive_report_only",
        "source_provenance": {**source, "input_sha256": raw_bytes_hash,
                              "input_hash_note": "hash of the exact input artifact; it is not a hash of a different upstream file"},
        "lesson_count": len(rows),
        "lessons": [_migrate_row(row, source=source) for row in rows],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-path", required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--retrieved-at-utc")
    args = parser.parse_args(argv)
    raw_bytes = Path(args.input).read_bytes()
    doc = json.loads(raw_bytes)
    doc["input_sha256"] = hashlib.sha256(raw_bytes).hexdigest()
    migrated = migrate_document(doc, source_path=args.source_path,
                                source_revision=args.source_revision,
                                retrieved_at_utc=args.retrieved_at_utc)
    Path(args.output).write_text(json.dumps(migrated, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"migrated": migrated["lesson_count"], "projection_ready": False,
                      "statuses": {state: sum(r["status"] == state for r in migrated["lessons"])
                                   for state in ("active", "shadow", "quarantined", "retired")}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
