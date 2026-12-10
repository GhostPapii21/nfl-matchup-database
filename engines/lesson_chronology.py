"""What the ledger learned, in time order, plus the postmortems already on disk.

A quarantined claim is a learned failure. It is not applied, and it is not
deleted. A later window can replace it only when the holdout gets better and
the hits outnumber the misses. projection_ready stays false.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

from engines.learning_memory import activation_timeline_valid, current_lessons

WINDOW_START = "2026-10-26"
WINDOW_END = "2026-11-06"
DATE = re.compile(r"(20\d{2}-\d{2}-\d{2})")


def learned_from(lesson):
    """The result the evidence already supports. Not a new claim."""
    if lesson["status"] == "active" and not activation_timeline_valid(lesson):
        return {
            "result": "active_unverified_timing",
            "draw_weight": 0.0,
            "reason": "active row lacks a valid evidence-to-activation chronology",
            "reopen_when": "append evidence availability, training, validation, approval, and activation timestamps",
        }
    if lesson["status"] == "active" and lesson.get("holdout_improved"):
        return {
            "result": "kept",
            "draw_weight": lesson["weight"],
            "reason": "holdout improved and the claim stayed inside the cap",
        }
    reason = lesson.get("gradient_reason") or "quarantined"
    if lesson["support_n"] <= lesson["oppose_n"] and reason == "flat":
        reason = "more_misses_than_hits"
    return {
        "result": "learned_failure",
        "draw_weight": 0.0,
        "reason": reason,
        "reopen_when": "a later window beats the baseline Brier and the hits outnumber the misses",
    }


def chronology(doc):
    rows = []
    for lesson in current_lessons(doc):
        learned = learned_from(lesson)
        rows.append({
            "evidence_as_of": lesson["evidence_as_of"],
            "lesson_id": lesson["lesson_id"],
            "signal_id": lesson["signal_id"],
            "engine": lesson["engine"],
            "status": lesson["status"],
            "activation_timeline_valid": activation_timeline_valid(lesson),
            "support_n": lesson["support_n"],
            "oppose_n": lesson["oppose_n"],
            "holdout_n": lesson.get("holdout_n"),
            "holdout_brier_candidate": lesson.get("holdout_brier_candidate"),
            "holdout_brier_baseline": lesson.get("holdout_brier_baseline"),
            "holdout_improved": lesson.get("holdout_improved"),
            **learned,
            "projection_ready": False,
        })
    rows.sort(key=lambda row: (row["evidence_as_of"], row["signal_id"], row["lesson_id"]))
    return {
        "schema": "lesson-chronology/1",
        "projection_ready": False,
        "lessons": rows,
        "kept": sum(row["result"] == "kept" for row in rows),
        "learned_failures": sum(row["result"] == "learned_failure" for row in rows),
        "active_unverified_timing": sum(row["result"] == "active_unverified_timing" for row in rows),
    }


def _title(text):
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
    return ""


def import_postmortems(directory, start=WINDOW_START, end=WINDOW_END):
    """Index files whose name carries a date inside the window. The bytes are not rewritten."""
    imported = []
    for path in sorted(Path(directory).glob("*.md")):
        dates = DATE.findall(path.name)
        if not dates:
            continue
        day = dates[-1]
        if day < start or day > end:
            continue
        raw = path.read_bytes()
        imported.append({
            "date": day,
            "path": str(path).replace("\\", "/"),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "title": _title(raw.decode("utf-8", "replace")),
            "projection_ready": False,
        })
    imported.sort(key=lambda row: (row["date"], row["path"]))
    return {
        "schema": "postmortem-index/1",
        "window": [start, end],
        "count": len(imported),
        "postmortems": imported,
        "projection_ready": False,
    }


def default_postmortem_dir():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "historical", "postmortems"))
