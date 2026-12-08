"""ESPN play-by-play directional audit. Descriptive; not certified NGS/PFF charting.

- Throw side is QB pass destination (left/middle/right), NOT pass-rush approach.
- Rush lane is the offensive carry direction; tackles are credited only as text-named.
- Sack side / attacking edge and blockers beaten are unknown absent charting.
- Named catch tacklers must NOT be mislabeled as the responsible coverage defender.
"""
from __future__ import annotations
import argparse, collections, json, re, urllib.request
from datetime import datetime, timezone
from pathlib import Path

EVENTS={"SEA_SF":"401873091","NE_LAC":"401873093","WAS_ARI":"401873092"}
HEADERS={"User-Agent":"nfl-matchup-database directional research 2026"}
PASS=re.compile(r"\bpass\s+(?:incomplete\s+)?(short|deep)\s+(left|middle|right)\b",re.I)
RUN=re.compile(r"\b(?:up the middle|(?:left|right)\s+(?:end|tackle|guard))\b",re.I)
SACK=re.compile(r"\bsacked\b",re.I)
BRACKET=re.compile(r"\[([^\]]+)\]")
DEFENDERS=re.compile(r"\(([^()]+)\)\s*(?:\.|$)")
QB=re.compile(r"\b([A-Z][a-zA-Z.'-]*\.[A-Z][a-zA-Z.'-]*)\s+(?:pass|sacked)",re.I)

def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers=HEADERS),timeout=20) as response:
  return json.load(response)
def unique_plays(doc):
 dr=doc.get("drives") or {};seen=set();out=[]
 for drive in dr.get("previous",[])+([dr["current"]] if dr.get("current") else []):
  off=(drive.get("team") or {}).get("abbreviation")
  for play in drive.get("plays") or []:
   key=play.get("id")
   if key in seen:continue
   seen.add(key);out.append((off,play))
 return out
