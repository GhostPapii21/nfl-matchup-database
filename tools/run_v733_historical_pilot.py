"""Historical V7.3.3 pilot with pregame-board gate and exact-outcome grading.

A backtest is run using the existing, predated board, with exclusive cutoff
equal to game day. Actual results are not loaded until AFTER the model completes.
This is an operational research replay, never automatically a sealed holdout.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
if __package__ in (None,""):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from datetime import datetime, timezone
from tools.historical_replay_preflight import historical_board_audit, ROOT, digest
from engines.sim_v7 import cli, data, engine

MARKET_COL={
    "targets":"tgt","receptions":"rec","rec_yds":"recyds",
    "rush_att":"car","rush_yds":"rushyds","pass_yds":"passyds",
    "anytime_td":None,"rush_rec_yds":None
}

def actual_market(stats,market):
    if market=="anytime_td":
        return int(float(stats.get("rectd",0)) + float(stats.get("rushtd",0))>=1)
    if market=="rush_rec_yds":
        return float(stats.get("rushyds",0))+float(stats.get("recyds",0))
    col=MARKET_COL.get(market)
    return float(stats[col]) if col else None

def grade(sim, actual, game_id, cutoff, board_audit, source_hash):
    if sim.get("meta",{}).get("engine")!=engine.ENGINE_VERSION:
        raise ValueError("output engine changed")
    if sim.get("meta",{}).get("game",{}).get("game_id")!=game_id:
        raise ValueError("wrong game")
    if cutoff!=board_audit.get("game_date") or not board_audit.get("snapshot_predates_game_date"):
        raise ValueError("not an auditable pregame-board replay")
    if any(rec.get("source_cutoff")!=cutoff for rec in sim.get("unconditional_records",[])):
        raise ValueError("mixed cutoff in result")
    records=[]
    for row in sim.get("unconditional_records") or []:
        pid=row.get("player_id")
        market=row.get("market")
        if not pid or market not in MARKET_COL: continue
        if pid not in actual.index:continue
        values=actual.loc[pid]
        if hasattr(values,"iloc") and getattr(values,"ndim",1)>1:values=values.iloc[0]
        value=actual_market(values,market)
        if value is None:continue
        dist=row.get("distribution") or {}
        mean=dist.get("mean")
        trials=row.get("trial_count") or 0
        if not isinstance(mean,(int,float)) or not math.isfinite(mean) or trials<100000:
            raise ValueError(f"invalid 100k historical run result {pid} {market}")
        # Predeclared fixed thresholds are scored separately from historical
        # sportsbook prices, which this board cannot authenticate. The event
        # is inclusive (>=t), represented as over t-0.5 for the binary scorer.
        for fixed in row.get("audit_threshold_probabilities") or []:
            t=fixed.get("threshold");pf=fixed.get("probability")
            if (fixed.get("event")!="stat_gte_threshold" or
                not isinstance(t,(int,float)) or not isinstance(pf,(int,float)) or not 0<=pf<=1):
                continue
            yy=int(value>=t)
            records.append({"game_id":game_id,"season":int(game_id[:4]),
                "player_id":pid,"player_name":row.get("player_name"),
                "team":row.get("team"),"method":row["method"],"market":market,
                "line":float(t)-0.5,"fixed_threshold":t,"actual":value,
                "actual_over":yy,"raw_p_over":float(pf),
                "brier":(pf-yy)**2,"model_mean":float(mean),
                "prediction_source_cutoff":cutoff,
                "prediction_input_hash":row.get("input_hash"),
                "market_source":"PREDECLARED_FIXED_RESEARCH_THRESHOLD_NOT_BOOK_QUOTE"})
        for q in row.get("line_probabilities") or []:
            line=q.get("line");p=q.get("p_over")
            if not isinstance(line,(int,float)) or not isinstance(p,(int,float)) or not 0<=p<=1:continue
            if value==line:continue # push is not a win/loss
            records.append({"game_id":game_id,"season":int(game_id[:4]),
                            "player_id":pid,"player_name":row.get("player_name"),
                            "team":row.get("team"),"method":row["method"],"market":market,
                            "line":float(line),"actual":value,"actual_over":int(value>line),
                            "raw_p_over":float(p),"brier":(p-int(value>line))**2,
                            "model_mean":float(mean),
                            "prediction_source_cutoff":cutoff,
                            "prediction_input_hash":row.get("input_hash"),
                            "market_source":"ARCHIVED_BOARD_QUOTE_REQUIRES_INDEPENDENT_PRICE_TIMESTAMP_AUDIT"})
    return {"schema":"v733_historical_replay_research/1",
      "game_id":game_id,"source_cutoff":cutoff,"model_engine":engine.ENGINE_VERSION,
      "board_sha256":board_audit["board_sha256"],"pbp_source_sha256":source_hash,
      "board_predated_game":True,"simulation_completed":True,
      "calibration_certified":False,"price_baseline_certified":False,
      "observation_count":len(records),"records":records}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--game",required=True)
    p.add_argument("--n",type=int,default=100000)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(argv)
    if a.n<100000:raise SystemExit("REFUSED_INSUFFICIENT_TRIALS")
    audit=historical_board_audit(a.game)
    if audit.get("board_status")!="PREDATES_GAME_DATE":
        raise SystemExit("REFUSED_BOARD_NOT_PRE_KICKOFF: "+json.dumps(audit))
    if audit.get("postgame_result_field_present") and audit.get("board_status")!="PREDATES_GAME_DATE":
        raise SystemExit("REFUSED_POSTGAME_BOARD")
    cutoff=audit["game_date"]
    # Resolve and verify a locally present historical source before simulation.
    historical_file=data.configure_pbp_asof(cutoff)
    cli.SOURCE_CUTOFF=cutoff # critical: CLI default is 2026-11-24, never use it for an earlier replay
    hist_hash=digest(ROOT/historical_file)
    a.out.mkdir(parents=True,exist_ok=True)
    print("HISTORICAL_PILOT_INPUT="+json.dumps({"game":a.game,"cutoff":cutoff,
       "board_sha256":audit["board_sha256"],"data_sha256":hist_hash,
       "engine":engine.ENGINE_VERSION}),flush=True)
    sim=cli.simulate_game(a.game,n=a.n,log=lambda m:print(m,flush=True))
    simfile=cli.write(sim,str(a.out))
    # Outcomes MUST be read only after the model has completed.
    actual=data.actual_player_stats(a.game)
    if actual.empty:raise SystemExit("REFUSED_NO_SETTLED_HISTORICAL_GAME")
    grade_doc=grade(sim,actual,a.game,cutoff,audit,hist_hash)
    grade_doc["sim_path"]=str(simfile)
    grade_doc["sim_sha256"]=digest(Path(simfile))
    grade_doc["graded_at_utc"]=datetime.now(timezone.utc).isoformat()
    out=a.out/(a.game+".historical_grade.json")
    out.write_text(json.dumps(grade_doc,indent=2,allow_nan=False)+"\n")
    print("HISTORICAL_PILOT_GRADE="+json.dumps({k:grade_doc[k] for k in
        ("game_id","source_cutoff","model_engine","observation_count","calibration_certified",
         "price_baseline_certified","board_sha256","pbp_source_sha256")}),flush=True)
    from collections import defaultdict
    grp=defaultdict(list)
    for row in grade_doc["records"]:
        grp[(row["market"],row["method"])].append(row)
    from tools.replay_log_export import emit
    emit(a.game,"ARCHIVED_PREGAME_BOARD",grade_doc["records"],cutoff,
         engine.ENGINE_VERSION,hist_hash,digest(Path(simfile)))
    print("HISTORICAL_PILOT_GRADE_SUMMARY="+json.dumps([
        {"market":m,"method":method,"n":len(rows),
         "brier":round(sum(z["brier"] for z in rows)/len(rows),6)}
        for (m,method),rows in sorted(grp.items())],default=str))
    return 0
if __name__=="__main__":raise SystemExit(main())
