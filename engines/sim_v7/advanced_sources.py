"""Source-aware advanced line, passing, route and personnel intelligence.

Read-only. Accepts licensed PFF CSV exports if supplied. No scraping, credentials,
unverified player-matchup mapping, or retroactive backfilling. Never treats 2025
personnel rates or through-week-9 NGS as current week-12 observations.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import pandas as pd
from . import data as D

SHARP_PERSONNEL = "data/historical/derived_tables/nfl-personnel-2025-2026.csv"
NGS_PASSING = "data/ngs/nflverse_ngs_raw/ngs_passing.csv.gz"
NGS_RECEIVING = "data/ngs/nflverse_ngs_raw/ngs_receiving.csv.gz"
SHARP_PUBLIC = "data/coverage/sharp_public_team_scouting_2026.json"
PFF_QB = "data/licensed/pff_qb_passing_2026.csv"
PFF_REC = "data/licensed/pff_receiving_routes_2026.csv"
PFF_LINE = "data/licensed/pff_pass_blocking_2026.csv"


def _n(v, digits=4):
    try:
        f = float(v)
        return round(f,digits) if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _load(rel):
    p=Path(D.REPO)/rel
    if not p.is_file():
        return pd.DataFrame()
    if p.suffix == ".parquet":
        return pd.read_parquet(p)
    return pd.read_csv(p,low_memory=False)


def _ngs_rel(kind):
    """Newest provenance-checked archived NGS pull (engines.source_discovery), not only the Nov-7 fixed file."""
    from engines import source_discovery as SD
    return SD.ngs_path(kind, repo=D.REPO)


def _ngs(rel, player_id, cutoff_week, season=2026):
    df=_load(rel)
    if df.empty or not {'player_gsis_id','season','week'}.issubset(df.columns):
        return pd.DataFrame()
    x=df[(df.player_gsis_id.astype(str)==str(player_id))
         &(df.season==season)
         &(df.week.between(1,cutoff_week))
         &(df.season_type=="REG" if 'season_type' in df else True)]
    return x.sort_values('week')


def _weighted(df, col, weight_col):
    if df.empty or col not in df or weight_col not in df:
        return None
    d=df[[col,weight_col]].apply(pd.to_numeric,errors='coerce').dropna()
    d=d[(d[weight_col]>0)&d[col].map(math.isfinite)]
    if d.empty: return None
    return _n(float((d[col]*d[weight_col]).sum()/d[weight_col].sum()))


def ngs_qb(player_id, cutoff_week):
    rel=_ngs_rel("passing")
    x=_ngs(rel,player_id,cutoff_week)
    if x.empty: return {"status":"MISSING","reason":"no pregame NGS passing observations"}
    last=int(x.week.max())
    return {"status":"MEASURED_HISTORICAL","source":rel,"weeks":sorted(set(int(a) for a in x.week)),
            "latest_week":last,"lag_weeks":cutoff_week-last,
            "attempts":int(pd.to_numeric(x.attempts,errors='coerce').fillna(0).sum()),
            "avg_time_to_throw_seconds":_weighted(x,"avg_time_to_throw","attempts"),
            "avg_intended_air_yards":_weighted(x,"avg_intended_air_yards","attempts"),
            "avg_completed_air_yards":_weighted(x,"avg_completed_air_yards","completions"),
            "completion_percentage_above_expectation":_weighted(x,"completion_percentage_above_expectation","attempts"),
            "deep_throw_rate":"UNAVAILABLE",
            "pressure_time_to_throw_split":"UNAVAILABLE",
            "note":"Aggregate NGS throw timing is not per-pressure or first-read timing."}


def ngs_receiver(player_id, cutoff_week):
    rel=_ngs_rel("receiving")
    x=_ngs(rel,player_id,cutoff_week)
    if x.empty:return {"status":"MISSING","reason":"no pregame NGS receiving observations"}
    last=int(x.week.max())
    return {"status":"MEASURED_HISTORICAL","source":rel,
            "weeks":sorted(set(int(a) for a in x.week)),
            "latest_week":last,"lag_weeks":cutoff_week-last,
            "targets":int(pd.to_numeric(x.targets,errors='coerce').fillna(0).sum()),
            "avg_target_depth":_weighted(x,"avg_intended_air_yards","targets"),
            "avg_separation":_weighted(x,"avg_separation","targets"),
            "avg_cushion":_weighted(x,"avg_cushion","targets"),
            "air_yard_share":_weighted(x,"percent_share_of_intended_air_yards","targets"),
            "routes_run":"UNAVAILABLE","route_depth_distribution":"UNAVAILABLE",
            "first_read_target_share":"UNAVAILABLE",
            "note":"Average intended air yards measures targeted throws, not route depth of all routes."}


def personnel(offense, defense, required_season=2026):
    df=_load(SHARP_PERSONNEL)
    if df.empty or not {'team','row_type','grouping','season','plays'}.issubset(df):
        return {"status":"MISSING","offense_packages":[],"defense_vs_packages":[]}
    source_seasons=sorted({str(x) for x in df.season.dropna().unique()})
    def rows(team, kind):
        subset=df[(df.team==team)&(df.row_type==kind)&(df.plays>=20)]
        out=[]
        for r in subset.itertuples(index=False):
            fields=("usage_share","pass_rate","neutral_pass_rate","epa","success",
                    "tgt_share_WR","tgt_share_TE","tgt_share_RB","base_rate",
                    "nickel_rate","dime_rate","epa_allowed","success_allowed")
            out.append({"package":str(r.grouping),"plays":int(r.plays),
                        "season":str(r.season),
                        **{f:_n(getattr(r,f,None)) for f in fields}})
        return sorted(out,key=lambda r:-r["plays"])
    off=rows(offense,"offense_usage")
    de=rows(defense,"defense_vs_personnel")
    return {"status":"HISTORICAL_ONLY" if off and de else "PARTIAL",
            "source":SHARP_PERSONNEL,"source_seasons":source_seasons,
            "requested_season":required_season,
            "current_season_verified":False,
            "offense_packages":off,"opponent_defense_vs_packages":de,
            "note":"Source rows are 2025 participation only; not a current 2026 personnel scouting report."}


def sharp_2026(team):
    from engines import source_discovery as SD
    sharp_public_rel=SD.sharp_public_path(repo=D.REPO)   # newest dated snapshot, else the fixed file
    path=Path(D.REPO)/sharp_public_rel
    if not path.is_file():return {"status":"MISSING_PUBLIC_CAPTURE"}
    try:
        obj=json.loads(path.read_text())
        if obj.get("schema")!="sharp-public-team-scouting/1" or obj.get("season")!=2026:
            return {"status":"REJECTED_PUBLIC_SCHEMA"}
        if len(obj.get("teams") or {})!=32 or team not in obj["teams"]:
            return {"status":"REJECTED_PUBLIC_TEAM_COVERAGE"}
        row=obj["teams"][team]
        if not row.get("line") or not row.get("personnel"):
            return {"status":"REJECTED_PUBLIC_TEAM_ROW"}
        return {"status":"MEASURED_PUBLIC_2026","source":sharp_public_rel,
                "retrieved_utc":obj.get("retrieved_utc"),
                "provider_urls":obj.get("sources"),
                "season":2026,"as_of_week":"UNVERIFIED",
                "line":row["line"],"personnel":row["personnel"],
                "note":"Team aggregate 2026 public Sharp measurements, not a pass-block grade or play-level line attribution."}
    except (OSError,ValueError,TypeError,KeyError):
        return {"status":"REJECTED_PUBLIC_CAPTURE"}


def _licensed(rel, id_field, player_id=None, team=None, *, cutoff_week):
    f=Path(D.REPO)/rel
    if not f.is_file():
        return {"status":"MISSING_LICENSED_EXPORT","source":rel,"records":0}
    df=pd.read_csv(f,low_memory=False)
    required={"season","week",id_field}
    if not required.issubset(df.columns):
        return {"status":"REJECTED_SCHEMA","source":rel,
                "missing_fields":sorted(required-set(df.columns))}
    if "source" not in df.columns or "captured_utc" not in df.columns:
        return {"status":"REJECTED_PROVENANCE","source":rel}
    x=df[(df.season==2026)&(df.week.between(1,cutoff_week))]
    selector=player_id if player_id is not None else team
    x=x[x[id_field].astype(str)==str(selector)]
    if x.empty:return {"status":"MISSING_PLAYER_TEAM","source":rel,"records":0}
    if not x["source"].dropna().astype(str).str.contains("PFF",case=False,regex=False).all():
        return {"status":"REJECTED_PROVENANCE","source":rel}
    return {"status":"MEASURED_LICENSED_EXPORT","source":rel,
            "records":len(x),"latest_week":int(x.week.max()),
            "columns":sorted(set(x.columns)),
            "data":x.to_dict("records")}


def pff_qb(player_id, cutoff_week):
    return _licensed(PFF_QB,"player_gsis_id",player_id=player_id,cutoff_week=cutoff_week)


def pff_receiver(player_id, cutoff_week):
    return _licensed(PFF_REC,"player_gsis_id",player_id=player_id,cutoff_week=cutoff_week)


def pff_offensive_line(team, cutoff_week):
    return _licensed(PFF_LINE,"team",team=team,cutoff_week=cutoff_week)


def team_intelligence(board, offense, qb_id=None, receiver_ids=(), *, cutoff_week):
    game=board.get("game") or {}
    defense=game.get("away") if game.get("home")==offense else game.get("home")
    side=next((s for s in (board.get("sides") or {}).values() if s.get("offense")==offense),{})
    os=side.get("offense_produced") or {}
    qb_ngs=ngs_qb(qb_id,cutoff_week) if qb_id else {"status":"MISSING"}
    qb_pff=pff_qb(qb_id,cutoff_week) if qb_id else {"status":"MISSING_LICENSED_EXPORT"}
    recv={pid:{"ngs":ngs_receiver(pid,cutoff_week),"pff":pff_receiver(pid,cutoff_week)}
          for pid in receiver_ids}
    grouping=personnel(offense,defense)
    sharp_current=sharp_2026(offense)
    opponent_sharp=sharp_2026(defense)
    if sharp_current.get("status")=="MEASURED_PUBLIC_2026":
        grouping["current_2026_offense"]=sharp_current["personnel"]
        grouping["current_2026_source"]=sharp_current["source"]
        grouping["current_2026_retrieved_utc"]=sharp_current["retrieved_utc"]
        grouping["current_season_verified"]=True
        grouping["status"]="MEASURED_CURRENT_2026_WITH_2025_DEFENSE_RESPONSE"
        grouping["note"]="Current 2026 team offensive personnel rates; opponent defense-vs-personnel responses remain historical 2025."
    line=pff_offensive_line(offense,cutoff_week)
    return {
        "status":"PARTIAL_SOURCE_COVERAGE",
        "offense":offense,"defense":defense,"cutoff_week":cutoff_week,
        "qb":{"player_id":qb_id,"ngs":qb_ngs,"pff":qb_pff},
        "receivers":recv,"personnel":grouping,"pass_protection":line,
        "sharp_public_2026_offense":sharp_current,
        "sharp_public_2026_opponent":opponent_sharp,
        "protection_proxy":{"sacks_allowed_rate":_n(os.get("sack_rate")),
                            "opponent_pressure_board":_n((side.get("coverage_profile") or {}).get("pressure_rate")),
                            "status":"TEAM_AGGREGATE_PROXY_NOT_PFF_PASS_BLOCK_GRADE"},
        "unverified":["pff_pass_blocking_efficiency",
                      "qb_first_read_target_rate","receiver_route_participation",
                      "receiver_route_depth_distribution","qb_pressure_time_to_throw_split"],
        "note":"Never infer first reads, protection assignments or routes from receiver aDOT or QB NGS timing."}
