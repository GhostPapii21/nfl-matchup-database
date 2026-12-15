"""Receiver-redistribution lessons (2026-12-15 Evans/Samuel mission): ingested from the committed intake file,
quarantined with weight 0, and recalled as mandatory for SF@LAC on every protected entrypoint."""
import json

from ghost6 import recall
from ghost6.intake import LOCAL_INTAKE_DIR, ingest_known_intakes, ingest_local_intakes

FILE = LOCAL_INTAKE_DIR / "receiver_redistribution_2026-12-15.json"
GAME = "2026_15_SF_LAC"   # kickoff 2026-12-18T01:15Z
BEFORE_KO = "2026-12-17T20:00:00Z"
REQUIRED = ("lesson_id", "version", "category", "mechanism", "evidence_sources", "applicability", "supporting_cases",
            "contradicting_cases", "validation_status", "available_at", "numeric_weight", "activation_status")


def _ours(receipt):
    return [e for e in receipt["external_lessons"] if e["lesson_key"].startswith("intake:RR-2026-12-15-")]


def test_intake_file_is_weight_zero_and_complete():
    doc = json.loads(FILE.read_text())
    assert doc["schema"] == "research_intake_not_native_ledger" and doc["numeric_weight"] == 0
    ids = [les["id"] for les in doc["lessons"]]
    assert len(ids) == len(set(ids)) == 8
    for les in doc["lessons"]:
        for k in ("id", "version", "category", "mechanism", "evidence", "evidence_sources", "applicability",
                  "supporting_cases", "contradicting_cases", "validation_status", "recall"):
            assert k in les, (les["id"], k)


def test_local_ingest_is_idempotent_and_structured(store):
    first = ingest_local_intakes(store)
    again = ingest_local_intakes(store)
    mine = [f for f in first["files"] if f["path"].endswith("receiver_redistribution_2026-12-15.json")]
    assert mine and mine[0]["created"] == 9          # 8 lessons + the file record
    assert again["records_created"] == 0
    rec = store.latest("external_lesson", "intake:RR-2026-12-15-04:v1")
    b = rec["body"]
    for k in REQUIRED:
        assert k in b, k
    assert b["numeric_weight"] == 0 and b["activation_status"] == "quarantined" and b["mandatory_recall"]
    assert set(b["teams"]) == {"SF", "LAC"}


def test_mandatory_recall_on_every_protected_entrypoint(store):
    ingest_known_intakes(store)       # the scheduled `python -m ghost6 ingest` path
    for ep in recall.PROTECTED_ENTRYPOINTS:
        r = recall.mandatory_recall(GAME, BEFORE_KO, entrypoint=ep, store=store, persist=False)
        got = _ours(r)
        assert len(got) == 8, ep
        assert all(e["mandatory"] and e["numeric_weight"] == 0 and e["activation_status"] == "quarantined" for e in got), ep
        assert "BLOCKED" != r["state"] or not any("RR-2026-12-15" in b for b in r["blockers"])


def test_not_visible_before_it_existed(store):
    ingest_local_intakes(store)
    early = recall.mandatory_recall(GAME, "2026-12-15T12:00:00Z", entrypoint="sim_v7.cli.run", store=store, persist=False)
    assert not _ours(early)


def test_not_recalled_for_unrelated_game(store):
    ingest_local_intakes(store)
    r = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint="sim_v7.cli.run", store=store, persist=False)
    assert not _ours(r)


ZONES_FILE = LOCAL_INTAKE_DIR / "receiver_zones_2026-12-15.json"


def test_zone_lessons_weight_zero_and_mandatory_after_available_at(store):
    doc = json.loads(ZONES_FILE.read_text())
    assert doc["numeric_weight"] == 0 and len(doc["lessons"]) == 3
    ingest_local_intakes(store)
    r = recall.mandatory_recall(GAME, BEFORE_KO, entrypoint="sim_v7.cli.run", store=store, persist=False)
    got = [e for e in r["external_lessons"] if e["lesson_key"].startswith("intake:RZ-2026-12-15-")]
    assert len(got) == 3 and all(e["numeric_weight"] == 0 and e["mandatory"] for e in got)
    early = recall.mandatory_recall(GAME, "2026-12-15T20:00:00Z", entrypoint="sim_v7.cli.run", store=store, persist=False)
    assert not [e for e in early["external_lessons"] if e["lesson_key"].startswith("intake:RZ-2026-12-15-")]
