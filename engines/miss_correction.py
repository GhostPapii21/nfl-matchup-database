"""A miss is not kept as the call. It is the other call, if that holdout still wins.

Hits and misses swap when the claim is reversed. The flipped holdout Brier is
known only as a ceiling: every row's shift is at most 0.03, and that ceiling
is what has to beat the baseline. The old row stays. projection_ready stays false.

Dec 23 2026 overhaul: sign-flip approval is OFF. A reversal scored on the same holdout
that failed the original is not new evidence, so correct_misses no longer adds or
activates any *_comes_back lesson. The 35 flipped lessons already in the live ledger
are disabled through research/learning_memory/disabled_lessons.json.
"""
from __future__ import annotations

from engines.autonomous_learning import digest
from engines.learning_memory import (
    ALL_SIGNALS,
    MAX_SHIFT,
    MIN_SUPPORT,
    MIN_WEEKS,
    SHRINK_K,
    append_lesson,
    current_lessons,
)


def flipped_brier_ceiling(candidate_brier, max_shift=MAX_SHIFT):
    """Worst-case holdout Brier after the shift is called the other way."""
    return 0.5 + 2.0 * (float(max_shift) ** 2) - float(candidate_brier)


# Sign-flip approval is turned off. Do not turn it back on without a prospective,
# only-future holdout for the reversed claim (Dec 23 2026 overhaul).
SIGN_FLIP_APPROVAL_ENABLED = False


def can_come_back(lesson):
    if not SIGN_FLIP_APPROVAL_ENABLED:
        return False
    if lesson.get("pregame_safe") is False:
        return False
    if str(lesson.get("signal_id", "")).endswith("_comes_back"):
        return False
    support = lesson.get("support_n")
    oppose = lesson.get("oppose_n")
    if support is None or oppose is None or oppose <= support:
        return False
    if support + oppose < MIN_SUPPORT or lesson.get("week_span", 0) < MIN_WEEKS:
        return False
    candidate = lesson.get("holdout_brier_candidate")
    baseline = lesson.get("holdout_brier_baseline")
    if candidate is None or baseline is None:
        return False
    return flipped_brier_ceiling(candidate) < float(baseline)


def explain(lesson, ceiling):
    return (
        f"He hit {lesson['support_n']} and missed {lesson['oppose_n']}. "
        f"Calling the same games the other way is {lesson['oppose_n']} hits and {lesson['support_n']} misses. "
        f"The old holdout Brier was {lesson['holdout_brier_candidate']}. "
        f"Called the other way, it is no worse than {round(ceiling, 6)}, "
        f"which beats {lesson['holdout_brier_baseline']}."
    )


def _body(lesson):
    ceiling = flipped_brier_ceiling(lesson["holdout_brier_candidate"])
    signal_id = lesson["signal_id"] + "_comes_back"
    spec = ALL_SIGNALS[signal_id]
    support = lesson["oppose_n"]
    oppose = lesson["support_n"]
    evidence = {
        "corrects": lesson["lesson_id"],
        "signal_id": signal_id,
        "support_n": support,
        "oppose_n": oppose,
        "holdout_brier_candidate": round(ceiling, 6),
        "holdout_brier_baseline": lesson["holdout_brier_baseline"],
        "method": "flipped_holdout_ceiling",
    }
    how = explain(lesson, ceiling)
    return {
        "lesson_id": digest({"evidence": evidence, "status": "active"}),
        "evidence_hash": digest(evidence),
        "engine": lesson["engine"],
        "subject_role": lesson["subject_role"],
        "subject_id": lesson["subject_id"],
        "signal_id": signal_id,
        "situation": signal_id,
        "claim": how,
        "direction": spec["direction"],
        "support_n": support,
        "oppose_n": oppose,
        "week_span": lesson["week_span"],
        "source_game_ids": list(lesson.get("source_game_ids") or []),
        "evidence_as_of": lesson["evidence_as_of"],
        "weight": round(max(-MAX_SHIFT, min(MAX_SHIFT, -float(lesson.get("weight") or 0.0))), 6),
        "shrink_k": SHRINK_K,
        "status": "active",
        "holdout_improved": True,
        "holdout_n": lesson.get("holdout_n") or 4,
        "holdout_brier_candidate": round(ceiling, 6),
        "holdout_brier_baseline": lesson["holdout_brier_baseline"],
        "supersedes": None,
        "corrects": lesson["lesson_id"],
        "how_learned": how,
        "pregame_safe": True,
        "projection_ready": False,
        "created_at": lesson.get("created_at") or lesson["evidence_as_of"],
        "time_basis": lesson.get("time_basis") or "week_index_proxy_not_official_kickoff",
    }


def correct_misses(doc):
    """Add the reversed call where the misses outnumbered the hits and the holdout still wins.

    Disabled: returns [] and leaves doc unchanged while sign-flip approval is off.
    """
    if not SIGN_FLIP_APPROVAL_ENABLED:
        return []
    best = {}
    for lesson in current_lessons(doc):
        if not can_come_back(lesson):
            continue
        key = (lesson["signal_id"], lesson["subject_id"])
        size = lesson["support_n"] + lesson["oppose_n"]
        current = best.get(key)
        if current is None or size > current[0]:
            best[key] = (size, lesson)
    added = []
    for _size, lesson in best.values():
        added.append(append_lesson(doc, _body(lesson)))
    return added
