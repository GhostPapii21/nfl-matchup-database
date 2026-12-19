import pytest
from packet_diagnosis import diagnose

def row(metric, forecast, actual):
    return {"game_id":"2026_14_A_B","team":"A","player":"A.Smith","kind":"player_projection",
            "source_class":"original_packet_engine_projection","market_type":metric,
            "forecast":forecast,"actual":actual,"grade_id":metric}

def test_midpoint_conserves_signed_error():
    data = [row("receiving_yards", 30, 84), row("targets", 5, 7)]
    d = diagnose(data)["games"][0]["all_rows"][0]
    assert (d["opportunity_component"],d["yards_per_opportunity_component"]) == (18,36)
    assert d["signed_error"] == 54

def test_unknown_opportunity_stays_unknown():
    d = diagnose([row("receiving_yards",30,0),row("targets",5,0)])
    r = d["games"][0]["all_rows"][0]
    assert r["opportunity_component"] is None
    assert r["arithmetic_class"] == "not_identifiable"

def test_ambiguous_player_rows_refused():
    with pytest.raises(ValueError,match="ambiguous"):
        diagnose([row("receiving_yards",30,84),row("receiving_yards",31,84)])
