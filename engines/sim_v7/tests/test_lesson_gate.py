"""The sim entry refuses to run a pregame forecast without a real recall."""
from datetime import datetime, timedelta, timezone

import pytest

from engines.learning_memory import empty_ledger
from engines.sim_v7.cli import simulate_game
from engines.sim_v7.lesson_gate import (
    bound_recall,
    kickoff_of,
    receipt_for_board,
    validate_operational_board,
)


def test_sim_refuses_a_pregame_run_with_no_recall():
    with pytest.raises(ValueError, match="mandatory pregame lesson recall missing"):
        simulate_game("2026_14_MIN_NE", n=10, require_lesson_recall=True, log=lambda *_: None)


def test_receipt_is_bound_before_kickoff_and_rejected_after(tmp_path):
    ledger = tmp_path / "ledger.json"
    ledger.write_text('{"schema":"learning-memory/1","projection_ready":false,"lessons":[],"grades":[],"diagnoses":[],"recalls":[]}\n')
    kickoff = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
    board = {"weather": {"kickoff_utc": kickoff.isoformat()}}
    forecast_at = (kickoff - timedelta(hours=6)).isoformat()
    receipt, when, kick = receipt_for_board("2026_14_MIN_NE", board, forecast_at, ledger_path=str(ledger))
    bound = bound_recall(receipt, when, kick)
    assert bound["recall_id"]
    assert bound["silent_bypass"] is False
    assert bound["projection_ready"] is False
    late = (kickoff + timedelta(minutes=1)).isoformat()
    with pytest.raises(ValueError, match="late forecast"):
        receipt_for_board("2026_14_MIN_NE", board, late, ledger_path=str(ledger))
    assert empty_ledger()["projection_ready"] is False


def test_indoor_operational_board_uses_cutoff_valid_official_schedule(tmp_path, monkeypatch):
    import sunday.kickoff

    forecast_at = "2026-12-11T15:51:00+00:00"
    official_kickoff = datetime(2026, 12, 13, 18, tzinfo=timezone.utc)
    monkeypatch.setattr(sunday.kickoff, "nfl_official_kickoff", lambda *_: {
        "status": "OK",
        "pregame_capture": True,
        "kickoff_utc": official_kickoff,
        "as_of": "2026-12-11T11:48:00+00:00",
        "retrieved_utc": "2026-12-11T11:48:00+00:00",
    })
    ledger = tmp_path / "ledger.json"
    ledger.write_text('{"schema":"learning-memory/1","projection_ready":false,"lessons":[],"grades":[],"diagnoses":[],"recalls":[]}\n')
    board = {
        "game": {"game_id": "2026_14_TEN_DET"},
        "result": None,
        "weather": {"status": "INDOOR", "roof": "dome"},
        "generated_utc": "2026-12-11T11:48:00+00:00",
        "board_built_utc": "2026-12-11T11:52:00+00:00",
    }

    assert kickoff_of(board, repo=tmp_path, game_id="2026_14_TEN_DET",
                      forecast_at=forecast_at) == official_kickoff.isoformat()
    receipt, when, kick = receipt_for_board(
        "2026_14_TEN_DET", board, forecast_at, ledger_path=str(ledger), repo=tmp_path)
    assert receipt["empty"] is True
    assert receipt["silent_bypass"] is False
    validate_operational_board(board, repo=tmp_path, game_id="2026_14_TEN_DET",
                               forecast_at=when, kickoff=kick, require_official=True)


def test_operational_kickoff_refuses_unavailable_future_or_conflicting_schedule(tmp_path, monkeypatch):
    import sunday.kickoff

    forecast_at = "2026-12-11T15:51:00+00:00"
    official_kickoff = datetime(2026, 12, 13, 18, tzinfo=timezone.utc)
    base = {
        "status": "OK",
        "pregame_capture": True,
        "kickoff_utc": official_kickoff,
        "as_of": "2026-12-11T11:48:00+00:00",
        "retrieved_utc": "2026-12-11T11:48:00+00:00",
    }
    monkeypatch.setattr(sunday.kickoff, "nfl_official_kickoff", lambda *_: base)
    board = {"weather": {"status": "INDOOR"}}
    assert kickoff_of(board, repo=tmp_path, game_id="2026_14_TEN_DET",
                      forecast_at=forecast_at) == official_kickoff.isoformat()

    monkeypatch.setattr(sunday.kickoff, "nfl_official_kickoff", lambda *_: {"status": "UNAVAILABLE"})
    with pytest.raises(ValueError, match="authoritative NFL kickoff unavailable"):
        kickoff_of(board, repo=tmp_path, game_id="2026_14_TEN_DET",
                   forecast_at=forecast_at)

    future_source = dict(base, retrieved_utc="2026-12-11T16:00:00+00:00")
    monkeypatch.setattr(sunday.kickoff, "nfl_official_kickoff", lambda *_: future_source)
    with pytest.raises(ValueError, match="later than the forecast cutoff"):
        kickoff_of(board, repo=tmp_path, game_id="2026_14_TEN_DET",
                   forecast_at=forecast_at)

    monkeypatch.setattr(sunday.kickoff, "nfl_official_kickoff", lambda *_: base)
    board["weather"]["kickoff_utc"] = "2026-12-13T19:00:00+00:00"
    with pytest.raises(ValueError, match="conflicts with the authoritative NFL schedule"):
        kickoff_of(board, repo=tmp_path, game_id="2026_14_TEN_DET",
                   forecast_at=forecast_at)


def test_real_week14_capture_resolves_indoor_board_without_weather():
    from pathlib import Path
    import json

    repo = Path(__file__).resolve().parents[3]
    game = "2026_14_TEN_DET"
    # Pinned copy of the 06:03Z packet refresh (board generated 05:57:15Z). The live
    # dashboard board is rebuilt by every pregame run, so reading it made this test
    # fail whenever a refresh landed after the 06:05Z forecast used below.
    fixture = Path(__file__).resolve().parent / "fixtures" / f"{game}_board_20261213T0557Z.json"
    board = json.loads(fixture.read_text())
    board["weather"] = {"status": "INDOOR"}
    # Use the captured board after its build timestamp but still before kickoff.
    receipt, when, kick = receipt_for_board(game, board, "2026-12-13T06:05:00Z", repo=repo)
    assert kick == "2026-12-13T18:00:00+00:00"
    assert receipt["subject_id"] == game
    validate_operational_board(board, repo=repo, game_id=game, forecast_at=when,
                               kickoff=kick, require_official=True)
    board["game"]["kickoff_utc"] = "2026-12-13T19:00:00Z"
    with pytest.raises(ValueError, match="conflicts"):
        kickoff_of(board, repo=repo, game_id=game, forecast_at=when)
