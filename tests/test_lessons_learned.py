"""Learned is not a block. A new lesson is accepted and has to pass his own test."""
from engines.learning_memory import empty_ledger
from engines.lessons_learned import catalog, teach


def _old(status="quarantined"):
    return {
        "lesson_id": "old",
        "evidence_hash": "h",
        "engine": "defense",
        "subject_role": "defense",
        "subject_id": "LEAGUE",
        "signal_id": "inside_runner_strength_persists",
        "support_n": 54,
        "oppose_n": 49,
        "week_span": 8,
        "weight": 0.02,
        "holdout_brier_candidate": 0.24,
        "holdout_brier_baseline": 0.25,
        "pregame_safe": True,
        "status": status,
        "holdout_improved": status == "active",
        "shrink_k": 8.0,
        "projection_ready": False,
    }


def test_a_stored_miss_is_learned_and_does_not_block_a_new_lesson():
    doc = empty_ledger()
    doc["lessons"].append({
        **_old(),
        "lesson_id": "miss",
        "evidence_hash": "m",
        "signal_id": "outside_runner_leak_persists",
        "support_n": 40,
        "oppose_n": 71,
        "holdout_brier_candidate": 0.26,
        "holdout_brier_baseline": 0.25,
    })
    added = teach(doc, {
        "id": "sharp_sunday",
        "told": "This defense's public Sharp pressure rate is 0.31 against a league 0.24.",
        "how": "He subtracted the league rate from the snapshot that was already on disk.",
        "ready_for_sunday": True,
        "answer": lambda given: round(given["team"] - given["league"], 2),
        "cases": [{
            "asked": "Team 0.31, league 0.24. What is the gap?",
            "given": {"team": 0.31, "league": 0.24},
            "expect": 0.07,
        }],
    })
    assert added["learned"] is True
    assert added["ready_for_sunday"] is True
    assert added["blocks_other_lessons"] is False
    report = catalog(doc)
    assert report["new_lessons_blocked"] is False
    assert any(row["id"] == "sharp_sunday" and row["learned"] for row in report["rules_learned"])
    assert all(row["id"] != "sharp_sunday" for row in report["still_to_learn"])
    missed = report["ledger_learned_not_used"]
    assert missed and missed[0]["learned"] is True
    assert missed[0]["ready_for_sunday"] is False
    assert "does not block" in missed[0]["how_learned"] or "still accepted" in missed[0]["how_learned"]


def test_failed_self_test_is_not_learned_and_the_old_lesson_stays():
    doc = empty_ledger()
    doc["lessons"].append(_old())
    added = teach(doc, {
        "id": "next_gen_sunday",
        "told": "The receiver's separation is 3.2 yards.",
        "how": "He would read the chart.",
        "ready_for_sunday": True,
        "answer": lambda given: given["separation"],
        "cases": [{
            "asked": "What is the separation on the chart?",
            "given": {"separation": 3.2},
            "expect": 2.0,
        }],
    })
    assert added["learned"] is False
    assert added["ready_for_sunday"] is False
    report = catalog(doc)
    assert any(row["signal_id"] == "inside_runner_strength_persists" and row["ready_for_sunday"] for row in report["ledger_ready"])
    assert any(row["id"] == "next_gen_sunday" and row["learned"] is False for row in report["still_to_learn"])


def test_curriculum_rules_pass_and_open_measurements_stay_to_learn():
    report = catalog(empty_ledger())
    learned = {row["id"] for row in report["rules_learned"]}
    assert "play_by_play_tackler" in learned
    assert "do_not_invent_coverage" in learned
    assert "rush_lesson_moves_rush_share" in learned
    still = {row["id"] for row in report["still_to_learn"]}
    assert "published_coverage_shell" in still
    assert "independent_weather" in still
    rule = next(row for row in report["rules_learned"] if row["id"] == "play_by_play_tackler")
    assert rule["self_test"][0]["passed"] is True
    assert "parentheses" in rule["how_learned"]
