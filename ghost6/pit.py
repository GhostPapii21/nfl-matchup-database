"""Point-in-time reads of mutable repo artifacts through git history.

Boards such as ``dashboard/data/<game>.json`` are rebuilt in place, including after kickoff
(the Week 14 NO@CAR board was rebuilt at 19:36Z, after the 18:00Z kickoff). Reading the working
copy for a pregame question would leak. ``pit_json`` instead returns the newest COMMITTED
version whose commit time is strictly before the cutoff and whose own generation stamps are
also before it. If the checkout's history does not reach back far enough (shallow CI clones)
the answer is ``None`` with a reason, never the current file.
"""
from __future__ import annotations

import json
import subprocess
from functools import lru_cache

from ghost6.core import ROOT, parse_ts

TIME_FIELDS = ("generated_utc", "board_built_utc", "created_at", "as_of")


@lru_cache(maxsize=512)
def _history(relpath: str) -> tuple:
    r = subprocess.run(["git", "log", "--format=%H %cI", "--", relpath], cwd=ROOT, capture_output=True,
                       text=True, timeout=30, check=False)
    return tuple(tuple(line.split(" ", 1)) for line in r.stdout.splitlines() if line.strip())


@lru_cache(maxsize=256)
def _show(sha: str, relpath: str) -> str | None:
    r = subprocess.run(["git", "show", f"{sha}:{relpath}"], cwd=ROOT, capture_output=True, text=True,
                       timeout=30, check=False)
    return r.stdout if r.returncode == 0 else None


def is_shallow() -> bool:
    r = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT, capture_output=True, text=True, check=False)
    return r.stdout.strip() == "true"


def clear_cache():
    _history.cache_clear()
    _show.cache_clear()


def pit_json(relpath: str, as_of, time_fields=TIME_FIELDS):
    """(doc, provenance) for the newest committed version available strictly before ``as_of``,
    or (None, {"reason": ...})."""
    cut = parse_ts(as_of)
    hist = _history(relpath)
    if not hist:
        return None, {"path": relpath, "reason": "not committed in this checkout"}
    for sha, when in hist:
        if parse_ts(when) >= cut:
            continue
        text = _show(sha, relpath)
        if text is None:
            continue
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            return None, {"path": relpath, "reason": f"commit {sha[:10]} is not valid JSON"}
        stamps = [doc.get(f) for f in time_fields if isinstance(doc, dict) and doc.get(f)]
        try:
            late = [s for s in stamps if parse_ts(s) >= cut]
        except ValueError:
            late = []
        if late:
            continue  # content claims to be generated after the cutoff: skip to an older commit
        return doc, {"path": relpath, "commit": sha, "committed_at": when, "time_basis": "git commit time < as_of",
                     "internal_stamps": stamps}
    oldest = hist[-1][1]
    reason = (f"no committed version before {as_of}; oldest in this checkout is {oldest}"
              + (" (shallow clone: deeper history may exist)" if is_shallow() else ""))
    return None, {"path": relpath, "reason": reason}
