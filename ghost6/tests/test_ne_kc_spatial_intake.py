from ghost6 import intake
from ghost6.memory import MemoryStore


PATH = "research/learning_memory/research_intake/ne_kc_spatial_reconciliation_20261221.json"


def test_ne_kc_spatial_intake_is_point_in_time_zero_weight(tmp_path, monkeypatch):
    assert PATH in intake.RECONCILED_INTAKES
    monkeypatch.setattr(intake, "RECONCILED_INTAKES", [PATH])
    monkeypatch.setattr(intake, "git_last_commit_time", lambda _path: "2026-12-21T20:20:00Z")
    store = MemoryStore(tmp_path)
    try:
        assert intake.ingest_reconciled_intakes(store)["records_created"] == 3
        assert intake.ingest_reconciled_intakes(store)["records_known"] == 3
    finally:
        store.close()
    reopened = MemoryStore(tmp_path)
    try:
        assert not intake.external_lessons_for(reopened, ("KC", "NE"), "2026-12-21T15:08:30Z")
        assert not intake.external_lessons_for(reopened, ("BAL", "PIT"), "2099-01-01T00:00:00Z")
        records = intake.external_lessons_for(reopened, ("KC", "NE"), "2099-01-01T00:00:00Z")
        assert len(records) == 3
        assert all(row["body"]["numeric_weight"] == 0 and
                   row["body"]["activation_status"] == "quarantined" and
                   not row["body"]["mandatory_recall"] for row in records)
    finally:
        reopened.close()
