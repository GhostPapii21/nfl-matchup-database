"""Missing-source inventory must never promote stale calibration to probability ready."""
from pathlib import Path
import json

from tools.audit_missing_feeds import summarize


def test_missing_feed_audit_differentiates_source_status(tmp_path):
    doc={"meta":{
        "status":"RESEARCH_ONLY_NOT_PROJECTION_READY",
        "game":{"cutoff":"2026-11-24"},
        "probability_calibration_gate":{"eligible":False,"artifact_engine":"sim_v7.0.0",
            "reasons":["ENGINE_VERSION_MISMATCH"]},
        "orchestrator_trigger":{"teams":{
            "NO":{"checks":{"qb_ngs_time_to_throw":{"status":"AVAILABLE"},
                            "verified_official_inactives":{"status":"MISSING"}}},
            "CIN":{"checks":{"qb_ngs_time_to_throw":{"status":"AVAILABLE"},
                             "verified_official_inactives":{"status":"MISSING"}}}}},
        "advanced_scouting":{"NO":{
            "qb":{"ngs":{"status":"MEASURED_HISTORICAL","latest_week":7},
                  "pff":{"status":"MISSING_LICENSED_EXPORT"}},
            "pass_protection":{"status":"MISSING_LICENSED_EXPORT"},
            "sharp_public_2026_offense":{"status":"MEASURED_PUBLIC_2026"},
            "personnel":{"status":"MEASURED_CURRENT_2026_WITH_2025_DEFENSE_RESPONSE"},
            "receivers":{"wr1":{"ngs":{"status":"MEASURED_HISTORICAL","latest_week":9},
                                "pff":{"status":"MISSING_LICENSED_EXPORT"}}}},
         "CIN":{
            "qb":{"ngs":{"status":"MEASURED_HISTORICAL","latest_week":8},
                  "pff":{"status":"MISSING_LICENSED_EXPORT"}},
            "pass_protection":{"status":"MISSING_LICENSED_EXPORT"},
            "sharp_public_2026_offense":{"status":"MEASURED_PUBLIC_2026"},
            "personnel":{"status":"MEASURED_CURRENT_2026_WITH_2025_DEFENSE_RESPONSE"},
            "receivers":{}}}}}
    (tmp_path/"2026_12_NO_CIN.sim_v7.json").write_text(json.dumps(doc))
    weather={"refreshed":0,"games":[{"game_id":"2026_12_NO_CIN",
                                     "status":"REFUSED","reason":"upstream unavailable"}]}
    out=summarize(tmp_path,["2026_12_NO_CIN"],weather)
    assert out["captured_games"]==1
    assert not out["probability_ready"]
    assert out["checks"]["verified_official_inactives"]["missing"]==2
    assert out["providers"]["pff_offensive_line"]["missing"]==2
    assert out["providers"]["ngs_qb"]["historical"]==2
    assert out["providers"]["sharp_2026"]["available"]==2
    assert out["weather_refresh"]["missing"][0]["status"]=="REFUSED"


def test_missing_game_is_not_a_pass(tmp_path):
    out=summarize(tmp_path,["missing"],None)
    assert out["missing_games"]==["missing"]
    assert out["captured_games"]==0
    assert out["probability_ready"] is False
