"""Historical team QB sacks, pass destination and sack-attribution replay.

ESPN official-summary PBP is enough for sack counts, named sack participants and
pass destination, not pass-rusher alignment/pressure origin, blockers beaten, or
blitz/pressure rate. Do not infer sack side from throw side or 'at IND 25'.
"""
from __future__ import annotations
import argparse,collections,json,re,urllib.request
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York")
SCOREBOARD="https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={year}&seasontype=2&limit=500"
SUMMARY="https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={eid}"
PASS_SIDE=re.compile(r"\bpass (?:incomplete )?(?:short|deep) (left|middle|right)\b",re.I)
SACK_NAME=re.compile(r"\(([^()]*)\)\s*\.?$")
QB_NAME=re.compile(r"\b([A-Z][A-Za-z.'-]*\.[A-Z][A-Za-z.'-]*)\s+sacked\b")
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"sports-research-audit/1"}),timeout=22) as r:return json.load(r)
def games(team,asof,all_events):
 arr=[]
 for e in all_events:
  co=e["competitions"][0]
  teams=[x["team"]["abbreviation"] for x in co["competitors"]]
  kickoff_local=datetime.fromisoformat(e["date"].replace("Z","+00:00")).astimezone(ET).date().isoformat()
  if team not in teams or kickoff_local>asof or co["status"]["type"]["state"]!="post":continue
  arr.append({"date":kickoff_local,"opponent":next(t for t in teams if t!=team),"eid":e["id"]})
 return sorted(arr,key=lambda x:(x["date"],x["eid"]))[-5:]
def analyze(team,date,opp,doc):
 comp=(doc.get("header") or {}).get("competitions") or [{}]
 status=comp[0].get("status",{}).get("type",{}).get("name","UNKNOWN")
 dr=doc.get("drives") or {}
 plays=[];seen=set()
 for drive in dr.get("previous",[])+([dr["current"]] if dr.get("current") else []):
  if (drive.get("team") or {}).get("abbreviation")!=team:continue
  for p in drive.get("plays",[]):
   if p.get("id") in seen:continue
   seen.add(p.get("id"));plays.append(p)
 sacks=[];dest=collections.Counter()
 for p in plays:
  text=p.get("text") or "";stype=(p.get("type") or {}).get("text","")
  if "sacked" in text.lower():
   m=SACK_NAME.search(text.strip())
   q=QB_NAME.search(text)
   sacks.append({"play_id":p.get("id"),"quarter":p.get("period",{}).get("number"),
     "clock":p.get("clock",{}).get("displayValue"),"qb":q.group(1) if q else "UNKNOWN",
     "yardage":p.get("statYardage"),"text":text,
     "sack_defenders_from_text":m.group(1) if m else "UNKNOWN",
     "pass_rush_entry_side":"UNKNOWN_UNCHARTED","blocker_beaten":"UNKNOWN_UNCHARTED",
     "blitz_on_play":"UNKNOWN_UNCHARTED"})
  if stype in ("Pass Reception","Pass Incompletion","Pass Interception Return","Passing Touchdown"):
   m=PASS_SIDE.search(text)
   dest[m.group(1).lower() if m else "unknown"]+=1
 passers=[]
 for side in (doc.get("boxscore") or {}).get("players",[]):
  if side.get("team",{}).get("abbreviation")!=team:continue
  for stat in side.get("statistics",[]):
   if stat.get("name")!="passing":continue
   for a in stat.get("athletes",[]):
    vals=dict(zip(stat.get("keys") or [],a.get("stats") or []))
    passers.append({"name":a["athlete"]["displayName"],"passes":vals.get("completions/passingAttempts"),
                    "sacks_sack_yards_lost":vals.get("sacks-sackYardsLost")})
 return {"date":date,"opponent":opp,"status":status,"play_count":len(plays),
         "sacks_allowed":len(sacks),"passers":passers,"pass_target_direction":dict(dest),
         "sack_events":sacks}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--team",default="IND");p.add_argument("--asof",default="2026-11-29")
 p.add_argument("--out",required=True,type=Path);a=p.parse_args()
 slate=games(a.team,a.asof,fetch(SCOREBOARD.format(year=a.asof[:4]))["events"])
 if len(slate)!=5:raise SystemExit("NOT_FIVE_OFFICIAL_FINALS")
 rows=[analyze(a.team,g["date"],g["opponent"],fetch(SUMMARY.format(eid=g["eid"]))) for g in slate]
 sacked=sum(g["sacks_allowed"] for g in rows)
 out={"team":a.team,"asof":a.asof,"captured_at_utc":datetime.now(timezone.utc).isoformat(),
      "status":"DESCRIPTIVE_FIVE_GAME_SACKS_CONFIRMED_PRESSURE_SIDE_NOT_CHARTED",
      "total_games":len(rows),"sacks_allowed":sacked,"sacks_per_game":round(sacked/len(rows),3),
      "games":rows,
      "limitations":["Pass location left/middle/right is not pass-rush entry side",
        "Sack yard line does not reveal failed tackle or guard",
        "QB change alters time-to-throw and sack rate; isolate before inferring line weakness",
        "A 5-game sample alone does not establish an exploitable sack prop",
        "Actual pass rush origin, protection losses, QB pressure rate and blitz rate need charted NGS/PFF/film"]}
 a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(out,indent=2)+"\n")
 print(json.dumps({"team":a.team,"sacks":sacked,"games":[{"date":x["date"],"opponent":x["opponent"],
   "sacks":x["sacks_allowed"],"passes_by_side":x["pass_target_direction"],"QBs":x["passers"]}
   for x in rows]}))
if __name__=="__main__":main()
