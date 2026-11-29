"""Prospective, sealed outcome-independent probability evaluation.

The freeze contains only predeclared events and model probabilities. It never
reads results. Outcome scoring is a separate command with strict timestamp,
identity and checksum validation; it cannot update the original forecast.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from datetime import datetime,timezone
from pathlib import Path
from statistics import mean
from urllib.parse import urlsplit

SCHEMA="sim-v73-prospective-probability-lock/1"
THRESHOLDS={
 "pass_yds":[150,200,250,300,350],
 "rec_yds":[25,50,80,100,125],
 "rush_yds":[25,50,75,100,125],
 "rush_rec_yds":[25,50,75,100,125],
 "receptions":[2,4,6,8,10],
 "targets":[3,5,7,10,12],
 "rush_att":[5,10,15,20,25],
 "pass_att":[20,25,30,35,40],
 "pass_cmp":[15,20,25,30,35],
 "pass_td":[1,2,3,4],
 "rush_td":[1,2],
 "rec_td":[1,2],
 "anytime_td":[1,2],
}
def _dt(x):
 try:return datetime.fromisoformat(str(x).replace("Z","+00:00")).astimezone(timezone.utc)
 except (TypeError,ValueError):return None

def _sha(raw):return hashlib.sha256(raw).hexdigest()

def threshold_probs(market,draws):
 # Nonnegative-count markets are inclusive; yards represent reaching at least
 # this yardage. These fixed alt thresholds are independent of paid book lines.
 if market not in THRESHOLDS:return []
 import numpy as np
 v=np.asarray(draws,dtype=float)
 if not len(v) or not np.isfinite(v).all():raise ValueError("invalid simulation draw vector")
 return [{"threshold":t,"event":"stat_gte_threshold",
          "probability":round(float((v>=t).mean()),6),
          "draw_count":int(len(v))}
         for t in THRESHOLDS[market]]

def freeze(sim_file:Path,kickoff_utc:str,freeze_utc:str,source_commit:str,out:Path):
 now=_dt(freeze_utc);kick=_dt(kickoff_utc)
 if not now or not kick or now>=kick:raise ValueError("freeze timestamp must precede kickoff")
 raw=sim_file.read_bytes();sim=json.loads(raw)
 m=sim.get("meta") or {}
 if m.get("engine")!="sim_v7.3.0-opportunity-last5":raise ValueError("exact V7.3 required")
 rows=[]
 for r in sim.get("unconditional_records") or []:
  if r.get("execution_status")!="OK":continue
  if r.get("player_id") is None:continue
  for event in r.get("audit_threshold_probabilities") or []:
   if event.get("event")!="stat_gte_threshold":continue
   if event.get("threshold") not in THRESHOLDS.get(r.get("market"),[]):raise ValueError("threshold not preregistered")
   p=event.get("probability")
   if not isinstance(p,(float,int)) or not 0<=p<=1:raise ValueError("invalid probability")
   rows.append({"player_id":str(r["player_id"]),"player_name":r.get("player_name"),
                "market":r["market"],"threshold":event["threshold"],
                "method":r["method"],"probability":p,
                "event":"stat_gte_threshold","game_id":r["game_id"],
                "draw_count":event.get("draw_count")})
 if not rows:raise ValueError("no real fixed-threshold draw probabilities in source artifact")
 ids=[(x["player_id"],x["market"],x["threshold"],x["method"]) for x in rows]
 if len(ids)!=len(set(ids)):raise ValueError("duplicate event per method")
 cutoff=_dt((sim.get("meta") or {}).get("source_cutoff")) if (sim.get("meta") or {}).get("source_cutoff") else None
 if cutoff and cutoff>now:raise ValueError("source cutoff after prediction freeze")
 d={"schema":SCHEMA,"game_id":rows[0]["game_id"],"model":"sim_v7.3.0-opportunity-last5",
    "source_commit":source_commit,"source_sha256":_sha(raw),
    "locked_at_utc":now.isoformat(),"official_kickoff_utc":kick.isoformat(),
    "source_cutoff":(sim.get("meta") or {}).get("game",{}).get("cutoff"),
    "research_only":True,"calibrated":False,"event_rule":"stat_gte_threshold",
    "thresholds_preregistered":THRESHOLDS,"forecast_rows":rows}
 if any(x["game_id"]!=d["game_id"] for x in rows):raise ValueError("cross game rows")
 if out.exists():raise FileExistsError("immutable freeze already exists")
 out.parent.mkdir(parents=True,exist_ok=True)
 out.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
 return d

def score(lock:Path,outcomes:Path,output:Path):
 if output.exists():raise FileExistsError("score immutable once written")
 pred=json.loads(lock.read_text())
 truth=json.loads(outcomes.read_text())
 if pred.get("schema")!=SCHEMA:raise ValueError("bad forecast schema")
 if pred.get("game_id")!=truth.get("game_id"):raise ValueError("game identity mismatch")
 kickoff=_dt(pred.get("official_kickoff_utc"))
 t0=_dt(pred.get("locked_at_utc"))
 done=_dt(truth.get("game_completed_utc"))
 retrieved=_dt(truth.get("outcome_retrieved_utc"))
 if not kickoff or not t0 or not done or not retrieved or not(t0<kickoff<=done<=retrieved):
  raise ValueError("outcome/forecast time ordering violated")
 if truth.get("official_source") not in ("NFL_GAMEBOOK","NFL_PBP_VERIFIED"):
  raise ValueError("official independently retrieved settlement required")
 # Require source bytes and hash in addition to a self-asserted 'official' flag.
 # This cannot authenticate the document's publisher by itself, but it
 # prevents outcome stats with no traceable external source from passing.
 url=urlsplit(str(truth.get("source_url") or ""))
 host=(url.hostname or "").lower()
 kind=truth["official_source"]
 if kind=="NFL_GAMEBOOK":
  source_ok=(host=="nfl.com" or host.endswith(".nfl.com"))
 else:
  source_ok=(host=="github.com" and url.path.startswith("/nflverse/"))
 if url.scheme!="https" or not source_ok:
  raise ValueError("official source URL does not match source kind")
 source_file=Path(str(truth.get("source_file_path") or ""))
 if not source_file.is_file():
  raise ValueError("independent official source document missing")
 source_hash=str(truth.get("source_document_sha256") or "")
 if len(source_hash)!=64 or _sha(source_file.read_bytes())!=source_hash:
  raise ValueError("independent outcome source checksum mismatch")

 actual=truth.get("player_stats") or {}
 results=[]
 for r in pred.get("forecast_rows") or []:
  p=r["probability"]
  pid=r["player_id"];market=r["market"]
  if pid not in actual or market not in actual[pid]:
   continue # do not silently call missing players zero; eligibility must be independently verified
  a=actual[pid][market]
  if not isinstance(a,(int,float)) or not math.isfinite(a):continue
  y=int(a>=r["threshold"])
  results.append({**r,"actual":a,"hit":y,"brier":round((p-y)**2,8),
                  "log_loss":round(-(y*math.log(max(p,1e-9))+(1-y)*math.log(max(1-p,1e-9))),8)})
 if not results:raise ValueError("no independently verifiable scored events")
 # A single game cannot establish calibration. Group comparisons must be done
 # across games; this is only one sealed per-game forecast score.
 d={"schema":"sim-v73-prospective-scored/1","game_id":pred["game_id"],
    "lock_sha256":_sha(lock.read_bytes()),"outcome_sha256":_sha(outcomes.read_bytes()),
    "source_commit":pred["source_commit"],"outcome_source":truth["official_source"],
    "outcome_source_url":truth["source_url"],"outcome_source_sha256":source_hash,
    "n_events_scored":len(results),"n_events_unscored":len(pred["forecast_rows"])-len(results),
    "brier_descriptive":round(mean(x["brier"] for x in results),6),
    "log_loss_descriptive":round(mean(x["log_loss"] for x in results),6),
    "certifies_calibration":False,"notes":"Thresholds within a game and methods are correlated; one-game Brier is descriptive only. No refit on held-out outcomes.",
    "events":results}
 output.parent.mkdir(parents=True,exist_ok=True)
 output.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
 return d

def main():
 ap=argparse.ArgumentParser()
 sub=ap.add_subparsers(dest="action",required=True)
 a=sub.add_parser("freeze");a.add_argument("--sim",type=Path,required=True);a.add_argument("--kickoff",required=True)
 a.add_argument("--frozen-at",required=True);a.add_argument("--commit",required=True);a.add_argument("--out",type=Path,required=True)
 a=sub.add_parser("score");a.add_argument("--lock",type=Path,required=True);a.add_argument("--outcomes",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
 args=ap.parse_args()
 d=(freeze(args.sim,args.kickoff,args.frozen_at,args.commit,args.out)
    if args.action=="freeze" else score(args.lock,args.outcomes,args.out))
 print(json.dumps({"action":args.action,"game_id":d["game_id"],"rows":len(d.get("forecast_rows",d.get("events",[]))),
                   "calibration_certified":False}))
if __name__=="__main__":main()
