"""A better holdout leaves quarantine. A miss, and unpublished coverage, do not."""
import json
from pathlib import Path

import pytest

from engines.learning_memory import empty_ledger
from engines.learning_quarantine import domain_ready, isolate, load_prompt, promote_eligible
from engines.sunday_breakdown import FORECAST_AT, breakdown_sunday, prepare, source_checklist


def _lesson(**over):
    body = {
        "lesson_id": "old",
        "evidence_hash": "h",
        "engine": "defense",
        "subject_role": "defense",
        "subject_id": "LEAGUE",
        "signal_id": "inside_runner_strength_persists",
        "situation": "inside_runner_strength_persists",
        "claim": "kept under the mean",
        "direction": 1,
        "support_n": 54,
        "oppose_n": 49,
        "week_span": 8,
        "source_game_ids": ["g"],
        "evidence_as_of": "2026-12-01T00:00:00Z",
        "weight": 0.02,
        "shrink_k": 8.0,
        "status": "quarantined",
        "holdout_improved": False,
        "holdout_n": 8,
        "holdout_brier_candidate": 0.24,
        "holdout_brier_baseline": 0.25,
        "gradient_reason": "holdout_loss_rose",
        "pregame_safe": True,
        "supersedes": None,
        "projection_ready": False,
        "created_at": "2026-12-01T00:00:00Z",
    }
    body.update(over)
    return body


def test_flat_gradient_is_not_a_veto_and_misses_still_block():
    assert domain_ready(brier_improved=True, support_n=10, oppose_n=4) is True
    assert domain_ready(brier_improved=True, support_n=4, oppose_n=10) is False
    assert domain_ready(brier_improved=False, support_n=10, oppose_n=4) is False
    assert domain_ready(brier_improved=True, support_n=10, oppose_n=4, pregame_safe=False) is False


def test_transfer_writes_a_new_row_and_leaves_the_old_one():
    doc = empty_ledger()
    original = _lesson()
    doc["lessons"].append(original)
    found = isolate(doc)
    assert found["transfer_ready"] == 1
    assert found["quarantined"] == 0
    moved = promote_eligible(doc)
    assert moved[0]["status"] == "active"
    assert moved[0]["supersedes"] == "old"
    assert moved[0]["lesson_id"] != "old"
    assert original["status"] == "quarantined"
    assert isolate(doc)["in_domain"] == 1
    assert promote_eligible(doc) == []


def test_weather_and_a_losing_record_stay_quarantined():
    doc = empty_ledger()
    doc["lessons"].append(_lesson(
        lesson_id="weather",
        evidence_hash="w",
        signal_id="official_book_adverse_weather",
        situation="official_book_adverse_weather",
        engine="passing_yards",
        subject_role="weather",
        direction=-1,
        weight=-0.02,
        pregame_safe=False,
    ))
    doc["lessons"].append(_lesson(
        lesson_id="miss",
        evidence_hash="m",
        signal_id="outside_runner_leak_persists",
        situation="outside_runner_leak_persists",
        support_n=40,
        oppose_n=71,
    ))
    report = isolate(doc)
    reasons = {row["lesson_id"]: row["reason"] for row in report["lessons"]}
    assert reasons["weather"] == "not_pregame_feature"
    assert reasons["miss"] == "more_misses_than_hits"
    assert promote_eligible(doc) == []


def test_sunday_recalls_before_it_speaks_and_does_not_invent_coverage():
    doc = empty_ledger()
    doc["lessons"].append(_lesson(status="active", holdout_improved=True, lesson_id="live", evidence_hash="live"))
    cards = {
        "CLE": {"team": "CLE", "games": 12, "strengths": [{
            "signal_id": "inside_runner_strength_persists",
            "yards_per_game": 3.5,
            "league_yards_per_game": 7.5,
        }], "weaknesses": []},
    }
    packet = breakdown_sunday(doc, cards)
    assert packet["projection_ready"] is False
    assert packet["sources"]["coverage_matchup"]["state"] == "still_to_learn"
    assert packet["sources"]["defensive_coverage"]["state"] == "still_to_learn"
    assert "Not invented" in packet["sources"]["coverage_matchup"]["note"]
    game = next(row for row in packet["games"] if row["home"] == "CLE" or row["away"] == "CLE")
    side = game["sides"]["CLE"]
    assert side["silent_bypass"] is False
    assert side["recall_id"]
    assert side["applied"][0]["signal_id"] == "inside_runner_strength_persists"
    assert side["memory_shift"] > 0
    assert game["coverage_invented"] is False
    assert load_prompt()["sha256"]
    assert set(source_checklist()) >= set(packet["required_sources"])


def test_prepare_force_feeds_then_the_breakdown_uses_the_new_row():
    doc = empty_ledger()
    doc["lessons"].append(_lesson())
    cards = {"CLE": {"team": "CLE", "games": 12, "strengths": [{
        "signal_id": "inside_runner_strength_persists",
        "yards_per_game": 3.5,
        "league_yards_per_game": 7.5,
    }], "weaknesses": []}}
    packet = prepare(doc, cards, FORECAST_AT)
    assert packet["quarantine"]["in_domain"] == 1
    assert packet["quarantine"]["transfer_ready"] == 0
    ne = next(row["sides"]["CLE"] for row in packet["games"] if "CLE" in (row["away"], row["home"]))
    assert ne["applied"]


def test_prompt_file_is_the_doc_the_cycle_loads():
    path = Path("workflows/prompts/sunday_correlation_lesson/PROMPT.md")
    text = path.read_text()
    assert "January 2027" in text
    assert "play-by-play" in text
    loaded = load_prompt()
    assert loaded["sha256"] == __import__("hashlib").sha256(text.encode()).hexdigest()


def test_gate_uses_the_brier_domain_not_the_flat_gradient(monkeypatch):
    from engines import gamebook_intelligence as gamebook

    def flat(*_args, **_kwargs):
        return {"updated": False, "reason": "flat", "weight": 0.0}

    monkeypatch.setattr(gamebook, "fit", flat)
    rows = []
    for week in (1, 1, 1, 2, 2, 2, 3, 3, 3):
        rows.append({
            "week": week, "split": "train", "game_id": f"t{week}-{len(rows)}", "applicable": True,
            "y": 1, "shift": 0.02, "kickoff": f"2026-10-{week:02d}T17:00:00Z",
            "brier_baseline": 0.25, "brier_candidate": 0.20,
            "features": {"prior_n": 8, "prior_rate": 0.4, "league_rate": 0.1},
        })
    for _ in range(4):
        rows.append({
            "week": 10, "split": "holdout", "game_id": f"h{len(rows)}", "applicable": True,
            "y": 1, "shift": 0.02, "kickoff": "2026-11-20T17:00:00Z",
            "brier_baseline": 0.25, "brier_candidate": 0.20,
            "features": {"prior_n": 8, "prior_rate": 0.4, "league_rate": 0.1},
        })
    lesson = gamebook.gate_signal(rows, "named_tackler_on_pass_20_40", "abc")
    assert lesson["status"] == "active"
    assert lesson["gradient_reason"] == "flat"
    assert lesson["projection_ready"] is False
