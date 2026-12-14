"""Acceptance 4-8: ingestion, 10 repeated cycles, concurrent writers, crash recovery, deployment persistence."""
import json
import multiprocessing as mp
import sqlite3
import tarfile

import pytest

from ghost6.core import Ghost6Error
from ghost6.journal import Journal, iter_records
from ghost6.memory import MemoryStore


def test_append_only_index_refuses_update_and_delete(store):
    store.put("evidence", "k1", {"v": 1}, available_at="2026-12-01T00:00:00Z")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        store.conn.execute("UPDATE records SET body = '{}'")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        store.conn.execute("DELETE FROM records")


def test_change_is_a_new_version_never_an_edit(store):
    store.put("lesson_version", "L", {"claim": "a"}, available_at="2026-12-01T00:00:00Z")
    store.put("lesson_version", "L", {"claim": "b"}, available_at="2026-12-08T00:00:00Z")
    assert [v["body"]["claim"] for v in store.versions("lesson_version", "L")] == ["a", "b"]
    assert store.latest("lesson_version", "L", as_of="2026-12-05T00:00:00Z")["body"]["claim"] == "a"


def test_point_in_time_is_strict(store):
    store.put("evidence", "k", {"v": 1}, available_at="2026-12-13T18:00:00Z")
    assert store.query("evidence", as_of="2026-12-13T18:00:00Z") == []
    assert len(store.query("evidence", as_of="2026-12-13T18:00:01Z")) == 1


def test_evidence_without_availability_is_refused(store):
    with pytest.raises(ValueError):
        store.put("evidence", "k", {"v": 1}, available_at=None)


def test_ten_repeated_learning_cycles_write_no_duplicates(store):
    from ghost6.intake import ingest_known_intakes
    from ghost6.lessons import ingest_native_ledger
    first = ingest_native_ledger(store)
    assert first["created"] == first["lessons"] > 0
    ingest_known_intakes(store)
    before = store.counts()
    for _ in range(10):
        r = ingest_native_ledger(store)
        assert r["created"] == 0
        ingest_known_intakes(store)
    assert store.counts() == before
    rids = [r["rid"] for r in iter_records(store.root)]
    assert len(rids) == len(set(rids))
    assert store.verify()["ok"]


def _writer(root, wid, n):
    s = MemoryStore(root, writer=f"w{wid % 2}")
    for i in range(n):
        s.put("evidence", f"shared-{i}", {"i": i}, available_at="2026-12-01T00:00:00Z")  # same facts from all writers
        s.put("evidence", f"own-{wid}-{i}", {"i": i}, available_at="2026-12-01T00:00:00Z")
    s.close()


