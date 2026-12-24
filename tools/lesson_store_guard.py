"""Rebuild the shadow lesson store, or say plainly that the last good one is being used.

    python -m tools.lesson_store_guard build     # exit 0 FRESH, 1 DEGRADED (last known good kept), 2 no usable store
    python -m tools.lesson_store_guard status

The builder used to run as `build_lessons_store || echo FAILED`: a failure left yesterday's store in place and every
later step read it as if it were today's. This tries a bounded number of times, checks the result (schema, unique
lesson IDs, nothing lost, built from the ledger that is on disk now) and restores the previous bytes if a new store
does not pass. The verdict is written to research/learning_state/lesson_store_status.json and is durable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from learning import build_lessons_store as B

ROOT = Path(__file__).resolve().parents[1]
STATUS = ROOT / "research" / "learning_state" / "lesson_store_status.json"


def _sha(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def problems(store, *, previous=None, ledger_sha=None):
    """Every reason this store may not be called fresh."""
    if not isinstance(store, dict) or store.get("schema") != B.SCHEMA:
        return ["schema"]
    out, lessons = [], store.get("lessons")
    if store.get("projection_ready") is not False:
        out.append("projection_ready must be false")
    if not isinstance(lessons, list) or not lessons:
        return out + ["no lessons"]
    ids = [x.get("id") for x in lessons if isinstance(x, dict)]
    if len(ids) != len(lessons) or None in ids or len(set(ids)) != len(ids):
        out.append("missing or duplicate lesson IDs")
    lost = {x["id"] for x in (previous or {}).get("lessons", [])} - set(ids)
    if lost:
        out.append(f"{len(lost)} earlier lessons lost")
    if ledger_sha and (store.get("sources", {}).get("ledger") or {}).get("sha256") != ledger_sha:
        out.append("not built from the current ledger")
    return out


def _read(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def build(attempts=3, wait=2, *, store_path=None, ledger_path=None, status_path=None, builder=None):
    store_path = Path(store_path or B.REPO_STORE)
    ledger_path = Path(ledger_path or B.SOURCES["ledger"])
    raw = store_path.read_bytes() if store_path.exists() else None
    previous = _read(store_path)
    if problems(previous):
        previous, raw = None, None   # a corrupt store is not a last known good one
    builder = builder or (lambda: B.write(B.build(prior_paths=(store_path,)), (store_path,)))
    errors = []
    for n in range(1, attempts + 1):
        try:
            builder()
            bad = problems(_read(store_path), previous=previous, ledger_sha=_sha(ledger_path))
        except Exception as exc:  # any builder failure degrades; it must never pass silently
            bad = [f"{type(exc).__name__}: {str(exc)[:200]}"]
        if not bad:
            break
        errors.append({"attempt": n, "problems": bad})
        if raw is not None:
            store_path.write_bytes(raw)
        if n < attempts:
            time.sleep(wait * n)
    current = _read(store_path)
    usable = not problems(current)
    fresh = usable and len(errors) < attempts
    doc = {"schema": "ghost6-lesson-store-status/1",
           "status": "FRESH" if fresh else "DEGRADED_LAST_KNOWN_GOOD" if usable else "UNAVAILABLE",
           "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "attempts": min(len(errors) + 1, attempts), "max_attempts": attempts, "errors": errors,
           "store_sha256": _sha(store_path), "ledger_sha256": _sha(ledger_path),
           "store_generated": (current or {}).get("generated_et") if usable else None,
           "lessons": len(current["lessons"]) if usable else 0, "projection_ready": False}
    status_path = Path(status_path or STATUS)
    status_path.parent.mkdir(parents=True, exist_ok=True)
    status_path.write_text(json.dumps(doc, indent=1) + "\n")
    return doc


def status(store_path=None, status_path=None, ledger_path=None):
    """The recorded verdict, downgraded when the store or the ledger on disk is no longer what was checked."""
    doc = _read(status_path or STATUS)
    if not doc:
        return {"status": "UNCHECKED", "reason": "no build has been recorded", "projection_ready": False}
    if doc["store_sha256"] != _sha(store_path or B.REPO_STORE):
        return dict(doc, status="STALE", reason="the store on disk is not the one that was checked")
    if doc["status"] == "FRESH" and doc["ledger_sha256"] != _sha(ledger_path or B.SOURCES["ledger"]):
        return dict(doc, status="STALE", reason="the ledger changed after the store was built")
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["build", "status"])
    a = ap.parse_args(argv)
    doc = build() if a.cmd == "build" else status()
    print("LESSON_STORE=" + doc["status"] + " " + json.dumps(doc))
    return {"FRESH": 0, "UNAVAILABLE": 2}.get(doc["status"], 1)


if __name__ == "__main__":
    sys.exit(main())
