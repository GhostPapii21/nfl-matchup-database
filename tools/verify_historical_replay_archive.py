"""Validate persisted replay rows are an exact byte-equivalent set to Render receipt.

Only valid game, engine, cutoff and SHA-256 qualifies as authenticated research
evidence. No claim of archived sportsbook price integrity or model certification.
"""
from __future__ import annotations
import argparse,hashlib,json
from collections import defaultdict
from pathlib import Path
from tools.replay_log_export import canonical

ENGINE="sim_v7.3.3-target-tilt-guard"

def validate(path):
    data=json.loads(path.read_text())
    if data.get("schema")!="v733_historical_prediction_outcome_rows/1":
        raise ValueError("UNSUPPORTED_HISTORICAL_REPLAY_SCHEMA")
    m=data.get("manifest") or {}
    rows=data.get("rows") or []
    if m.get("model")!=ENGINE:raise ValueError("MODEL_VERSION_MISMATCH")
    if len(rows)!=m.get("rows"):raise ValueError("ROW_COUNT_MISMATCH")
    if hashlib.sha256(canonical(rows)).hexdigest()!=m.get("records_sha256"):
        raise ValueError("SOURCE_LOG_SHA_MISMATCH")
    if m.get("kind") not in ("RETROSPECTIVE_SCHEDULE_ONLY","ARCHIVED_PREGAME_BOARD"):
        raise ValueError("UNKNOWN_BOARD_MODE")
    if m.get("kind")=="RETROSPECTIVE_SCHEDULE_ONLY" and data.get("certified_betting_probabilities") is not False:
        raise ValueError("HISTORICAL_PRICE_CERTIFICATION_NOT_SUPPORTED")
    keyset=set();group=defaultdict(list)
    for row in rows:
        if row.get("game_id")!=m["game_id"] or row.get("source_cutoff",row.get("prediction_source_cutoff"))!=m["source_cutoff"]:
            raise ValueError("MISMATCHED_GAME_CUTOFF")
        p=row.get("p_at_least",row.get("raw_p_over"));y=row.get("event_occurred",row.get("actual_over"))
        if not isinstance(p,(float,int)) or not 0<=p<=1 or y not in (0,1):
            raise ValueError("INVALID_BINARY_EVENT")
        threshold=row.get("fixed_research_threshold",row.get("fixed_threshold",row.get("line")))
        k=(row.get("method"),row.get("player_id"),row.get("market"),threshold)
        if k in keyset:raise ValueError("DUPLICATE_REPLAY_MARKET")
        keyset.add(k)
        group[(row["method"],row["market"])].append((float(p)-int(y))**2)
    summary={"game":m["game_id"],"model":m["model"],"mode":m["kind"],
      "rows":len(rows),"unique_events":len(keyset),
      "sha256":m["records_sha256"],"certified":False,
      "methods":sorted(set(row["method"] for row in rows)),
      "market_brier":[{"method":method,"market":market,"n":len(vals),
        "brier":round(sum(vals)/len(vals),7)}
        for (method,market),vals in sorted(group.items())]}
    return summary

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("files",nargs="+",type=Path)
    a=p.parse_args(argv)
    for f in a.files:
        print("HISTORICAL_PERSISTENCE_VERIFIED="+json.dumps(validate(f),separators=(",",":")))
    return 0
if __name__=="__main__":raise SystemExit(main())
