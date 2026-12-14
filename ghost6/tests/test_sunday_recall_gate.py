"""Regression for the Sunday engine's native mandatory-recall boundary."""
import json

import pytest

from ghost6 import recall
from sim.sunday_slate_engine import generate_sunday_breakdown


def test_direct_sunday_breakdown_refuses_blocked_game_before_simulation(tmp_path, monkeypatch):
    # A point-in-time-valid scheduled game is deliberately paired with a later-week
    # positional snapshot. The real recall resolver must block it before Blueprint/simulation.
    positional = tmp_path / "positional.json"
    positional.write_text(json.dumps({"as_of_week": 16, "defenses": {}}))
    out = tmp_path / "out"
    monkeypatch.setattr(recall, "POSITIONAL_MEMORY", positional)
    monkeypatch.setenv("GHOST6_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("GHOST6_RECALL_MODE", "research_only")

    with pytest.raises(ValueError, match="mandatory pregame recall blocked every selected game"):
        generate_sunday_breakdown(
            15,
            "2026-12-20",
            n_sims=1,
            as_of="2026-12-20T12:00:00Z",
            game_ids=["2026_15_NO_TB"],
            out_dir=str(out),
            store=False,
        )

    receipt = json.loads((out / "ghost6_recall" / "2026_15_NO_TB.json").read_text())
    assert receipt["state"] == "BLOCKED"
    assert receipt["game_id"] == "2026_15_NO_TB"
    assert any("positional_memory" in item for item in receipt["blockers"])
    assert not (out / "breakdown_wk15.json").exists()
