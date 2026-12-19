"""Regression for zero-weight coverage of the completed Week 14 schedule."""
import json
from types import SimpleNamespace

from ghost6 import intake, recall
from ghost6.memory import MemoryStore

PATH = "research/learning_memory/research_intake/week14_verified_game_context_20261216.json"

def test_all_15_notes_only_enter_later_recall_and_never_adjust(tmp_path, monkeypatch):
    monkeypatch.setattr(intake, "RECONCILED_INTAKES", [PATH])
    # Stable synthetic commit clock for the tests; real ingestion reads git provenance.
    monkeypatch.setattr(intake, "git_last_commit_time", lambda _: "2026-12-16T11:05:00Z")
    doc = json.loads((intake.ROOT / PATH).read_text())
    assert len({n["evidence"]["game_id"] for n in doc["notes"]}) == 15
    store = MemoryStore(tmp_path)
    assert intake.ingest_reconciled_intakes(store)["records_created"] == 15
    assert intake.ingest_reconciled_intakes(store)["records_created"] == 0
    store.close()
    store = MemoryStore(tmp_path)
    try:
        assert store.verify()["ok"]
        assert not store.query("external_lesson", as_of="2026-12-15T23:59:59Z")
        for note in doc["notes"]:
            game = SimpleNamespace(teams=tuple(note["teams"]))
            candidates = recall._external(store, game, "2099-01-01T00:00:00Z")
            found, = [x for x in candidates if x["intake_id"] == note["id"]]
            assert found["numeric_weight"] == 0
            assert found["activation_status"] == "quarantined"
    finally:
        store.close()
