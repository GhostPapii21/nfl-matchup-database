"""As-of pregame directional offense/defense matchup diagnostics.

Uses *frozen pregame* board pass zones and rush directions, never game-day outcome.
Throw direction != pass-rush arrival edge. Run lane != responsibility of named defender.
No unsupported pressure-side, pass block loss, one-on-one assignment or sack prop claim.
"""
from __future__ import annotations
import argparse, json, statistics
from datetime import datetime,timezone
from pathlib import Path

DIRECTIONS=("left","middle","right")
def direction(zone):
 s=str(zone or "").strip().lower()
 # Accept only charted pass destination labels, never a free-text sack or blocker phrase.
 if s not in ("short left","short middle","short right","deep left","deep middle","deep right"):
  return None
 return s.rsplit(" ",1)[-1]
def stable_metric(rows,field,opportunities):
 vals=[(float(x[field]),int(x[opportunities])) for x in rows if x.get(field) is not None and x.get(opportunities) is not None]
 if not vals:return None
 weight=sum(n for _,n in vals)
 return round(sum(v*n for v,n in vals)/weight,4) if weight else None
def pass_breakdown(rows):
 out={}
 for side in DIRECTIONS:
  ar=[r for r in rows if direction(r.get("zone"))==side]
  n=sum(int(r.get("attempts") or 0) for r in ar)
  ypa=stable_metric(ar,"yards_per_attempt","attempts")
  comp=stable_metric(ar,"completion_rate","attempts")
  out[side]={"attempts":n,"attempt_share":None,"yards_per_attempt":ypa,
              "completion_rate":comp,"explosives":sum(int(r.get("explosive") or 0) for r in ar)}
 total=sum(v["attempts"] for v in out.values())
 for side in out:out[side]["attempt_share"]=round(out[side]["attempts"]/total,3) if total else None
 return out
def run_breakdown(rows):
 out={}
 for lane in ("left end","left tackle","left guard","middle","right guard","right tackle","right end"):
  arr=[r for r in rows if str(r.get("direction","")).lower()==lane]
  attempts=sum(int(r.get("carries") or 0) for r in arr)
  yards=sum(int(r.get("yards") or 0) for r in arr)
  out[lane]={"carries":attempts,"yards":yards,
             "ypc":round(yards/attempts,3) if attempts else None,
             "explosive":sum(int(r.get("explosive") or 0) for r in arr)}
 return out
