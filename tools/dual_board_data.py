"""Lossless, fail-closed GHOST6 dual-board pregame adapter.

The dashboard history is descriptive research, never independent source attestation.
Missing or mismatched data are explicit. No prices/projections are certified here.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

SCHEMA = "ghost6-dual-board-data/1"
LANES = ("left end", "left tackle", "left guard", "middle", "right guard", "right tackle", "right end")
ZONES = {(d,l) for d in ("behind","short","intermediate","deep") for l in ("left","middle","right")}
ID = re.compile(r"00-\d{7}$")

def clock(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timestamp missing timezone")
    return t.astimezone(timezone.utc)

def clean(o):
    # Keep evidence structured, not embedded base64 photographs.
    if isinstance(o, dict):
        return {k:clean(v) for k,v in o.items() if k != "photo"}
    if isinstance(o, list):
        return [clean(v) for v in o]
    return o

def name_key(name):
    return re.sub(r"[^a-z]","",str(name).lower())

def name_match(short, long):
    a,b=name_key(short),name_key(long)
    if a==b:return True
    parts=str(long).split()
    if len(parts)<2:return False
    return a==name_key(parts[0][0]+parts[-1]) or a==name_key(parts[0][0]+parts[1])

def totals_valid(cells, terms):
    for key, total, nonnegative in terms:
        if not isinstance(total,int) or isinstance(total,bool):return False
        if any(not isinstance(c.get(key),int) or isinstance(c.get(key),bool) or (nonnegative and c[key]<0) for c in cells):return False
        if sum(c[key] for c in cells)!=total:return False
    return True

def build_payload(board_path, cutoff=None, *, spatial_index=None, spatial_index_sha256=None, opportunity_index=None, opportunity_index_sha256=None, repo=None, evidence_dir=None):
    path=Path(board_path)
    raw=path.read_bytes()
    board=json.loads(raw, parse_constant=lambda v: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
    g=board["game"]
    gid,season,week,home,away=(g[k] for k in ("game_id","season","week","home","away"))
    if not isinstance(season,int) or not isinstance(week,int) or week<1 or home==away or gid!=f"{season}_{week:02d}_{away}_{home}":
        raise ValueError("game identity mismatch")
    kickoff=datetime.fromisoformat(g["date"]+"T"+g["kickoff_et"]).replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
    observed=clock(board["board_built_utc"])
    end=clock(cutoff) if isinstance(cutoff,str) else cutoff or observed
    if end.tzinfo is None or not observed<=end<kickoff or board.get("result") is not None:
        raise ValueError("board is not point-in-time pregame evidence")
    missing=[]
    def gap(team, field, reason, required=False):
        missing.append({"team":team,"field":field,"reason":reason,"required":required})
    if end-observed>timedelta(hours=24):gap(None,"freshness","board older than 24 hours at evidence cutoff",True)
    sources=board.get("sources",{})
    if not sources:gap(None,"sources","no source evidence manifest",True)
    for key,source in sources.items():
        stamp=source.get("retrieved_utc")
        if stamp and clock(stamp)>end:raise ValueError(f"future source {key}")
    gap(None,"independent_provenance","upstream source hashes are reported by dashboard, not independently reviewed",True)
    teams,players,qbs={},{},{}
    for team,opp in ((away,home),(home,away)):
        s=clean(board["sides"][f"{team}_vs_{opp}"])
        defense=clean(board["sides"][f"{opp}_vs_{team}"])
        roster=clean(board["teams"][team])
        if s.get("offense")!=team or s.get("defense")!=opp:
            raise ValueError("wrong matchup direction")
        depth=roster.get("depth_chart",{})
        if depth.get("as_of") and clock(depth["as_of"])>end:raise ValueError("future depth chart")
        gap(team,"active_roster","weekly roster and depth chart are not a verified game-day active census",True)
        qb=s.get("qb") or {}
        listed=g.get("listed_qbs",{}).get(team)
        qb_rows=s.get("quarterbacks",[])
        candidates=[x for x in qb_rows if name_match(x.get("player"),listed)]
        selected_id=qb.get("player_id") or (candidates[0].get("player_id") if len(candidates)==1 else None)
        conflicts=[x for x in s.get("offense_injuries",[]) if x.get("position")=="QB" and name_key(x.get("player"))==name_key(listed) and x.get("next_up") and x.get("espn") in ("Doubtful","Out","IR")]
        candidate_name=conflicts[0]["next_up"] if conflicts else listed
        candidate_rows=[x for x in qb_rows if name_match(x.get("player"),candidate_name)]
        candidate_id=candidate_rows[0].get("player_id") if len(candidate_rows)==1 else None
        status="conflict" if conflicts or (qb.get("player") and name_key(qb["player"])!=name_key(listed)) else "unconfirmed"
        qbs[team]={"status":status,"listed_name":listed,"player_id":selected_id if isinstance(selected_id,str) and ID.fullmatch(selected_id) else None,"candidate_name":candidate_name,"candidate_id":candidate_id,"evidence":conflicts,"history":candidate_rows[0] if len(candidate_rows)==1 else None}
        gap(team,"quarterback_decision","listed QB conflicts with availability evidence" if status=="conflict" else "game-specific confirmed starter receipt absent",True)
        gap(team,"defensive_zones","source has legacy six zones, not precise 12-zone defense totals",True)
        gap(team,"qb_zones","no independently reconciled quarterback-specific 12-zone map",True)
        gap(team,"defender_assignment","depth-chart alignment is schematic, not measured",False)
        gap(team,"current_route_participation","historical targeted routes do not establish current full route participation",False)
        gap(team,"current_package_frequency","historical package sample is not current usage",False)
        gap(team,"conditioned_opportunity","game-script and pressure-conditioned player opportunity distributions have not been validated",True)
        team_players={}
        visual=s.get("visual",{})
        for role in ("receivers","rushers","quarterbacks"):
            rows=qb_rows if role=="quarterbacks" else s.get("roles",{}).get(role,[])
            for row in rows:
                pid=row.get("player_id")
                if not isinstance(pid,str) or not ID.fullmatch(pid):
                    gap(team,role,"missing stable player identifier",True)
                    continue
                p=team_players.setdefault(pid,{"team":team,"player_id":pid,"name":row.get("full_name",row.get("player")),"position":row.get("pos","QB" if role=="quarterbacks" else None)})
                for log in row.get("log",[]):
                    if not isinstance(log.get("week"),int) or log["week"]>=week:raise ValueError("future or unknown role log week")
                p[role]=row
                if role=="receivers":
                    m=visual.get(role,{}).get(pid,{}).get("targets")
                    cells=m.get("cells",[]) if m else []
                    valid=(len(cells)==12 and {(c.get("depth"),c.get("lane")) for c in cells}==ZONES and totals_valid(cells,(("targets",row.get("targets"),True),("catches",row.get("receptions"),True),("yards",row.get("yards"),False))) and all(c["catches"]<=c["targets"] for c in cells))
                    p["receiving_zones"]={"status":"reconciled_dashboard" if valid else "unreconciled","cells":cells if valid else None,"unknown":None,"window":row.get("games"),"source":"visual.receivers.targets; role totals, not independent official total proof"}
                    if not valid:gap(team,f"receiving_zones.{pid}","missing or inconsistent player zone totals",True)
                if role=="rushers":
                    m=visual.get(role,{}).get(pid,{}).get("runs")
                    cells=m.get("cells",[]) if m else []
                    official_c=row.get("rush_attempts_official")
                    official_y=row.get("rushing_yards_official")
                    valid=(len(cells)==7 and {c.get("direction") for c in cells}==set(LANES) and official_c is not None and official_y is not None and totals_valid(cells,(("carries",official_c,True),("yards",official_y,False))))
                    p["rushing_lanes"]={"status":"reconciled_dashboard" if valid else "unreconciled","cells":cells if valid else None,"unknown":None,"window":row.get("games"),"source":"visual.rushers.runs; official-labelled dashboard role totals, not independent official verification"}
                    if not valid:gap(team,f"rushing_lanes.{pid}","missing or inconsistent individual rushing lane totals",True)
        for pid,p in team_players.items():
            if pid in players:raise ValueError("duplicate player on opposing teams")
            players[pid]=p
        teams[team]={"team":team,"opponent":opp,"roster":roster,"offense":s,"defense":defense,"players":team_players}
    payload={"schema":SCHEMA,"game_id":gid,"season":season,"week":week,"home":home,"away":away,"kickoff_utc":kickoff.isoformat(),"evidence_cutoff_utc":end.isoformat(),"source":{"sha256":hashlib.sha256(raw).hexdigest(),"path":path.name,"clock":observed.isoformat(),"upstream":sources},"teams":teams,"players":players,"qb_decisions":qbs,"missing_data":missing,"research_only":True,"renderer_versions":{"tactical":"ghost6_tactical_intelligence_v5","rushing":"ghost6_rushing_intelligence_v4"},"forecasts":{},"actuals":None,"weather":clean(board.get("weather")),"data_completeness":"incomplete","projection_ready":False}

    if repo is not None:
        from tools.dual_board_pbp import add_research
        payload=add_research(payload,repo)
    if evidence_dir is not None:
        # Disclosure only: required gaps and data_completeness stay exactly as they were.
        from tools.dual_board_certify import load_certificate
        try:payload["free_evidence"]=load_certificate(evidence_dir,game_id=gid,board_sha256=payload["source"]["sha256"],at=end)
        except (OSError,KeyError,TypeError,ValueError) as e:payload["free_evidence"]={"stage":"NOT_CERTIFIED","reason":str(e) if isinstance(e,ValueError) else type(e).__name__}
    if spatial_index and spatial_index_sha256:
        from tools.dual_board_attestation import overlay_reviewed
        return overlay_reviewed(payload,board,raw,spatial_index=spatial_index,spatial_index_sha256=spatial_index_sha256,opportunity_index=opportunity_index,opportunity_index_sha256=opportunity_index_sha256,repo=repo)
    return payload

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("board")
    p.add_argument("--cutoff")
    p.add_argument("--output")
    args=p.parse_args()
    encoded=json.dumps(build_payload(args.board,args.cutoff),sort_keys=True,allow_nan=False)
    if args.output:Path(args.output).write_text(encoded+"\n")
    else:print(encoded)

