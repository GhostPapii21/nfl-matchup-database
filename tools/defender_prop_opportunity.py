"""Frozen-pre-game defensive prop research candidate board.

Produces candidates, not calibrated sack/interception probabilities.
A defender pressure count per charted game is not a verified pressure rate
or a pass-rush side. No claims of blocker assignment or positive betting EV.
"""
import argparse,json,math
from pathlib import Path
def clean(x):
 try:return float(x)
 except (TypeError,ValueError):return None
def score_game(board):
 g=board.get("game") or {};rows=[]
 for side in board.get("sides",{}).values():
  defense=side.get("defense");offense=side.get("offense")
  qb=side.get("qb") or {};season=(qb.get("this_season") or {}).get("all") or {}
  qb_sack=clean(season.get("sack_rate"))
  qb_int=clean(season.get("int"))
  qb_attempts=clean(season.get("attempts"))
  defenders=side.get("defenders") or {}
  rushers=[];corners=[]
  for p in defenders.get("pass_rush") or []:
   games=clean(p.get("games"));pressures=clean(p.get("pressures"))
   sacks=clean(p.get("sacks"))
   if not games or pressures is None or sacks is None:continue
   if games<3:status="THIN_SAMPLE"
   else:status="RESEARCH_CANDIDATE"
   pressures_pg=pressures/games;sacks_pg=sacks/games
   # A descriptive standardized prioritization, explicitly NOT probability/edge.
   evidence=round(min(100,20*pressures_pg+30*sacks_pg+(qb_sack or 0)*100),1)
   rushers.append({"player":p.get("player"),"games":int(games),
      "pressures_per_game":round(pressures_pg,2),"sacks_per_game":round(sacks_pg,3),
      "opponent_qb_sack_rate":qb_sack,
      "priority_index_uncalibrated":evidence,"status":status,
      "pressure_origin":"UNKNOWN_NO_ALIGNMENT","blocker_beaten":"UNKNOWN_NO_PASSBLOCK_DATA",
      "active_status":"UNVERIFIED_NEEDS_GAME_DAY_ROSTER",
      "defender_sack_probability":None,"specific_side_edge":None})
  for p in defenders.get("coverage") or []:
   targets=clean(p.get("targets"));ints=clean(p.get("interceptions"))
   if not targets or ints is None:continue
   corners.append({"player":p.get("player"),"position":p.get("position"),
       "interceptions":ints,"targets_in_coverage":targets,
       "interceptions_per_charted_target":round(ints/targets,4),
       "qb_prior_interceptions":qb_int,"qb_prior_attempts":qb_attempts,
       "individual_interception_probability":None,
       "coverage_alignment_side":"UNKNOWN_NO_SNAP_CHART",
       "active_status":"UNVERIFIED_NEEDS_GAME_DAY_ROSTER"})
  rushers.sort(key=lambda p:p["priority_index_uncalibrated"],reverse=True)
  corners.sort(key=lambda p:p["interceptions_per_charted_target"],reverse=True)
  rows.append({"offense":offense,"defense":defense,"qb":qb.get("player"),
    "qb_recent_sack_rate_proxy":qb_sack,
    "sack_candidates":rushers,"interception_candidates":corners,
    "not_measured":["individual blocker failure by snap","pressure side of offensive line",
       "QB hold time vs defender rush win time","man/zone actual target side matchup",
       "active line replacement snaps and verified defender role",
       "market-implied vig-free probability and calibrated outcomes"]})
 return {"game_id":g.get("game_id"),"asof":g.get("date"),
   "status":"RESEARCH_ONLY_DEFENDER_CANDIDATES_NOT_SACK_OR_INT_PREDICTIONS",
   "sides":rows}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,default=Path("dashboard/data"))
 ap.add_argument("--slate",default="2026-11-29");ap.add_argument("--out",required=True,type=Path);a=ap.parse_args()
 rows=[]
 for file in sorted(a.root.glob("2026_12_*.json")):
  doc=json.loads(file.read_text())
  if doc.get("game",{}).get("date")!=a.slate:continue
  rows.append(score_game(doc))
 if not rows:raise SystemExit("NO_DATED_GAMES")
 # Historical weekly data can include traded players on both defensive teams.
 # Do not treat such duplicates as certified roster/position-based prop candidates.
 teams_by_player={}
 for game in rows:
  for side in game["sides"]:
   for p in side["sack_candidates"]:
    if p.get("player"):teams_by_player.setdefault(p["player"],set()).add(side["defense"])
 collisions={n:sorted(v) for n,v in teams_by_player.items() if len(v)>1}
 for game in rows:
  for side in game["sides"]:
   for p in side["sack_candidates"]:
    if p.get("player") in collisions:
     p["status"]="ROSTER_COLLISION_HOLD"
     p["active_status"]="REQUIRES_OFFICIAL_CURRENT_TEAM_VERIFICATION"
     p["priority_index_uncalibrated"]=None
 a.out.parent.mkdir(parents=True,exist_ok=True)
 a.out.write_text(json.dumps({"status":"RESEARCH_ONLY","games":rows,"count":len(rows),
     "roster_collision_holds":collisions},indent=2)+"\n")
 print(json.dumps({"count":len(rows),"status":"RESEARCH_ONLY_NOT_CALIBRATED",
   "candidates":sum(len(s["sack_candidates"]) for g in rows for s in g["sides"]),
   "roster_collision_holds":collisions}))
if __name__=="__main__":main()
