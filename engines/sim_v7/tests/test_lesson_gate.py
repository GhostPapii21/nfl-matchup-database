"""The sim entry refuses to run a pregame forecast without a real recall."""
from datetime import datetime, timedelta, timezone

import pytest

from engines.learning_memory import empty_ledger
from engines.sim_v7.cli import simulate_game
from engines.sim_v7.lesson_gate import bound_recall, receipt_for_board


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
