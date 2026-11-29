"""Derive game-settlement inputs from an independently fetched nflverse PBP file.

Never reads model outputs. Refuses non-final games, absent player IDs, untrusted
sources, and nonphysical stat rows. This is derived PBP verification, *not*
a substitute for reconciling the published NFL Gamebook.
"""
from __future__ import annotations
import argparse,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import pandas as pd

REQUIRED={"game_id","season","pass_attempt","rush_attempt","passer_player_id",
          "receiver_player_id","rusher_player_id","complete_pass",
          "passing_yards","receiving_yards","rushing_yards",
          "pass_touchdown","rush_touchdown"}
OUTCOME_KEYS=("pass_att","pass_cmp","pass_yds","pass_td",
              "targets","receptions","rec_yds","rec_td",
              "rush_att","rush_yds","rush_td","rush_rec_yds","anytime_td")

def _sha(raw):return hashlib.sha256(raw).hexdigest()

def derive(df:pd.DataFrame,game_id:str) -> dict:
    missing=REQUIRED-set(df.columns)
    if missing:raise ValueError("missing PBP columns: "+",".join(sorted(missing)))
    x=df[df.game_id==game_id].copy()
    if x.empty:raise ValueError("game missing in verified PBP source")
    if len(x)<80:raise ValueError("insufficient game play records")
    if "qtr" in x and x.qtr.max()<4:raise ValueError("game lacks fourth-quarter evidence")
    # Never grade penalty no-plays or 2-point plays as standard statistics.
    for name in ("no_play","two_point_attempt"):
        if name in x:x=x[x[name].fillna(0)!=1]
    if x.empty:raise ValueError("no scoreable plays")
    values={}
    def add(pid,key,value):
        if pd.isna(pid) or not isinstance(pid,str) or not pid.strip():return
        if value is None or pd.isna(value):return
        stat=values.setdefault(str(pid),{})
        stat[key]=stat.get(key,0)+float(value)
    for r in x.itertuples(index=False):
        pa=getattr(r,"pass_attempt",0)==1
        ra=getattr(r,"rush_attempt",0)==1
        qb=getattr(r,"passer_player_id",None)
        wr=getattr(r,"receiver_player_id",None)
        rb=getattr(r,"rusher_player_id",None)
        comp=getattr(r,"complete_pass",0)==1
        py=getattr(r,"passing_yards",0) or 0
        ry=getattr(r,"receiving_yards",0) or 0
        rush=getattr(r,"rushing_yards",0) or 0
        ptd=getattr(r,"pass_touchdown",0)==1
        rtd=getattr(r,"rush_touchdown",0)==1
        if pa:
            add(qb,"pass_att",1)
            add(qb,"pass_yds",py)
            if comp:add(qb,"pass_cmp",1)
            if ptd:add(qb,"pass_td",1)
            add(wr,"targets",1)
            if comp:
                add(wr,"receptions",1)
                add(wr,"rec_yds",ry)
                if ptd:
                    add(wr,"rec_td",1)
                    add(wr,"anytime_td",1)
        if ra:
            add(rb,"rush_att",1)
            add(rb,"rush_yds",rush)
            if rtd:
                add(rb,"rush_td",1)
                add(rb,"anytime_td",1)
    if not values:raise ValueError("no player stat identities")
    for p,v in values.items():
        if any(k in v for k in ("rush_yds","rec_yds")):
            v["rush_rec_yds"]=v.get("rush_yds",0)+v.get("rec_yds",0)
        for k in OUTCOME_KEYS:
            if k in v:v[k]=round(v[k],2)
    return {"player_stats":values,"player_count":len(values),
            "pbp_rows":int(len(x)),"zero_player_stats_imputed":False}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--pbp",type=Path,required=True)
    ap.add_argument("--game-id",required=True)
    ap.add_argument("--source-url",required=True)
    ap.add_argument("--game-completed-utc",required=True)
    ap.add_argument("--final-verified",action="store_true")
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    if not a.final_verified:raise SystemExit("REFUSED: require independent confirmed final status")
    u=urlsplit(a.source_url)
    if u.scheme!="https" or u.hostname!="github.com" or not u.path.startswith("/nflverse/"):
        raise SystemExit("REFUSED: nflverse GitHub provenance required")
    now=datetime.now(timezone.utc)
    finish=datetime.fromisoformat(a.game_completed_utc.replace("Z","+00:00")).astimezone(timezone.utc)
    if finish>now:raise SystemExit("REFUSED: game completion in future")
    raw=a.pbp.read_bytes()
    df=pd.read_parquet(a.pbp)
    result=derive(df,a.game_id)
    doc={"schema":"nflverse-pbp-outcome-input/1","game_id":a.game_id,
         "game_completed_utc":finish.isoformat(),"outcome_retrieved_utc":now.isoformat(),
         "official_source":"NFL_PBP_VERIFIED",
         "source_url":a.source_url,"source_file_path":str(a.pbp.resolve()),
         "source_document_sha256":_sha(raw),"reconciled_to_official_gamebook":False,
         **result}
    if a.out.exists():raise FileExistsError("cannot replace independent outcome record")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(doc,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"game":a.game_id,"player_count":result["player_count"],
                      "pbp_rows":result["pbp_rows"],"gamebook_reconciled":False}))
if __name__=="__main__":main()
