"""engines.sim_v7.receiver_breakdown.emit never raises and always writes its status file."""
import json

from engines.sim_v7 import receiver_breakdown as RB


def test_emit_bad_doc_fails_soft(tmp_path, monkeypatch):
    monkeypatch.setenv("RECEIVER_BREAKDOWN_FETCH", "0")       # offline: no downloads in tests
    res = RB.emit({"meta": {"game": {"game_id": "2026_99_XX_YY"}}}, str(tmp_path))
    assert res["status"] == "FAILED" and res["files"] == [] and res["markdown"] == ""
    st = json.loads((tmp_path / "2026_99_XX_YY.receiver_breakdown.status.json").read_text())
    assert st["status"] == "FAILED" and st["projection_ready"] is False


def test_emit_missing_meta_does_not_raise(tmp_path):
    assert RB.emit({}, str(tmp_path))["status"] == "FAILED"


def test_sim_by_player_prefers_mc():
    doc = {"unconditional_records": [
        {"market": "rec_yds", "player_id": "p1", "method": "copula", "distribution": {"median": 1}},
        {"market": "rec_yds", "player_id": "p1", "method": "mc", "distribution": {"median": 2}},
        {"market": "rush_yds", "player_id": "p2", "method": "mc", "distribution": {"median": 3}}]}
    s = RB._sim_by_player(doc)
    assert list(s) == ["p1"] and s["p1"]["method"] == "mc"
