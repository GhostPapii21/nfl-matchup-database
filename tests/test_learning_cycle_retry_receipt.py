import json

from engines.learning_memory import empty_ledger, file_sha256, save
from tools import run_learning_cycle as cycle


def test_restarted_cycle_reuses_completed_receipt_without_mutating_ledger(tmp_path, monkeypatch):
    source = tmp_path / "source.csv"
    source.write_text("pinned replay bytes")
    state = tmp_path / "ledger.json"
    doc = empty_ledger()
    fingerprint = file_sha256(source)
    doc["source_sha256"] = fingerprint
    doc["completed_cycle_receipt"] = dict(
        status="RESEARCH_ONLY", executor="render", source_sha256=fingerprint,
        ran_at="2026-12-11T15:00:00Z", projection_ready=False, ledger_hash=cycle._ledger_identity(doc),
    )
    save(state, doc)
    original = state.read_bytes()

    def unexpected(_):
        raise AssertionError("the successful cycle should not be ingested again")

    monkeypatch.setattr(cycle, "load_public_qb_rows", unexpected)
    receipt_path = tmp_path / "evidence" / "receipt.json"
    assert cycle.main(["--ledger", str(state), "--stats", str(source), "--receipt", str(receipt_path)]) == 0
    receipt = json.loads(receipt_path.read_text())
    assert receipt["status"] == "RESEARCH_ONLY_ALREADY_PERSISTED"
    assert receipt["original_executor"] == "render"
    assert receipt["new_grades"] == 0
    assert state.read_bytes() == original

    source.write_text("new source")
    assert cycle.run(state, source)["status"] == "SOURCE_DRIFT_NO_PROMOTION"
    assert state.read_bytes() == original
