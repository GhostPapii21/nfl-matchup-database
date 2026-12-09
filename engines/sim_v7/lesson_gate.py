"""Refuse a pregame sim_v7 run that has no lesson recall before kickoff.

An empty ledger still produces a receipt. A missing receipt, a late
forecast, or a silent bypass does not. projection_ready stays false.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from engines.learning_memory import load, recall, require_recall

LEDGER = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "research", "learning_memory", "ledger.json"))


def bound_recall(lesson_recall, forecast_at, kickoff):
    if not lesson_recall or not forecast_at or not kickoff:
        raise ValueError("mandatory pregame lesson recall missing")
    return require_recall({
        "lesson_recall": lesson_recall,
        "forecast_at": forecast_at,
        "kickoff": kickoff,
    })


def kickoff_of(board: dict) -> str:
    kick = (board.get("weather") or {}).get("kickoff_utc")
    if not isinstance(kick, str) or not kick.strip():
        raise ValueError("mandatory pregame lesson recall missing")
    return kick


def recall_for_game(game_id: str, forecast_at: str, kickoff: str, ledger_path: str | None = None):
    doc = load(ledger_path or LEDGER)
    return recall(
        doc,
        engine="defense",
        subject_role="defense",
        subject_id=str(game_id),
        situation=None,
        forecast_at=forecast_at,
        kickoff=kickoff,
        features=None,
    )


def receipt_for_board(game_id: str, board: dict, forecast_at: str | None, ledger_path: str | None = None):
    kickoff = kickoff_of(board)
    when = forecast_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    receipt = recall_for_game(game_id, when, kickoff, ledger_path)
    bound_recall(receipt, when, kickoff)
    return receipt, when, kickoff
