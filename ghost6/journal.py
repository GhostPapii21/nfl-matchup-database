"""Append-only, crash-safe, replay-safe evidence journal.

Layout: ``<state>/journal/<writer>/<YYYY-MM>.jsonl``. Each environment (github_actions,
render, local, ...) writes only its own directory, so a git merge of two environments'
state is a plain union of files and can never conflict on the same line.

Record identity (``rid``) is the content hash of (kind, key, body, available_at). It does
not include the writer or the time of writing, so the same fact written by GitHub and by
Render, or written twice by a retried job, is one record.

Crash safety: a record is one line written with a single ``write`` followed by fsync while
holding an exclusive flock. A torn trailing line from a crash mid-write is detected on the
next open, moved to ``<file>.torn`` (never deleted) and the file is truncated back to the
last complete line before anything else is appended.
"""
from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path

from ghost6 import SCHEMA_VERSION
from ghost6.core import Ghost6Error, canonical, content_hash, iso, parse_ts, utcnow, writer_id


class JournalCorruption(Ghost6Error):
    code = "MEMORY_CORRUPTION"


def record_id(kind: str, key: str, body: dict, available_at: str | None) -> str:
    return content_hash({"kind": kind, "key": key, "body": body, "available_at": available_at})


def make_record(kind: str, key: str, body: dict, *, available_at, recorded_at=None, writer=None) -> dict:
    if not kind or not key:
        raise ValueError("record needs kind and key")
    avail = iso(available_at) if available_at else None
    if avail is None:
        raise ValueError(f"{kind}:{key} has no available_at; refusing evidence without an availability time")
    return {
        "schema": SCHEMA_VERSION,
        "rid": record_id(kind, key, body, avail),
        "kind": kind,
        "key": key,
        "available_at": avail,
        "recorded_at": iso(recorded_at) if recorded_at else iso(utcnow()),
        "writer": writer or writer_id(),
        "body": body,
    }


class Journal:
    def __init__(self, root: Path, writer: str | None = None):
        self.root = Path(root)
        self.writer = writer or writer_id()
        self.dir = self.root / "journal" / self.writer
        self.dir.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _locked(self):
        with open(self.root / "journal" / ".lock", "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def _file_for(self, recorded_at: str) -> Path:
        return self.dir / f"{parse_ts(recorded_at).strftime('%Y-%m')}.jsonl"

    @staticmethod
    def repair_torn_tail(path: Path) -> int:
        """Move an incomplete last line aside. Returns bytes moved (0 when the file is clean)."""
        if not path.exists() or path.stat().st_size == 0:
            return 0
        with open(path, "rb+") as fh:
            data = fh.read()
            if data.endswith(b"\n"):
                return 0
            cut = data.rfind(b"\n") + 1
            torn = data[cut:]
            with open(str(path) + ".torn", "ab") as side:
                side.write(torn + b"\n")
                side.flush()
                os.fsync(side.fileno())
            fh.seek(cut)
            fh.truncate()
            fh.flush()
            os.fsync(fh.fileno())
            return len(torn)

    def append(self, records: list[dict], known_rids: set[str] | None = None) -> list[dict]:
        """Append records not already known. All-or-nothing per call: the batch is one write."""
        if not records:
            return []
        with self._locked():
            known = set(known_rids or ())
            known |= {r["rid"] for r in iter_records(self.root, writers=[self.writer])}
            fresh, seen = [], set()
            for rec in records:
                if rec["rid"] != record_id(rec["kind"], rec["key"], rec["body"], rec["available_at"]):
                    raise JournalCorruption(f"record {rec['key']} rid does not match its content")
                if rec["rid"] in known or rec["rid"] in seen:
                    continue
                seen.add(rec["rid"])
                fresh.append(rec)
            if not fresh:
                return []
            by_file: dict[Path, list[dict]] = {}
            for rec in fresh:
                by_file.setdefault(self._file_for(rec["recorded_at"]), []).append(rec)
            for path, rows in by_file.items():
                self.repair_torn_tail(path)
                payload = "".join(canonical(r) + "\n" for r in rows).encode("utf-8")
                fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
                try:
                    os.write(fd, payload)
                    os.fsync(fd)
                finally:
                    os.close(fd)
            return fresh


def journal_files(root: Path, writers=None) -> list[Path]:
    base = Path(root) / "journal"
    if not base.exists():
        return []
    dirs = [base / w for w in writers] if writers else sorted(p for p in base.iterdir() if p.is_dir())
    return sorted(f for d in dirs if d.exists() for f in d.glob("*.jsonl"))


def iter_records(root: Path, writers=None, problems: list | None = None):
    """Yield every complete, self-consistent record. Torn or tampered lines go to ``problems``."""
    for path in journal_files(root, writers):
        with open(path, "rb") as fh:
            data = fh.read()
        lines = data.split(b"\n")
        tail_torn = not data.endswith(b"\n") and data != b""
        for i, raw in enumerate(lines):
            if not raw:
                continue
            if tail_torn and i == len(lines) - 1:
                if problems is not None:
                    problems.append({"file": str(path), "line": i + 1, "problem": "torn_tail"})
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                if problems is not None:
                    problems.append({"file": str(path), "line": i + 1, "problem": "unparseable"})
                continue
            if rec.get("rid") != record_id(rec.get("kind"), rec.get("key"), rec.get("body"), rec.get("available_at")):
                if problems is not None:
                    problems.append({"file": str(path), "line": i + 1, "problem": "hash_mismatch", "rid": rec.get("rid")})
                continue
            yield rec
