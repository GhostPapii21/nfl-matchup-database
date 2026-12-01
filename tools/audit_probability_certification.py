"""Reproducible, fail-closed certification gate for exact current engine.

Do not relabel a historical calibration fit to a different engine or use
implied prices in place of sealed outcome labels.
"""
from __future__ import annotations
import argparse,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from engines.sim_v7.calibration_gate import calibration_eligibility
from engines.sim_v7.engine import ENGINE_VERSION

def audit(model:dict,calibration:dict,reference:dict)->dict:
    if model.get("meta",{}).get("engine")!=ENGINE_VERSION:
        raise ValueError("actual model engine does not match running code")
    gate=calibration_eligibility(calibration,ENGINE_VERSION,
          kickoff_utc="2026-12-01T01:15:00Z")
    observation_is_book_verified=(reference.get("official_book_lock") is True
       and bool(reference.get("book_quote_timestamp_utc")))
    model_gate=(model.get("meta") or {}).get("probability_calibration_gate") or {}
    passed=bool(gate.get("eligible") and model_gate.get("eligible") and observation_is_book_verified)
    reasons=list(gate.get("reasons") or [])
    if not model_gate.get("eligible"):
        reasons.append("ACTUAL_SIM_OUTPUT_NOT_CALIBRATION_ELIGIBLE")
    if not observation_is_book_verified:
        reasons.append("NOT_DIRECT_BOOK_QUOTES_OR_UNVERIFIED_LAST_UPDATE")
    return {"schema":"CAR_TB_calibration_certification_audit/1",
            "engine":ENGINE_VERSION,"certified":passed,
            "model_holdout_eligible":bool(gate.get("eligible")),
            "direct_book_quote_verified":observation_is_book_verified,
            "production_betting_allowed":False,"reasons":sorted(set(reasons)),
            "historical_artifact_engine":calibration.get("engine"),
            "markets":gate.get("market_eligibility",{})}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--calibration",type=Path,default=Path("engines/sim_v7/calibration_v7.json"))
    p.add_argument("--market-lock",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(argv)
    doc=audit(json.loads(a.model.read_text()),json.loads(a.calibration.read_text()),
              json.loads(a.market_lock.read_text()))
    doc["created_at_utc"]=datetime.now(timezone.utc).isoformat()
    doc["calibration_artifact_sha256"]=hashlib.sha256(a.calibration.read_bytes()).hexdigest()
    doc["model_artifact_sha256"]=hashlib.sha256(a.model.read_bytes()).hexdigest()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")
    print("CALIBRATION_CERTIFICATION_AUDIT "+json.dumps(doc,separators=(",",":"),default=str))
    return 0 # Audit ran successfully even when an eligibility gate is REFUSED.
if __name__=="__main__":
    raise SystemExit(main())
