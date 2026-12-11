"""Isolate why a lesson never reached the model, then transfer the ones that earned it.

A quarantined row is not deleted and not edited. A transfer is a new row that
names the row it replaces. projection_ready stays false.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from engines.autonomous_learning import digest
from engines.learning_memory import (
    MAX_SHIFT,
    MIN_SUPPORT,
    MIN_WEEKS,
    append_lesson,
    current_lessons,
    now_iso,
)

PROMPT = Path(__file__).resolve().parents[1] / "workflows" / "prompts" / "sunday_correlation_lesson" / "PROMPT.md"
TRANSFER = "domain_transfer_brier_gate"


def load_prompt(path=PROMPT):
    text = Path(path).read_text()
    if "Recall lesson memory before you move a number" not in text:
        raise ValueError("sunday correlation prompt is not the bound lesson")
    return {
        "path": str(path).replace("\\", "/"),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "bytes": len(text.encode()),
        "projection_ready": False,
    }


def domain_ready(*, brier_improved, support_n, oppose_n, pregame_safe=True):
    """The registered Brier gate. A flat gradient is not a veto."""
    return bool(
        brier_improved
        and support_n > oppose_n
        and pregame_safe is not False
    )


def _block_reason(lesson):
    brier_c = lesson.get("holdout_brier_candidate")
    brier_b = lesson.get("holdout_brier_baseline")
    if lesson.get("pregame_safe") is False:
        return "not_pregame_feature"
    if brier_c is None or brier_b is None:
        return lesson.get("gradient_reason") or "no_holdout"
    if not (brier_c < brier_b):
        return "holdout_brier_not_better"
    if lesson["support_n"] <= lesson["oppose_n"]:
        return "more_misses_than_hits"
    if lesson["support_n"] + lesson["oppose_n"] < MIN_SUPPORT or lesson["week_span"] < MIN_WEEKS:
        return "sample_gate"
    if abs(float(lesson["weight"])) > MAX_SHIFT:
        return "shift_cap"
    return None


def isolate(doc):
    """Name the block on every current lesson. Do not drop the row."""
    rows = []
    for lesson in current_lessons(doc):
        if lesson["status"] == "active" and lesson.get("holdout_improved"):
            kind, reason = "in_domain", "already_active"
        else:
            reason = _block_reason(lesson)
            kind = "transfer_ready" if reason is None else "quarantined"
        rows.append({
            "lesson_id": lesson["lesson_id"],
            "signal_id": lesson["signal_id"],
            "subject_id": lesson["subject_id"],
            "engine": lesson["engine"],
            "status": lesson["status"],
            "gradient_reason": lesson.get("gradient_reason"),
            "support_n": lesson["support_n"],
            "oppose_n": lesson["oppose_n"],
            "holdout_brier_candidate": lesson.get("holdout_brier_candidate"),
            "holdout_brier_baseline": lesson.get("holdout_brier_baseline"),
            "isolation": kind,
            "reason": reason or "holdout_brier_beat_baseline_and_hits_lead",
            "projection_ready": False,
        })
    rows.sort(key=lambda row: (row["isolation"], row["signal_id"], row["lesson_id"]))
    return {
        "schema": "learning-quarantine/1",
        "projection_ready": False,
        "in_domain": sum(row["isolation"] == "in_domain" for row in rows),
        "transfer_ready": sum(row["isolation"] == "transfer_ready" for row in rows),
        "quarantined": sum(row["isolation"] == "quarantined" for row in rows),
        "lessons": rows,
    }


def promote_eligible(doc):
    """Force-feed only the isolated transfers. The old row stays immutable."""
    moved = []
    for row in isolate(doc)["lessons"]:
        if row["isolation"] != "transfer_ready":
            continue
        prior = next(lesson for lesson in current_lessons(doc) if lesson["lesson_id"] == row["lesson_id"])
        evidence = {
            "prior": prior["evidence_hash"],
            "reason": TRANSFER,
            "holdout_brier_candidate": prior.get("holdout_brier_candidate"),
            "holdout_brier_baseline": prior.get("holdout_brier_baseline"),
            "support_n": prior["support_n"],
            "oppose_n": prior["oppose_n"],
        }
        body = dict(prior)
        body["status"] = "active"
        body["holdout_improved"] = True
        body["supersedes"] = prior["lesson_id"]
        body["revision_reason"] = TRANSFER
        body["created_at"] = now_iso()
        body["evidence_hash"] = digest(evidence)
        body["lesson_id"] = digest({"supersedes": prior["lesson_id"], "evidence": evidence})
        body["projection_ready"] = False
        moved.append(append_lesson(doc, body))
    return moved


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    from engines.learning_memory import load, save

    doc = load(args.ledger)
    prompt = load_prompt()
    before = isolate(doc)
    moved = promote_eligible(doc) if args.write else []
    after = isolate(doc)
    if args.write and moved:
        save(args.ledger, doc)
    report = {
        "prompt": prompt,
        "before": {"in_domain": before["in_domain"], "transfer_ready": before["transfer_ready"], "quarantined": before["quarantined"]},
        "transferred": [row["signal_id"] for row in moved],
        "after": {"in_domain": after["in_domain"], "transfer_ready": after["transfer_ready"], "quarantined": after["quarantined"]},
        "projection_ready": False,
    }
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(text)
    return report


if __name__ == "__main__":
    main()
