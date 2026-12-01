"""Only current-engine, pregame-cutoff exact probabilities qualify."""
import pytest
from engines.sim_v7.engine import ENGINE_VERSION
from tools.score_chronological_calibration import evaluate, fit_isotonic, predict_isotonic

def doc(game,season,prob=.6,outcome=1):
    return {"schema":"v733_historical_replay_research/1","game_id":game,
        "model_engine":ENGINE_VERSION,"source_cutoff":f"{season}-10-01",
        "board_predated_game":True,"calibration_certified":False,
        "price_baseline_certified":False,
        "records":[{"game_id":game,"season":season,"method":"mc","market":"rec_yds",
                    "line":39.5,"raw_p_over":prob,"actual_over":outcome,
                    "prediction_source_cutoff":f"{season}-10-01"}]}

def test_unsealed_insufficient_sample_is_not_certified():
    ds=[doc("2024_04_KC_BAL",2024),doc("2025_04_KC_BAL",2025),doc("2026_04_KC_BAL",2026)]
    out=evaluate(ds)
    assert out["game_count"]==3
    assert out["betting_probabilities_certified"] is False
    assert out["certified_markets"]==[]
    assert out["markets"]["rec_yds:mc"]["status"]=="INSUFFICIENT_CHRONOLOGICAL_OBSERVATIONS"

def test_blocks_future_source_and_wrong_engine():
    x=doc("2026_04_KC_BAL",2026)
    x["board_predated_game"]=False
    with pytest.raises(ValueError,match="MISSING_PREKICKOFF_PROVENANCE"):
        evaluate([x])
    x=doc("2026_04_KC_BAL",2026)
    x["model_engine"]="sim_v7.0.0"
    with pytest.raises(ValueError,match="ENGINE_VERSION_MISMATCH"):
        evaluate([x])

def test_rejects_duplicate_game_and_bad_probabilities():
    x=doc("2024_04_KC_BAL",2024)
    with pytest.raises(ValueError,match="DUPLICATE_GAME_REPLAY"):
        evaluate([x,x])
    x["records"][0]["raw_p_over"]=1.1
    with pytest.raises(ValueError,match="INVALID_BINARY_PROBABILITY"):
        evaluate([x])

def test_isotonic_monotonic_on_synthetic_training():
    examples=[{"raw_p_over":p,"actual_over":y} for p,y in
        [(0.1,0),(0.1,0),(0.25,1),(0.25,0),(0.5,0),(0.7,1),(0.8,1)]]
    bins=fit_isotonic(examples)
    vals=[predict_isotonic(p/100,bins) for p in range(1,99)]
    assert all(vals[i]<=vals[i+1]+1e-10 for i in range(len(vals)-1))
