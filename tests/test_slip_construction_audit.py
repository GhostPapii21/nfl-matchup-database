import pytest
from engines.slip_construction_audit import audit, joint_frequency, learning_records

def slip():
    return {"id":"s1","placed_at":"2026-12-01T12:00:00Z","settled_at":"2026-12-01T22:00:00Z","legs":[{"event_id":"g","player_id":"p","market":"rush","direction":"over","line":100,"median":80,"p25":60,"p75":105,"actual":90,"probability":0.3,"result":"loss","forecast_at":"2026-12-01T11:00:00Z","kickoff":"2026-12-01T18:00:00Z"}]}

def test_reach():
    r=audit([slip()])
    assert r["rows"][0]["flags"]==["over_reach_vs_projection"]
    assert r["attribution_fraction"]=={"structure_signal":1}
    assert not r["causal_attribution"]
    assert next(learning_records(r,slip()["settled_at"]))["projection_weight_updates"] is False

def test_joint():
    assert joint_frequency([[True,True],[False,False]])["joint_frequency"]==0.5
    with pytest.raises(ValueError):
        joint_frequency([[True],[True,False]])

def test_chronology():
    s=slip()
    s["legs"][0]["forecast_at"]="2026-12-01T13:00:00Z"
    with pytest.raises(ValueError):
        audit([s])

def test_void():
    s=slip()
    s["legs"][0]["result"]="void"
    assert audit([s])["rows"][0]["outcome"]=="void"

def test_duplicate():
    with pytest.raises(ValueError):
        audit([slip(),slip()])
