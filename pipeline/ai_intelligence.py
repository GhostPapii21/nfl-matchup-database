"""Read-only, evidence-labelled football intelligence packet. No new forecasts."""
from __future__ import annotations
import argparse
import json
from datetime import datetime
from pathlib import Path
from pregame.weather import kickoff_utc

ROOT=Path(__file__).resolve().parents[1]
BOOKS={"fanduel","draftkings","betmgm","pinnacle"}
def clock(value):
    d=datetime.fromisoformat(value.replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("timezone required")
    return d

def before(doc, key, gid, cutoff):
    if not doc: return False
    try:
        return (doc.get("game_id") or (doc.get("game") or {}).get("game_id"))==gid and clock(doc[key])<=cutoff
    except (ValueError,TypeError,KeyError,AttributeError):
        return False

def field(value, source, label="reported_aggregate", season=None):
    return {"value":value,"evidence":label if value is not None and value!=[] and value!={} else "missing",
            "source":source,"season":season}

def compile_packet(packet, board=None, feed=None, quotes=None, *, as_of):
    game=packet["game"]; gid=game["game_id"]; season=game["season"]
    cutoff=clock(as_of); ko=kickoff_utc(game["date"],game["kickoff_et"])
    if cutoff>=ko or not before(packet,"generated_utc",gid,cutoff): raise ValueError("not a pregame packet")
    board=board if before(board,"board_built_utc",gid,cutoff) and before(board,"generated_utc",gid,cutoff) else {}
    feed=feed if before(feed,"built_utc",gid,cutoff) else {}
    quotes=quotes if before(quotes,"retrieved_utc",gid,cutoff) else {}
    directions=[]
    for off,defense in ((game["away"],game["home"]),(game["home"],game["away"])):
        o=packet["teams"][off]; d=packet["teams"][defense]
        s=next((x for x in (board.get("sides") or {}).values() if x.get("offense")==off and x.get("defense")==defense),{})
        cov=s.get("coverage_profile") or {}; qb=s.get("qb") or {}
        players=o["offense"]["players"]
        directions.append({"offense":off,"defense":defense,"coach":(game.get("coaches") or {}).get(off),
          "offensive_window":o.get("window"),"defensive_window":d.get("window"),
          "production":field(o["offense"].get("produced"),"packet.offense.produced",season=season),
          "allowances":field(d["defense"].get("allowed"),"packet.defense.allowed",season=season),
          "allowance_by_game":field(d["defense"].get("by_game"),"packet.defense.by_game",season=season),
          "defense_ranks":field(d["defense"].get("rank"),"packet.defense.rank",season=season),
          "formation":field((o.get("formation_zone_splits") or {}).get("offense_by_formation"),"packet.formation_zone_splits",season=season),
          "formation_allowed":field((d.get("formation_zone_splits") or {}).get("defense_vs_formation"),"packet.formation_zone_splits",season=season),
          "passing_locations":field(s.get("pass_zones"),"dashboard.pass_zones",season=season),
          "coverage_current":field(cov.get("coverage_this_season"),"dashboard.coverage_profile.coverage_this_season",season=(cov.get("coverage_this_season") or {}).get("season")),
          "blitz_current":field(cov.get("blitz_this_season"),"dashboard.coverage_profile.blitz_this_season",season=(cov.get("blitz_this_season") or {}).get("season")),
          "coverage_detail_historical":field({k:cov[k] for k in ("shells","allowed_vs_man","allowed_vs_zone","dropbacks") if k in cov},"dashboard.coverage_profile","historical",cov.get("season")),
          "quarterback_current":field(qb.get("this_season"),"dashboard.qb.this_season",season=season),
          "quarterback_historical":field(qb.get("last_season"),"dashboard.qb.last_season","historical",(qb.get("last_season") or {}).get("season")),
          "quarterback_identity":{k:qb.get(k) for k in ("player","player_id","recent_starts")},
          "qb_logs":field(players.get("quarterbacks"),"packet.offense.players.quarterbacks",season=season),
          "target_shares":field(sorted(players.get("receivers",[]),key=lambda x:x.get("target_share") or 0,reverse=True),"packet.offense.players.receivers",season=season),
          "rushers":field(players.get("rushers"),"packet.offense.players.rushers",season=season),
          "run_lanes_allowed":field(d["defense"].get("run_defense_by_direction"),"packet.defense.run_defense_by_direction",season=season),
          "run_lanes_used":field(o["offense"].get("run_game_by_direction"),"packet.offense.run_game_by_direction",season=season),
          "player_maps":field(s.get("visual"),"dashboard.visual","mixed_seasons_and_inferred_matchups"),
          "defenders":field(d["defense"].get("defenders"),"packet.defense.defenders",season=season),
          "role_profiles":field(s.get("roles"),"dashboard.roles","derived"),
          "offense_injuries":field(o.get("injuries"),"packet.injuries"),
          "defense_injuries":field(d.get("injuries"),"packet.injuries"),
          "depth_chart":field(o.get("depth_chart"),"packet.depth_chart"),
          "unverified_requirements":["current play-level shells and coverage assignments","actual routes run by concept (not targeted routes)","score-state coaching response fit","full W13 appearance verification","individual blocking assignments","validated positional-engine integration"]})
    weather=packet.get("weather") or {}
    weather=weather if weather.get("status")=="INDOOR" or (weather.get("retrieved_utc") and clock(weather["retrieved_utc"])<=cutoff) else {}
    return {"schema":"ai-matchup-intelligence/1","game":game,"as_of":as_of,"projection_ready":False,"research_only":True,
            "directions":directions,"weather":field(weather,"packet.weather","forecast"),
            "weather_quantitative_status":"available" if weather.get("hourly_quantitative") else "missing",
            "source_manifest":packet.get("sources"),"engine_output":field(feed or None,"dashboard.engine_feed","reported_simulation_summary"),
            "market_snapshot":field({"retrieved_utc":quotes["retrieved_utc"],"rows":[r for r in quotes.get("rows",[]) if r.get("book") in BOOKS]} if quotes else None,"pregame.direct_lines","raw_unpaired_quotes"),
            "limitations":["Packet timestamps checked; individual source publication and Git archive provenance not independently established.","Do not treat targeted routes as routes run, pass location as coverage, inferred defender as assignment, or raw quotes as verified price pairs.","Do not infer a probability or edge from historical averages or engine medians.","No new simulation executed by this adapter."]}

def load_game(gid, as_of, root=ROOT):
    if not isinstance(gid,str) or not __import__("re").fullmatch(r"\d{4}_\d{2}_[A-Z]{2,3}_[A-Z]{2,3}",gid): raise ValueError("invalid game ID")
    def read(path, required=False):
        p=root/path
        if not p.exists() and not required:return None
        return json.loads(p.read_text())
    return compile_packet(read(f"pregame/packets/{gid}/packet.json",True),read(f"dashboard/data/{gid}.json"),
                          read(f"dashboard/engine_feed/{gid}.json"),read(f"pregame/direct_lines/{gid}.json"),as_of=as_of)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--game",required=True);ap.add_argument("--as-of",required=True);ap.add_argument("--out",type=Path)
    a=ap.parse_args(); output=json.dumps(load_game(a.game,a.as_of),indent=2,allow_nan=False)
    if a.out:a.out.write_text(output+"\n")
    else:print(output)
if __name__=="__main__":main()
