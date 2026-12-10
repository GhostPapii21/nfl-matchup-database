"""Verify a GitHub ↔ Render learning-state carryover without mutating either host."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from engines.autonomous_learning import stamp
from engines.learning_memory import load

HEX = re.compile(r"[a-f0-9]{64}\Z")
REV = re.compile(r"[a-f0-9]{40}\Z")
HOSTS = {"github_actions", "render"}
IMMUTABLE = {"lessons": "lesson_id", "grades": "forecast_hash",
             "recalls": "recall_id", "diagnoses": "forecast_hash"}


def _read(path):
    return json.loads(Path(path).read_bytes())


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(first_receipt, first_ledger, next_receipt, next_ledger, revision):
    """Prove bytes and append-only state, not identity beyond the supplied trusted receipts."""
    if not REV.fullmatch(revision):
        raise ValueError("an exact code revision is required")
    a, b = _read(first_receipt), _read(next_receipt)
    if {a.get("executor"), b.get("executor")} != HOSTS:
        raise ValueError("exactly one GitHub Actions and one Render execution are required")
    for r in (a, b):
        if (r.get("status") != "RESEARCH_ONLY" or r.get("revision") != revision
                or r.get("projection_ready") is not False
                or (r.get("checklist") or {}).get("passed") is not True
                or any(not HEX.fullmatch(str(r.get(k, ""))) for k in
                       ("ledger_before_sha256", "ledger_after_sha256", "source_sha256"))):
            raise ValueError("unsuccessful, unpinned, or mismatched executor receipt")
    if stamp(b["ran_at"]) <= stamp(a["ran_at"]):
        raise ValueError("failover must complete after the first hosted execution")
    if a["source_sha256"] != b["source_sha256"]:
        raise ValueError("publisher drift is not same-source failover")
    before, after = _hash(first_ledger), _hash(next_ledger)
    if before != a["ledger_after_sha256"] or before != b["ledger_before_sha256"] or after != b["ledger_after_sha256"]:
        raise ValueError("persisted ledger bytes do not connect these runs")
    x, y = load(first_ledger), load(next_ledger)
    for category, key in IMMUTABLE.items():
        prior = {row[key]: row for row in x[category]}
        later = {row[key]: row for row in y[category]}
        if any(later.get(ident) != row for ident, row in prior.items()):
            raise ValueError(f"failover rewrote or lost immutable {category} evidence")
    return {"schema": "nfl-learning-handoff/1", "status": "VERIFIED_TRUSTED_RECEIPT_CHAIN",
            "source_executor": a["executor"], "target_executor": b["executor"], "revision": revision,
            "checkpoint_sha256": before, "final_sha256": after, "source_sha256": a["source_sha256"],
            "research_only": True, "projection_ready": False}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("first-receipt", "first-ledger", "next-receipt", "next-ledger", "revision"):
        p.add_argument("--" + name, required=True)
    try:
        result = verify(**vars(p.parse_args(argv)))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc), "projection_ready": False}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
