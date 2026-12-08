"""Independent game-cluster probability evaluation never refits on truth."""
import json
import pytest
from engines.sim_v7.prospective_reliability import evaluate


def _score(tmp_path,game,p,y,method="mc"):
    path=tmp_path/(game+".json")
    path.write_text(json.dumps({
       "schema":"sim-v73-prospective-scored/1","certifies_calibration":False,
       "game_id":game,"lock_sha256":"f"*64,"outcome_sha256":"a"*64,
       "events":[{"game_id":game,"market":"rec_yds","threshold":80,
                  "method":method,"player_id":"p1",
                  "probability":p,"hit":y,"brier":(p-y)**2}]}))
    return path


def test_one_game_cannot_certify_probability_calibration(tmp_path):
    p=_score(tmp_path,"GAME1",.8,1)
    r=evaluate([p])
    assert r["unique_games"]==1
    card=r["market_threshold_cards"][0]
    assert card["sample_gate"].startswith("INSUFFICIENT")
    assert card["brier_game_bootstrap_95"] is None
    assert card["certifies_calibration"] is False


def test_multiple_games_have_cluster_bootstrap_and_logloss(tmp_path):
    a=_score(tmp_path,"A",.8,1)
    b=_score(tmp_path,"B",.4,0)
    r=evaluate([a,b],min_games=2,min_events=2,baseline={"rec_yds|80":.5})
    c=r["market_threshold_cards"][0]
    assert abs(c["brier"]-.1)<1e-6
    assert c["independent_games"]==2 and c["events"]==2
    assert c["baseline_brier"]==.25 and c["beats_pretrained_baseline"]
    assert c["brier_game_bootstrap_95"]==[.04,.16]
    assert c["sample_gate"]=="ENOUGH_TO_REPORT"
    assert r["recalibration_fitted"] is False


def test_duplicate_games_and_bad_scorecard_rejected(tmp_path):
    a=_score(tmp_path,"A",.8,1)
    with pytest.raises(ValueError):evaluate([a,a])
    d=json.loads(a.read_text());d["certifies_calibration"]=True
    a.write_text(json.dumps(d))
    with pytest.raises(ValueError):evaluate([a])


def test_unseen_requirements_do_not_become_certified_on_override(tmp_path):
    a=_score(tmp_path,"A",.1,1)
    r=evaluate([a],min_games=1,min_events=1)
    assert r["market_threshold_cards"][0]["sample_gate"]=="ENOUGH_TO_REPORT"
    assert r["market_threshold_cards"][0]["certifies_calibration"] is False
