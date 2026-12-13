"""End-to-end acceptance check for duplicate-safe learning persistence (follow-up to PR #280).

Runs the real learning-cycle CLI (public nflverse player file + official gamebooks)
on a scratch ledger and checks Rico's persistence criteria:

  1. run the original learning cycle
  2. record every forecast, grade, diagnosis, recall and lesson identity
  3. repeat the identical cycle ten times: zero added rows
  4. restart with a changed memory snapshot: zero added grades/diagnoses/recalls
  5. hard-kill a cycle mid-ingestion (SIGKILL), then resume: nothing lost or doubled
  6. four cycles at once on one ledger: same identities as a single run
  8. reload the saved ledger in a later simulation and recall the persisted lessons, twice, same receipt

Criterion 7 (GitHub-to-Render continuity) needs the hosted cron and is not checked here.

    python -m tools.verify_learning_persistence --stats <stats_player_week_2026.csv> --out <report.json>

Never touches research/learning_memory/ledger.json. Exit 0 only if every check passes.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from engines import learning_memory as lm

ROOT = Path(__file__).resolve().parents[1]


def _cycle(ledger, stats):
    done = subprocess.run([sys.executable, "-m", "tools.run_learning_cycle", "--ledger", str(ledger), "--stats", str(stats)],
                          cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=str(ROOT)))
    if done.returncode != 0:
        raise RuntimeError(f"cycle exit {done.returncode}: {done.stderr[-600:]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


def identities(path):
    doc = lm.load(path)
    recalls = {row["recall_id"]: row for row in doc["recalls"]}
    return {
        "forecasts": sorted(lm.recall_identity(recalls[g["recall_id"]]) for g in doc["grades"]),
        "grades": sorted(g["forecast_hash"] for g in doc["grades"]),
        "diagnoses": sorted(d["forecast_hash"] for d in doc["diagnoses"]),
        "recalls": sorted(recalls),
        "lessons": sorted(lm.lesson_identity(row) for row in doc["lessons"]),
    }


def _counts(ids):
    return {key: len(value) for key, value in ids.items()}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--repeats", type=int, default=10)
    a = ap.parse_args(argv)
    work = Path(tempfile.mkdtemp(prefix="learning-persist-"))
    checks, report = {}, {"stats_sha256": lm.file_sha256(a.stats), "started": lm.now_iso()}
    try:
        base = work / "base" / "ledger.json"
        first = _cycle(base, a.stats)
        baseline = identities(base)
        report["baseline_counts"] = _counts(baseline)
        report["baseline_duplicates"] = lm.duplicate_report(lm.load(base))
        checks["1_original_cycle_ran"] = first["status"] == "RESEARCH_ONLY" and baseline["grades"] != []
        checks["2_identities_recorded_unique"] = (len(set(baseline["forecasts"])) == len(baseline["forecasts"])
                                                  and report["baseline_duplicates"]["total"] == 0)

        added = []
        for _ in range(a.repeats):
            added.append(_cycle(base, a.stats)["persistence"]["added"])
        report["repeat_added"] = added
        checks["3_ten_identical_repeats_add_nothing"] = (identities(base) == baseline
                                                         and all(not any(x.values()) for x in added))

        doc = lm.load(base)
        before_hash = lm.memory_hash(doc)
        seed = next(row for row in lm.current_lessons(doc) if row["subject_id"] == "LEAGUE")
        extra = dict(seed, status="shadow", evidence_as_of="2026-12-13T00:00:00Z", created_at="2026-12-13T00:00:00Z")
        extra["evidence_hash"] = lm.digest({"acceptance_snapshot": seed["evidence_hash"]})
        extra["lesson_id"] = lm.digest({"acceptance_snapshot_id": seed["lesson_id"]})
        lm.append_lesson(doc, extra)
        lm.save(base, doc)
        restart = _cycle(base, a.stats)["persistence"]["added"]
        settle = _cycle(base, a.stats)["persistence"]["added"]
        after = identities(base)
        report["changed_snapshot"] = {"memory_hash_changed": lm.memory_hash(lm.load(base)) != before_hash,
                                      "restart_added": restart, "second_restart_added": settle}
        checks["4_changed_snapshot_restart_no_duplicates"] = (
            report["changed_snapshot"]["memory_hash_changed"]
            and all(after[k] == baseline[k] for k in ("forecasts", "grades", "diagnoses", "recalls"))
            and set(baseline["lessons"]) <= set(after["lessons"])
            and restart["grades"] == restart["diagnoses"] == restart["recalls"] == 0
            and not any(settle.values()))

        killed = work / "killed" / "ledger.json"
        proc = subprocess.Popen([sys.executable, "-m", "tools.run_learning_cycle", "--ledger", str(killed), "--stats", str(a.stats)],
                                cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=dict(os.environ, PYTHONPATH=str(ROOT)))
        time.sleep(3)
        proc.send_signal(signal.SIGKILL)
        proc.wait()
        if killed.exists():
            lm.load(killed)  # raises if half-written
            state_after_kill = "valid_ledger"
        else:
            state_after_kill = "absent_nothing_half_written"
        _cycle(killed, a.stats)
        # Kill again, this time during a re-run of an existing ledger.
        saved = killed.read_bytes()
        proc = subprocess.Popen([sys.executable, "-m", "tools.run_learning_cycle", "--ledger", str(killed), "--stats", str(a.stats)],
                                cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env=dict(os.environ, PYTHONPATH=str(ROOT)))
        time.sleep(1.5)
        proc.send_signal(signal.SIGKILL)
        proc.wait()
        lm.load(killed)  # still a valid ledger
        unchanged_after_second_kill = killed.read_bytes() == saved
        _cycle(killed, a.stats)
        resumed = identities(killed)
        report["interrupt"] = {"first_kill_left_ledger": state_after_kill,
                               "second_kill_ledger_byte_identical": unchanged_after_second_kill}
        checks["5_interrupt_and_resume"] = (resumed["forecasts"] == baseline["forecasts"]
                                            and lm.duplicate_report(lm.load(killed))["total"] == 0)

        shared = work / "concurrent" / "ledger.json"
        procs = [subprocess.Popen([sys.executable, "-m", "tools.run_learning_cycle", "--ledger", str(shared), "--stats", str(a.stats)],
                                  cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                  env=dict(os.environ, PYTHONPATH=str(ROOT))) for _ in range(4)]
        codes = [p.wait(timeout=900) for p in procs]
        conc = identities(shared)
        report["concurrent"] = {"exit_codes": codes, "counts": _counts(conc)}
        checks["6_concurrent_execution"] = (codes == [0, 0, 0, 0] and conc["forecasts"] == baseline["forecasts"]
                                            and conc["lessons"] == baseline["lessons"]
                                            and lm.duplicate_report(lm.load(shared))["total"] == 0)

        from engines.sim_v7.lesson_draw import recall_defenses
        game, lock, kick = "2026_15_KC_DEN", "2026-12-20T16:00:00Z", "2026-12-20T18:00:00Z"
        before = base.read_bytes()
        _doc1, rec1, _f1 = recall_defenses(game, lock, kick, base)
        _doc2, rec2, _f2 = recall_defenses(game, lock, kick, base)
        persisted = {row["lesson_id"] for row in lm.current_lessons(lm.load(base))}
        recalled = {row["lesson_id"] for r in rec1.values() for row in r["lessons"]}
        report["recall"] = {"game": game, "teams": sorted(rec1), "recalled_lessons": len(recalled),
                            "applied": sum(row["disposition"] == "applied" for r in rec1.values() for row in r["lessons"]),
                            "recall_ids": {t: r["recall_id"] for t, r in rec1.items()}}
        checks["8_lessons_recalled_in_later_simulation"] = (
            bool(recalled) and recalled <= persisted
            and {t: r["recall_id"] for t, r in rec1.items()} == {t: r["recall_id"] for t, r in rec2.items()}
            and base.read_bytes() == before)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    report["checks"] = checks
    report["passed"] = bool(checks) and all(checks.values())
    report["not_checked"] = {"7_github_to_render_continuity": "needs the hosted Render cron; see PR notes"}
    report["finished"] = lm.now_iso()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": checks}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
