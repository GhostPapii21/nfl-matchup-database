import json
from pathlib import Path

import pytest

from engines.autonomous_learning import freeze
from engines.learning_memory import (
    ENGINES,
    MAX_SHIFT,
    append_lesson,
    authorized_shift,
    closed_loop,
    empty_ledger,
    execution_target,
    load,
    memory_hash,
    recall,
    research_probability,
    revise,
    save,
)


def _lesson(**overrides):
    body = {
        "lesson_id": "lesson-1",
        "evidence_hash": "evidence-1",
        "engine": "passing_yards",
        "subject_role": "quarterback",
        "subject_id": "LEAGUE",
        "signal_id": "prior_sack_rate_above_league",
        "situation": "prior_sack_rate_above_league",
        "claim": "sack pressure",
        "direction": -1,
        "support_n": 12,
        "oppose_n": 4,
        "week_span": 5,
        "source_game_ids": ["g1"],
        "evidence_as_of": "2026-10-01T21:00:00Z",
        "evidence_available_at": "2026-10-01T21:00:00Z",
        "training_cutoff": "2026-10-02T00:00:00Z",
        "validation_cutoff": "2026-10-03T00:00:00Z",
        "approved_at": "2026-10-04T00:00:00Z",
        "activated_at": "2026-10-05T00:00:00Z",
        "memory_version": "learning-memory/1",
        "evidence_refs": ["g1"],
        "weight": -0.02,
        "shrink_k": 8.0,
        "status": "active",
        "holdout_improved": True,
        "holdout_n": 6,
        "holdout_brier_candidate": 0.2,
        "holdout_brier_baseline": 0.25,
        "supersedes": None,
        "time_basis": "week_index_proxy_not_official_kickoff",
        "projection_ready": False,
        "created_at": "2026-10-01T21:00:00Z",
    }
    body.update(overrides)
    return body


def _features(**overrides):
    body = {
        "signal_id": "prior_sack_rate_above_league",
        "prior_n": 8,
        "prior_rate": 0.12,
        "league_rate": 0.05,
        "observed_at": "2026-10-07T17:00:00Z",
        "source_hash": "abc",
    }
    body.update(overrides)
    return body


def test_empty_recall_is_explicit_for_every_engine():
    doc = empty_ledger()
    for engine in ENGINES:
        role = "quarterback" if engine in ("passing_yards", "touchdowns") else "receiving"
        receipt = recall(
            doc, engine=engine, subject_role=role, subject_id="p",
            situation=None, forecast_at="2026-10-08T15:00:00Z", kickoff="2026-10-08T17:00:00Z",
            features=None,
        )
        assert receipt["empty"] is True
        assert receipt["silent_bypass"] is False
        assert receipt["empty_reason"] == "no_lesson_at_or_before_lock"
        assert receipt["memory_hash"] == memory_hash(doc)


def test_other_tracks_cannot_write_lessons():
    doc = empty_ledger()
    with pytest.raises(PermissionError):
        append_lesson(doc, _lesson(subject_role="rushing", engine="rushing_yards", signal_id="prior_sack_rate_above_league"))
    with pytest.raises(PermissionError):
        append_lesson(doc, _lesson(subject_role="defense", engine="passing_yards"))


def test_shift_requires_recall_and_stays_capped():
    with pytest.raises(ValueError):
        research_probability(0.5, None, _features())
    lesson = _lesson()
    doc = empty_ledger()
    append_lesson(doc, lesson)
    receipt = recall(
        doc, engine="passing_yards", subject_role="quarterback", subject_id="qb",
        situation="prior_sack_rate_above_league", forecast_at="2026-10-08T15:00:00Z",
        kickoff="2026-10-08T17:00:00Z", features=_features(prior_rate=0.9, league_rate=0.0, prior_n=40),
    )
    probability, shift = research_probability(0.5, receipt, _features(prior_rate=0.9, league_rate=0.0, prior_n=40))
    assert shift == pytest.approx(-MAX_SHIFT)
    assert probability == pytest.approx(0.47)
    assert authorized_shift(lesson, _features(prior_rate=0.9, league_rate=0.0, prior_n=40)) == -MAX_SHIFT


def test_future_lesson_is_rejected_not_applied():
    doc = empty_ledger()
    append_lesson(doc, _lesson(evidence_as_of="2026-10-09T21:00:00Z"))
    receipt = recall(
        doc, engine="passing_yards", subject_role="quarterback", subject_id="qb",
        situation="prior_sack_rate_above_league", forecast_at="2026-10-08T15:00:00Z",
        kickoff="2026-10-08T17:00:00Z", features=_features(),
    )
    assert receipt["lessons"][0]["disposition"] == "rejected"
    assert receipt["lessons"][0]["reason"] == "evidence_after_lock"
    probability, shift = research_probability(0.5, receipt, _features())
    assert shift == 0
    assert probability == 0.5


def test_activation_after_forecast_is_rejected():
    doc = empty_ledger()
    append_lesson(doc, _lesson(activated_at="2026-10-09T00:00:00Z"))
    receipt = recall(
        doc, engine="passing_yards", subject_role="quarterback", subject_id="qb",
        situation="prior_sack_rate_above_league", forecast_at="2026-10-08T15:00:00Z",
        kickoff="2026-10-08T17:00:00Z", features=_features(),
    )
    assert receipt["lessons"][0]["disposition"] == "rejected"
    assert receipt["lessons"][0]["reason"] == "lesson_not_active_at_lock"


