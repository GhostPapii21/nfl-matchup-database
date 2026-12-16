"""Week 14 original-forecast grades: provenance, unique ids and idempotent ledger reconciliation. Research only."""
import json
from pathlib import Path

from engines.learning_memory import load
from research.week14_p2_native_grading import reconcile_ledger as R

ROOT = Path(__file__).resolve().parents[1]
SUP = json.loads((ROOT / "research/week14_p2_native_grading/supplement.json").read_text())


def test_every_original_packet_was_pushed_before_kickoff():
    games = SUP["games"]
    assert len(games) == 15
    assert all(g["generated_before_kickoff"] and g["pushed_before_kickoff"] for g in games)
    assert [g["game_id"] for g in games if g["execution_class"] == "official_100k_sim_executed"] == ["2026_14_MIN_NE"]
    assert SUP["projection_ready"] is False and SUP["production_weight"] == 0.0


def test_records_have_unique_ids_and_reconcile_idempotently(tmp_path):
    recs = R.records()
    assert len({r["grade_id"] for r in recs}) == len(recs)
    assert all(r["projection_ready"] is False and r["production_weight"] == 0.0 for r in recs)
    ledger = tmp_path / "ledger.json"
    R.main(["--ledger", str(ledger), "--receipt", str(tmp_path / "r1.json")])
    first = ledger.read_text()
    R.main(["--ledger", str(ledger), "--receipt", str(tmp_path / "r2.json")])
    assert ledger.read_text() == first
    r2 = json.loads((tmp_path / "r2.json").read_text())
    assert r2["added"] == 0 and r2["already_present"] == len(recs) and r2["learning_complete_marked"] == 0
    assert load(ledger)["grades"] == []


def test_refuses_the_shared_ledger(tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        R.main(["--ledger", str(ROOT / "research/learning_memory/ledger.json"), "--receipt", str(tmp_path / "r.json")])
