import pytest
from engines.sim_v7.calibration_gate import calibration_eligibility, FEATURES

def artifact():
    return dict(engine="current", feature_signature=list(FEATURES),
        market_line_basis="VERIFIED_PREGAME_SPORTSBOOK_SNAPSHOTS",
        holdout_scorecard=dict(exact_engine_full_pipeline=True, phase="test",
            markets={"pass_yds":{"mc_raw":{"n":100,"crps":10,"brier_proxy_line":.25},
            "bias_calibrated":{"n":100,"crps":9,"brier_proxy_line":.24}}}))

@pytest.mark.parametrize("key,value",[("n",99),("n","100"),("n",True),("n",101),
    ("crps",-1),("crps",float("nan")),("crps",float("inf")),("crps","9"),
    ("brier_proxy_line",-1),("brier_proxy_line",float("nan"))])
def test_invalid_holdout_refused(key,value):
    a=artifact()
    a["holdout_scorecard"]["markets"]["pass_yds"]["bias_calibrated"][key]=value
    assert not calibration_eligibility(a,"current")["eligible"]

def test_valid_holdout_admitted():
    assert calibration_eligibility(artifact(),"current")["eligible"]
