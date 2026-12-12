import copy
import pytest
from engines.autonomous_learning import freeze, grade, devig

def fixture():
    return dict(game_id="g",market_id="m",kickoff="2026-01-01T18:00:00Z",
        forecast_at="2026-01-01T17:00:00Z",p=.6,baseline_p=.5,
        features=[dict(observed_at="2026-01-01T16:00:00Z",source_hash="abc")],
        quotes=[dict(market_id="m",observed_at="2026-01-01T16:00:00Z",american=-110)])

def test_grade():
    f=fixture()
    g=grade(f,dict(forecast_hash=freeze(f),observed_at="2026-01-01T22:00:00Z",outcome=1))
    assert g["brier_delta"] < 0
    assert g["expected_roi"] == pytest.approx(.6*(1+100/110)-1)
    assert g["projection_ready"] is False

def test_late_quote():
    f=fixture()
    f["quotes"][0]["observed_at"]=f["kickoff"]
    with pytest.raises(ValueError): freeze(f)

def test_wrong_market():
    f=fixture()
    f["quotes"][0]["market_id"]="other"
    with pytest.raises(ValueError): freeze(f)

def test_devig():
    assert devig(-110,-110)==pytest.approx(.5)
