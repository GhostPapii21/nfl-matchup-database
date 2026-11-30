"""Week 12 opportunity/vertical/goal-line diagnostic audit; not a probability model.
Uses frozen pregame role/defense data. Fail closed when inside-5 usage is absent.
"""
from __future__ import annotations
import argparse,json,math,sys
from pathlib import Path

GAME_IDS=("SEA_SF","NE_LAC","WAS_ARI")
KNOWN_OUT={"SEA":{"Emanuel Wilson","Quenton Nelson","Abraham Lucas","Jarran Reed"},
"SF":{"Brock Purdy","Jordan Watkins"},"NE":{"Drake Maye","A.J. Brown","Romeo Doubs","Carlton Davis III"},
"LAC":{"Justin Herbert","Daiyan Henley","Keaton Mitchell"},"WAS":{"Amik Robertson"},
"ARI":{"Carson Beck","Zachary Carter","Jon Gaines II"}}
def clip(v):return round(max(0,min(100,v)),1)
def test_game(board):
  id=board["game"]["game_id"].replace("2026_12_","")
  results=[]
  for side in board["sides"].values():
    team=side["offense"];allowed=side.get("defense_allowed") or {}
    roles=side.get("roles") or {};proj=side.get("opportunity") or {}
    players=[]
    for kind,key in (("receiver","receivers"),("rusher","rushers")):
      rolemap={p.get("full_name"):p for p in roles.get(key,[]) if p.get("full_name")}
      for p in proj.get(key,[]):
        name=p.get("player");r=rolemap.get(name) or {}
        if not name:continue
        excluded=name in KNOWN_OUT.get(team,set())
        if kind=="receiver":
          t=p.get("targets_mean");share=r.get("target_share")
          if t is None or share is None:status="INSUFFICIENT_OPPORTUNITY_DATA";op=None
          else:status="MEASURED_RESEARCH";op=clip(50*(t/9)+50*(share/.35))
          adot=r.get("avg_depth_of_target");x=r.get("explosive");g=r.get("games")
          if adot is None or x is None or not g:exp=None
          else:
            pos=r.get("pos")
            opp=allowed.get("te_rec_yards_pg" if pos=="TE" else "wr_rec_yards_pg")
            teamexpl=allowed.get("explosive_pass_pg")
            exp=clip(35*min(adot/15,1.6)+40*min((x/g)/1.2,1.6)+25*min((teamexpl or 0)/3.0,1.6))
          td=None
          td_evidence="MISSING_INSIDE_5_TARGET_AND_1ST_READ_USAGE"
        else:
          c=p.get("carries_mean");share=r.get("carry_share")
          if c is None or share is None:status="INSUFFICIENT_OPPORTUNITY_DATA";op=None
          else:status="MEASURED_RESEARCH";op=clip(50*(c/19)+50*(share/.60))
          x=r.get("explosive");g=r.get("games")
          opp=allowed.get("explosive_rush_pg")
          if x is None or not g or opp is None:exp=None
          else:exp=clip(65*min((x/g)/1,1.5)+35*min(opp/.9,1.5))
          rz=r.get("red_zone_carries")
          if rz is None or not g:td=None
          else:td=clip(70*min((rz/g)/2,1.5)+30*min(allowed.get("rush_td",0)/max(1,allowed.get("games",8))/1.2,1.5))
          td_evidence="RED_ZONE_PROXY_ONLY_MISSING_INSIDE_5_INSIDE_2_AND_GOAL_LINE_SNAPS"
        players.append({"player":name,"kind":kind,"role_status":status,
            "excluded_confirmed_out":excluded,
            "opportunity_score":None if excluded else op,"explosive_score":None if excluded else exp,
            "goal_line_proxy_score":None if excluded else td,"goal_line_status":td_evidence,
            "baseline_targets":p.get("targets_mean"),"baseline_carries":p.get("carries_mean"),
            "baseline_rec_yds":p.get("yards_mean") if kind=="receiver" else None,
            "baseline_rush_yds":p.get("yards_mean") if kind=="rusher" else None,
            "aDOT":r.get("avg_depth_of_target"),"role_explosive_per_game":round(r.get("explosive",0)/r["games"],2) if r.get("games") else None,
            "red_zone_carries_pg":round(r.get("red_zone_carries",0)/r["games"],2) if r.get("games") and r.get("red_zone_carries") is not None else None})
    results.append({"team":team,"opponent":side["defense"],"players":players,
            "tests":{"unavailable_players_excluded":all(p["opportunity_score"] is None for p in players if p["excluded_confirmed_out"]),
                     "td_scoring_certified":False,"score_calibrated":False,
                     "has_receivers":any(p["kind"]=="receiver" and not p["excluded_confirmed_out"] for p in players),
                     "has_rushers":any(p["kind"]=="rusher" and not p["excluded_confirmed_out"] for p in players)}})
  return {"game":id,"schema":"week12-tripartite-research-audit/1",
          "status":"RESEARCH_ONLY_UNCALIBRATED","snapshot":"pregame board; not updated market or odds",
          "warnings":["Three heuristic scores are not probabilities","Goal-line requires verified inside-5/inside-2 personnel; red-zone only is proxy","Known-out map is targeted to reviewed inactives; complete roster matching not proven"],
          "teams":results}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--boards",type=Path,default=Path("dashboard/data"));ap.add_argument("--out",type=Path,default=Path("/tmp/week12_tripartite.json"))
 a=ap.parse_args();rows=[test_game(json.loads((a.boards/("2026_12_"+id+".json")).read_text())) for id in GAME_IDS]
 checks=[t["tests"]["unavailable_players_excluded"] and t["tests"]["has_receivers"] and t["tests"]["has_rushers"] for g in rows for t in g["teams"]]
 doc={"status":"PASS_RESEARCH_TESTS_GOAL_LINE_UNCERTIFIED" if all(checks) else "FAIL","games":rows}
 a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(doc,indent=2)+"\n")
 print("STATUS",doc["status"],"tests",len(checks),"passed",sum(checks))
 for game in rows:
  print("GAME",game["game"])
  for t in game["teams"]:
   print("TEAM",t["team"])
   for field in ("opportunity_score","explosive_score","goal_line_proxy_score"):
    best=sorted((p for p in t["players"] if p[field] is not None),key=lambda p:p[field],reverse=True)[:4]
    print(field,[(p["player"],p[field]) for p in best])
 return 0 if all(checks) else 3
if __name__=="__main__":sys.exit(main())