def safe_matchup(board):
 game=board.get("game") or {}
 sides=[]
 for data in (board.get("sides") or {}).values():
  pzones=data.get("pass_zones") or {}
  offense=pass_breakdown(pzones.get("offense") or [])
  defense=pass_breakdown(pzones.get("defense_allowed") or [])
  lineup=data.get("official_inactives") or []
  lane_off=run_breakdown(data.get("run_game_by_direction") or [])
  lane_def=run_breakdown(data.get("run_defense_by_direction") or [])
  candidates=[]
  for side in DIRECTIONS:
   o=offense[side];d=defense[side]
   # Normalized *relative* opportunity vs this defense, not predictive hit probability.
   # If neither has sufficient samples, abstain.
   if o["attempts"]<15 or d["attempts"]<15:
    candidates.append({"direction":side,"rating":"INSUFFICIENT_SAMPLE","sample_off":o["attempts"],"sample_def":d["attempts"]})
   else:
    candidates.append({"direction":side,"rating":"DESCRIPTIVE_ONLY",
       "sample_off":o["attempts"],"sample_def":d["attempts"],
       "offense_attempt_share":o["attempt_share"],"defense_ypa_allowed":d["yards_per_attempt"],
       "defense_completion_allowed":d["completion_rate"],
       "defense_explosives_per_attempt":round(d["explosives"]/d["attempts"],4)})
  runlanes=[]
  for lane in lane_off:
   o=lane_off[lane];d=lane_def[lane]
   if o["carries"]<10 or d["carries"]<10:continue
   runlanes.append({"lane":lane,"offense_carries":o["carries"],"offense_ypc":o["ypc"],
                    "defense_carries_faced":d["carries"],"defense_ypc_allowed":d["ypc"],
                    "opponent_adjusted":False})
  defenders=data.get("defenders") or {}
  players=(defenders.get("coverage") or [])
  cover=[{"player":p.get("player"),"position":p.get("position"),"targets":p.get("targets"),
           "completions_allowed":p.get("completions"),"yards_per_target":p.get("yards_per_target"),
           "td_allowed":p.get("td_allowed"),"interceptions":p.get("interceptions"),
           "coverage_side":"UNKNOWN_NO_ALIGNMENT_CHART"} for p in players]
  # Make every active receiver's repeatable role visible, including screen/YAC
  # candidates with small air-yard share. This is not QB-specific first-read proof.
  receiver_roles=[]
  projected={p.get("player"):p for p in ((data.get("opportunity") or {}).get("receivers") or [])}
  for p in ((data.get("roles") or {}).get("receivers") or []):
   name=p.get("full_name")
   if not name:continue
   prior=(p.get("log") or [])[-5:]
   t=[int(x["targets"]) for x in prior if x.get("targets") is not None]
   adot=p.get("avg_depth_of_target")
   pproj=projected.get(name) or {}
   receiver_roles.append({"player":name,"position":p.get("pos"),"target_share":p.get("target_share"),
     "baseline_targets":pproj.get("targets_mean"),"baseline_receptions":pproj.get("receptions_mean"),
     "baseline_yards":pproj.get("yards_mean"),"last_five_tracked_targets":t,
     "last_five_games_tracked":len(t),"aDOT":adot,
     "air_yards_share":p.get("air_yards_share"),
     "explosive_plays_in_sample":p.get("explosive"),"games_in_sample":p.get("games"),
     "route_profile_proxy":("SHORT_SCREEN_YAC_CANDIDATE" if adot is not None and adot<=3
                          else "VERTICAL_CANDIDATE" if adot is not None and adot>=12
                          else "INTERMEDIATE_CANDIDATE" if adot is not None else "UNKNOWN"),
     "quarterback_specific_target_preference":"MISSING_QB_PLAYER_ON_FIELD_TARGET_SPLITS",
     "pressure_specific_receiver_usage":"MISSING_QB_PRESSURE_TARGET_SPLITS",
     "active_roster_gate":"REQUIRES_OFFICIAL_GAMEDAY_ACTIVE_MATCH"})
  sides.append({"offense":data.get("offense"),"defense":data.get("defense"),
     "qb":(data.get("qb") or {}).get("player"),
     "pass_offense_by_direction":offense,"pass_defense_allowed_by_direction":defense,
     "pass_matchup_candidate_directions":candidates,
     "rush_offense_lanes":lane_off,"rush_defense_allowed_lanes":lane_def,
     "rush_matchups":runlanes,"receiver_archetype_watchlist":receiver_roles,
     "defender_coverage_metrics_without_verified_side_assignment":cover,
     "official_inactives_as_in_board":lineup,
     "pass_rush_entry_side":"MISSING_CHARTED_PRESSURE_DATA",
     "offensive_blocker_beaten_by_side":"MISSING_CHARTED_BLOCKING_DATA",
     "sack_prop_by_defender":"REFUSED_INSUFFICIENT_EDGE_PRESSURE_EVIDENCE"})
 return {"game_id":game.get("game_id"),"date":game.get("date"),
         "source":"frozen pregame dashboard data / existing season charting",
         "status":"RESEARCH_ONLY_DIRECTIONAL_NO_SACK_PROP_CERTIFICATION",
         "asof_integrity":"REQUIRES_FROZEN_BOARD_PRE_KICKOFF_TIMESTAMP_FOR_PROSPECTIVE_USE",
         "limitations":["pass location is not edge pressure direction",
           "defensive pass destination is not defender alignment",
           "tackler is not necessarily coverage assignment",
           "single-game pattern requires prior five/ten game persistence tests",
           "missing offensive blocker loss / pressure-origin tracking"],
         "sides":sides}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--board",type=Path)
 p.add_argument("--slate",default="2026-11-29")
 p.add_argument("--root",type=Path,default=Path("dashboard/data"))
 p.add_argument("--out",type=Path,required=True)
 a=p.parse_args()
 boards=[a.board] if a.board else sorted(a.root.glob("*.json"))
 docs=[]
 for f in boards:
  b=json.loads(f.read_text())
  if b.get("game",{}).get("date")!=a.slate:continue
  docs.append(safe_matchup(b))
 a.out.parent.mkdir(parents=True,exist_ok=True)
 payload={"status":"RESEARCH_ONLY_DIRECTIONAL","created_utc":datetime.now(timezone.utc).isoformat(),
          "games":docs,"total_games":len(docs)}
 if not docs:raise SystemExit("NO_MATCHING_PREGAME_BOARDS")
 a.out.write_text(json.dumps(payload,indent=2)+"\n")
 print("DIRECTIONAL_PREGAME_GAMES",len(docs),"output",a.out)
if __name__=="__main__":main()
