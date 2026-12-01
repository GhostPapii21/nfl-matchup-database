"""Research-only book implied probabilities and exact-engine holdout certification.

Quotes are *observations* and NEVER labels for fitting a calibration curve.
A two-sided book margin can be removed mathematically, but the resulting fair
book probability does not validate any simulation probability.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from engines.sim_v7 import calibration_gate as CG
from engines.sim_v7 import engine as E

def audit(lock:dict,calib:dict|None):
    if lock.get("schema")!="car-tb-research-price-freeze/1" or lock.get("official_book_lock") is not False:
        raise ValueError("unrecognized or purportedly authenticated price reference")
    eligible=CG.calibration_eligibility(calib,E.ENGINE_VERSION)
    out=[]
    for q in lock.get("quoted_props") or []:
        i=q.get("over_raw_implied")
        u=q.get("under_raw_implied")
        nv=q.get("no_vig_over")
        if i is not None and u is not None:
            if not 0 < i < 1 or not 0 < u < 1 or abs(nv-i/(i+u))>1e-8:
                raise ValueError("invalid no-vig probability or bookmaker arithmetic")
        out.append({"player":q.get("player"),"market":q.get("market"),"book":q.get("book"),
                    "line":q.get("line"),"over_implied":i,"under_implied":u,
                    "no_vig_over":nv,"no_vig_under":(1-nv if nv is not None else None),
                    "price_is_current_verified":False,"model_calibrated":False})
    return {"schema":"monday-calibration-evidence-audit/1","game_id":lock["game_id"],
            "current_engine":E.ENGINE_VERSION,"required_market_line_basis":"VERIFIED_PREGAME_SPORTSBOOK_SNAPSHOTS",
            "calibration_eligibility":eligible,"historical_test_source":"EXACT_ENGINE_SEALED_HOLDOUT_REQUIRED",
            "book_prices_not_model_outcomes":True,"book_current_verified":False,
            "model_calibrated":False,"projection_ready":False,
            "quotes":out}
def main(argv=None):
    a=argparse.ArgumentParser()
    a.add_argument("--lock",type=Path,required=True)
    a.add_argument("--calibration",type=Path,required=True)
    a.add_argument("--out",type=Path,required=True)
    args=a.parse_args(argv)
    lock=json.loads(args.lock.read_text())
    calib=json.loads(args.calibration.read_text()) if args.calibration.exists() else None
    result=audit(lock,calib)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("PROBABILITY_CALIBRATION_GATE "+json.dumps({"engine":result["current_engine"],
        "eligible":result["calibration_eligibility"]["eligible"],
        "reasons":result["calibration_eligibility"]["reasons"],
        "reference_lines":len(result["quotes"]),"book_current_verified":False,
        "projection_ready":False},separators=(",",":")))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
