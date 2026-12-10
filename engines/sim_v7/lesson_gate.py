"""Refuse a pregame sim_v7 run that has no lesson recall before kickoff.

An empty ledger still produces a receipt. A missing receipt, a late
forecast, or a silent bypass does not. projection_ready stays false.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from engines.autonomous_learning import digest, stamp
from engines.learning_memory import load, memory_hash, recall, require_recall

LEDGER = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "research", "learning_memory", "ledger.json"))


def bound_recall(lesson_recall, forecast_at, kickoff):
    if not lesson_recall or not forecast_at or not kickoff:
        raise ValueError("mandatory pregame lesson recall missing")
    return require_recall({
        "lesson_recall": lesson_recall,
        "forecast_at": forecast_at,
        "kickoff": kickoff,
    })


def require_game_recall(lesson_recall, *, game_id, forecast_at, kickoff, ledger_path=None):
    """Prove the exact game receipt against fresh authoritative lesson memory.

    This is the neutral game receipt (engine=defense, no applicability features).
    Team-specific draw receipts use a separate features-aware contract.
    """
    if not isinstance(lesson_recall, dict):
        raise ValueError("mandatory pregame lesson recall missing")
    got = bound_recall(lesson_recall, forecast_at, kickoff)
    if (got.get("subject_id") != game_id or got.get("engine") != "defense"
            or got.get("subject_role") != "defense" or got.get("situation") is not None):
        raise ValueError("lesson recall is not bound to the requested game")
    if (got.get("forecast_at") != forecast_at or got.get("kickoff") != kickoff
            or got.get("recalled_at") != forecast_at or stamp(forecast_at) >= stamp(kickoff)):
        raise ValueError("lesson recall timestamps do not match the forecast and kickoff")
    if got.get("recall_id") != digest({k: v for k, v in got.items() if k != "recall_id"}):
        raise ValueError("lesson recall digest does not match its contents")
    path = ledger_path or LEDGER
    if not os.path.isfile(path):
        raise ValueError("authoritative lesson ledger is missing")
    doc = load(path)
    if got.get("memory_hash") != memory_hash(doc):
        raise ValueError("lesson recall is not bound to the current lesson memory")
    # Remove persisted receipts before recomputing: a malicious stored row must
    # not be returned as the expected receipt simply because the ID is present.
    expected = recall(dict(doc, recalls=[]), engine="defense", subject_role="defense",
                      subject_id=game_id, situation=None, forecast_at=forecast_at,
                      kickoff=kickoff, features=None)
    if got != expected:
        raise ValueError("lesson recall applications disagree with the current pregame evidence")
    return got


def kickoff_of(board: dict) -> str:
    kick = (board.get("weather") or {}).get("kickoff_utc")
    if not isinstance(kick, str) or not kick.strip():
        raise ValueError("mandatory pregame lesson recall missing")
    return kick


def validate_operational_board(board, *, repo, game_id, forecast_at, kickoff):
    """Bind the actual loaded board and dated source evidence before modeling."""
    forecast = stamp(forecast_at)
    actual = stamp(kickoff_of(board))
    if (board["game"].get("game_id") != game_id or board.get("result")
            or board["game"].get("result")):
        raise ValueError("operational board must be the requested pregame game")
    if actual != stamp(kickoff) or forecast >= actual:
        raise ValueError("lesson recall kickoff disagrees with actual board kickoff")
    generated = board.get("generated_utc")
    if not generated or stamp(generated) > forecast:
        raise ValueError("board generation is missing or later than the forecast")
    built = board.get("board_built_utc")
    if built and stamp(built) > forecast:
        raise ValueError("board build is later than the forecast")
    for source in (board.get("sources") or {}).values():
        retrieved = source.get("retrieved_utc") if isinstance(source, dict) else None
        if retrieved and stamp(retrieved) > forecast:
            raise ValueError("board source is later than the forecast")
    from sunday.kickoff import nfl_official_kickoff
    nfl = nfl_official_kickoff(Path(repo), game_id)
    if (nfl["status"] == "OK" and nfl.get("pregame_capture")
            and stamp(nfl["as_of"]) <= forecast and stamp(nfl["retrieved_utc"]) <= forecast
            and nfl["kickoff_utc"] != actual):
        raise ValueError("board kickoff disagrees with the available official NFL capture")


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