def entity_dict():return collections.defaultdict(lambda:{"plays":0,"yards":0,"completed":0,"incomplete":0,"sacks":0,"tackles_named":collections.Counter(),"pressure_annotations":collections.Counter(),"explosive20":0})
def inspect(doc,game):
 by_offense=collections.defaultdict(lambda:{"passing":entity_dict(),"rushing":entity_dict(),"sacks":{"total":0,"named_defenders":collections.Counter(),"offensive_leak_side":"UNKNOWN_UNCHARTED"},"qb_throw_direction":collections.defaultdict(lambda:collections.Counter()),"defensive_stops_named":collections.Counter()})
 for off,p in unique_plays(doc):
  if not off:continue
  t=p.get("text") or "";typ=(p.get("type") or {}).get("text") or ""
  y=p.get("statYardage") or 0
  team=by_offense[off]
  if typ in ("Pass Reception","Pass Incompletion","Passing Touchdown","Pass Interception Return"):
   m=PASS.search(t)
   side=m.group(2).lower() if m else "UNKNOWN"
   depth=m.group(1).lower() if m else "UNKNOWN"
   key=side+"/"+depth
   n=team["passing"][key];n["plays"]+=1
   if typ in ("Pass Reception","Passing Touchdown"):n["completed"]+=1;n["yards"]+=max(0,y)
   else:n["incomplete"]+=1
   if y>=20 and typ in ("Pass Reception","Passing Touchdown"):n["explosive20"]+=1
   qb=QB.search(t)
   if qb:team["qb_throw_direction"][qb.group(1)][side]+=1
   # On incompletions these are identified breakups. On catches tackle, not coverage.
   if typ in ("Pass Reception","Passing Touchdown"):
    m2=DEFENDERS.search(t.strip())
    if m2 and not re.search("Shotgun|No Huddle|Field Goal",m2.group(1),re.I):
     for defender in m2.group(1).split(";"):
      defender=defender.strip()
      if re.search(r"[A-Za-z]+",defender):
       n["tackles_named"][defender]+=1;team["defensive_stops_named"][defender]+=1
   for piece in BRACKET.findall(t):
    if piece.strip():n["pressure_annotations"][piece.strip()]+=1
  elif typ in ("Rush","Rushing Touchdown"):
   m=RUN.search(t);lane=m.group().lower() if m else "UNKNOWN"
   n=team["rushing"][lane];n["plays"]+=1;n["yards"]+=int(y)
   if y>=20:n["explosive20"]+=1
   d=DEFENDERS.search(t.strip())
   if d:
    for defender in d.group(1).split(";"):
     defender=defender.strip()
     if re.search(r"[A-Za-z]+",defender):
      n["tackles_named"][defender]+=1;team["defensive_stops_named"][defender]+=1
  if SACK.search(t) and "sacked" in t.lower():
   team["sacks"]["total"]+=1
   m=DEFENDERS.search(t.strip())
   if m:team["sacks"]["named_defenders"][m.group(1).strip()]+=1
 result={}
 for off,row in by_offense.items():
  passrows={k:{**{j:v for j,v in dat.items() if j not in ("tackles_named","pressure_annotations")},
                   "tacklers_named_not_coverage":dict(dat["tackles_named"]),
                   "pass_rush_annotations_unvalidated":dict(dat["pressure_annotations"]),
                   "completion_rate":round(dat["completed"]/dat["plays"],3) if dat["plays"] else None}
             for k,dat in row["passing"].items()}
  rushrows={k:{"attempts":dat["plays"],"yards":dat["yards"],
               "yards_per_carry":round(dat["yards"]/dat["plays"],2) if dat["plays"] else None,
               "explosive20":dat["explosive20"],"named_tacklers":dict(dat["tackles_named"])}
            for k,dat in row["rushing"].items()}
  result[off]={"pass_destinations":passrows,"rush_lanes":rushrows,
               "qb_target_side_attempts":{k:dict(v) for k,v in row["qb_throw_direction"].items()},
               "sacks":{"count":row["sacks"]["total"],
                        "text_named_defenders":dict(row["sacks"]["named_defenders"]),
                        "attacking_edge":"UNKNOWN_UNCHARTED",
                        "offensive_line_side_beaten":"UNKNOWN_UNCHARTED"},
               "named_tacklers_all_lanes_not_official_tackle_counts":dict(row["defensive_stops_named"])}
 return {"game":game,"event_id":EVENTS[game],"capture_utc":datetime.now(timezone.utc).isoformat(),
         "state":((doc.get("header") or {}).get("competitions") or [{}])[0].get("status",{}).get("type",{}).get("name"),
         "plays":len(unique_plays(doc)),"by_offense":result,
         "confidence":"DESCRIPTIVE_PBP_ONLY",
         "not_available":["pass-rush arrival edge","which offensive lineman lost","QB pressure rate","blitz rate",
                          "true coverage defender on each catch","official defender tackle counts"],
         "repeatability":"REQUIRES_MULTIGAME_ASOF_COUNTS_MATCHUP_ADJUSTMENT_AND_OPPONENT_QUALITY"}
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("research/live_2026_w12/directional"))
 p.add_argument("--date",default="20261129");a=p.parse_args()
 summary=[]
 for g,eid in EVENTS.items():
  doc=fetch("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event="+eid)
  info=inspect(doc,g)
  a.out.mkdir(parents=True,exist_ok=True)
  (a.out/(g+".json")).write_text(json.dumps(info,indent=2)+"\n")
  summary.append({"game":g,"plays":info["plays"],"status":info["state"],
                  "offense":{k:{"pass_attempts":sum(x["plays"] for x in v["pass_destinations"].values()),
                                 "rush_attempts":sum(x["attempts"] for x in v["rush_lanes"].values()),
                                 "sacks":v["sacks"]["count"]} for k,v in info["by_offense"].items()}})
 print(json.dumps({"status":"DESCRIPTIVE_CAPTURE_ONLY","games":summary}))
if __name__=="__main__":main()
