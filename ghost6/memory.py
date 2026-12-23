"""Durable Ghost6 memory: journal (source of truth) + SQLite index (derived, rebuildable).

Guarantees, each with a test in ghost6/tests/test_memory.py:

* append-only: the index has triggers that abort any UPDATE or DELETE; the journal is only
  ever appended to; a changed fact is a new version, never an edit.
* deduplication and replay safety: identical facts share one ``rid``; re-ingesting the same
  source any number of times writes nothing new.
* transactional writes: a batch is appended to the journal as one write and indexed in one
  SQLite transaction (BEGIN IMMEDIATE).
* concurrent writers: journal appends hold an exclusive flock; index inserts are
  INSERT OR IGNORE on the primary key.
* crash recovery: torn journal tails are moved aside, the index can always be rebuilt.
* point-in-time: every record has ``available_at``; ``as_of`` queries return only records
  with available_at strictly before the cutoff (the same strict rule as analytics/pit_data).
* integrity: every journal line is re-hashed; the index is compared to the journal.
* backup / restore: a tarball with a sha256 manifest; restore verifies before it merges.
* schema migrations: ``schema_migrations`` table with ordered, idempotent steps.
"""
from __future__ import annotations

import io
import json
import sqlite3
import tarfile
from pathlib import Path

from ghost6 import SCHEMA_VERSION
from ghost6.core import STATE_DIR, Ghost6Error, content_hash, file_sha256, iso, parse_ts, utcnow
from ghost6.journal import Journal, iter_records, journal_files, make_record

MIGRATIONS = [
    ("0001_records", """
        CREATE TABLE IF NOT EXISTS records (
            rid TEXT PRIMARY KEY, kind TEXT NOT NULL, key TEXT NOT NULL,
            available_at TEXT NOT NULL, recorded_at TEXT NOT NULL, writer TEXT NOT NULL,
            body TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS records_kind_key ON records(kind, key, available_at);
        CREATE TRIGGER IF NOT EXISTS records_no_update BEFORE UPDATE ON records
            BEGIN SELECT RAISE(ABORT, 'append-only: records cannot be updated'); END;
        CREATE TRIGGER IF NOT EXISTS records_no_delete BEFORE DELETE ON records
            BEGIN SELECT RAISE(ABORT, 'append-only: records cannot be deleted'); END;
    """),
    ("0002_meta", """
        CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL);
    """),
]


