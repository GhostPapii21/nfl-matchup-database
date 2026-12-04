"""Second-look 2024–25 personnel-only suppression. From repository root, run via python."""
from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import pandas as pd
from engines.breakout_proxies import personnel_group
from engines.breakout_radar_defense import defense_reports

BASE = Path("data/historical/nflverse")
ROWS = Path("research/breakout_radar_validation_2026-12-04/RADAR_DK_FINAL.json.gz")
FILES = {2024:BASE/"play_by_play_2024.parquet",2025:Path("fixtures/week8/phase_walk/src/pbp25.parquet")}
REPORT = json.loads(gzip.decompress(ROWS.read_bytes()))
admitted = [x for x in REPORT["rows"] if str(x["season"]) in ("2024","2025") and x["cohort"]=="depth"]
sources={str(ROWS):hashlib.sha256(ROWS.read_bytes()).hexdigest()}
audit=Counter()
results=[]
for year, pbp_file in FILES.items():
    position_file=BASE/f"stats_player_week_{year}.parquet"
    chart_file=BASE/f"charting/participation_{year}.parquet"
    for p in (pbp_file,position_file,chart_file):
        sources[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
    X=pd.read_parquet(pbp_file,columns=["game_id","game_date","play_id","season_type","posteam","defteam",
                                      "pass_attempt","receiver_player_id","air_yards","qb_hit","sack","two_point_attempt"])
    X=X[(X.season_type=="REG") & (X.pass_attempt==1) & X.two_point_attempt.ne(1) & X.posteam.notna() & X.defteam.notna()].copy()
    C=pd.read_parquet(chart_file,columns=["nflverse_game_id","play_id","offense_personnel","offense_players"])
    C=C.rename(columns={"nflverse_game_id":"game_id"})
    P=pd.read_parquet(position_file,columns=["game_id","team","player_id","position_group"])
    pos=P.dropna().drop_duplicates().groupby(["game_id","team","player_id"]).position_group.agg(
        lambda a:a.iloc[0] if len(a)==1 else None).to_dict()
    raw,games,seen=[],{},defaultdict(dict)
    for x in X.itertuples(index=False):
        g,t,d,day=x.game_id,x.posteam,x.defteam,x.game_date
        games[g, t]=(day,d)
        pid=x.receiver_player_id if pd.notna(x.receiver_player_id) else None
        p=pos.get((g,t,pid))
        raw.append(dict(game_id=g,play_id=str(x.play_id),game_date=day,offense=t,defense=d,player_id=pid,position=p,
                        air_yards=float(x.air_yards) if pd.notna(x.air_yards) else None,
                        qb_hit=bool(x.qb_hit) if pd.notna(x.qb_hit) else None,sack=bool(x.sack) if pd.notna(x.sack) else None))
        if p in ("WR","TE","RB","FB"):
            seen[g,t][pid]=p
    J=X[["game_id","play_id","posteam"]].merge(C,on=["game_id","play_id"],validate="one_to_one")
    snap,personnel=Counter(),defaultdict(Counter)
    for x in J.itertuples(index=False):
        ids=x.offense_players.split(";") if isinstance(x.offense_players,str) else []
        if len(ids)!=11 or len(set(ids))!=11:continue
        k=x.game_id,x.posteam
        snap[k]+=1
        if personnel_group(x.offense_personnel):
            personnel[k].update(ids)
        else:
            # Other known formations stay in denominator. Missing personnel is not a known negative.
            if not isinstance(x.offense_personnel,str) or not x.offense_personnel.strip():snap[k]-=1
    hist=defaultdict(list); target_by_g=defaultdict(Counter)
    for (g,t),(day,d) in games.items():hist[t].append((day,g))
    for r in raw:
        if r["player_id"]:target_by_g[r["game_id"],r["offense"]][r["player_id"]]+=1
    for t in hist:hist[t].sort()
    @lru_cache(maxsize=None)
    def defs(day):
        return defense_reports([r for r in raw if r["game_date"]<day],as_of_utc=day+"T17:00:00Z")
    for r in admitted:
        if int(r["season"])!=year:continue
        t,g,i=r["team"],r["game_id"],r["player_id"]; k=g,t
        if k not in games:
            audit["no_game_identity"]+=1;continue
        day,opp=games[k]
        prev=[old for dt,old in hist[t] if dt<day][-3:]
        if len(prev)<3:
            audit["insufficient_prior_games"]+=1;continue
        N=sum(snap[old,t] for old in prev)
        n=sum(personnel[old,t][i] for old in prev)
        # Ascertain prior role without the evaluation game's position/targets.
        positions={pos.get((old,t,i)) for old in prev}-{None}
        rank=None
        if len(positions)==1:
            p=next(iter(positions))
            if p in ("WR","TE"):
                totals=Counter()
                for old in prev:
                    totals.update({j:v for j,v in target_by_g[old,t].items() if seen[old,t].get(j)==p})
                elected=sorted(totals,key=lambda j:(-totals[j],j))
                if i in elected:rank=elected.index(i)+1
            else:
                p=p if p in ("RB","FB") else None
        else:p=None
        secondary=p in ("RB","FB") or (rank is not None and rank>1)
        triggers=defs(day).get(opp,{}).get("trigger_roles",[])
        matched=bool(triggers)
        flag=secondary and N>=20 and n>=10 and n/N>=.25 and matched
        audit["evaluated_depth"]+=1
        audit["secondary"]+=secondary
        audit["adequate_prior_chart"]+=N>=20
        audit["observed_pat_11_12_13"]+=N>=20 and n>=10 and n/N>=.25
        audit["positive_opponent_suppression"]+=matched
        results.append({"season":year,"g":g,"team":t,"id":i,"y":r["y"],"flag":flag,"legacy":r.get("legacy")})
def grade(rows):
    out={"games":len({r["g"] for r in rows}),"rows":len(rows),"alerts":sum(r["flag"] for r in rows)}
    out["equal_alert_budget_on_legacy_supported"]={}
    for t in (60,80):
        key=str(t)+"+"
        eligible=[r for r in rows if r["legacy"] and r["legacy"].get(key) is not None]
        n=sum(r["flag"] for r in eligible)
        ranked=sorted(eligible,key=lambda r:(-r["legacy"][key],r["g"],r["team"],r["id"]))[:n]
        out["equal_alert_budget_on_legacy_supported"][str(t)]={"rows":len(eligible),"both_alert_counts":n,
            "legacy_hits":sum(r["y"]>=t for r in ranked),
            "personnel_suppression_hits":sum(r["flag"] and r["y"]>=t for r in eligible)}
        positives=sum(r["y"]>=t for r in rows); hit=sum(r["flag"] and r["y"]>=t for r in rows)
        out[str(t)]={"positives":positives,"hits":hit,"precision":hit/out["alerts"] if out["alerts"] else None,
                     "recall":hit/positives if positives else None}
    return out
print(json.dumps({"status":"UNPROMOTED_RETROSPECTIVE_SECOND_LOOK", "projection_ready":False,
    "point_in_time_verified":False,"route_claim":False,"probabilities_changed":False,
    "strict_receipt_changes":False,"sources":sources,"coverage":dict(audit),"reports":{
         "pooled":grade(results),**{str(y):grade([r for r in results if r["season"]==y]) for y in FILES}}},
    indent=2,sort_keys=True))
