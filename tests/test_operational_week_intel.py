import json

from dashboard import operational_status as op


def test_kickoff_asof_is_descriptive_not_verified(tmp_path):
    game = "2026_15_BAL_PIT"
    kickoff = "2026-12-20T18:00:00Z"
    doc = {"schema":"week-intel/1","status":"RESEARCH_ONLY_NOT_BETTING_ADVICE",
           "game":{"game_id":game,"season":2026,"week":15,"away":"BAL","home":"PIT",
                   "kickoff_utc":kickoff,"final":False},
           "as_of_utc":kickoff,"generated_utc":"2026-12-20T13:09:48Z",
           "market_snapshot":{},"recall":{},"provenance":{},"missing_sources":[],
           "leakage":{"pass":True,"target_game_used":False,"games_final_after_as_of":[]},
           "teams":{team:{"side":side,"opponent":opp,"scoring":{"windows":{"last5":{"n":5}}}}
                    for team,side,opp in (("BAL","away","PIT"),("PIT","home","BAL"))}}
    artifact = tmp_path / f"{game}.json"
    artifact.write_text(json.dumps(doc))
    out = op._descriptive_week_intel(artifact,game,op._stamp(kickoff))
    assert out["status"] == "COLLECTED_DESCRIPTIVE_ONLY"
    assert "later than artifact generation" in out["reason"]
    assert out["freshness_verified"] is False
    assert op._descriptive_week_intel(artifact,game,op._stamp("2026-12-20T19:00:00Z"))["status"] == "REFUSED"
    doc["leakage"]["games_final_after_as_of"] = ["future"]
    artifact.write_text(json.dumps(doc))
    assert op._descriptive_week_intel(artifact,game)["status"] == "REFUSED"