def test_concurrent_writers_do_not_duplicate(tmp_path):
    root = tmp_path / "state"
    MemoryStore(root, writer="w0").close()
    procs = [mp.get_context("fork").Process(target=_writer, args=(root, w, 25)) for w in range(4)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(60)
        assert p.exitcode == 0
    s = MemoryStore(root, writer="reader")
    keys = [r["key"] for r in s.query("evidence")]
    assert len([k for k in keys if k.startswith("shared-")]) == 25
    assert len([k for k in keys if k.startswith("own-")]) == 100
    v = s.verify()
    assert v["ok"] and v["journal_records"] == v["index_records"] == 125
    # Each writer directory holds the shared facts at most once (cross-writer copies collapse in the index).
    for w in ("w0", "w1"):
        per = [r["key"] for r in iter_records(root, writers=[w]) if r["key"].startswith("shared-")]
        assert len(per) == len(set(per))


def test_crash_mid_write_torn_tail_is_quarantined_and_recovered(tmp_path):
    s = MemoryStore(tmp_path / "state", writer="crashy")
    s.put("evidence", "good", {"v": 1}, available_at="2026-12-01T00:00:00Z")
    f = next((tmp_path / "state" / "journal" / "crashy").glob("*.jsonl"))
    with open(f, "ab") as fh:
        fh.write(b'{"schema":"ghost6-memory/1","rid":"abc","kind":"evidence","key":"half')  # crash mid-line
    s.close()
    s2 = MemoryStore(tmp_path / "state", writer="crashy")  # restart
    v = s2.verify()
    assert any(p["problem"] == "torn_tail" for p in v["line_problems"])
    s2.put("evidence", "after", {"v": 2}, available_at="2026-12-01T00:00:00Z")  # next append repairs first
    v2 = s2.verify()
    assert v2["ok"] and not v2["line_problems"]
    assert v2["torn_sidecars"], "torn bytes are kept aside, never silently deleted"
    assert {r["key"] for r in s2.query("evidence")} == {"good", "after"}


def test_tampered_line_is_detected(store):
    store.put("evidence", "k", {"v": 1}, available_at="2026-12-01T00:00:00Z")
    f = next((store.root / "journal" / "test").glob("*.jsonl"))
    f.write_text(f.read_text().replace('"v":1', '"v":2'))
    v = store.verify()
    assert not v["ok"] and v["line_problems"][0]["problem"] == "hash_mismatch"


def test_index_loss_is_recovered_from_journal(store):
    """Deployment persistence: the index is disposable; a fresh deploy rebuilds it from the journal."""
    store.put_many([("evidence", f"k{i}", {"i": i}, "2026-12-01T00:00:00Z") for i in range(20)])
    digest = store.verify()["journal_digest"]
    store.rebuild_index()
    assert store.verify()["journal_digest"] == digest
    assert len(store.query("evidence")) == 20


def test_backup_restore_round_trip_and_checksum(tmp_path, store):
    store.put_many([("evidence", f"k{i}", {"i": i}, "2026-12-01T00:00:00Z") for i in range(5)])
    b = store.backup(tmp_path / "b.tgz")
    restored = MemoryStore.restore(b["path"], tmp_path / "restored")
    assert restored.verify()["journal_digest"] == store.verify()["journal_digest"]
    # tamper: rewrite the archive with a changed journal file but the old manifest
    bad = tmp_path / "bad.tgz"
    with tarfile.open(b["path"]) as src, tarfile.open(bad, "w:gz") as dst:
        for m in src.getmembers():
            data = src.extractfile(m).read()
            if m.name.endswith(".jsonl"):
                data = data.replace(b'"i":1', b'"i":9')
            m.size = len(data)
            import io
            dst.addfile(m, io.BytesIO(data))
    with pytest.raises(Ghost6Error, match="checksum"):
        MemoryStore.restore(bad, tmp_path / "restored2")


def test_migrations_are_idempotent(store):
    assert store.migrate() == []
    ids = [r[0] for r in store.conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
    assert ids == ["0001_records", "0002_meta"]


def test_git_merge_of_two_environments_is_a_union(tmp_path):
    """GitHub and Render write separate journal directories; copying both into one tree merges cleanly."""
    a = MemoryStore(tmp_path / "a", writer="github_actions")
    b = MemoryStore(tmp_path / "b", writer="render")
    a.put("lesson_version", "L1", {"x": 1}, available_at="2026-12-01T00:00:00Z")
    b.put("lesson_version", "L1", {"x": 1}, available_at="2026-12-01T00:00:00Z")  # same fact
    b.put("lesson_version", "L2", {"x": 2}, available_at="2026-12-02T00:00:00Z")
    import shutil
    shutil.copytree(tmp_path / "b" / "journal" / "render", tmp_path / "a" / "journal" / "render")
    a.sync()
    assert sorted(a.keys("lesson_version")) == ["L1", "L2"]
    assert len(a.query("lesson_version")) == 2


def test_journal_rejects_forged_rid(tmp_path):
    j = Journal(tmp_path, "x")
    with pytest.raises(Ghost6Error):
        j.append([{"rid": "0" * 64, "kind": "evidence", "key": "k", "body": {}, "available_at": "2026-12-01T00:00:00Z",
                   "recorded_at": "2026-12-01T00:00:00Z", "writer": "x"}])


def test_lesson_verification_reports_every_field():
    from ghost6.lessons import REQUIRED_FIELDS, verification_report
    rep = verification_report()
    assert rep["counts"]["lessons"] >= 54
    assert all(set(r["checks"]) == set(REQUIRED_FIELDS) for r in rep["lessons"])
    # Honest finding, pinned so a fix is noticed: no lesson cites play-level evidence yet.
    assert rep["missing_field_counts"].get("source_plays", 0) == rep["counts"]["lessons"]
    assert json.dumps(rep, default=str)
