"""One lesson ledger for recall: main's ledger plus the Render learning-state lessons.

The learning ledger is split. ``main`` carries an older copy of
``research/learning_memory/ledger.json`` while Render (and the learning cron) restore a
newer copy from the ``data/learning-state`` branch before each cycle. The lessons that
exist only on ``data/learning-state`` are committed here as a snapshot
(``research/learning_memory/learning_state_lessons_snapshot.json``) and merged by
``lesson_id`` when the canonical ledger is loaded:

* a lesson already in the loaded ledger is never overwritten (the loaded row wins);
* a snapshot lesson whose id is new is appended unchanged;
* nothing is merged into any other ledger path (temporary test ledgers, fixtures).

Sign-flipped lessons (``*_comes_back``, made by ``engines.miss_correction`` on the same
holdout that failed the original) are listed in
``research/learning_memory/disabled_lessons.json``. They stay in the ledger for audit but
are never applied. The ledger rows themselves are not rewritten, so the append-only
save guard and every stored hash stay valid.

Shadow only. ``projection_ready`` stays false.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_LEDGER = ROOT / "research" / "learning_memory" / "ledger.json"
SNAPSHOT = ROOT / "research" / "learning_memory" / "learning_state_lessons_snapshot.json"
DISABLED = ROOT / "research" / "learning_memory" / "disabled_lessons.json"
FLIP_SUFFIX = "_comes_back"


def is_canonical(path) -> bool:
    try:
        return Path(path).resolve() == CANONICAL_LEDGER.resolve()
    except OSError:
        return False


def snapshot_lessons(snapshot=SNAPSHOT) -> list[dict]:
    snapshot = Path(snapshot)
    if not snapshot.exists():
        return []
    doc = json.loads(snapshot.read_text())
    if doc.get("schema") != "learning-state-lessons-snapshot/1" or doc.get("projection_ready") is not False:
        raise ValueError("refusing unfamiliar learning-state lesson snapshot")
    return list(doc.get("lessons", []))


def merge_snapshot(doc: dict, lessons: list[dict] | None = None) -> dict:
    """Append snapshot lessons whose lesson_id is not already present. Never overwrites."""
    lessons = snapshot_lessons() if lessons is None else lessons
    present = {row["lesson_id"] for row in doc.get("lessons", [])}
    for row in lessons:
        if row["lesson_id"] in present:
            continue
        doc.setdefault("lessons", []).append(copy.deepcopy(row))
        present.add(row["lesson_id"])
    ids = [row["lesson_id"] for row in doc.get("lessons", [])]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate lesson_id after ledger merge")
    return doc


def disabled_lesson_ids(path=DISABLED) -> frozenset[str]:
    path = Path(path)
    if not path.exists():
        return frozenset()
    doc = json.loads(path.read_text())
    if doc.get("schema") != "disabled-lessons/1":
        raise ValueError("refusing unfamiliar disabled-lesson list")
    return frozenset(row["lesson_id"] for row in doc.get("disabled", []))


def is_sign_flipped(lesson: dict) -> bool:
    return str(lesson.get("signal_id", "")).endswith(FLIP_SUFFIX) or bool(lesson.get("corrects"))


def is_disabled(lesson: dict, disabled_ids: frozenset[str] | None = None) -> bool:
    """A lesson is disabled when it is a sign flip or is named in the disabled list."""
    if is_sign_flipped(lesson):
        return True
    disabled_ids = disabled_lesson_ids() if disabled_ids is None else disabled_ids
    return lesson.get("lesson_id") in disabled_ids
