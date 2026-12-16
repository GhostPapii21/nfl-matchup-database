"""Verified game-book revisions keep historical grades and let new games through. Research only.

The 202 game-book conflicts (PR #312) came from the first book learner summing each player's final,
first_half and overtime rows (e45f449c; fixed in 67cc2216). The registry in
data/gamebooks/source_revisions records each corrected outcome with independent nflverse evidence.
The cycle must keep the historical grade as written, skip re-grading only those verified forecasts,
grade new games, and still raise on any conflict that is not a verified revision.
"""
import json
from pathlib import Path

import pytest

from engines.gamebook_intelligence import gamebook_source_digest, grade_learned_rows, load_source_revisions
from engines.learning_memory import forecast_identity, load

REGISTRY = Path(__file__).resolve().parents[1] / "data/gamebooks/source_revisions/2026_gamebook_scope_v2.json"
SIGNAL = "prior_rush_ypc_above_league"


def _row(game_id, kickoff, y, player="ATL:Bi.Robinson"):
    forecast_at = kickoff.replace("T17:", "T15:")
    return {
        "player_id": player, "week": int(game_id.split("_")[1]), "game_id": game_id, "split": "train",
        "applicable": True, "y": y, "revision_outcomes": {"2026_01_ATL_PIT": 83, game_id: 72}, "baseline_p": 0.5, "shift": 0.0,
        "features": {"signal_id": SIGNAL, "prior_n": 1, "prior_rate": 4.0, "league_rate": 4.2,
                     "observed_at": kickoff.replace("T17:", "T15:"), "source_hash": "x", "same_game_film": False},
        "forecast_at": forecast_at, "kickoff": kickoff, "engine": "rushing_yards", "subject_role": "rusher",
        "pregame_safe": True, "time_basis": "official_gamebook_date_17z_proxy_not_parsed_local_kickoff",
    }


def _identity(row):
    return forecast_identity(engine=row["engine"], subject_role=row["subject_role"], subject_id=row["player_id"],
                             situation=SIGNAL, forecast_at=row["forecast_at"], kickoff=row["kickoff"])


def _registry(tmp_path, entries):
    path = tmp_path / "rev.json"
    path.write_text(json.dumps({"schema": "gamebook-source-revision/1", "revision_id": "t",
                                "historical_grades_mutated": False, "entries": entries}))
    return path


@pytest.fixture
def graded(tmp_path):
    doc = load(tmp_path / "ledger.json")
    old = _row("2026_02_CAR_ATL", "2026-09-20T17:00:00Z", 1)
    grade_learned_rows(doc, {SIGNAL: [old]})
    return doc, old


def test_unverified_conflict_still_raises(graded):
    doc, old = graded
    with pytest.raises(ValueError, match="immutable grade mutation"):
        grade_learned_rows(doc, {SIGNAL: [dict(old, y=0)]})


@pytest.mark.parametrize("tampered", [None, "recall_id", "historical_forecast_hash", "independent_outcome_nflverse", "values"])
def test_verified_revision_keeps_the_historical_grade_and_grades_new_games(graded, tmp_path, tampered):
    doc, old = graded
    before = json.dumps(doc["grades"], sort_keys=True)
    revisions = load_source_revisions(_registry(tmp_path, [{
        "forecast_identity": _identity(old), "historical_outcome": 1, "corrected_outcome": 0,
        "historical_forecast_hash": doc["grades"][0]["forecast_hash"], "recall_id": doc["grades"][0]["recall_id"],
        "game_id": old["game_id"], "independent_outcome_nflverse": 0,
        "historical_outcome_reproduced_by_legacy_parser": True,
        "values": [{"game_id": gid, "book_final": y, "nflverse": y} for gid, y in old["revision_outcomes"].items()],
        "verdict": "corrected_outcome_confirmed"}]))
    if tampered:
        entry = revisions[_identity(old)]
        entry[tampered] = {"recall_id": "bad", "historical_forecast_hash": "bad",
                           "independent_outcome_nflverse": 1, "values": []}[tampered]
        with pytest.raises(ValueError, match="source revision does not match"):
            grade_learned_rows(doc, {SIGNAL: [dict(old, y=0)]}, revisions)
        assert json.dumps(doc["grades"], sort_keys=True) == before
        return
    new_game = _row("2026_14_TB_BAL", "2026-12-13T17:00:00Z", 1, player="BLT:D.Henry")
    out = grade_learned_rows(doc, {SIGNAL: [dict(old, y=0), new_game]}, revisions)
    assert out["historical_grades_preserved_after_verified_revision"] == 1
    assert out["graded_pregame_rows"] == 1
    assert json.dumps(doc["grades"][:1], sort_keys=True) == before  # historical grade byte-identical
    assert doc["grades"][0]["outcome"] == 1
    assert doc["grades"][-1]["game_id"] == "2026_14_TB_BAL"
    assert all(g["projection_ready"] is False for g in doc["grades"])


def test_revision_that_disagrees_with_the_rebuilt_book_raises(graded, tmp_path):
    doc, old = graded
    revisions = load_source_revisions(_registry(tmp_path, [{
        "forecast_identity": _identity(old), "historical_outcome": 0, "corrected_outcome": 1,
        "verdict": "corrected_outcome_confirmed"}]))
    with pytest.raises(ValueError, match="source revision does not match"):
        grade_learned_rows(doc, {SIGNAL: [dict(old, y=0)]}, revisions)


def test_only_confirmed_revisions_are_honoured(tmp_path):
    path = _registry(tmp_path, [
        {"forecast_identity": "a", "historical_outcome": 1, "corrected_outcome": 0, "verdict": "corrected_outcome_confirmed"},
        {"forecast_identity": "b", "historical_outcome": 1, "corrected_outcome": 0, "verdict": "unresolved_evidence_disagrees"},
    ])
    assert set(load_source_revisions(path)) == {"a"}
    assert load_source_revisions(tmp_path / "missing.json") == {}
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": "gamebook-source-revision/1", "historical_grades_mutated": True, "entries": []}))
    with pytest.raises(ValueError):
        load_source_revisions(bad)


def test_committed_registry_evidence_is_complete():
    doc = json.loads(REGISTRY.read_text())
    entries = doc["entries"]
    assert doc["projection_ready"] is False and doc["production_weight"] == 0.0
    assert doc["historical_grades_mutated"] is False
    assert len(entries) == doc["counts"]["conflicts"] == 202
    assert len({e["forecast_identity"] for e in entries}) == 202
    for e in entries:
        assert e["verdict"] == "corrected_outcome_confirmed"
        assert e["historical_outcome_reproduced_by_legacy_parser"] is True
        assert e["historical_outcome"] != e["corrected_outcome"] == e["independent_outcome_nflverse"]
        assert all(v["book_final"] == v["nflverse"] for v in e["values"])
        assert e["values"][-1]["game_id"] == e["game_id"] and len(e["values"]) >= 2


def test_duplicate_identity_fails_closed(tmp_path):
    row = {"forecast_identity": "dup", "verdict": "corrected_outcome_confirmed"}
    with pytest.raises(ValueError, match="duplicate source revision identity"):
        load_source_revisions(_registry(tmp_path, [row, row]))


def test_new_book_scope_digest_tracks_input_bytes(tmp_path):
    parsed = tmp_path / "wk14" / "2026_14_MIN_NE" / "parsed"
    parsed.mkdir(parents=True)
    source = parsed / "rushing.csv"
    source.write_text("original")
    before = gamebook_source_digest(tmp_path)
    source.write_text("corrected")
    assert gamebook_source_digest(tmp_path) != before
