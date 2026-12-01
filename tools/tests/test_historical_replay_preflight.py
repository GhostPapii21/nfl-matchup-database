"""Protect V7.3.3 historical replays against game-date leakage."""
import json
from tools import historical_replay_preflight as H

def test_engine_version_and_inventory():
    assert H.extract_engine_version()=="sim_v7.3.3-target-tilt-guard"
    a=H.audit()
    assert a["grades_in_inventory"]==38
    assert a["complete_grades"]==29
    assert a["summary_only"]==9
    assert set(a["years"])=={"2024","2025","2026"}
    assert len(a["board_audits"])==38
    assert a["certification_status"]=="NOT_CERTIFIED_UNTIL_CHRONOLOGICAL_HOLDOUT"

def test_history_game_ids_and_missing_board():
    assert H.game_id_season("2026_12_CAR_TB")==2026
    assert H.game_id_season("2024_01_KC_BAL")==2024
    assert H.game_id_season("random")==None
    x=H.historical_board_audit("2024_01_KC_BAL")
    if x["board_status"]!="MISSING":
        assert x["pregame_snapshot_certified"] is False

def test_postgame_current_board_cannot_be_certified():
    x=H.historical_board_audit("2026_12_CAR_TB")
    assert x["game_date"]=="2026-11-30"
    assert x["pregame_snapshot_certified"] is False
    assert x["book_quote_individual_last_update_certified"] is False
    assert x["postgame_result_field_present"] is True

def test_source_manifest_gates_by_real_file():
    a=H.run_source_audit()
    assert len(a)>=10
    assert a["pbp_2024"]["status"] in ("MISSING","PRESENT_NOT_MANIFESTED","HASH_VERIFIED","HASH_MISMATCH")
    for name,v in a.items():
        if v["status"]=="HASH_VERIFIED":
            assert v["sha256"]==v["manifest_sha256"]
        if v["status"]=="MISSING":
            assert v["manifest_hash_verified"] is False
