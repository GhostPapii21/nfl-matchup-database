"""Acceptance tests for duplicate-safe learning persistence (follow-up to PR #280).

The defect: a grade's identity was the hash of the whole forecast, and the
forecast carries the lesson-recall receipt, which carries the lesson-memory
hash. Any memory change (a lesson written later in the same cycle, or a
different snapshot on restart) gave every settled forecast a new identity, so
the next run graded all of them again.

Criteria covered here (Rico's screenshot list):
  1-3  run the cycle, record every identity, repeat it ten times, zero added
  4    restart with a changed memory snapshot, zero added
  5    interrupt and resume ingestion, nothing duplicated or lost
  6    concurrent cycles on one ledger
  8    persisted lessons recalled in a later simulation, reproducibly
Criterion 7 (GitHub-to-Render continuity) needs the hosted service and is
reported separately, not asserted here.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from engines import learning_memory as lm
from engines.learning_memory import (
    append_lesson,
    closed_loop,
    current_lessons,
    duplicate_report,
    lesson_identity,
    load,
    memory_hash,
    recall,
    recall_identity,
    save,
)
from tools import run_learning_cycle as cycle

ROOT = Path(__file__).resolve().parents[1]


def _write_stats(path, weeks=12, qbs=10):
    cols = ["player_id", "player_display_name", "position", "season_type", "week", "game_id",
            "attempts", "sacks_suffered", "passing_yards", "passing_tds"]
    with open(path, "w", newline="") as handle:
        out = csv.writer(handle)
        out.writerow(cols)
        for week in range(1, weeks + 1):
            for i in range(qbs):
                high = i < qbs // 2
                yards = (250 - 3 * week + (i * 7 + week) % 5) if high else (230 + 4 * week + (i * 3 + week) % 5)
                out.writerow([f"00-QB{i}", f"QB {i}", "QB", "REG", week, f"2026_{week:02d}_T{i}",
                              30, 7 if high else 1, yards, (week + i) % 4])
    return path


@pytest.fixture
def offline_cycle(monkeypatch):
    # Official gamebooks are large; this keeps the cycle at well under a second.
    monkeypatch.setattr(cycle, "GAMEBOOK_ROOT", Path("/nonexistent-gamebooks"))
    return cycle


def identities(path):
    doc = load(path)
    recalls = {row["recall_id"]: row for row in doc["recalls"]}
    return {
        "forecasts": sorted(recall_identity(recalls[g["recall_id"]]) for g in doc["grades"]),
        "grades": sorted(g["forecast_hash"] for g in doc["grades"]),
        "diagnoses": sorted(d["forecast_hash"] for d in doc["diagnoses"]),
        "recalls": sorted(recalls),
        "lessons": sorted(lesson_identity(row) for row in doc["lessons"]),
        "lesson_ids": sorted(row["lesson_id"] for row in doc["lessons"]),
    }


def _assert_clean(path):
    report = duplicate_report(load(path))
    assert report["total"] == 0, report


def test_repeat_identical_cycle_ten_times_adds_nothing(tmp_path, offline_cycle):
    stats = _write_stats(tmp_path / "stats.csv")
    ledger = tmp_path / "ledger.json"
    first = offline_cycle.run(ledger, stats)
    assert first["persistence"]["added"]["grades"] > 100
    # A lesson is written after grading in the first run, so memory changed
    # under the settled forecasts. That is what used to duplicate them.
    # Sign-flip approval is off (Dec 23 2026 overhaul), so memory changes only through new lessons.
    assert first["called_the_other_way"] == []
    assert first["transferred"] or first["persistence"]["added"]["lessons"] > 0
    baseline = identities(ledger)
    assert len(baseline["grades"]) == len(set(baseline["forecasts"]))
    for _ in range(10):
        again = offline_cycle.run(ledger, stats)
        assert again["persistence"]["added"] == {"lessons": 0, "grades": 0, "diagnoses": 0, "recalls": 0}
        assert again["persistence"]["logical_duplicates"]["total"] == 0
    assert identities(ledger) == baseline
    _assert_clean(ledger)


def test_restart_with_changed_memory_snapshot_adds_nothing(tmp_path, offline_cycle):
    stats = _write_stats(tmp_path / "stats.csv")
    ledger = tmp_path / "ledger.json"
    offline_cycle.run(ledger, stats)
    baseline = identities(ledger)
    doc = load(ledger)
    hash_before = memory_hash(doc)
    league = next(row for row in current_lessons(doc)
                  if row["signal_id"] == "prior_sack_rate_above_league" and row["subject_id"] == "LEAGUE")
    extra = dict(league, subject_id="00-QB0", status="shadow", evidence_as_of="2026-12-12T00:00:00Z",
                 created_at="2026-12-12T00:00:00Z")
    extra["evidence_hash"] = lm.digest({"snapshot_change": league["evidence_hash"]})
    extra["lesson_id"] = lm.digest({"snapshot_change_id": league["lesson_id"]})
    append_lesson(doc, extra)
    save(ledger, doc)
    assert memory_hash(load(ledger)) != hash_before
    receipt = offline_cycle.run(ledger, stats)
    added = receipt["persistence"]["added"]
    assert {key: added[key] for key in ("grades", "diagnoses", "recalls")} == {"grades": 0, "diagnoses": 0, "recalls": 0}
    # The only lesson rows the restart may add are lifecycle revisions of the
    # injected snapshot lesson (the domain-transfer gate can promote it). That
    # is new learning, not a copy; a further restart adds nothing at all.
    for row in load(ledger)["lessons"]:
        if row["lesson_id"] not in baseline["lesson_ids"] and row["lesson_id"] != extra["lesson_id"]:
            assert row["subject_id"] == "00-QB0" and row.get("supersedes")
    assert offline_cycle.run(ledger, stats)["persistence"]["added"] == {"lessons": 0, "grades": 0, "diagnoses": 0, "recalls": 0}
    after = identities(ledger)
    for key in ("forecasts", "grades", "diagnoses", "recalls"):
        assert after[key] == baseline[key]
    assert set(baseline["lessons"]) < set(after["lessons"])  # the snapshot lesson is kept, nothing lost
    _assert_clean(ledger)


def test_interrupted_ingestion_resumes_without_duplicates_or_losses(tmp_path, offline_cycle, monkeypatch):
    stats = _write_stats(tmp_path / "stats.csv")
    reference = tmp_path / "reference" / "ledger.json"
    offline_cycle.run(reference, stats)
    expected = identities(reference)

    ledger = tmp_path / "ledger.json"
    real = offline_cycle.closed_loop
    calls = {"n": 0}

    def crash_midway(doc, forecast, result):
        calls["n"] += 1
        if calls["n"] == 60:
            raise KeyboardInterrupt("simulated interruption")
        return real(doc, forecast, result)

    monkeypatch.setattr(offline_cycle, "closed_loop", crash_midway)
    with pytest.raises(KeyboardInterrupt):
        offline_cycle.run(ledger, stats)
    assert not ledger.exists()  # nothing half-written
    monkeypatch.setattr(offline_cycle, "closed_loop", real)
    offline_cycle.run(ledger, stats)
    assert identities(ledger)["forecasts"] == expected["forecasts"]
    _assert_clean(ledger)

    # A ledger that holds only part of the forecasts (an older run stopped
    # half way) resumes to the full set, and the settled half keeps its rows.
    doc = load(reference)
    keep = doc["grades"][: len(doc["grades"]) // 2]
    kept_hashes = {g["forecast_hash"] for g in keep}
    kept_recalls = {g["recall_id"] for g in keep}
    partial = dict(doc, grades=keep,
                   diagnoses=[d for d in doc["diagnoses"] if d["forecast_hash"] in kept_hashes],
                   recalls=[r for r in doc["recalls"] if r["recall_id"] in kept_recalls])
    resume = tmp_path / "partial" / "ledger.json"
    save(resume, partial)
    offline_cycle.run(resume, stats)
    resumed = identities(resume)
    assert resumed["forecasts"] == expected["forecasts"]
    assert kept_hashes <= set(resumed["grades"])
    _assert_clean(resume)


RUNNER = """
import sys
from pathlib import Path
from tools import run_learning_cycle as cycle
cycle.GAMEBOOK_ROOT = Path("/nonexistent-gamebooks")
cycle.run(sys.argv[1], sys.argv[2])
"""


def test_concurrent_cycles_on_one_ledger(tmp_path, offline_cycle):
    stats = _write_stats(tmp_path / "stats.csv")
    reference = tmp_path / "reference" / "ledger.json"
    offline_cycle.run(reference, stats)
    expected = identities(reference)
    ledger = tmp_path / "ledger.json"
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    procs = [subprocess.Popen([sys.executable, "-c", RUNNER, str(ledger), str(stats)], cwd=ROOT, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) for _ in range(4)]
    for proc in procs:
        _out, err = proc.communicate(timeout=120)
        assert proc.returncode == 0, err[-800:]
    assert identities(ledger)["forecasts"] == expected["forecasts"]
    assert identities(ledger)["lessons"] == expected["lessons"]
    _assert_clean(ledger)


def test_persisted_lessons_recalled_in_later_simulation(tmp_path, offline_cycle):
    stats = _write_stats(tmp_path / "stats.csv")
    ledger = tmp_path / "ledger.json"
    offline_cycle.run(ledger, stats)
    offline_cycle.run(ledger, stats)
    active = {row["lesson_id"] for row in current_lessons(load(ledger)) if row["status"] == "active"}
    assert active

    def simulate():
        # A fresh process-like load of the saved file, then a pregame recall for
        # a game after everything in the ledger.
        doc = load(ledger)
        features = {"signal_id": "prior_sack_rate_above_league", "prior_n": 12,
                    "prior_rate": 0.2, "league_rate": 0.07,
                    "observed_at": "2026-12-13T12:00:00Z", "source_hash": "test"}
        receipt = recall(doc, engine="passing_yards", subject_role="quarterback", subject_id="00-QB0",
                         situation="prior_sack_rate_above_league", forecast_at="2026-12-13T16:00:00Z",
                         kickoff="2026-12-13T18:00:00Z", features=features)
        return receipt

    saved = ledger.read_bytes()
    one, two = simulate(), simulate()
    assert one["recall_id"] == two["recall_id"]  # reproducible
    applied = {row["lesson_id"] for row in one["lessons"] if row["disposition"] == "applied"}
    assert applied and applied <= active
    p, shift = lm.research_probability(0.5, one, {"signal_id": "prior_sack_rate_above_league", "prior_n": 12,
                                                  "prior_rate": 0.2, "league_rate": 0.07})
    assert shift < 0 and p < 0.5
    # The live recall did not write to the saved ledger.
    assert ledger.read_bytes() == saved
    assert duplicate_report(load(ledger))["total"] == 0


def test_closed_loop_is_idempotent_even_without_reuse(tmp_path, offline_cycle):
    """A caller that forgets reuse_graded still cannot add a grade, diagnosis or recall."""
    stats = _write_stats(tmp_path / "stats.csv")
    ledger = tmp_path / "ledger.json"
    offline_cycle.run(ledger, stats)
    doc = load(ledger)
    before = {key: len(doc[key]) for key in ("grades", "diagnoses", "recalls")}
    rec = next(r for r in doc["recalls"] if any(x["disposition"] == "applied" for x in r["lessons"]))
    grade_row = next(g for g in doc["grades"] if g["recall_id"] == rec["recall_id"])
    feature = {"signal_id": rec["situation"], "prior_n": 5, "prior_rate": 0.2, "league_rate": 0.07,
               "observed_at": rec["forecast_at"], "source_hash": "x"}
    # Change memory, then recall the settled forecast the old way.
    extra = dict(current_lessons(doc)[0], status="shadow", evidence_as_of="2026-12-12T00:00:00Z")
    extra["evidence_hash"] = lm.digest({"x": 1})
    extra["lesson_id"] = lm.digest({"y": 1})
    append_lesson(doc, extra)
    fresh = recall(doc, engine=rec["engine"], subject_role=rec["subject_role"], subject_id=rec["subject_id"],
                   situation=rec["situation"], forecast_at=rec["forecast_at"], kickoff=rec["kickoff"],
                   features=feature)
    assert fresh["recall_id"] != rec["recall_id"]
    forecast = {"game_id": grade_row["game_id"], "market_id": "m", "kickoff": rec["kickoff"],
                "forecast_at": rec["forecast_at"], "p": 0.5, "baseline_p": 0.5, "features": [feature],
                "quotes": [], "lesson_recall": fresh, "subject_role": rec["subject_role"],
                "subject_id": rec["subject_id"], "engine": rec["engine"]}
    out = closed_loop(doc, forecast, {"observed_at": "2027-01-01T00:00:00Z", "outcome": grade_row["outcome"],
                                      "forecast_hash": ""})
    assert out["already_graded"] is True
    assert {key: len(doc[key]) for key in before} == before
    with pytest.raises(ValueError, match="immutable grade mutation"):
        closed_loop(doc, dict(forecast, lesson_recall=rec),
                    {"observed_at": "2027-01-01T00:00:00Z", "outcome": 1 - grade_row["outcome"], "forecast_hash": ""})


def test_receipt_keeps_market_gaps_explicit(tmp_path, offline_cycle):
    receipt = offline_cycle.run(tmp_path / "ledger.json", _write_stats(tmp_path / "stats.csv"))
    assert receipt["data_gaps"]["market_lock_recorded"] is False
    assert receipt["data_gaps"]["book_prices"].startswith("absent")
    assert receipt["data_gaps"]["alternate_ladders"].startswith("absent")
    assert receipt["projection_ready"] is False


def test_committed_ledger_has_no_logical_duplicates():
    path = ROOT / "research" / "learning_memory" / "ledger.json"
    if not path.exists():
        pytest.skip("no committed ledger")
    report = duplicate_report(load(path))
    assert report["total"] == 0, report
