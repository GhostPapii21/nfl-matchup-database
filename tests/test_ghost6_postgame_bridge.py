from __future__ import annotations

from ghost6 import memory
from postgame_review import final_watch as FW


def test_final_game_episode_is_persisted_and_read_back_idempotently(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "STATE_DIR", tmp_path / "ghost6-state")
    game = {
        "final_detected_at": "2026-12-14T20:00:00Z",
        "final_source": "espn_scoreboard",
    }
    receipt = {
        "game_id": "2026_14_NO_CAR",
        "written_at": "2026-12-14T21:00:00Z",
        "learning_status": "STATS_COMPLETE_FILM_PENDING",
        "official_final_verified": True,
        "play_by_play_ingested": True,
        "gamebook_ingested": False,
        "projections_graded": True,
        "breakdown_written": True,
        "film_status": "PENDING_NO_CREDENTIAL",
        "outstanding_evidence_gaps": ["gamebook_ingested", "film_comprehension_verified"],
    }

    first = FW._persist_ghost6_experience(receipt["game_id"], game, receipt)
    second = FW._persist_ghost6_experience(receipt["game_id"], game, receipt)

    assert first["status"] == second["status"] == "PERSISTED_AND_READ_BACK"
    assert first["record_ids"] == second["record_ids"]
    assert first["numerical_weight"] == second["numerical_weight"] == 0
    store = memory.MemoryStore(tmp_path / "ghost6-state")
    try:
        for team in ("NO", "CAR"):
            rows = store.query("postgame_experience", key=team)
            assert len(rows) == 1
            assert rows[0]["body"]["game_id"] == "2026_14_NO_CAR"
            assert rows[0]["body"]["activation_status"] == "episodic_recall_only"
            assert rows[0]["body"]["evidence_hash"]
            assert rows[0]["available_at"] == "2026-12-14T20:00:00Z"
        assert store.verify()["ok"]
    finally:
        store.close()
