"""Strict chronological calibration evidence from ACTUAL historical replay rows.

Inputs must be output by the current engine, have pregame board dates and
unconditional simulation probabilities at the exact line. Never treat this
scorer, the game grades, or current bookmaker prices as proof of profitability.
"""
from __future__ import annotations
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from engines.sim_v7.engine import ENGINE_VERSION

MIN_TRAIN=100
MIN_VALIDATION=100
MIN_TEST=300
MIN_TEST_GAMES=30

def brier(rows,key="raw_p_over"):
    return sum((z[key]-z["actual_over"])**2 for z in rows)/len(rows)

def logloss(rows,key="raw_p_over"):
    return -sum(z["actual_over"]*math.log(max(1e-6,min(1-1e-6,z[key])))+
          (1-z["actual_over"])*math.log(max(1e-6,min(1-1e-6,1-z[key])))
          for z in rows)/len(rows)

def fit_isotonic(rows):
    """PAVA on sorted p, including equal p as one aggregated block."""
    bins=defaultdict(list)
    for x in rows:bins[round(x["raw_p_over"],8)].append(x["actual_over"])
    blocks=[]
    for p,ys in sorted(bins.items()):
        blocks.append([p,p,float(sum(ys)),len(ys)])
        while len(blocks)>=2:
            a,c=blocks[-2:]
            if a[2]/a[3]<=c[2]/c[3]:break
            blocks[-2:]=[[a[0],c[1],a[2]+c[2],a[3]+c[3]]]
    return [{"p_min":a,"p_max":b,"posterior_rate":(s+1)/(n+2),"n":n} for a,b,s,n in blocks]

def predict_isotonic(p,blocks):
    if not blocks:return p
    if p<=blocks[0]["p_max"]:return blocks[0]["posterior_rate"]
    for a,b in zip(blocks,blocks[1:]):
        if p<=b["p_max"]:
            return b["posterior_rate"]
    return blocks[-1]["posterior_rate"]

def validate_records(records):
    ids={}
    for x in records:
        if x.get("model_engine")!=ENGINE_VERSION:raise ValueError("ENGINE_VERSION_MISMATCH")
        if x.get("price_baseline_certified") is True:raise ValueError("unexpected source certification")
        gid=x.get("game_id");cutoff=x.get("source_cutoff")
        if not gid or not cutoff or not x.get("board_predated_game"):raise ValueError("MISSING_PREKICKOFF_PROVENANCE")
        if x.get("calibration_certified"):raise ValueError("PREEXISTING_UNVERIFIED_CALIBRATION")
        if gid in ids:raise ValueError("DUPLICATE_GAME_REPLAY")
        ids[gid]=x
        for row in x.get("records") or []:
            if row.get("game_id")!=gid or row.get("prediction_source_cutoff")!=cutoff:
                raise ValueError("GAME_CUTOFF_MISMATCH")
            p=row.get("raw_p_over");y=row.get("actual_over")
            if not isinstance(p,(float,int)) or not 0<=p<=1 or y not in (0,1):
                raise ValueError("INVALID_BINARY_PROBABILITY")
            if row.get("season")!=int(gid[:4]):raise ValueError("SEASON_ID_MISMATCH")
            if row.get("line") is None:raise ValueError("NO_EXACT_LINE")
    return ids

def evaluate(games):
    by_id=validate_records(games)
    d=defaultdict(list)
    for x in games:
        for row in x.get("records") or []:
            d[(row["market"],row["method"])].append(row)
    markets={}
    for (market,method),rows in sorted(d.items()):
        train=[z for z in rows if z["season"]<=2024]
        val=[z for z in rows if z["season"]==2025]
        test=[z for z in rows if z["season"]>=2026]
        result={"training_n":len(train),"validation_n":len(val),"test_n":len(test),
            "test_games":len({z["game_id"] for z in test}),"certified":False}
        if train:result["train_brier_raw"]=brier(train)
        if val:result["validation_brier_raw"]=brier(val)
        if test:result["test_brier_raw"]=brier(test)
        if min(len(train),len(val),len(test))<min(MIN_TRAIN,MIN_VALIDATION):
            result["status"]="INSUFFICIENT_CHRONOLOGICAL_OBSERVATIONS"
        elif len(test)<MIN_TEST or result["test_games"]<MIN_TEST_GAMES:
            result["status"]="INSUFFICIENT_SEALED_TEST_SAMPLE"
        else:
            fitted=fit_isotonic(train)
            corrected=[dict(z,calibrated=predict_isotonic(z["raw_p_over"],fitted)) for z in val]
            scored=[dict(z,calibrated=predict_isotonic(z["raw_p_over"],fitted)) for z in test]
            result.update({"validation_brier_calibrated":brier(corrected,"calibrated"),
                "test_brier_calibrated":brier(scored,"calibrated"),
                "test_logloss_raw":logloss(test),
                "test_logloss_calibrated":logloss(scored,"calibrated"),
                "calibration_bin_count":len(fitted)})
            result["status"]="EVALUATED_NOT_CERTIFIED_WITHOUT_PRICE_AND_CLUSTER_BOOTSTRAP"
        markets[market+":"+method]=result
    return {"schema":"v733_chronological_market_probability_audit/1",
        "engine":ENGINE_VERSION,"game_count":len(by_id),
        "seasons":sorted({int(x[:4]) for x in by_id}),
        "evaluation_partitions":{"train":"2024","validation":"2025","sealed_test":"2026"},
        "markets":markets,"certified_markets":[],
        "betting_probabilities_certified":False,
        "missing_gate":"Market-specific no-vig timestamped book baseline and game-level clustered confidence intervals required in addition to this scorecard",
        "no_future_labels_as_features":True}

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--inputs",nargs="+",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args(argv)
    games=[json.loads(p.read_text()) for p in args.inputs]
    d=evaluate(games)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(d,indent=2)+"\n")
    print("CHRONOLOGICAL_CALIBRATION_SCORECARD "+json.dumps(d,separators=(",",":")))
    return 0
if __name__=="__main__":raise SystemExit(main())
