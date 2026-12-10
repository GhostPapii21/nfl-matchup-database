"""Operational downstream evidence gate; direct research kernels remain separate."""
from datetime import date
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from engines.autonomous_learning import stamp
from engines.sim_v7.lesson_gate import require_game_recall, validate_operational_board

MAX_FROZEN_BYTES = 64 * 1024 * 1024


def verify_frozen_recall(gid, path, *, repo, forecast_at, source_cutoff=None):
    with Path(path).open("rb") as fh:
        raw = fh.read(MAX_FROZEN_BYTES + 1)
    if len(raw) > MAX_FROZEN_BYTES:
        raise ValueError("frozen SIM V7 evidence exceeds resource bound")
    doc = json.loads(raw)
    meta = doc.get("meta") or {}
    game = meta.get("game") or {}
    receipt = meta.get("lesson_recall")
    if not isinstance(receipt, dict):
        raise ValueError("frozen SIM V7 mandatory pregame lesson recall missing")
    when, kick = receipt.get("forecast_at"), receipt.get("kickoff")
    if game.get("game_id") != gid or meta.get("projection_ready") is True:
        raise ValueError("frozen SIM V7 game identity or readiness does not match")
    if not when or stamp(when) != stamp(forecast_at):
        raise ValueError("frozen SIM V7 forecast clock does not match the downstream clock")
    if source_cutoff is not None:
        day = stamp(when).astimezone(ZoneInfo("America/New_York")).date()
        if date.fromisoformat(source_cutoff) > day:
            raise ValueError("downstream model cutoff is later than the pregame forecast day")
    require_game_recall(receipt, game_id=gid, forecast_at=when, kickoff=kick)
    board_raw = (Path(repo) / "dashboard" / "data" / f"{gid}.json").read_bytes()
    if game.get("board_sha256") != hashlib.sha256(board_raw).hexdigest():
        raise ValueError("frozen SIM V7 board SHA differs from the native board")
    validate_operational_board(json.loads(board_raw), repo=repo, game_id=gid,
                               forecast_at=when, kickoff=kick)
    return doc, hashlib.sha256(raw).hexdigest(), receipt
