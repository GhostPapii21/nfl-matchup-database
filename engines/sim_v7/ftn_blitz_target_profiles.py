"""FTN charted blitz and true checkdown target profiles, joined to nflverse PBP.

FTN data via nflverse is CC BY-SA 4.0. The public 2025/2026 files
contain per-play n_blitzers and read_thrown ('CHK' = actual charted
checkdown). They DO NOT contain was_pressure or defensive coverage;
no 'pressure target share' or zone-specific target share is inferred.

All rows come from pre-game seasons/weeks. No game itself or future
weeks enter its model evidence.
"""
from __future__ import annotations
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json,math,urllib.request
import pandas as pd
from . import data as D

BASE="https://github.com/nflverse/nflverse-data/releases/download/ftn_charting"
LICENSE="FTN Data via nflverse, CC BY-SA 4.0"
def qb_pbp_name(name):
    # nflverse passer_player_name usually uses initial.surname. Use an
    # actual matched play as final proof rather than assuming the name exists.
    parts=[p for p in str(name).strip().split()
           if p.rstrip(".").casefold() not in {"jr","sr","ii","iii","iv","v"}]
    if len(parts)<2:return None
    return parts[0][0].upper()+"."+parts[-1]
COLS=["game_id","play_id","week","posteam","passer_player_name",
      "receiver_player_name","receiver_player_id","qb_dropback","qb_hit",
      "pass_attempt","sack","complete_pass","passing_yards","air_yards",
      "epa","two_point_attempt"]

def _fmt(x,d=4):
    try:
        f=float(x)
        return round(f,d) if math.isfinite(f) else None
    except (ValueError,TypeError):return None

@lru_cache(maxsize=3)
def _fetch_year(year):
    url=f"{BASE}/ftn_charting_{year}.parquet"
    req=urllib.request.Request(url,headers={"User-Agent":"NFL-Research-Engine/1.0"})
    with urllib.request.urlopen(req,timeout=18) as resp:
        raw=resp.read(12_000_000)
        if resp.read(1):raise ValueError("unexpected FTN file size")
    import io
    data=pd.read_parquet(io.BytesIO(raw))
    keys={"nflverse_game_id","nflverse_play_id","n_blitzers","read_thrown","date_pulled","season","week"}
    if not keys.issubset(data):raise ValueError("FTN schema missing event/join/read evidence")
    if int(data.season.max())!=year:raise ValueError("FTN wrong season")
    if data.duplicated(["nflverse_game_id","nflverse_play_id"]).any():
        raise ValueError("duplicate FTN event keys")
    return data,{"url":url,"sha256":sha256(raw).hexdigest(),
                 "rows":len(data),"max_week_file":int(data.week.max()),
                 "latest_source_pulled_utc":str(data.date_pulled.max()),
                 "attribution":LICENSE}

@lru_cache(maxsize=3)
def _pbp_year(year):
    df=pd.read_parquet(Path(D.REPO)/D.PBP_FILES[year],columns=COLS)
    return df

def _group(d):
    counts=d.receiver_player_name.value_counts()
    rows=[]
    for name,num in counts.items():
        row=d[d.receiver_player_name==name]
        rows.append({"player":name,"targets":int(num),
          "target_share":_fmt(num/len(d)) if len(d) else None,
          "catches":int(row.complete_pass.sum()),
          "receiving_yards":int(row.passing_yards.sum()),
          "catch_rate":_fmt(row.complete_pass.mean()),
          "avg_target_air_yards":_fmt(row.air_yards.mean(),2),
          "charted_checkdowns":int((row.read_thrown=="CHK").sum()),
          "screens":int((row.is_screen_pass==True).sum())})
    return rows

