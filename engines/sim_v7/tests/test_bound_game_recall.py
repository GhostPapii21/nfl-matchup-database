import copy
import json

import pytest

from engines.autonomous_learning import digest
from engines.learning_memory import empty_ledger
from engines.sim_v7.lesson_gate import recall_for_game, require_game_recall


def test_bound_game_recall_recomputes_authority(tmp_path):
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps(empty_ledger()))
    game = "2026_14_MIN_NE"
    when = "2026-12-10T21:00:00Z"
    kick = "2026-12-11T01:15:00Z"
    inputs = dict(game_id=game, forecast_at=when, kickoff=kick, ledger_path=ledger)
    receipt = recall_for_game(game, when, kick, ledger)
    assert require_game_recall(receipt, **inputs) == receipt

    with pytest.raises(ValueError, match="requested game"):
        require_game_recall(recall_for_game("2026_14_BAL_PIT", when, kick, ledger), **inputs)
    with pytest.raises(ValueError, match="timestamps"):
        require_game_recall(recall_for_game(game, "2026-12-10T20:00:00Z", kick, ledger), **inputs)
    with pytest.raises(ValueError, match="digest"):
        require_game_recall({**receipt, "empty_reason": "tampered"}, **inputs)

    for mutation in ({"memory_hash": "another"}, {"lessons": [
        {"lesson_id": "same", "disposition": "applied", "evidence_as_of": kick},
        {"lesson_id": "same", "disposition": "applied", "evidence_as_of": kick}]}):
        forged = copy.deepcopy(receipt) | mutation
        forged["recall_id"] = digest({k: v for k, v in forged.items() if k != "recall_id"})
        # A forged matching receipt in the store may never establish authority.
        ledger.write_text(json.dumps(empty_ledger() | {"recalls": [forged]}))
        with pytest.raises(ValueError, match="current"):
            require_game_recall(forged, **inputs)

    ledger.unlink()
    with pytest.raises(ValueError, match="ledger is missing"):
        require_game_recall(receipt, **inputs)


def test_entry_guard_checks_before_inputs_and_pins_sim_asof(tmp_path, monkeypatch):
    from engines.sim_v7 import cli, lesson_gate

    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps(empty_ledger()))
    monkeypatch.setattr(lesson_gate, "LEDGER", ledger)
    game = "2026_14_MIN_NE"
    when, kick = "2026-12-10T21:00:00Z", "2026-12-11T01:15:00Z"
    receipt = recall_for_game(game, when, kick)
    opts = dict(require_lesson_recall=True, forecast_at=when, kickoff=kick)

    calls = []
    def inputs(*args, **kwargs):
        calls.append(kwargs["as_of"])
        raise RuntimeError("reached_inputs")
    monkeypatch.setattr(cli, "game_config", inputs)
    with pytest.raises(ValueError, match="requested game"):
        cli.simulate_game("2026_14_BAL_PIT", lesson_recall=receipt, **opts)
    with pytest.raises(ValueError, match="as-of differs"):
        cli.simulate_game(game, lesson_recall=receipt, as_of="2026-12-10T21:00:01Z", **opts)
    for fake in ({"memory_hash": "bad"}, {"lessons": [
        {"lesson_id": "same", "disposition": "applied", "evidence_as_of": kick},
        {"lesson_id": "same", "disposition": "applied", "evidence_as_of": kick}]}):
        forged = receipt | fake
        forged["recall_id"] = digest({k: v for k, v in forged.items() if k != "recall_id"})
        with pytest.raises(ValueError, match="current"):
            cli.simulate_game(game, lesson_recall=forged, **opts)
    assert not calls
    with pytest.raises(RuntimeError, match="reached_inputs"):
        cli.simulate_game(game, lesson_recall=receipt, **opts)
    assert calls == [when]
