"""NGS route context explicitly refuses unsupported route/defender assignments."""
import json
from pathlib import Path
from engines.sim_v7.ngs_route_matchups import build,markdown


def _board():
    return json.loads((Path(__file__).resolve().parents[3] /
                       "dashboard/data/2026_12_SEA_SF.json").read_text())


def test_sea_sf_route_data_is_measured_but_assignment_unknown():
    r=build(_board())
    assert r["ngs_public_max_week"]<=9
    assert not r["measured_receiver_defender_assignments_available"]
    sea=r["teams"]["SEA"]
    jsn=next(x for x in sea["receivers"] if x["player"]=="Jaxon Smith-Njigba")
    assert jsn["ngs_weeks_available"]>=4
    assert jsn["ngs_avg_intended_air_yards_last5"]>7
    assert jsn["ngs_avg_separation_yards_last5"]>0
    assert jsn["routes_run_by_type"]=="UNAVAILABLE"
    assert jsn["cornerback_assignment"]=="UNAVAILABLE"
    assert jsn["route_based_yards_multiplier"] is None
    assert len(jsn["likely_defender_candidates_not_confirmed"])>0
    assert all(x["field_side"]=="UNKNOWN" for x in jsn["likely_defender_candidates_not_confirmed"])


def test_route_report_never_invents_side():
    text=markdown(build(_board()))
    assert "assigned CB/safety=UNAVAILABLE" in text
    assert "not confirmed matchups" in text
    assert "depth bands" in text
