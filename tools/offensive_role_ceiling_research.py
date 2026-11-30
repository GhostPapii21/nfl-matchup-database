"""Research-only offensive opportunity / ceiling / role-risk review.

Designed to expose breakouts and low-mean players without silently increasing a
calibrated projection. Only prior-week role logs and frozen pregame board inputs
are used. Requires current game-day roster+QB+starting lineup checks before bet.
"""
from __future__ import annotations
import argparse,json,math
from pathlib import Path

def value(x):
 try:
  v=float(x)
  return v if math.isfinite(v) else None
 except (TypeError,ValueError):return None
def high_quantile(xs,q=.8):
 if not xs:return None
 ar=sorted(xs);idx=max(0,min(len(ar)-1,math.ceil(q*len(ar))-1))
 return ar[idx]
def role_archetype(p):
 a=value(p.get("avg_depth_of_target"))
 if a is None:return "DEPTH_NOT_CHARTED"
 if a<=3:return "SCREEN/YAC"
 if a>=12:return "VERTICAL/EXPLOSIVE"
 return "SHORT_INTERMEDIATE"
def sample_role(role,kind,cutoff_week=12):
 opp="targets" if kind=="receivers" else "carries"
 history=[r for r in (role.get("log") or []) if isinstance(r.get("week"),int) and
          r["week"]<cutoff_week and value(r.get(opp)) is not None and value(r.get("yards")) is not None]
 recent=history[-5:]
 opportunities=[value(r[opp]) for r in recent]
 yards=[value(r["yards"]) for r in recent]
 if not opportunities:return {"n":0,"role_opp_recent":None,"opp_p80":None,"yard_p80":None}
 return {"n":len(recent),"role_opp_recent":round(sum(opportunities)/len(opportunities),2),
  "opp_p80":high_quantile(opportunities),"yard_p80":high_quantile(yards),
  "yards_per_opportunity_recent":round(sum(yards)/max(1,sum(opportunities)),3),
  "opps_recent":opportunities,"yards_recent":yards}
