from __future__ import annotations

import pytest


def test_native_simulate_game_rejects_missing_recall_before_loading_game_data(tmp_path, monkeypatch):
    from ghost6.core import BlockedError
    from engines.sim_v7.cli import simulate_game

    monkeypatch.setenv("GHOST6_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("GHOST6_RECALL_MODE", "research_only")
    with pytest.raises(BlockedError, match="mandatory recall blocked"):
        simulate_game("unknown-game", n=1, ghost6_recall_mode="research_only")


def test_native_simulate_game_rejects_receipt_for_another_game(tmp_path, monkeypatch):
    from ghost6.core import BlockedError
    from engines.sim_v7.cli import simulate_game

    monkeypatch.setenv("GHOST6_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("GHOST6_RECALL_MODE", "research_only")
    receipt = {"game_id": "2026_15_SEA_CLE", "state": "READY"}
    with pytest.raises(BlockedError, match="game_id does not match"):
        simulate_game("2026_15_SEA_CLE", n=1, ghost6_recall_receipt={**receipt, "game_id": "2026_15_SEA_DEN"},
                      ghost6_recall_mode="research_only")
