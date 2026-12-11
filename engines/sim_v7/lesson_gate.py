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


def kickoff_of(board: dict, *, repo=None, game_id: str | None = None,
               forecast_at: str | None = None) -> str:
    """Resolve the kickoff from the authoritative NFL schedule when operational.

    Weather captures are not schedule records: indoor boards commonly omit a
    weather timestamp. Research/test callers that do not provide a repository
    and game id retain the legacy packet-only behavior. Operational callers
    must prove a cutoff-valid NFL schedule capture and reject packet conflicts.
    """
    packet_kick = (board.get("weather") or {}).get("kickoff_utc")
    if repo is None or not game_id:
        if not isinstance(packet_kick, str) or not packet_kick.strip():
            raise ValueError("kickoff timestamp missing from board")
        return packet_kick

    from sunday.kickoff import nfl_official_kickoff, packet_kickoff, parse_utc

    resolved = nfl_official_kickoff(Path(repo), str(game_id))
    if resolved.get("status") != "OK" or resolved.get("pregame_capture") is not True:
        reason = resolved.get("reason") or "schedule is not a verified pregame capture"
        raise ValueError(f"authoritative NFL kickoff unavailable: {reason}")
    official_dt = parse_utc(resolved.get("kickoff_utc"))
    if official_dt is None:
        raise ValueError("authoritative NFL kickoff is malformed")
    if not forecast_at:
        raise ValueError("forecast timestamp required to validate NFL schedule cutoff")
    cutoff = stamp(forecast_at)
    evidence_times = {}
    for key in ("as_of", "retrieved_utc"):
        evidence_time = resolved.get(key)
        if not isinstance(evidence_time, str) or parse_utc(evidence_time) is None:
            raise ValueError(f"NFL schedule {key} is missing or malformed")
        evidence_times[key] = stamp(evidence_time)
        if evidence_times[key] > cutoff:
            raise ValueError(f"NFL schedule {key} is later than the forecast cutoff")
    if evidence_times["as_of"] > evidence_times["retrieved_utc"] or evidence_times["retrieved_utc"] >= official_dt:
        raise ValueError("NFL schedule evidence has invalid pregame chronology")
    game = board.get("game") or {}
    wall_clock = packet_kickoff({"game": {"date": game.get("date"), "kickoff_et": game.get("kickoff_et")}})
    for clock in (packet_kick, game.get("kickoff_utc"), wall_clock):
        if clock is not None and parse_utc(clock) != official_dt:
            raise ValueError("board kickoff conflicts with the authoritative NFL schedule")
    if game.get("kickoff_et") is not None and wall_clock is None:
        raise ValueError("board local kickoff is malformed")
    return official_dt.isoformat()


def validate_operational_board(board, *, repo, game_id, forecast_at, kickoff, require_official=False):
    """Bind the actual loaded board and dated source evidence before modeling."""
    forecast = stamp(forecast_at)
    if (board["game"].get("game_id") != game_id or board.get("result")
            or board["game"].get("result")):
        raise ValueError("operational board must be the requested pregame game")
    if require_official or not (board.get("weather") or {}).get("kickoff_utc"):
        actual = stamp(kickoff_of(board, repo=repo, game_id=game_id, forecast_at=forecast_at))
    else:
        actual = stamp(kickoff_of(board))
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
    if require_official:
        return
    from sunday.kickoff import nfl_official_kickoff
    nfl = nfl_official_kickoff(Path(repo), game_id)
    if (nfl["status"] == "OK" and nfl.get("pregame_capture")
            and stamp(nfl["as_of"]) <= forecast and stamp(nfl["retrieved_utc"]) <= forecast
            and nfl["kickoff_utc"] != actual):
        raise ValueError("board kickoff disagrees with the available official NFL capture")


def recall_for_game(game_id: str, forecast_at: str, kickoff: str, ledger_path: str | None = None):
    path = ledger_path or LEDGER
    if not os.path.isfile(path):
        raise ValueError("authoritative lesson ledger is missing")
    doc = load(path)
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


def receipt_for_board(game_id: str, board: dict, forecast_at: str | None,
                      ledger_path: str | None = None, *, repo=None):
    when = forecast_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    kickoff = kickoff_of(board, repo=repo, game_id=game_id, forecast_at=when)
    receipt = recall_for_game(game_id, when, kickoff, ledger_path)
    bound_recall(receipt, when, kickoff)
    return receipt, when, kickoff
