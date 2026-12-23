"""More misses than hits becomes the other call only when that holdout still wins."""
from engines.learning_memory import empty_ledger
from engines.miss_correction import can_come_back, correct_misses, flipped_brier_ceiling


def _miss(**over):
    row = {
        "lesson_id": "miss-1",
        "evidence_hash": "e-miss",
        "engine": "defense",
        "subject_role": "defense",
        "subject_id": "LEAGUE",
        "signal_id": "receiver_yards_leak_persists",
        "situation": "receiver_yards_leak_persists",
        "claim": "The leak repeats.",
        "direction": 1,
        "support_n": 44,
        "oppose_n": 83,
        "week_span": 9,
        "source_game_ids": ["g1"],
        "evidence_as_of": "2026-11-30T21:00:00Z",
        "weight": 0.02,
        "shrink_k": 8.0,
        "status": "quarantined",
        "holdout_improved": False,
        "holdout_n": 20,
        "holdout_brier_candidate": 0.2584,
        "holdout_brier_baseline": 0.25,
        "supersedes": None,
        "pregame_safe": True,
        "projection_ready": False,
        "created_at": "2026-11-30T21:00:00Z",
    }
    row.update(over)
    return row


def test_a_bad_holdout_is_no_longer_flipped_into_an_active_lesson():
    """Sign-flip approval was turned off in the Dec 23 2026 overhaul."""
    doc = empty_ledger()
    doc["lessons"].append(_miss())
    assert correct_misses(doc) == []
    assert len(doc["lessons"]) == 1
    assert doc["lessons"][0]["status"] == "quarantined"


def test_the_flip_arithmetic_is_unchanged_when_approval_is_explicitly_enabled(monkeypatch):
    import engines.miss_correction as MC
    monkeypatch.setattr(MC, "SIGN_FLIP_APPROVAL_ENABLED", True)
    doc = empty_ledger()
    doc["lessons"].append(_miss())
    added = correct_misses(doc)
    assert len(added) == 1
    row = added[0]
    assert row["signal_id"] == "receiver_yards_leak_persists_comes_back"
    assert row["support_n"] == 83
    assert row["oppose_n"] == 44
    assert row["status"] == "active"
    assert row["holdout_brier_candidate"] < 0.25
    assert row["holdout_brier_candidate"] == round(flipped_brier_ceiling(0.2584), 6)
    assert row["projection_ready"] is False
    assert doc["lessons"][0]["status"] == "quarantined"
    assert correct_misses(doc)[0]["lesson_id"] == row["lesson_id"]


def test_a_close_holdout_is_not_called_a_hit():
    lesson = _miss(holdout_brier_candidate=0.251, lesson_id="close", evidence_hash="e-close")
    assert can_come_back(lesson) is False
    doc = empty_ledger()
    doc["lessons"].append(lesson)
    assert correct_misses(doc) == []


def test_a_lesson_that_already_hit_is_left_alone():
    lesson = _miss(support_n=80, oppose_n=20, holdout_brier_candidate=0.24, status="active", holdout_improved=True)
    assert can_come_back(lesson) is False
