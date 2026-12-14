"""Small shared helpers: canonical hashing, UTC timestamps, repo paths, provenance."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = Path(os.environ.get("GHOST6_STATE_DIR", ROOT / "research" / "ghost6_state"))


class Ghost6Error(Exception):
    """Base error. ``code`` is surfaced as GraphQL ``extensions.code``."""

    code = "GHOST6_ERROR"

    def __init__(self, message, *, code=None, details=None):
        super().__init__(message)
        if code:
            self.code = code
        self.details = details or {}


class LeakageError(Ghost6Error):
    code = "POINT_IN_TIME_LEAKAGE"


class BlockedError(Ghost6Error):
    code = "BLOCKED"


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False, default=str)


def content_hash(obj) -> str:
    return hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()


def file_sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def parse_ts(value) -> datetime | None:
    """Parse an ISO timestamp. Naive values are refused: a time without a zone is ambiguous."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip().replace("Z", "+00:00")
        if len(text) == 10:  # a bare date is the start of that UTC day
            text += "T00:00:00+00:00"
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {value!r}")
    return dt.astimezone(timezone.utc)


def iso(dt) -> str | None:
    if dt is None:
        return None
    dt = parse_ts(dt) if not isinstance(dt, datetime) else dt.astimezone(timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def later(*values):
    stamps = [parse_ts(v) for v in values if v]
    return max(stamps) if stamps else None


def execution_target() -> str:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return "github_actions"
    if os.environ.get("RENDER_SERVICE_ID") or os.environ.get("RENDER") == "true":
        return "render"
    return os.environ.get("GHOST6_EXECUTION_TARGET", "local")


def writer_id() -> str:
    """Stable per-environment writer name; journals are split by writer so git merges never conflict."""
    explicit = os.environ.get("GHOST6_WRITER_ID")
    if explicit:
        return "".join(c for c in explicit if c.isalnum() or c in "-_")[:40]
    return execution_target()


@lru_cache(maxsize=4096)
def git_first_commit_time(relpath: str) -> str | None:
    """When a committed file first entered the repo: an upper bound on when its content was knowable.

    Returns None outside a git checkout or for uncommitted files (callers then fall back to the
    evidence's own timestamps and say so in provenance).
    """
    try:
        out = subprocess.run(
            ["git", "log", "--diff-filter=A", "--follow", "--format=%cI", "--", relpath],
            cwd=ROOT, capture_output=True, text=True, timeout=20, check=False,
        ).stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        return None
    return iso(out[-1]) if out else None


@lru_cache(maxsize=4096)
def git_last_commit_time(relpath: str) -> str | None:
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cI", "--", relpath], cwd=ROOT,
                             capture_output=True, text=True, timeout=20, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return iso(out) if out else None


def git_head() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=10, check=False).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def provenance(path, *, source_ref=None, available_at=None, note=None) -> dict:
    """Provenance block for a repo artifact: path, sha256, commit times and an availability claim."""
    p = Path(path)
    rel = str(p.resolve().relative_to(ROOT)) if p.resolve().is_relative_to(ROOT) else str(p)
    return {
        "path": rel,
        "sha256": file_sha256(p) if p.exists() else None,
        "first_committed_at": git_first_commit_time(rel),
        "last_committed_at": git_last_commit_time(rel),
        "source_ref": source_ref,
        "available_at": iso(available_at) if available_at else None,
        "note": note,
    }


def backoff_seconds(attempt: int, *, base: float = 30.0, cap: float = 3600.0, jitter: float = 0.0) -> float:
    """Exponential backoff: base * 2^(attempt-1), capped. ``jitter`` in [0,1) is supplied by the caller
    (deterministic in tests, random in production)."""
    delay = min(cap, base * (2 ** max(0, attempt - 1)))
    return delay * (1.0 + jitter)


def plus(dt, **kw):
    return parse_ts(dt) + timedelta(**kw)
