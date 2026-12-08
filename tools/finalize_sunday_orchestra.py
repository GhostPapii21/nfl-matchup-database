"""Write immutable per-game and slate-level one-trigger orchestra receipts.

No partial game can be counted as successful; missing games, modules, narrative,
source receipts, calibration or prices are preserved in the result. This reads
existing engine artifacts only and never regenerates/recalibrates forecasts.
"""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path
from tools.verify_game_orchestra import evaluate

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def audit(folder:Path,games:list[str],trigger="tools/run_sunday_v72_scheduled.sh"):
    if len(games)!=len(set(games)):raise ValueError("duplicate game IDs")
    records=[]
    for gid in sorted(games):
        path=folder/(gid+".sim_v7.json")
        if not path.is_file():
            records.append({"game_id":gid,"result":"FAILED_MISSING_GAME_OUTPUT",
                            "modules_executed":0,"modules_expected":14,"not_executed":["ALL"],"sha256":None})
            continue
        doc=json.loads(path.read_text())
        if (doc.get("meta",{}).get("game") or {}).get("game_id")!=gid:
            records.append({"game_id":gid,"result":"FAILED_GAME_ID_MISMATCH",
                            "modules_executed":0,"modules_expected":14,"not_executed":["GAME_ID"],"sha256":sha(path)})
            continue
        report=folder/(gid+".matchup.md")
        price=folder/(gid+".fanduel_draftkings_prices.json")
        evidence=evaluate(doc,report,price)
        record={
            "game_id":gid,
            "result":"ALL_MODULES_TRIGGERED" if evidence["all_modules_triggered"] else "FAILED_MODULE_OMISSION",
            "modules_executed":evidence["executed_modules"],
            "modules_expected":evidence["expected_modules"],
            "not_executed":evidence["not_executed"],
            "all_data_available":evidence["full_data_available"],
            "source_gaps":[m for m,v in evidence["module_receipts"].items()
                           if v["status"]!="EXECUTED"],
            "sha256":sha(path),
            "meta_engine":(doc.get("meta") or {}).get("engine"),
            "probability_calibration_certified":False,
            "module_receipts":evidence["module_receipts"],
        }
        records.append(record)
    return {"schema":"nfl-sunday-single-trigger-orchestra/1",
            "entrypoint":trigger,
            "games_expected":len(games),
            "games_with_all_modules_triggered":sum(r["result"]=="ALL_MODULES_TRIGGERED" for r in records),
            "all_games_executed":len(records)==len(games) and all(r["result"]=="ALL_MODULES_TRIGGERED" for r in records),
            "projection_ready":False,
            "game_receipts":records}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--dir",type=Path,required=True)
    ap.add_argument("--games",nargs="+",required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    result=audit(a.dir,a.games)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"all_games_executed":result["all_games_executed"],
                      "games":result["games_with_all_modules_triggered"],
                      "expected":result["games_expected"]}))
    return 0 if result["all_games_executed"] else 3
if __name__=="__main__":raise SystemExit(main())