class MemoryStore:
    def __init__(self, root: Path | str | None = None, writer: str | None = None):
        self.root = Path(root or STATE_DIR)
        self.root.mkdir(parents=True, exist_ok=True)
        self.journal = Journal(self.root, writer)
        self.index_path = self.root / "index.sqlite"
        # One process at a time creates the index. SQLite does not wait on a switch to WAL mode, and two first-time
        # openers both tried to record the same migration, so recall refused a game for no football reason.
        with self.journal._locked():
            self.conn = sqlite3.connect(self.index_path, timeout=30, isolation_level=None)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA busy_timeout=30000")
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.migrate()
        self.sync()

    # -- schema -----------------------------------------------------------------
    def migrate(self) -> list[str]:
        self.conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
        done = {r[0] for r in self.conn.execute("SELECT id FROM schema_migrations")}
        applied = []
        for mid, sql in MIGRATIONS:
            if mid in done:
                continue
            stamp = iso(utcnow())
            try:  # one script = one transaction; a failed step rolls the whole migration back
                self.conn.executescript(f"BEGIN IMMEDIATE;\n{sql}\nINSERT INTO schema_migrations VALUES ('{mid}', '{stamp}');\nCOMMIT;")
            except Exception:
                if self.conn.in_transaction:
                    self.conn.execute("ROLLBACK")
                raise
            applied.append(mid)
        return applied

    def close(self):
        self.conn.close()

    # -- index ------------------------------------------------------------------
    def sync(self) -> int:
        """Index every journal record not yet indexed (all writers, e.g. after a git pull)."""
        rows = list(iter_records(self.root))
        return self._index(rows)

    def _index(self, rows) -> int:
        if not rows:
            return 0
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            before = self.conn.total_changes
            self.conn.executemany(
                "INSERT OR IGNORE INTO records (rid, kind, key, available_at, recorded_at, writer, body) VALUES (?,?,?,?,?,?,?)",
                [(r["rid"], r["kind"], r["key"], r["available_at"], r["recorded_at"], r["writer"],
                  json.dumps(r["body"], sort_keys=True)) for r in rows])
            self.conn.execute("COMMIT")
            return self.conn.total_changes - before
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def rebuild_index(self):
        self.conn.close()
        for suffix in ("", "-wal", "-shm"):
            Path(str(self.index_path) + suffix).unlink(missing_ok=True)
        self.__init__(self.root, self.journal.writer)

    # -- writes -----------------------------------------------------------------
    def put(self, kind: str, key: str, body: dict, *, available_at, recorded_at=None) -> dict:
        return self.put_many([(kind, key, body, available_at)], recorded_at=recorded_at)[0]

    def put_many(self, items, *, recorded_at=None) -> list[dict]:
        """Write a batch. Returns each record with ``created`` True/False (False = already known)."""
        recs = [make_record(k, key, body, available_at=avail, recorded_at=recorded_at) for k, key, body, avail in items]
        known = {r[0] for r in self.conn.execute(
            f"SELECT rid FROM records WHERE rid IN ({','.join('?' * len(recs))})", [r["rid"] for r in recs])} if recs else set()
        fresh = self.journal.append([r for r in recs if r["rid"] not in known], known_rids=known)
        self._index(fresh)
        fresh_ids = {r["rid"] for r in fresh}
        return [{**r, "created": r["rid"] in fresh_ids} for r in recs]

    # -- reads ------------------------------------------------------------------
    @staticmethod
    def _row(r) -> dict:
        return {"rid": r["rid"], "kind": r["kind"], "key": r["key"], "available_at": r["available_at"],
                "recorded_at": r["recorded_at"], "writer": r["writer"], "body": json.loads(r["body"])}

    def query(self, kind: str, *, key: str | None = None, as_of=None, known_by=None, limit=None, after_rid=None):
        """Records of one kind. ``as_of``: available strictly before. ``known_by``: also recorded before
        (what Ghost6 actually had in hand at that time, for audits of past runs)."""
        sql, args = "SELECT * FROM records WHERE kind = ?", [kind]
        if key is not None:
            sql += " AND key = ?"
            args.append(key)
        if as_of is not None:
            sql += " AND available_at < ?"
            args.append(iso(as_of))
        if known_by is not None:
            sql += " AND recorded_at < ?"
            args.append(iso(known_by))
        if after_rid is not None:
            sql += " AND rid > ?"
            args.append(after_rid)
        sql += " ORDER BY available_at, rid"
        if limit:
            sql += f" LIMIT {int(limit)}"
        rows = [self._row(r) for r in self.conn.execute(sql, args)]
        if as_of is not None:
            cut = parse_ts(as_of)
            for r in rows:  # defence in depth: the SQL string compare must agree with real time compare
                if parse_ts(r["available_at"]) >= cut:
                    raise Ghost6Error("point-in-time filter disagreement", code="POINT_IN_TIME_LEAKAGE")
        return rows

    def latest(self, kind: str, key: str, *, as_of=None):
        rows = self.query(kind, key=key, as_of=as_of)
        return rows[-1] if rows else None

    def versions(self, kind: str, key: str, as_of=None):
        return self.query(kind, key=key, as_of=as_of)

    def keys(self, kind: str, as_of=None) -> list[str]:
        sql, args = "SELECT DISTINCT key FROM records WHERE kind = ?", [kind]
        if as_of is not None:
            sql += " AND available_at < ?"
            args.append(iso(as_of))
        return [r[0] for r in self.conn.execute(sql + " ORDER BY key", args)]

    def counts(self) -> dict:
        return {r[0]: r[1] for r in self.conn.execute("SELECT kind, COUNT(*) FROM records GROUP BY kind")}

    # -- integrity / backup ------------------------------------------------------
    def verify(self) -> dict:
        problems: list = []
        journal_rids = {r["rid"] for r in iter_records(self.root, problems=problems)}
        index_rids = {r[0] for r in self.conn.execute("SELECT rid FROM records")}
        sqlite_ok = self.conn.execute("PRAGMA integrity_check").fetchone()[0]
        torn_sidecars = [str(p) for p in (self.root / "journal").rglob("*.torn")]
        report = {
            "schema": SCHEMA_VERSION,
            "checked_at": iso(utcnow()),
            "journal_records": len(journal_rids),
            "index_records": len(index_rids),
            "in_journal_not_indexed": len(journal_rids - index_rids),
            "indexed_not_in_journal": len(index_rids - journal_rids),
            "line_problems": problems,
            "torn_sidecars": torn_sidecars,
            "sqlite_integrity": sqlite_ok,
            "journal_digest": content_hash(sorted(journal_rids)),
        }
        report["ok"] = (sqlite_ok == "ok" and not problems and report["indexed_not_in_journal"] == 0)
        return report

    def backup(self, dest: Path | str) -> dict:
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        files = journal_files(self.root)
        manifest = {"schema": SCHEMA_VERSION, "created_at": iso(utcnow()),
                    "files": {str(f.relative_to(self.root)): file_sha256(f) for f in files}}
        with tarfile.open(dest, "w:gz") as tar:
            for f in files:
                tar.add(f, arcname=str(f.relative_to(self.root)))
            data = json.dumps(manifest, indent=1, sort_keys=True).encode()
            info = tarfile.TarInfo("MANIFEST.json")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        return {"path": str(dest), "sha256": file_sha256(dest), "files": len(files)}

    @classmethod
    def restore(cls, archive: Path | str, root: Path | str, writer: str | None = None) -> "MemoryStore":
        """Verify every file against the manifest, then merge (union) records into ``root``.
        Existing records are never overwritten; restore into a non-empty store is a merge."""
        root = Path(root)
        with tarfile.open(archive, "r:gz") as tar:
            manifest = json.loads(tar.extractfile("MANIFEST.json").read())
            payload = {}
            for name, digest in manifest["files"].items():
                if ".." in Path(name).parts or Path(name).is_absolute():
                    raise Ghost6Error(f"unsafe path in backup: {name}", code="BACKUP_INVALID")
                blob = tar.extractfile(name).read()
                import hashlib
                if hashlib.sha256(blob).hexdigest() != digest:
                    raise Ghost6Error(f"backup file {name} fails its checksum", code="BACKUP_INVALID")
                payload[name] = blob
        store = cls(root, writer)
        records = []
        for blob in payload.values():
            for line in blob.decode().splitlines():
                if line.strip():
                    records.append(json.loads(line))
        # re-append under the original writer directories so provenance survives
        by_writer: dict[str, list] = {}
        for r in records:
            by_writer.setdefault(r["writer"], []).append(r)
        for w, rows in by_writer.items():
            Journal(root, w).append(rows)
        store.sync()
        return store
