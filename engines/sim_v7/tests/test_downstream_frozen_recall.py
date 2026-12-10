import hashlib
import json

import pytest

from engines.learning_memory import empty_ledger
from engines.sim_v7 import data, lesson_gate
from engines.sim_v7.frozen_recall import verify_frozen_recall

GID, WHEN, KICK = "2026_14_MIN_NE", "2026-12-10T21:00:00Z", "2026-12-11T01:15:00Z"


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.json"
    ledger.write_text(json.dumps(empty_ledger()))
    monkeypatch.setattr(lesson_gate, "LEDGER", ledger)
    monkeypatch.setattr(data, "REPO", str(tmp_path))
    board = tmp_path / "dashboard" / "data" / f"{GID}.json"
    board.parent.mkdir(parents=True)
    board.write_text(json.dumps({"game": {"game_id": GID}, "weather": {"kickoff_utc": KICK},
                                 "generated_utc": WHEN}))
    frozen = tmp_path / f"{GID}.sim_v7.json"
    doc = {"meta": {"game": {"game_id": GID, "board_sha256": hashlib.sha256(board.read_bytes()).hexdigest()},
                    "lesson_recall": lesson_gate.recall_for_game(GID, WHEN, KICK)}}
    frozen.write_text(json.dumps(doc))
    return tmp_path, board, frozen, doc


def test_real_verifier_only_accepts_same_board_clock_and_receipt(evidence):
    root, board, frozen, doc = evidence
    got = verify_frozen_recall(GID, frozen, repo=root, forecast_at=WHEN)
    assert got == (doc, hashlib.sha256(frozen.read_bytes()).hexdigest(), doc["meta"]["lesson_recall"])
    with pytest.raises(ValueError, match="downstream clock"):
        verify_frozen_recall(GID, frozen, repo=root, forecast_at="2026-12-10T22:00:00Z")
    with pytest.raises(ValueError, match="model cutoff"):
        verify_frozen_recall(GID, frozen, repo=root, forecast_at=WHEN, source_cutoff="2026-12-11")
    board.write_text(board.read_text() + " ")
    with pytest.raises(ValueError, match="board SHA"):
        verify_frozen_recall(GID, frozen, repo=root, forecast_at=WHEN)


@pytest.mark.parametrize("family", ["spatial", "dooe"])
@pytest.mark.parametrize("bad", ["missing", "wrong_game"])
def test_real_cli_refuses_minted_or_missing_receipt_before_modeling(evidence, monkeypatch, family, bad):
    import importlib

    root, _, frozen, doc = evidence
    cli = importlib.import_module(f"engines.{family}.slate")
    monkeypatch.setattr(cli, "frozen_games", lambda *_: {GID: str(frozen)})
    monkeypatch.setattr(cli, "Context", lambda *_: pytest.fail("model context before validation"))
    monkeypatch.setattr(cli, "run_game", lambda *_: pytest.fail("run invoked before validation"))
    if bad == "missing":
        del doc["meta"]["lesson_recall"]
    else:
        doc["meta"]["lesson_recall"] = lesson_gate.recall_for_game("2026_14_BAL_PIT", WHEN, KICK)
    frozen.write_text(json.dumps(doc))
    with pytest.raises(SystemExit, match="refused downstream frozen evidence"):
        cli.main(["--frozen", str(root), "--out", str(root / "out"), "--games", GID,
                  "--forecast-at", WHEN])
    assert not (root / "out").exists()
