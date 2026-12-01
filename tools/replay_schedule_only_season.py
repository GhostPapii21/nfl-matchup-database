"""2024/2025 V7.3.3 research-only historical game replay.

Constructs a limited pregame board from schedule ID/date/teams ONLY, without
reading postgame performance as a model feature. This is intentionally not
equivalent to a full-feature frozen pregame sportsbook board. Outcomes are
read only after prediction for fixed predeclared threshold grading.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from datetime import datetime,timezone
if __package__ in (None,""):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.historical_replay_preflight import ROOT,digest
from engines.sim_v7 import data as D,cli,engine as E

STATS={"targets":"tgt","receptions":"rec","rec_yds":"recyds",
       "rush_att":"car","rush_yds":"rushyds","pass_yds":"passyds"}

def choose_game(season,week):
    import pandas as pd
    p=D.load_pbp()
    g=p[(p.season==season)&(p.week==week)]
    if g.empty:raise ValueError(f"NO_HISTORY_FOR_SEASON_WEEK {season} {week}")
    games=g.groupby("game_id").agg(game_date=("game_date","first"),
      home=("home_team","first"),away=("away_team","first")).reset_index()
    games=games.sort_values("game_id")
    if games.empty:raise ValueError("NO_GAMES_IN_PBP")
    return games.iloc[0].to_dict()

def reconstruct_board(game_id,season,week,home,away,game_date):
    if not (season in (2024,2025) and game_date.startswith(str(season))):
        raise ValueError("BAD_STATIC_SCHEDULE")
    if any(not isinstance(v,str) or not v for v in (game_id,home,away,game_date)):
        raise ValueError("MISSING_STATIC_GAME_IDENTITY")
    return {"schema":"v733-retrospective-schedule-only/1",
      "game":{"game_id":game_id,"season":int(season),"week":int(week),
              "date":game_date,"home":home,"away":away,
              "listed_qbs":{}},
      "market":{"source":"NO_VERIFIED_HISTORICAL_PREGAME_ODDS","home_spread":None,"total":None},
      "books":{"markets":{}},"sides":{},"weather":{},
      "reconstruction_notes":{"model_input_fields":"game identity/date/home/away only",
         "not_archived_pregame_snapshot":True,
         "no_player_outcomes_no_final_score_no_boxscore_in_board":True,
         "missing_asof_injuries_weather_starter_qbs_and_market_lines":True,
         "research_only_no_betting_calibration_certificate":True}}

def actual_stat(row,market):
    if market=="anytime_td":
        return int(float(row.get("rectd",0))+float(row.get("rushtd",0))>=1)
    if market=="rush_rec_yds":
        return float(row.get("rushyds",0))+float(row.get("recyds",0))
    field=STATS.get(market)
    return float(row[field]) if field else None

def grade_fixed(sim,actual):
    rows=[]
    for pred in sim.get("unconditional_records") or []:
        pid=pred.get("player_id")
        if pid is None or pid not in actual.index:continue
        stat=actual.loc[pid]
        if getattr(stat,"ndim",1)>1:stat=stat.iloc[0]
        value=actual_stat(stat,pred.get("market"))
        if value is None:continue
        for x in pred.get("audit_threshold_probabilities") or []:
            if x.get("event")!="stat_gte_threshold":continue
            p=x.get("probability")
            if not isinstance(p,(int,float)) or not 0<=p<=1:continue
            y=int(value>=x["threshold"])
            rows.append({"game_id":pred["game_id"],"season":int(pred["game_id"][:4]),
                "method":pred["method"],"player_id":pid,"player_name":pred.get("player_name"),
                "market":pred["market"],"fixed_research_threshold":x["threshold"],
                "p_at_least":float(p),"actual":value,"event_occurred":y,
                "brier":round((p-y)**2,9),
                "source_cutoff":pred["source_cutoff"],
                "input_hash":pred["input_hash"]})
    return rows

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--season",type=int,choices=(2024,2025),required=True)
    ap.add_argument("--week",type=int,default=9)
    ap.add_argument("--n",type=int,default=100000)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args(argv)
    if a.n<100000:raise SystemExit("REFUSED_TRIAL_COUNT_BELOW_100000")
    # Before reading any outcomes, identify a game by static metadata only.
    D.configure_pbp_asof(f"{a.season}-10-01")
    info=choose_game(a.season,a.week)
    gid=info["game_id"];date=str(info["game_date"])
    board=reconstruct_board(gid,a.season,a.week,info["home"],info["away"],date)
    board_file=ROOT/"dashboard"/"data"/f"{gid}.json"
    if board_file.exists():
        raise SystemExit("REFUSED_EXISTING_GAME_BOARD_REQUIRES_ARCHIVED_SNAPSHOT_AUDIT")
    board_file.parent.mkdir(parents=True,exist_ok=True)
    board_file.write_text(json.dumps(board,indent=2)+"\n")
    cli.SOURCE_CUTOFF=date
    D.configure_pbp_asof(date)
    a.out.mkdir(parents=True,exist_ok=True)
    print("HISTORICAL_SCHEDULE_ONLY_INPUT="+json.dumps({
        "game":gid,"date":date,"board_sha256":digest(board_file),
        "model":E.ENGINE_VERSION,"source_mode":"RECONSTRUCTED_STATIC_SCHEDULE_ONLY",
        "full_pregame_features_available":False,"betting_certified":False}),flush=True)
    sim=cli.simulate_game(gid,n=a.n,log=lambda z:print(z,flush=True))
    simfile=cli.write(sim,str(a.out))
    # NOW load realized outcomes, after simulation has finished.
    actual=D.actual_player_stats(gid)
    if actual.empty:raise SystemExit("REFUSED_NO_ACTUAL_STATS")
    rows=grade_fixed(sim,actual)
    if not rows:raise SystemExit("NO_AUDIT_THRESHOLD_DRAWS")
    from collections import defaultdict
    groups=defaultdict(list)
    for x in rows:groups[(x["market"],x["method"])].append(x)
    summary=[{"market":m,"method":method,"n":len(z),
              "brier":round(sum(y["brier"] for y in z)/len(z),6)}
             for (m,method),z in sorted(groups.items())]
    output={"schema":"v733_schedule_only_retro_grade/1","game_id":gid,
      "season":a.season,"week":a.week,"source_cutoff":date,
      "model_engine":E.ENGINE_VERSION,"research_only":True,
      "full_pregame_feature_parity":False,
      "certification_status":"NOT_ELIGIBLE_SCHEDULE_ONLY",
      "board_sha256":digest(board_file),"simulation_sha256":digest(Path(simfile)),
      "fixed_threshold_market_rows":len(rows),
      "market_method_scores":summary,"forecast_rows":rows}
    target=a.out/(gid+".retro_schedule_only_grade.json")
    target.write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    # Persist enough information in immutable logs for an audited GitHub
    # import after this ephemeral job exits.
    from tools.replay_log_export import emit
    emit(gid,"RETROSPECTIVE_SCHEDULE_ONLY",rows,date,E.ENGINE_VERSION,
         digest(ROOT/D.PBP_FILES[a.season]),digest(Path(simfile)))
    print("HISTORICAL_SCHEDULE_ONLY_GRADE="+json.dumps({
       "game_id":gid,"season":a.season,"fixed_threshold_market_rows":len(rows),
       "market_method_scores":summary,"certification_status":output["certification_status"]},
       separators=(",",":")),flush=True)
    return 0
if __name__=="__main__":raise SystemExit(main())