def assess(qb_pbp,ftn,starter,team,season,week):
    token=qb_pbp_name(starter)
    if token is None:raise ValueError("starter lacks verified PBP name mapping")
    d=qb_pbp.copy()
    # Caller supplies correct season and week cutoff; here week is exclusive
    # for current season, 99 for the previous full season.
    d=d[(d.week<week)&(d.passer_player_name==token)&(d.posteam==team)&
        (d.qb_dropback==1)&(d.two_point_attempt!=1)]
    f=ftn[ftn.week<week].rename(columns={"nflverse_game_id":"game_id","nflverse_play_id":"play_id"})
    merged=d.merge(f[["game_id","play_id","n_blitzers","read_thrown",
                       "is_screen_pass","date_pulled"]],
                   on=["game_id","play_id"],how="left",validate="one_to_one",indicator=True)
    missing=int((merged["_merge"]!="both").sum())
    invalid_blitz=int((~merged.n_blitzers.between(0,7)).sum())
    out={"season":season,"team":team,"starting_qb":starter,
         "qb_dropbacks":len(merged),"ftn_play_join_matched":len(merged)-missing,
         "ftn_play_join_missing":missing,"invalid_blitzer_count":invalid_blitz,
         "season_week_exclusive":week,"states":{},
         "blitz_definition":"FTN number of additional blitzers >= 1",
         "pressure_charted":False,"coverage_charted":False,
         "checkdown_definition":"FTN read_thrown CHK, not short-pass approximation"}
    if not len(merged):out["status"]="NO_QB_HISTORY";return out
    if missing or invalid_blitz:
        out["status"]="INCOMPLETE_FTN_JOIN_OR_INVALID_BLITZ_CHARTING"
        return out
    # FTN data_pulled is source metadata, not a time of play.
    for kind,condition in [
        ("blitz",merged.n_blitzers.between(1,7)),
        ("not_blitz",merged.n_blitzers==0),
        ("recorded_qb_hit",merged.qb_hit==1),
        ("not_recorded_qb_hit",merged.qb_hit==0)]:
        q=merged[condition]
        t=q[(q.sack!=1)&(q.pass_attempt==1)&q.receiver_player_id.notna()]
        chk=t[t.read_thrown=="CHK"]
        out["states"][kind]={
          "dropbacks":len(q),"sacks":int((q.sack==1).sum()),
          "epa_per_dropback":_fmt(q.epa.mean()),
          "identified_targets":len(t),
          "all_target_destinations":_group(t),
          "charted_checkdown_targets":len(chk),
          "checkdown_destinations":_group(chk),
          "sack_rate":_fmt((q.sack==1).mean()) if len(q) else None,
          "coverage_vs_man_zone":"UNAVAILABLE",
          "actual_pressure_status":"UNAVAILABLE_NOT_THE_SAME_AS_BLITZ"
        }
    out["status"]="MEASURED_FTN_BLITZ_READS_WITHOUT_PRESSURE_OR_COVERAGE"
    return out

def build(game_id,board=None,root=None):
    root=Path(root) if root else Path(D.REPO)
    if board is None:
        with (root/"dashboard/data"/(game_id+".json")).open() as f:board=json.load(f)
    game=board["game"];week=int(game["week"]);year=int(game["season"])
    if game_id!=game["game_id"]:raise ValueError("wrong game")
    response={"schema":"sim-v73-ftn-blitz-checkdown-profile/1","game_id":game_id,
              "play_level_blitz":False,"read_thrown_checkdowns":False,
              "play_level_pressure":False,"play_level_coverage":False,
              "calibrated_prop_modifier":False,
              "status":"UNAVAILABLE","source_receipts":[],"qbs":{}}
    try:
        files={yr:_fetch_year(yr) for yr in (year-1,year)}
    except (OSError,TimeoutError,ValueError,urllib.error.URLError) as e:
        response["status"]="FTN_NOT_AVAILABLE_SOURCE_FETCH_FAILED"
        response["failure_type"]=type(e).__name__
        return response
    response["source_receipts"]=[x[1] for x in files.values()]
    for team,name in (game.get("listed_qbs") or {}).items():
        prof=[]
        for yr in (year,year-1):
            cutoff=week if yr==year else 99
            f,receipt=files[yr]
            # The roster/history may be absent. Never borrow another QB's
            # blitz target distribution for the named starter.
            if not qb_pbp_name(name):
                continue
            p=_pbp_year(yr) if root==Path(D.REPO) else pd.read_parquet(root/D.PBP_FILES[yr],columns=COLS)
            stat=assess(p,f,name,team,yr,cutoff)
            if stat["qb_dropbacks"]:prof.append(stat)
        response["qbs"][team]={"starter":name,"by_season":prof,
            "status":"MEASURED" if prof and all(p["status"].startswith("MEASURED") for p in prof)
            else "NO_MATCHED_OR_INCOMPLETE_CHARTING"}
    if response["qbs"] and all(v["status"]=="MEASURED" for v in response["qbs"].values()):
        response["status"]="MEASURED_FTN_PRE_GAME_BLITZ_CHECKDOWNS"
        response["play_level_blitz"]=True
        response["read_thrown_checkdowns"]=True
    else:response["status"]="PARTIAL_FTN_CHARTING"
    return response

def markdown(doc):
    rows=["","## Quarterback blitz-response and actual FTN-charted checkdowns",
          f"Source: {LICENSE}. Play-by-play keys: game_id + play_id. Charted blitz (n_blitzers > 0) is NOT the same as QB pressure; man/zone assignment is absent."]
    for team,q in doc.get("qbs",{}).items():
        rows.append(f"### {team}: {q['starter']}")
        for s in q["by_season"]:
            rows.append(f"- {s['season']}: {s['qb_dropbacks']} dropbacks, matched={s['ftn_play_join_matched']}, status={s['status']}")
            for kind in ("blitz","not_blitz"):
                v=s["states"].get(kind)
                if not v:continue
                destinations=", ".join(f"{x['player']} {x['targets']} ({x['target_share']:.1%})" for x in v["all_target_destinations"][:6])
                checks=", ".join(f"{x['player']} {x['targets']}" for x in v["checkdown_destinations"][:6])
                rows.append(f"  - {kind}: {v['dropbacks']} dropbacks, {v['sacks']} sacks, EPA/db {v['epa_per_dropback']}; receivers: {destinations}. True CHK {v['charted_checkdown_targets']}: {checks}.")
    rows.append("**No calibrated target-share adjustment is applied:** need true pressure and man/zone-by-play data plus prospective holdout validation.")
    return "\n".join(rows)+"\n"
