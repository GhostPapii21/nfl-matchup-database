"""The learning cycle learns from a newer nflverse file only when nflverse added rows.

Rico, Dec 15 2026: "learn new weeks, keep the guard". Before this, any change to the public
weekly file (it changes every week) stopped the cycle with SOURCE_DRIFT_NO_PROMOTION, so the
ledger stayed at week 12. Now a new file is accepted when every forecast already graded is
still there with the same outcome; a revised or removed graded row still stops the cycle.
"""
import csv
import json
from pathlib import Path

import pytest

from engines.learning_memory import load
from tests.test_learning_persistence_idempotent import _write_stats
from tools import run_learning_cycle as cycle


@pytest.fixture
def offline_cycle(monkeypatch):
    monkeypatch.setattr(cycle, "GAMEBOOK_ROOT", Path("/nonexistent-gamebooks"))
    return cycle


def _rewrite(src, dest, change):
    with open(src, newline="") as handle:
        rows = list(csv.DictReader(handle))
    rows = [r for r in (change(dict(r)) for r in rows) if r is not None]
    with open(dest, "w", newline="") as handle:
        out = csv.DictWriter(handle, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    return dest


def test_new_weeks_are_learned_when_graded_rows_are_unchanged(tmp_path, offline_cycle):
    ledger = tmp_path / "ledger.json"
    offline_cycle.run(ledger, _write_stats(tmp_path / "w10.csv", weeks=10))
    before = load(ledger)
    receipt = offline_cycle.run(ledger, _write_stats(tmp_path / "w12.csv", weeks=12))
    after = load(ledger)
    assert receipt["status"] == "RESEARCH_ONLY"
    assert receipt["persistence"]["added"]["grades"] > 0
    assert len(after["grades"]) > len(before["grades"])
    assert after["source_sha256"] == receipt["source_sha256"] != before["source_sha256"]
    hist = after["source_history"][-1]
    assert hist["from_sha256"] == before["source_sha256"] and hist["to_sha256"] == after["source_sha256"]
    assert hist["unchanged"] == len(before["grades"]) and hist["new"] > 0


def test_revised_graded_rows_still_stop_the_cycle(tmp_path, offline_cycle):
    ledger = tmp_path / "ledger.json"
    stats = _write_stats(tmp_path / "w12.csv", weeks=12)
    offline_cycle.run(ledger, stats)
    frozen = ledger.read_text()

    def revise(row):  # nflverse "corrects" weeks 4-8: every QB flips to the other extreme
        if 4 <= int(row["week"]) <= 8:
            row["passing_yards"] = str(500 - int(row["passing_yards"]))
            row["sacks_suffered"] = str(8 - int(row["sacks_suffered"]))
            row["passing_tds"] = str(5 - int(row["passing_tds"]))
        return row

    receipt = offline_cycle.run(ledger, _rewrite(stats, tmp_path / "revised.csv", revise))
    assert receipt["status"] == "SOURCE_DRIFT_NO_PROMOTION"
    assert receipt["revision"]["revised"] > 0
    assert ledger.read_text() == frozen  # nothing learned, nothing rewritten


def test_removed_graded_rows_still_stop_the_cycle(tmp_path, offline_cycle):
    ledger = tmp_path / "ledger.json"
    stats = _write_stats(tmp_path / "w12.csv", weeks=12)
    offline_cycle.run(ledger, stats)
    frozen = ledger.read_text()
    receipt = offline_cycle.run(ledger, _rewrite(stats, tmp_path / "dropped.csv",
                                                 lambda r: None if r["player_id"] == "00-QB0" else r))
    assert receipt["status"] == "SOURCE_DRIFT_NO_PROMOTION"
    assert receipt["revision"]["removed"] > 0
    assert ledger.read_text() == frozen
    json.dumps(receipt)  # the receipt stays printable


def test_revised_game_books_skip_book_learning_without_crashing(tmp_path, monkeypatch):
    """A game book re-parsed after grading must not crash the daily cycle or rewrite old grades."""
    books = tmp_path / "books"
    books.mkdir()
    monkeypatch.setattr(cycle, "GAMEBOOK_ROOT", books)
    monkeypatch.setattr(cycle, "gamebook_source_digest", lambda root: "d" * 64)  # the empty folder stands in for parsed books

    def revised_books(doc, *args, **kwargs):
        doc["film_summary"] = {"touched": True}  # partial writes must not leak into the saved ledger
        raise ValueError("immutable grade mutation")

    monkeypatch.setattr(cycle, "learn_gamebooks", revised_books)
    ledger = tmp_path / "ledger.json"
    receipt = cycle.run(ledger, _write_stats(tmp_path / "w12.csv", weeks=12))
    assert receipt["status"] == "RESEARCH_ONLY"
    assert receipt["gamebooks"]["status"] == "GAMEBOOK_SOURCE_REVISED_NO_PROMOTION"
    assert receipt["graded"] > 0
    assert "film_summary" not in load(ledger)
