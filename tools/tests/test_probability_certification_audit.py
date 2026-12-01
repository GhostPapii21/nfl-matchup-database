import pytest
from engines.sim_v7.engine import ENGINE_VERSION
from tools.audit_probability_certification import audit

def test_old_engine_never_certifies_even_with_markets():
    model={"meta":{"engine":ENGINE_VERSION,"probability_calibration_gate":{"eligible":False}}}
    old={"engine":"sim_v7.0.0","feature_signature":[],
         "market_line_basis":"VERIFIED_PREGAME_SPORTSBOOK_SNAPSHOTS",
         "holdout_scorecard":{"exact_engine_full_pipeline":False,"phase":"test","markets":{}}}
    q={"official_book_lock":False,"book_quote_timestamp_utc":None}
    a=audit(model,old,q)
    assert a["certified"] is False
    assert a["model_holdout_eligible"] is False
    assert "ENGINE_VERSION_MISMATCH" in a["reasons"]
    assert "NOT_DIRECT_BOOK_QUOTES_OR_UNVERIFIED_LAST_UPDATE" in a["reasons"]

def test_reject_mislabeled_runtime():
    with pytest.raises(ValueError,match="actual model engine"):
        audit({"meta":{"engine":"old"}},{"engine":"old"},{"official_book_lock":False})
