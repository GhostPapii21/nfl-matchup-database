import json
from pathlib import Path
import pytest
from tools.research_probability_audit import audit

LOCK=Path("research/market_locks/2026-11-30_CAR_TB_last_observed_reference.json")
CALIB=Path("engines/sim_v7/calibration_v7.json")

def test_latest_engine_cannot_inherit_old_calibration():
    report=audit(json.loads(LOCK.read_text()),json.loads(CALIB.read_text()))
    assert report["calibration_eligibility"]["eligible"] is False
    assert "ENGINE_VERSION_MISMATCH" in report["calibration_eligibility"]["reasons"]
    assert report["book_current_verified"] is False
    assert report["projection_ready"] is False
    assert len(report["quotes"])==45

def test_de_vig_math_and_no_bet_promotion():
    report=audit(json.loads(LOCK.read_text()),None)
    x=next(r for r in report["quotes"] if r["no_vig_over"] is not None)
    assert x["no_vig_over"]+x["no_vig_under"]==pytest.approx(1)
    assert x["model_calibrated"] is False
    assert x["price_is_current_verified"] is False

def test_bad_lock_refused():
    lock=json.loads(LOCK.read_text())
    lock["official_book_lock"]=True
    with pytest.raises(ValueError):
        audit(lock,None)