def make_game(board):
 game=board.get("game") or {};out=[]
 for side in board.get("sides",{}).values():
  defense=side.get("defense_allowed") or {}
  qb=side.get("qb") or {};q=(qb.get("this_season") or {}).get("all") or {}
  db=value(q.get("dropbacks"))
  quarterback=qb.get("player");name=side.get("offense")
  players=[]
  for kind in ("receivers","rushers"):
   # Role histories are sometimes sharded across repeated player entries by week.
   # Merge all weeks, newest duplicate wins. Keep one last-shard baseline row.
   roles={}
   for r in (side.get("roles") or {}).get(kind,[]):
    nm=r.get("full_name")
    if not nm:continue
    merged=roles.setdefault(nm,{"log":[]})
    merged.update({k:v for k,v in r.items() if k!="log"})
    merged["log"].extend(r.get("log") or [])
   for merged in roles.values():
    unique={}
    for item in merged["log"]:
     if isinstance(item.get("week"),int):unique[item["week"]]=item
    merged["log"]=[unique[w] for w in sorted(unique)]
   latest={}
   for p in (side.get("opportunity") or {}).get(kind,[]):
    if p.get("player"):latest[p["player"]]=p
   for nm,p in latest.items():
    mean=value(p.get("yards_mean"));o=value(p.get("targets_mean") if kind=="receivers" else p.get("carries_mean"))
    if mean is None or o is None:continue
    role=roles.get(nm) or {};h=sample_role(role,kind,int(game.get("week") or 12));prev=h["role_opp_recent"]
    opp_mult=round(prev/o,2) if prev is not None and o>0 else None
    attr=role_archetype(role) if kind=="receivers" else "RUSHING"
    allow=value(defense.get("wr_rec_yards_pg" if kind=="receivers" and p.get("pos")=="WR" else
                        "te_rec_yards_pg" if kind=="receivers" and p.get("pos")=="TE" else
                        "rb_rec_yards_pg" if kind=="receivers" else "rb_rush_yards_pg"))
    explosive_rate=value(defense.get("explosive_pass_pg" if kind=="receivers" else "explosive_rush_pg"))
    recent_high=h["yard_p80"]
    # Explicit what-if envelope, not an empirical player probability quantile:
    candidate_high=max(mean, recent_high or 0,
                       (h["opp_p80"] or 0)*max(0,h.get("yards_per_opportunity_recent") or 0))
    flaglist=[]
    if db is None or db<40:flaglist.append("QB_SMALL_OR_MISSING_DROPBACK_SAMPLE")
    if h["n"]<3:flaglist.append("PLAYER_RECENT_ROLE_THIN")
    if not side.get("official_inactives"):flaglist.append("CURRENT_OFFICIAL_INACTIVES_NOT_VERIFIED")
    if role.get("games",0)<5:flaglist.append("PLAYER_FULL_SEASON_SAMPLE_THIN")
    if opp_mult is not None and opp_mult>=1.3:flaglist.append("RECENT_OPPORTUNITY_ABOVE_PROJECTED")
    if kind=="receivers" and value(defense.get("blitz_rate")) is not None and value(defense.get("sack_rate")) is not None:
     if value(defense["blitz_rate"])>=.35 and value(defense["sack_rate"])>=.07:
      flaglist.append("HIGH_OPPONENT_BLITZ_AND_SACK_RATE_RECEPTION_CONVERSION_RISK")
    if attr=="SCREEN/YAC":flaglist.append("YAC_SCHEME_COMPATIBILITY_REVIEW")
    if attr=="VERTICAL/EXPLOSIVE":flaglist.append("EXPLOSIVE_TAIL_REVIEW")
    if attr=="RUSHING" and allow is not None and allow>=100:flaglist.append("RUN_DEFENSE_POTENTIAL_VOLUME_UPSIDE")
    # Defensive PG allowances alone do not determine this player's specific opportunity.
    high_flag=bool(recent_high is not None and recent_high>= (80 if kind=="receivers" else 100))
    if candidate_high>= (80 if kind=="receivers" else 100):flaglist.append("UPPER_SCENARIO_ABOVE_MARKET_MILESTONE")
    if not high_flag and attr=="SCREEN/YAC":flaglist.append("HIDDEN_ROLE_BREAKOUT_REQUIRES_QB_ROUTE_EVIDENCE")
    rank_evidence=round( min(100, 30*min(2,(prev or 0)/(7 if kind=="receivers" else 16))+
       30*min(2, (recent_high or 0)/(80 if kind=="receivers" else 100))+
       20*min(2,(explosive_rate or 0)/(3 if kind=="receivers" else 1)) ),2)
    players.append({"player":nm,"kind":kind,"position":p.get("pos"),"archetype":attr,
      "baseline_mean":round(mean,1),"baseline_opportunities":round(o,2),
      "prior_five_tracked":h,"recent_to_baseline_opportunity_ratio":opp_mult,
      "hypothetical_high_yards":round(candidate_high,1),
      "hypothetical_high_is_calibrated_probability":False,
      "opponent_position_yards_allowed_per_game":allow,
      "opponent_explosive_plays_per_game":explosive_rate,
      "source_qb":quarterback,"qb_dropbacks_prior":db,
      "player_opportunity_evidence_index_uncalibrated":rank_evidence,
      "alerts":flaglist,
      "pre_bet_gate":"NOT_READY_UNTIL_OFFICIAL_ACTIVE_QB_ROUTE_LINE_MATCHUP_CHECK"})
  players.sort(key=lambda x:(-x["player_opportunity_evidence_index_uncalibrated"],-x["hypothetical_high_yards"],x["player"]))
  volume=sorted([p for p in players if p["kind"]=="receivers"],
     key=lambda p:(-(p["prior_five_tracked"]["role_opp_recent"] or 0),-p["baseline_opportunities"]))
  vertical=sorted([p for p in players if p["archetype"]=="VERTICAL/EXPLOSIVE"],
     key=lambda p:(-p["player_opportunity_evidence_index_uncalibrated"],-p["hypothetical_high_yards"]))
  yac=sorted([p for p in players if p["archetype"]=="SCREEN/YAC"],
     key=lambda p:(-(p["prior_five_tracked"]["role_opp_recent"] or 0),-p["hypothetical_high_yards"]))
  rushing=sorted([p for p in players if p["kind"]=="rushers"],
     key=lambda p:(-(p["prior_five_tracked"]["role_opp_recent"] or 0),-p["hypothetical_high_yards"]))
  archetype_lanes={"target_volume":[p["player"] for p in volume[:3]],
                   "vertical_explosive":[p["player"] for p in vertical[:3]],
                   "screen_yac":[p["player"] for p in yac[:3]],
                   "rush_volume":[p["player"] for p in rushing[:3]]}
  out.append({"team":name,"opponent":side.get("defense"),"qb":quarterback,
     "shortlist":players[:12],"archetype_lanes":archetype_lanes,"all_players":players})
 return {"game":game.get("game_id"),"date":game.get("date"),
   "status":"RESEARCH_ONLY_UNCALIBRATED_UPSIDE_NOT_PROJECTION_READY",
   "outcomes_used_in_scoring":False,
   "warnings":["hypothetical_high_yards is a what-if envelope, NOT a p80/p90 or sportsbook-edge estimate",
    "market lines and vig not considered","some frozen boards include stale traded/inactive players",
    "no receiver-CB shadow or pass-block assignment without charted snaps",
    "no inferred QB chemistry with substitute passer","defensive team yardage allowance not a direct per-player boost"],
   "teams":out}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--board",type=Path)
 ap.add_argument("--root",type=Path,default=Path("dashboard/data"))
 ap.add_argument("--slate",default="2026-11-29")
 ap.add_argument("--out",type=Path,required=True);a=ap.parse_args()
 files=[a.board] if a.board else sorted(a.root.glob("2026_12_*.json"))
 results=[]
 for f in files:
  if not f or not f.exists():raise SystemExit("BOARD_MISSING")
  b=json.loads(f.read_text())
  if (b.get("game") or {}).get("date")==a.slate:results.append(make_game(b))
 if not results:raise SystemExit("NO_MATCHING_GAMES")
 a.out.parent.mkdir(parents=True,exist_ok=True)
 a.out.write_text(json.dumps({"total_games":len(results),"games":results},indent=2)+"\n")
 print(json.dumps({"games":len(results),"status":"RESEARCH_ONLY",
   "scored_players":sum(len(t["all_players"]) for g in results for t in g["teams"])}))
if __name__=="__main__":main()