def test_active_legacy_lesson_without_timeline_is_not_applied():
    doc = empty_ledger()
    legacy = _lesson()
    for key in ("evidence_available_at", "training_cutoff", "validation_cutoff", "approved_at",
                "activated_at", "memory_version", "evidence_refs"):
        legacy.pop(key)
    doc["lessons"].append(legacy)
    receipt = recall(
        doc, engine="passing_yards", subject_role="quarterback", subject_id="qb",
        situation="prior_sack_rate_above_league", forecast_at="2026-10-08T15:00:00Z",
        kickoff="2026-10-08T17:00:00Z", features=_features(),
    )
    assert receipt["lessons"][0]["disposition"] == "rejected"
    assert receipt["lessons"][0]["reason"] == "activation_timeline_unverified"


def test_inverted_activation_chronology_cannot_be_appended():
    with pytest.raises(ValueError, match="chronology"):
        append_lesson(empty_ledger(), _lesson(approved_at="2026-10-04T00:00:00Z",
                                               activated_at="2026-10-03T00:00:00Z"))


def test_duplicate_and_immutable_memory(tmp_path):
    doc = empty_ledger()
    first = append_lesson(doc, _lesson())
    second = append_lesson(doc, _lesson())
    assert first["lesson_id"] == second["lesson_id"]
    assert len(doc["lessons"]) == 1
    path = tmp_path / "ledger.json"
    save(path, doc)
    doc["lessons"][0]["claim"] = "changed"
    with pytest.raises(ValueError, match="immutable"):
        save(path, doc)


def test_append_only_history_rejects_truncation(tmp_path):
    path = tmp_path / "ledger.json"
    doc = empty_ledger()
    append_lesson(doc, _lesson())
    save(path, doc)
    with pytest.raises(ValueError, match="cannot be deleted or truncated"):
        save(path, empty_ledger())


def test_revision_quarantines_without_erasing_history():
    doc = empty_ledger()
    original = append_lesson(doc, _lesson())
    revised = revise(doc, original["lesson_id"], status="quarantined", reason="holdout_reversed", holdout_improved=False)
    assert revised["status"] == "quarantined"
    assert revised["supersedes"] == original["lesson_id"]
    assert doc["lessons"][0]["status"] == "active"
    assert doc["lessons"][0]["claim"] == "sack pressure"


def test_closed_loop_refuses_silent_bypass_and_links_grade():
    doc = empty_ledger()
    append_lesson(doc, _lesson())
    features = _features()
    receipt = recall(
        doc, engine="passing_yards", subject_role="quarterback", subject_id="qb1",
        situation="prior_sack_rate_above_league", forecast_at="2026-10-08T15:00:00Z",
        kickoff="2026-10-08T17:00:00Z", features=features,
    )
    forecast = {
        "game_id": "g", "market_id": "passing_yards|qb1|trailing_mean",
        "kickoff": "2026-10-08T17:00:00Z", "forecast_at": "2026-10-08T15:00:00Z",
        "p": 0.5, "baseline_p": 0.5, "features": [features], "quotes": [],
        "lesson_recall": receipt, "subject_role": "quarterback", "subject_id": "qb1",
        "engine": "passing_yards",
    }
    out = closed_loop(doc, forecast, {"observed_at": "2026-10-08T22:00:00Z", "outcome": 0, "forecast_hash": ""})
    assert out["projection_ready"] is False
    assert out["shift"] < 0
    assert out["grade"]["forecast_hash"] == doc["grades"][0]["forecast_hash"]
    assert doc["diagnoses"][0]["forecast_hash"] == out["grade"]["forecast_hash"]
    again = closed_loop(doc, forecast, {"observed_at": "2026-10-08T22:00:00Z", "outcome": 0, "forecast_hash": ""})
    assert again["grade"]["forecast_hash"] == out["grade"]["forecast_hash"]
    assert len(doc["grades"]) == 1
    missing = dict(forecast)
    missing["lesson_recall"] = None
    with pytest.raises(ValueError, match="mandatory"):
        closed_loop(doc, missing, {"observed_at": "2026-10-08T22:00:00Z", "outcome": 0, "forecast_hash": ""})


def test_freeze_rejects_silent_recall():
    row = dict(
        game_id="g", market_id="m", kickoff="2026-01-01T18:00:00Z",
        forecast_at="2026-01-01T17:00:00Z", p=0.6, baseline_p=0.5,
        features=[dict(observed_at="2026-01-01T16:00:00Z", source_hash="abc")],
        quotes=[dict(market_id="m", observed_at="2026-01-01T16:00:00Z", american=-110)],
        lesson_recall={"silent_bypass": True},
    )
    with pytest.raises(ValueError, match="silent"):
        freeze(row)


def test_execution_target_names_render_and_github(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    assert execution_target() == "local"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert execution_target() == "github_actions"
    monkeypatch.delenv("GITHUB_ACTIONS")
    monkeypatch.setenv("RENDER_SERVICE_ID", "crn-test")
    assert execution_target() == "render"


def test_worker_and_workflow_call_the_same_cycle():
    root = Path(__file__).resolve().parents[1]
    script = (root / "tools/run_autonomous_research.sh").read_text()
    workflow = (root / ".github/workflows/autonomous-learning.yml").read_text()
    assert "python -m tools.run_learning_cycle --ledger research/learning_memory/ledger.json" in script
    assert "python -m tools.run_learning_cycle --ledger research/learning_memory/ledger.json" in workflow


def test_load_refuses_projection_ready(tmp_path):
    path = tmp_path / "bad.json"
    doc = empty_ledger()
    doc["projection_ready"] = True
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        load(path)
