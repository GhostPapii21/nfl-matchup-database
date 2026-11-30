"""Quarterback disruption response and target destinations from actual NFL PBP.

nflverse play-by-play supplies QB_HIT and sack, but NOT full pressure,
blitz, actual man/zone coverage, or first-read progression. We therefore
expose measured recorded-contact samples and short-target *proxies* only.
No pressure/blitz/coverage-specific estimates are inferred from QB_HIT=0.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import math
import pandas as pd
from . import data as D

SEASONS=(2024,2025,2026)
def qb_pbp_name(name):
    parts=[p for p in str(name).strip().split()
           if p.rstrip(".").casefold() not in {"jr","sr","ii","iii","iv","v"}]
    return parts[0][0].upper()+"."+parts[-1] if len(parts)>=2 else None
PBP_FIELDS=["season","week","passer_player_name","posteam","qb_dropback",
            "qb_hit","sack","pass_attempt","receiver_player_id",
            "receiver_player_name","air_yards","complete_pass","epa",
            "two_point_attempt","qb_scramble","pass_touchdown",
            "passing_yards","desc"]

def _f(v,places=3):
    try:
        f=float(v)
        return round(f,places) if math.isfinite(f) else None
    except (TypeError,ValueError):return None

def summarize(data:pd.DataFrame,qb:str,team:str,season:int,max_week:int):
    d=data[(data.season==season)&(data.week<max_week)&
           (data.passer_player_name==qb)&(data.posteam==team)&
           (data.qb_dropback==1)&(data.two_point_attempt!=1)].copy()
    out={"season":season,"team":team,"qb":qb,"weeks":sorted(d.week.dropna().unique().astype(int).tolist()),
         "dropbacks":len(d),"blitz_charting_available":False,
         "true_pressure_charting_available":False,"coverage_by_play_available":False,
         "read_progression_charting_available":False,
         "contact_indicator":"nflverse qb_hit==1 (NOT equal to all pressures; contact may be after throw)",
         "target_classification":"receiver_player_id present, pass_attempt==1, sack!=1",
         "short_target_proxy":"air_yards <= 5; NOT a measured checkdown or first read",
         "states":{}}
    for tag,hit in (("recorded_qb_hit",1),("no_recorded_qb_hit",0)):
        x=d[d.qb_hit==hit]
        p=x[(x.receiver_player_id.notna())&(x.pass_attempt==1)&(x.sack!=1)]
        n=len(p)
        vc=p.receiver_player_name.value_counts(dropna=True)
        short=p[p.air_yards.notna()&(p.air_yards<=5)]
        short_counts=short.receiver_player_name.value_counts()
        by=[]
        for name,c in vc.items():
            sub=p[p.receiver_player_name==name]
            by.append({"player":name,"targets":int(c),
                       "share_of_intended_targets":_f(c/n,4) if n else None,
                       "catches":int(sub.complete_pass.sum()),
                       "catch_rate":_f(sub.complete_pass.mean(),4),
                       "yards":_f(sub.passing_yards.sum(),1),
                       "short_target_count":int(short_counts.get(name,0)),
                       "mean_air_yards":_f(sub.air_yards.mean(),2)})
        out["states"][tag]={
            "dropbacks":len(x),"sacks":int((x.sack==1).sum()),
            "sack_rate":_f((x.sack==1).mean(),4) if len(x) else None,
            "epa_per_dropback":_f(x.epa.mean()),
            "passes_with_identified_receiver":n,
            "overall_receiver_catch_rate":_f(p.complete_pass.mean(),4),
            "mean_target_air_yards":_f(p.air_yards.mean(),2),
            "short_targets_all":len(short),
            "destinations":by}
    out["contact_dropback_fraction"]=_f((d.qb_hit==1).mean(),4) if len(d) else None
    out["quality_gate"]="DESCRIPTIVE_HIT_PROXY_ONLY" if len(d)>=50 else "INSUFFICIENT_QB_SAMPLE"
    return out

@lru_cache(maxsize=3)
def _load_pbp(year:int):
    f=Path(D.REPO)/D.PBP_FILES[year]
    d=pd.read_parquet(f,columns=[x for x in PBP_FIELDS if x!="season"])
    d.insert(0,"season",year)
    return d

def from_repo(game_id:str,board=None,repo=None):
    import json
    root=Path(repo) if repo else Path(D.REPO)
    if board is None:
        with open(root/"dashboard/data"/(game_id+".json")) as f:board=json.load(f)
    game=board["game"];season=int(game["season"]);week=int(game["week"])
    if not game_id==game["game_id"]:raise ValueError("game id mismatch")
    names=game.get("listed_qbs") or {}
    r={"schema":"sim-v73-qb-contact-target-diagnostics/1",
       "game_id":game_id,"source_cutoff_week_exclusive":week,
       "pressure_definition":"UNAVAILABLE_PLAY_LEVEL",
       "blitz_definition":"UNAVAILABLE_PLAY_LEVEL",
       "coverage_definition":"UNAVAILABLE_PLAY_LEVEL",
       "not_valid_for_calibrated_pressure_target_model":True,
       "quarterbacks":{}}
    for team,name in names.items():
        token=qb_pbp_name(name)
        if not token:
            r["quarterbacks"][team]={"starter":name,"status":"NAME_NOT_MAPPED_NO_FABRICATED_TARGET_PROFILE"}
            continue
        seasons=[season,season-1] if season-1>=2024 else [season]
        rec=[]
        for yr in seasons:
            # Recent same-QB/team data only. Never merge another QB's
            # targets into the named starter's pressure tendencies.
            d=_load_pbp(yr) if root==Path(D.REPO) else pd.read_parquet(
                root/D.PBP_FILES[yr],columns=[x for x in PBP_FIELDS if x!="season"])
            if "season" not in d:d=d.assign(season=yr)
            rcut=week if yr==season else 99
            stat=summarize(d,token,team,yr,rcut)
            if stat["dropbacks"]>0:rec.append(stat)
        r["quarterbacks"][team]={"starter":name,"sample_by_season":rec,
          "status":"OBSERVED_QB_HIT_PROXY_NO_TRUE_BLITZ_PRESSURE_CLASSIFICATION" if rec
                   else "NO_SAME_QB_TEAM_HISTORY",
          "warning":"qb_hit==0 does NOT establish a clean pocket, or absence of blitz. Short air-yard targets are NOT necessarily checkdowns."}
    return r

def markdown(d):
    lines=["","## QB disruption response: who receives targets when contact is recorded?",
           "**Evidence tier:** nflverse QB hit and intended receiver on the same play. This is NOT a complete blitz, pressure, Cover 3, or first-read split.",
           "Contact samples are highly selected: many end in sacks without any target. The small samples should not be used as calibrated prop modifiers.",""]
    for team,q in d["quarterbacks"].items():
        lines.append(f"### {team}: {q['starter']}")
        for g in q.get("sample_by_season",[]):
            lines.append(f"- {g['season']} ({g['dropbacks']} QB dropbacks, {g['contact_dropback_fraction']} recorded-hit fraction):")
            for state,entry in g["states"].items():
                top=", ".join(f"{z['player']} {z['targets']} ({z['share_of_intended_targets']:.1%})"
                              for z in entry["destinations"][:6])
                lines.append(f"  - {state}: {entry['dropbacks']} plays, {entry['sacks']} sacks, {entry['passes_with_identified_receiver']} identified targets; EPA/dropback={entry['epa_per_dropback']}; intended targets: {top or 'none'}")
        if not q.get("sample_by_season"):lines.append("  - No same-player/same-team historical dropbacks, cannot assign pressure destinations.")
        lines.append(f"- **Evidence limitation:** {q['warning'] if 'warning' in q else 'No validated identity'}")
        lines.append("")
    return "\n".join(lines)
