"""Strict prospective probability lock and independent outcomes, no contamination."""
import json
from datetime import datetime,timezone
import numpy as np
import pytest
from engines.sim_v7.prospective import freeze, score, threshold_probs



def _official(tmp_path):
    import hashlib
    p=tmp_path/"official_gamebook.pdf"
    p.write_bytes(b"independent NFL Gamebook fixture")
    return {"source_url":"https://static.clubs.nfl.com/gamebook/sample.pdf",
            "source_file_path":str(p),
            "source_document_sha256":hashlib.sha256(p.read_bytes()).hexdigest()}

def _sim(tmp_path):
    p=tmp_path/"sim.json"
    rows=[]
    for method in ("mc","bias","gr"):
        rows.append({"game_id":"2026_12_NO_CIN","method":method,
                     "scenario":"unconditional","execution_status":"OK",
                     "player_id":"p1","player_name":"Player",
                     "market":"rec_yds","audit_threshold_probabilities":[
                         {"event":"stat_gte_threshold","threshold":80,
                          "probability":.55,"draw_count":2000}]})
    p.write_text(json.dumps({"meta":{"engine":"sim_v7.3.0-opportunity-last5",
                                      "game":{"cutoff":"2026-11-24"}},
                             "unconditional_records":rows}))
    return p


def test_actual_draws_required_and_no_proxies():
    assert threshold_probs("rec_yds",np.array([0,79,80,120]))[2]["probability"] == .5
    assert threshold_probs("unknown",np.array([1,2]))==[]
    with pytest.raises(ValueError):threshold_probs("rec_yds",np.array([float("nan")]))


def test_freeze_is_immutable_and_requires_pregame_timestamps(tmp_path):
    p=_sim(tmp_path)
    dest=tmp_path/"lock.json"
    d=freeze(p,"2026-11-29T18:00:00Z","2026-11-28T22:00:00Z","abc123",dest)
    assert len(d["forecast_rows"])==3
    assert d["research_only"] and d["calibrated"] is False
    with pytest.raises(FileExistsError):
        freeze(p,"2026-11-29T18:00:00Z","2026-11-28T22:00:00Z","abc123",dest)
    with pytest.raises(ValueError):
        freeze(p,"2026-11-29T18:00:00Z","2026-11-29T19:00:00Z","abc123",tmp_path/"late.json")


def test_future_results_are_scored_without_training_or_eligibility_guess(tmp_path):
    p=_sim(tmp_path)
    lock=tmp_path/"lock.json"
    freeze(p,"2026-11-29T18:00:00Z","2026-11-28T22:00:00Z","a",lock)
    outcomes=tmp_path/"truth.json"
    truth={"game_id":"2026_12_NO_CIN","game_completed_utc":"2026-11-29T22:00:00Z",
           "outcome_retrieved_utc":"2026-11-29T23:00:00Z",
           "official_source":"NFL_GAMEBOOK","player_stats":{"p1":{"rec_yds":85}}}
    truth.update(_official(tmp_path))
    outcomes.write_text(json.dumps(truth))
    scored=score(lock,outcomes,tmp_path/"scored.json")
    assert scored["n_events_scored"]==3
    assert scored["brier_descriptive"]==.2025
    assert scored["certifies_calibration"] is False
    assert all(v["hit"]==1 for v in scored["events"])
    with pytest.raises(FileExistsError):
        score(lock,outcomes,tmp_path/"scored.json")


def test_no_lookahead_or_improper_source(tmp_path):
    p=_sim(tmp_path);lock=tmp_path/"lock.json"
    freeze(p,"2026-11-29T18:00:00Z","2026-11-28T22:00:00Z","a",lock)
    bad={"game_id":"2026_12_NO_CIN","game_completed_utc":"2026-11-29T22:00:00Z",
         "outcome_retrieved_utc":"2026-11-29T21:00:00Z",
         "official_source":"NFL_PBP_VERIFIED","player_stats":{"p1":{"rec_yds":85}}}
    outcomes=tmp_path/"outcomes.json"
    bad.update(_official(tmp_path))
    outcomes.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        score(lock,outcomes,tmp_path/"s1.json")
    bad["outcome_retrieved_utc"]="2026-11-29T23:00:00Z"
    bad["official_source"]="SYNTHETIC"
    outcomes.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        score(lock,outcomes,tmp_path/"s2.json")


def test_missing_player_not_falsely_scored_zero(tmp_path):
    p=_sim(tmp_path);lock=tmp_path/"lock.json"
    freeze(p,"2026-11-29T18:00:00Z","2026-11-28T22:00:00Z","a",lock)
    truth={"game_id":"2026_12_NO_CIN","game_completed_utc":"2026-11-29T22:00:00Z",
           "outcome_retrieved_utc":"2026-11-29T23:00:00Z",
           "official_source":"NFL_GAMEBOOK","player_stats":{"different":{"rec_yds":0}}}
    truth.update(_official(tmp_path))
    outcomes=tmp_path/"truth.json";outcomes.write_text(json.dumps(truth))
    with pytest.raises(ValueError):
        score(lock,outcomes,tmp_path/"graded.json")


def test_no_official_source_document_is_rejected(tmp_path):
    p=_sim(tmp_path);lock=tmp_path/"lock.json"
    freeze(p,"2026-11-29T18:00:00Z","2026-11-28T22:00:00Z","a",lock)
    truth={"game_id":"2026_12_NO_CIN",
           "game_completed_utc":"2026-11-29T22:00:00Z",
           "outcome_retrieved_utc":"2026-11-29T23:00:00Z",
           "official_source":"NFL_GAMEBOOK",
           "player_stats":{"p1":{"rec_yds":85}}}
    o=tmp_path/"truth.json";o.write_text(json.dumps(truth))
    with pytest.raises(ValueError):score(lock,o,tmp_path/"no_source.json")
    truth.update(_official(tmp_path))
    truth["source_document_sha256"]="0"*64
    o.write_text(json.dumps(truth))
    with pytest.raises(ValueError):score(lock,o,tmp_path/"bad_hash.json")
