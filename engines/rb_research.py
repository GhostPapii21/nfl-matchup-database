"""RB research cards: strictly historical team-game windows; no production override."""
from collections import defaultdict
from math import isfinite
from datetime import date

def ratio(n, d):
    return n / d if d else None

def summarize(rows):
    played = [r for r in rows if r["participation"] == "played"]
    keys = ("carries","rush_yards","targets","receptions","rec_yards","rush_td","rec_td","explosive_runs","explosive_catches","rz_carries","rz_targets","goal_line_carries","goal_line_targets","third_down_targets")
    s = {k: sum(r[k] for r in played) for k in keys}
    c,t,r = s["carries"],s["targets"],s["receptions"]
    s.update(games=len(rows), played=len(played), unknown=sum(x["participation"]=="unknown" for x in rows),
             ypc=ratio(s["rush_yards"],c), catch_rate=ratio(r,t), ypt=ratio(s["rec_yards"],t),
             ypr=ratio(s["rec_yards"],r), explosive_run_rate=ratio(s["explosive_runs"],c),
             explosive_catch_rate=ratio(s["explosive_catches"],r),
             carry_share=ratio(c,sum(x["team_carries"] for x in played)),
             target_share=ratio(t,sum(x["team_targets"] for x in played)))
    s["combined_yards"]=s["rush_yards"]+s["rec_yards"]
    s["per_played_game"]={k:ratio(s[k],len(played)) for k in ("carries","targets","receptions","rush_yards","rec_yards","combined_yards")}
    return s

def build(plays, census, participation, cutoff, *, window=12):
    """Normalized official play rows, current stable-ID census, historical participation map.
    Caller verifies source provenance and final game status. Missing participation is unknown,
    never silently inactive. Historical game quality uses only earlier games; no current outcome.
    """
    day=date.fromisoformat(cutoff)
    if window!=12: raise ValueError("RB card requires 12 team games")
    seen={}
    for p in plays:
        if date.fromisoformat(p["game_date"])>=day: continue
        if p.get("final") is not True: continue
        key=(p["game_id"],p["play_id"])
        if key in seen and seen[key]!=p: raise ValueError("conflicting play identity")
        seen[key]=p
    games=defaultdict(list)
    for p in seen.values(): games[(p["team"],p["game_id"])].append(p)
    order=sorted(games,key=lambda k:(games[k][0]["game_date"],k))
    defense=defaultdict(lambda:[0,0])
    offense=defaultdict(lambda:[0,0])
    league=[0,0]
    quality={}
    # Same-date games cannot influence each other. Residual vs offense's prior YPC.
    dates=defaultdict(list)
    for k in order: dates[games[k][0]["game_date"]].append(k)
    for d,ks in sorted(dates.items()):
        eligible={k:v[0]/v[1] for k,v in defense.items() if v[1]>=60}
        ranked=sorted(eligible.values())
        for k in ks:
            opp=games[k][0]["opponent"]
            score=eligible.get(opp)
            rank=ratio(sum(x<score for x in ranked)+.5*sum(x==score for x in ranked),len(ranked)) if score is not None else None
            quality[k]=("strong" if rank<1/3 else "weak" if rank>=2/3 else "middle") if rank is not None and len(ranked)>=24 else "unknown"
        updates=[]
        for k in ks:
            team=k[0]; opp=games[k][0]["opponent"]
            ru=[p for p in games[k] if p["kind"]=="carry"]
            if not ru: continue
            baseline=ratio(*offense[team]) if offense[team][1]>=60 else ratio(*league)
            y=sum(p["yards"] for p in ru)
            updates.append((team,opp,y,len(ru),baseline))
        for team,opp,y,n,b in updates:
            if b is not None:
                defense[opp][0]+=y-n*b; defense[opp][1]+=n
            offense[team][0]+=y; offense[team][1]+=n
            league[0]+=y; league[1]+=n
    cards=[]
    ids=set()
    for player in census:
        pid,team=player["player_id"],player["team"]
        if player["position"] not in ("RB","FB","HB"): continue
        if pid in ids: raise ValueError("duplicate census player")
        ids.add(pid)
        rows=[]
        for k in [k for k in order if k[0]==team][-window:]:
            ps=games[k]; ru=[p for p in ps if p["kind"]=="carry"]; tg=[p for p in ps if p["kind"]=="target"]
            c=[p for p in ru if p.get("player_id")==pid]; t=[p for p in tg if p.get("player_id")==pid]; rec=[p for p in t if p.get("complete") is True]
            part=participation.get((k[1],pid),"unknown")
            if c or t:
                if part=="inactive": raise ValueError("participation conflicts with touches")
                part="played"
            if part not in ("played","inactive","unknown"): raise ValueError("invalid participation")
            rz=lambda p,n: p.get("yardline") is not None and p["yardline"]<=n
            row=dict(game_id=k[1],game_date=ps[0]["game_date"],opponent=ps[0]["opponent"],defense_quality=quality[k],participation=part,
                     carries=len(c),rush_yards=sum(p["yards"] for p in c),targets=len(t),receptions=len(rec),rec_yards=sum(p["yards"] for p in rec),
                     rush_td=sum(p.get("td") is True for p in c),rec_td=sum(p.get("td") is True for p in rec),
                     explosive_runs=sum(p["yards"]>=15 for p in c),explosive_catches=sum(p["yards"]>=20 for p in rec),
                     rz_carries=sum(rz(p,20) for p in c),rz_targets=sum(rz(p,20) for p in t),goal_line_carries=sum(rz(p,5) for p in c),goal_line_targets=sum(rz(p,5) for p in t),
                     third_down_targets=sum(p.get("down")==3 for p in t),team_carries=len(ru),team_targets=len(tg))
            rows.append(row)
        cards.append(dict(player=player,history=rows,summary=summarize(rows),
                          defense_splits={q:summarize([r for r in rows if r["defense_quality"]==q]) for q in ("strong","middle","weak","unknown")},
                          projection_status="REQUIRES_ALIGNED_ENGINE_TRIALS",research_only=True))
    return cards

