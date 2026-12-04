"""Leak-aware RB research adapters and independent ability/role labels."""
from datetime import date
from math import isfinite
from .rb_research import build, ratio

def num(x):
    try:
        v=float(x)
        return v if isfinite(v) else None
    except (ValueError,TypeError):
        return None

def normalize(pbp, final_ids, cutoff):
    """nflverse records -> research rows; final_ids must come from verified schedule."""
    out=[]
    for p in pbp:
        if p.get("game_id") not in final_ids or date.fromisoformat(str(p["game_date"])[:10])>=date.fromisoformat(cutoff): continue
        if p.get("season_type")!="REG" or p.get("two_point_attempt")==1 or p.get("play_type")=="no_play": continue
        if not p.get("posteam") or not p.get("defteam"): continue
        if p.get("rush_attempt")==1 and p.get("qb_scramble")==0 and p.get("qb_kneel")==0:
            kind,pid,y="carry",p.get("rusher_player_id"),num(p.get("rushing_yards"))
        elif p.get("pass_attempt")==1 and p.get("sack")==0 and p.get("qb_spike")==0 and p.get("receiver_player_id"):
            kind,pid="target",p["receiver_player_id"]
            y=num(p.get("receiving_yards")) if p.get("complete_pass")==1 else 0
        else: continue
        if not pid or y is None or p.get("play_id") is None: raise ValueError("missing play identity or yards")
        out.append(dict(game_id=p["game_id"],play_id=str(p["play_id"]),game_date=str(p["game_date"])[:10],team=p["posteam"],opponent=p["defteam"],kind=kind,player_id=pid,yards=y,final=True,complete=p.get("complete_pass")==1,td=p.get("rush_touchdown" if kind=="carry" else "pass_touchdown")==1,yardline=num(p.get("yardline_100")),down=num(p.get("down"))))
    return out

def census(roster, *, season, week):
    """Use an externally pinned weekly roster, not latest historical player dimension."""
    result=[]
    for r in roster:
        if r.get("season")!=season or r.get("week")!=week: continue
        if r.get("position") not in ("RB","FB","HB"): continue
        if not r.get("gsis_id") or not r.get("team"): raise ValueError("unresolved roster identity")
        result.append(dict(player_id=r["gsis_id"],team=r["team"],position=r["position"],status=r.get("status"),name=r.get("full_name")))
    if not result: raise ValueError("empty weekly RB census")
    return result

def enrich(cards, observations, league):
    """Observations keyed by (game_id, GSIS); measured counts only, no route proxies.
    Caller must verify historical source dates and stable-ID mapping.
    League reference is fitted strictly before the forecast cutoff.
    """
    for card in cards:
        pid=card["player"]["player_id"]
        for row in card["history"]:
            o=observations.get((row["game_id"],pid),{})
            for k in ("offense_snaps","team_offense_snaps","routes","dropbacks","yards_after_contact","contact_carries"):
                row[k]=num(o.get(k))
            row["snap_share"]=ratio(row["offense_snaps"],row["team_offense_snaps"]) if row["offense_snaps"] is not None else None
            row["route_share"]=ratio(row["routes"],row["dropbacks"]) if row["routes"] is not None else None
        s=card["summary"]
        c,t=s["carries"],s["targets"]
        def shrink(value,n,prior,k):
            return (value*n+prior*k)/(n+k) if value is not None and prior is not None and n else None
        eff=shrink(s["ypc"],c,league.get("ypc"),80)
        explosive=shrink(s["explosive_run_rate"],c,league.get("explosive_run_rate"),80)
        receiving=shrink(s["ypt"],t,league.get("ypt"),30)
        # Thresholds are research hypotheses, not validated production parameters.
        ability="U"
        if c>=40 and eff is not None and explosive is not None and league.get("ypc") is not None and league.get("explosive_run_rate") is not None:
            ability="A" if eff>=league["ypc"] and explosive>=league["explosive_run_rate"] else "B" if eff>=league["ypc"] or explosive>=league["explosive_run_rate"] else "C"
        share=s["carry_share"]
        role="U" if share is None else "lead" if share>=.55 else "committee" if share>=.30 else "secondary"
        card["archetype"]={"ability_tier":ability,"workload_role":role,"receiving_role":"high_share" if t>=12 and s["target_share"] is not None and s["target_share"]>=.10 else "unclassified","shrunk_ypc":eff,"shrunk_explosive_rate":explosive,"shrunk_ypt":receiving,"research_only":True}
        for split in card["defense_splits"].values():
            split["yards_per_20_carries"]=None if split["ypc"] is None else 20*split["ypc"]
            split["yards_per_5_targets"]=None if split["ypt"] is None else 5*split["ypt"]
    return cards

def relative_tails(draws,line):
    """Exact integer-yard events, not main-line overs or implied alt-line prices."""
    import numpy as np
    a=np.asarray(draws,dtype=float)
    if a.ndim!=1 or not len(a) or not np.isfinite(a).all() or num(line) is None or float(line)<0: raise ValueError("invalid draws or line")
    return {str(k):float((a>=float(line)+k).mean()) for k in (10,20)}
