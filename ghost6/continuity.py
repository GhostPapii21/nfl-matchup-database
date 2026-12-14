"""Cross-deployment continuity markers (GitHub Actions <-> Render).

Each environment writes a ``continuity_marker`` into its own journal directory after a run,
naming the lesson identities it can see and the memory digest. Continuity between two
environments is VERIFIED only when markers written by both real environments exist and each
one's lesson identities are visible to the other. Markers from local test runs are labeled
``local`` and never count as GitHub or Render evidence.
"""
from __future__ import annotations

import os
import subprocess

from ghost6.core import ROOT, content_hash, execution_target, iso, utcnow, writer_id

REAL_ENVIRONMENTS = ("github_actions", "render")
STATE_BRANCH = os.environ.get("LEARNING_STATE_BRANCH", "data/learning-state")


def write_marker(store, run_id: str | None = None, now=None) -> dict:
    now = now or utcnow()
    lesson_keys = sorted(store.keys("lesson_version"))
    body = {"environment": execution_target(), "writer": writer_id(),
            "simulated": os.environ.get("GHOST6_SIMULATION") == "1",
            "run_id": run_id or os.environ.get("GITHUB_RUN_ID") or os.environ.get("RENDER_INSTANCE_ID") or iso(now),
            "lesson_keys": lesson_keys, "lesson_digest": content_hash(lesson_keys),
            "journal_digest": store.verify()["journal_digest"], "written_at": iso(now)}
    return store.put("continuity_marker", f"{body['writer']}:{body['run_id']}", body, available_at=now, recorded_at=now)


def status(store) -> dict:
    allm = [r["body"] for r in store.query("continuity_marker")]
    simulated = [m for m in allm if m.get("simulated")]
    markers = [m for m in allm if not m.get("simulated")]  # simulations never count as real continuity
    by_env: dict[str, dict] = {}
    for m in markers:
        prev = by_env.get(m["environment"])
        if prev is None or m["written_at"] > prev["written_at"]:
            by_env[m["environment"]] = m
    gh, rd = by_env.get("github_actions"), by_env.get("render")
    verdict = "UNVERIFIED"
    detail = []
    if not gh:
        detail.append("no marker from GitHub Actions has been merged into this memory")
    if not rd:
        detail.append("no marker from Render has been merged into this memory (Render has never persisted state)")
    if gh and rd:
        mine = set(store.keys("lesson_version"))
        if set(gh["lesson_keys"]) <= mine and set(rd["lesson_keys"]) <= mine:
            verdict = "VERIFIED"
        else:
            verdict = "DIVERGED"
            detail.append("lesson identities differ between environments")
    return {"verdict": verdict, "environments": {k: {kk: v[kk] for kk in ("writer", "run_id", "written_at", "lesson_digest")}
                                                 for k, v in by_env.items()},
            "detail": detail, "simulated_markers": len(simulated), "state_branch": STATE_BRANCH, "state_branch_exists": state_branch_exists()}


def state_branch_exists() -> bool | None:
    try:
        r = subprocess.run(["git", "ls-remote", "--heads", "origin", STATE_BRANCH], cwd=ROOT, capture_output=True,
                           text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return bool(r.stdout.strip())