def projection(draws):
    """Summarize aligned same-trial player outcomes, never sum marginal quantiles."""
    import numpy as np
    keys=("carries","targets","receptions","rush_yards","rec_yards","rush_td","rec_td","explosive_runs")
    a={k:np.asarray(draws[k],dtype=float) for k in keys}
    n=len(a["carries"])
    if not n or any(v.shape!=(n,) or not np.isfinite(v).all() for v in a.values()): raise ValueError("invalid aligned trials")
    for k in ("carries","targets","receptions","rush_td","rec_td","explosive_runs"):
        if (a[k]<0).any() or (a[k]!=np.floor(a[k])).any(): raise ValueError("invalid counts")
    if (a["receptions"]>a["targets"]).any() or (a["rush_td"]>a["carries"]).any() or (a["rec_td"]>a["receptions"]).any() or (a["explosive_runs"]>a["carries"]).any(): raise ValueError("opportunity violation")
    a["combined_yards"]=a["rush_yards"]+a["rec_yards"]
    a["any_td"]=a["rush_td"]+a["rec_td"]
    thresholds={"carries":[15,20,25],"targets":[3,5,8],"receptions":[3,5,6,8],"rush_yards":[80,100,125],"rec_yards":[20,40,60,80],"combined_yards":[80,100,125,150],"rush_td":[1,2],"rec_td":[1,2],"any_td":[1,2],"explosive_runs":[1,2]}
    return {"trials":n,"markets":{k:{"mean":float(v.mean()),**{f"p{q:02}":float(np.percentile(v,q)) for q in (5,10,50,90,95)}, "gte":{str(t):float((v>=t).mean()) for t in thresholds[k]}} for k,v in a.items()}}
