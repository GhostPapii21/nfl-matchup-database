"""No winning ticket or legacy grade may certify a changed engine."""
from tools.audit_current_engine_calibration import audit, read_engine

def test_certification_stays_refused_for_old_calibration():
    out=audit()
    assert out["current_engine"]==read_engine()
    assert out["current_engine"]!=out["historical_calibration_engine"]
    assert out["complete_grades_with_evidence"]==29
    assert out["summary_only_game_grades"]==9
    assert out["distinct_graded_games"]==38
    assert out["legacy_market_scorecards"]==12
    assert out["legacy_markets_passing_both_scores_at_min_100"]==2
    assert out["certification_status"]=="REFUSED_CERTIFICATION"
    assert out["betting_probability_validated"] is False
    assert out["production_betting_enabled"] is False
    assert all(x["current_version_certified"] is False
               for x in out["market_diagnostics"].values())
    assert "NO_SEALED_EXACT_VERSION_FULL_PIPELINE_OUT_OF_TIME_TEST" in out["reasons"]
