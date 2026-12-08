"""One-trigger acceptance fails on omitted FTN, NGS, QB response or board prices."""
import copy,json
from pathlib import Path
from tools.verify_game_orchestra import evaluate
from tools.finalize_sunday_orchestra import audit

def _doc():
    # This test uses real tiny fixture built by a game smoke? Avoid network:
    # only test negative behavior with intentionally incomplete metadata.
    return {"meta":{"game":{"game_id":"G","home":"A","away":"B",
                            "starter_qbs":{"A":"QB A","B":"QB B"}}},
            "records":[],"residual_records":[]}

def test_missing_ftn_and_ngs_rejected():
    r=evaluate(_doc())
    assert not r["all_modules_triggered"]
    assert "ftn_blitz_read_checkdowns" in r["not_executed"]
    assert "ngs_receivers_routes" in r["not_executed"]
    assert "qb_contact_target_response" in r["not_executed"]
    assert "simulation_three_methods" in r["not_executed"]

def test_slate_with_missing_game_is_not_green(tmp_path):
    out=audit(tmp_path,["2026_12_SEA_SF","2026_12_NO_CIN"])
    assert not out["all_games_executed"]
    assert out["games_with_all_modules_triggered"]==0
    assert all(x["result"]=="FAILED_MISSING_GAME_OUTPUT" for x in out["game_receipts"])

def test_game_id_mismatch_rejected(tmp_path):
    p=tmp_path/"2026_12_SEA_SF.sim_v7.json"
    p.write_text(json.dumps({"meta":{"game":{"game_id":"2026_12_NO_CIN"}}}))
    v=audit(tmp_path,["2026_12_SEA_SF"])
    assert v["game_receipts"][0]["result"]=="FAILED_GAME_ID_MISMATCH"

def test_duplicate_game_is_rejected(tmp_path):
    import pytest
    with pytest.raises(ValueError,match="duplicate"):
        audit(tmp_path,["X","X"])
