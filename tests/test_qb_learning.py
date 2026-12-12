import pytest

from engines.learning_memory import current_lessons, empty_ledger
from engines.qb_learning import build_lessons, store_lessons


def _games(high_goes_under):
    rows = []
    for week in range(1, 11):
        for index in range(8):
            high = index < 4
            rows.append({
                "player_id": f"qb{index}",
                "player_name": f"QB {index}",
                "week": week,
                "game_id": f"2026_{week:02d}_G{index}",
                "attempts": 30.0,
                "sacks": 8.0 if high else 0.0,
                "passing_yards": 250.0 if week == 1 else (200.0 if high == high_goes_under else 280.0),
                "passing_tds": 1.0,
            })
    return rows


def _status(high_goes_under, signal):
    lessons, _rows = build_lessons(_games(high_goes_under), "abc", per_player=False)
    match = [lesson for lesson in lessons if lesson["signal_id"] == signal and lesson["subject_id"] == "LEAGUE"]
    assert match
    return match[0]["status"], match[0]["projection_ready"]


def test_sack_signal_promotes_only_when_holdout_improves():
    status, ready = _status(True, "prior_sack_rate_above_league")
    assert status == "active"
    assert ready is False
    status, ready = _status(False, "prior_sack_rate_above_league")
    assert status == "quarantined"
    assert ready is False


def test_td_signal_without_separation_is_not_active():
    lessons, _rows = build_lessons(_games(True), "abc", per_player=False)
    td = [lesson for lesson in lessons if lesson["signal_id"] == "prior_td_rate_above_league"]
    assert td == [] or td[0]["status"] != "active"


def test_store_is_idempotent_and_quarterback_only():
    doc = empty_ledger()
    lessons, _rows = build_lessons(_games(True), "abc", per_player=False)
    store_lessons(doc, lessons)
    store_lessons(doc, lessons)
    assert len(doc["lessons"]) == len(lessons)
    assert {row["subject_role"] for row in current_lessons(doc)} == {"quarterback"}
    assert all(abs(row["weight"]) <= 0.03 for row in doc["lessons"])
    with pytest.raises(ValueError):
        store_lessons(doc, [dict(lessons[0], signal_id="not_registered", lesson_id="x", evidence_hash="y")])
