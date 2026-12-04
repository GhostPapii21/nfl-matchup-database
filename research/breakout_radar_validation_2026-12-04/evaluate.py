"""Chronological Legacy q101 + additive depth radar research; no freeze or model writes."""
import csv,gzip,hashlib,json,math,sys
from collections import Counter,defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from engines.sim_v7 import data as D
from engines.breakout_radar import evaluate_player

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"research/breakout_proxy_validation_2026-12-04"))
from validate import gamebook, parse_time, nm, abbrev, csvrows

BASE = Path("data/historical/nflverse")
Q = Path("research/method_archive/walkforward/simv7_mc_gr_q101.parquet")
QUOTE = Path("data/historical/odds_canonical/blitz_v2/canonical/CANONICAL_PREGAME_BLITZ.csv.gz")
SNAPS = {2024:BASE/"snap_counts_2024.parquet",2025:BASE/"snaps_2025.parquet",2026:BASE/"snaps_2026.parquet"}
STAT = {y:BASE/f"stats_player_week_{y}.parquet" for y in SNAPS}
PTS = (60,80,100)
BOOKS = {"draftkings"}
SKILL = {"WR","TE","RB","FB"}
COUNTS=Counter()

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def teams(gid):
    return gid.split("_")[2:4]

def pct(x):
    return float(x) if np.isfinite(x) else None

def name(s):
    return nm(s) if isinstance(s,str) else ""

def active_quotes(games):
    """Positive line only. Missing historical store means unknown, not unlisted."""
    result,cache,fileref,ko = defaultdict(set),{},{},{}
    rawdir=QUOTE.parents[1]/"raw_oddsapi"
    for p in rawdir.glob("*.json"):
        fileref.setdefault(p.name.split("_")[0],[]).append(p)
    with gzip.open(QUOTE,"rt",newline="") as f:
        for row in csv.DictReader(f):
            gid=row["game_id"]; book=row["book"]
            if gid not in games or not gid.startswith("2026_") or book not in BOOKS:
                continue
            if (row["market"],row["period"],row["record_class"],row["observation_pregame_status"]) != ("player_reception_yds","FULL_GAME","RAW_BOOK_QUOTE","PREGAME_SNAPSHOT"):
                continue
            q=row["raw_sha256"]
            if q not in cache:
                found=[p for p in fileref.get(q[:16],[]) if sha(p)==q]
                cache[q]=json.loads(found[0].read_bytes()) if len(found)==1 else None
            raw=cache[q]
            if not raw: continue
            if gid not in ko:
                try:
                    meta,kick,*_=gamebook(gid)
                    ko[gid]=(kick,nm(meta["home_team"]),nm(meta["visitor_team"]))
                except (ValueError,TypeError,IndexError,KeyError,FileNotFoundError):
                    ko[gid]=None
            if ko[gid] is None: continue
            try:
                d=raw["data"]; t=parse_time(raw["timestamp"]); scheduled=parse_time(d["commence_time"])
                if d["id"]!=row["event_id"] or t!=parse_time(row["snapshot_ts_utc"]) or scheduled!=parse_time(row["commence_time_utc"]): continue
                kick,home,away=ko[gid]
                if (nm(d["home_team"]),nm(d["away_team"]))!=(home,away) or not t<min(kick,scheduled) or scheduled-t>timedelta(hours=6): continue
                bb,=[b for b in d["bookmakers"] if b["key"]==book]
                mm,=[m for m in bb["markets"] if m["key"]=="player_reception_yds"]
                last=max(parse_time(mm["last_update"]),parse_time(bb["last_update"]))
                if last>t or t-last>timedelta(hours=6): continue
                rn=row["player"]; line=float(row["line"])
                sides=[o for o in mm["outcomes"] if o["description"]==rn and float(o["point"])==line]
                if len(sides)!=2 or {s["name"] for s in sides}!={"Over","Under"}:continue
                if float(row["price"])!=next(float(o["price"]) for o in sides if o["name"]==row["outcome"]):continue
                result[gid].add(nm(rn))
            except (ValueError,TypeError,KeyError,StopIteration):
                COUNTS["quote_source_refused"]+=1
    return result

def load(census):
    profile=pd.read_parquet(D.PLAYERS_FILE,columns=["gsis_id","pfr_id","display_name","position_group"]).dropna(subset=["gsis_id"])
    pos_for_history=profile.drop_duplicates("gsis_id").set_index("gsis_id").position_group.to_dict()
    ptr=defaultdict(set)
    for r in profile.itertuples():
        if pd.notna(r.pfr_id):ptr[r.pfr_id].add(r.gsis_id)
    pmap={p:next(iter(ids)) for p,ids in ptr.items() if len(ids)==1}
    names=profile.drop_duplicates("gsis_id").set_index("gsis_id").display_name.to_dict()
    pos=profile.drop_duplicates("gsis_id").set_index("gsis_id").position_group.to_dict()
    act, stats, seen=defaultdict(set),{},defaultdict(set)
    for y in SNAPS:
        f=pd.read_parquet(SNAPS[y],columns=["game_id","game_type","pfr_player_id","team","position","offense_snaps"])
        for r in f[f.game_type.eq("REG") & f.offense_snaps.gt(0) & f.position.isin(SKILL)].itertuples():
            p=pmap.get(r.pfr_player_id); t=D.NV.get(r.team,r.team)
            if p:act[(r.game_id,t)].add(p)
            else:COUNTS["unmapped_skill_offense_snap_rows"]+=1
        f=pd.read_parquet(STAT[y],columns=["game_id","team","player_id","targets","receiving_yards","season_type","position_group"])
        for r in f[f.season_type.eq("REG") & f.position_group.isin(SKILL)].itertuples():
            pid=r.player_id; t=D.NV.get(r.team,r.team); k=(r.game_id,t,pid)
            record=(int(r.targets),int(r.receiving_yards))
            if k in stats and stats[k]!=record:raise ValueError("conflicting weekly source key "+str(k))
            stats[k]=record
            if record[0] or record[1]:seen[(r.game_id,t)].add(pid)
    # Create both game and team schedules from recorded final REG PBP labels, not future slate metadata.
    raw=D.load_pbp()
    games,calendar,plays={},{},defaultdict(list)
    reg=raw.groupby("game_id",sort=False)
    for g, f in reg:
        a,h=teams(g)
        if not str(g).startswith(("2024_","2025_","2026_")) or (g.startswith("2026_") and int(g[5:7])>=13):continue
        dates=set(f.game_date)
        if len(dates)!=1 or len(f)<80 or f.qtr.max()<4 or not f.home_score.notna().any() or not f.away_score.notna().any():continue
        dt=next(iter(dates)); games[g]=dt
        if g in census:
            calendar[g]=(dt,a,h)
        for t in (a,h):plays[(g[:4],t)].append((dt,g))
    pb={}
    for r in raw[raw.pass_attempt.eq(1)&raw.sack.ne(1)&raw.two_point_attempt.ne(1)&raw.receiver_player_id.notna()].groupby(["game_id","posteam","receiver_player_id"]).agg(targets=("receiver_player_id","size"),yards=("receiving_yards","sum")).itertuples():
        pb[r.Index]=(int(r.targets),int(r.yards))
        game, team, pid = r.Index
        if pos_for_history.get(pid) in SKILL:
            seen[(game,team)].add(pid)
    return names,pos,act,stats,seen,calendar,plays,pb

def metrics(data):
    o={}
    for n in PTS:
        total=len(data); positives=sum(x["y"]>=n for x in data)
        valid=[x for x in data if x["legacy"]]
        y=np.asarray([x["y"]>=n for x in valid])
        p=np.asarray([x["legacy"][f"{n}+"] for x in valid])
        clipped=np.clip(p,.005,.995)
        m={"n":total,"actual_positives":positives,"legacy_scored":len(valid),
           "legacy_prob_brier":float(np.mean((p-y)**2)) if len(p) else None,
           "legacy_prob_logloss":float(-np.mean(y*np.log(clipped)+(1-y)*np.log(1-clipped))) if len(p) else None}
        for label,flag in [("radar",lambda x:x["radar"]),("legacy_20pct",lambda x:bool(x["legacy"] and x["legacy"][f"{n}+"]>=.2)),("legacy_plus_radar",lambda x:bool(x["radar"] or (x["legacy"] and x["legacy"][f"{n}+"]>=.2)))]:
            tp=sum(flag(x) and x["y"]>=n for x in data);fp=sum(flag(x) and x["y"]<n for x in data)
            m[label]=dict(tp=tp,fp=fp,fn=positives-tp,alerts=tp+fp,
                         precision=tp/(tp+fp) if tp+fp else None,recall=tp/positives if positives else None)
        paired_radar=[x for x in valid if x["radar"]]
        paired_positives=int(y.sum())
        paired_hits=sum(x["y"]>=n for x in paired_radar)
        count=len(paired_radar)
        m["radar_paired_model_only"]={"n":len(valid),"positives":paired_positives,
            "alerts":count,"tp":paired_hits,"precision":paired_hits/count if count else None,
            "recall":paired_hits/paired_positives if paired_positives else None}
        control=sorted(valid,key=lambda x:(-x["legacy"][f"{n}+"],x["game_id"],x["team"],x["player_id"]))[:count]
        hits=sum(x["y"]>=n for x in control)
        m["legacy_equal_alert_budget"]={"alerts":len(control),"tp":hits,"precision":hits/len(control) if control else None,
                                         "recall":hits/paired_positives if paired_positives else None}
        m["legacy_reliability"]=[dict(lo=lo,hi=min(hi,1),n=int(b.sum()),prediction=float(p[b].mean()),actual=float(y[b].mean()))
                                 for lo,hi in zip((0,.05,.1,.2,.3,.5,.7),(.05,.1,.2,.3,.5,.7,1.01))
                                 if (b:=(p>=lo)&(p<hi)).any()]
        o[f"{n}+"]=m
    return o

def main():
    source_manifest=json.loads((Q.parent/"manifest.json").read_bytes())
    if sha(Q)!=source_manifest["file_sha256"]:
        raise ValueError("archived Legacy q101 source hash mismatch")
    raw_archives=(Path("research/eq_vwx_2026-12-02/inputs/bt24.parquet"),
                  Path("runs/simv7_wf/bt25.parquet"),Path("runs/simv7_wf/bt26_fresh.parquet"))
    for tup,art in zip(source_manifest["sources"],raw_archives):
        if sha(art)!=tup["sha256"]:
            raise ValueError("source walk-forward bytes mismatch: "+str(art))
    q=pd.read_parquet(Q)
    q=q[q.method.eq("mc") & q.market.isin(["targets","rec_yds"]) & ((q.season<2026)|(q.week<13))]
    if q.duplicated(["game_id","team","player_id","market"]).any():raise ValueError("duplicate native archive row")
    qrec=q[q.market.eq("rec_yds")]
    preds={}
    target={}
    players=defaultdict(set)
    for r in q.itertuples():
        v=np.asarray(r.q101,dtype=float)
        if len(v)!=101 or not np.isfinite(v).all() or (np.diff(v)<0).any():raise ValueError("invalid q101 grid")
        k=(r.game_id,r.team,r.player_id)
        if r.market=="targets":
            target[k]=float((v.sum() - (v[0]+v[-1])/2)/100)
        else:
            # Each archive quantile cell occupies one percent mass; endpoints carry half weight.
            preds[k]={f"{n}+": (float((v>=n).sum())-.5*float(v[0]>=n)-.5*float(v[-1]>=n))/100 for n in PTS}
            players[(r.game_id,r.team)].add(r.player_id)
    names,pos,act,stats,seen,calendar,plays,pbp=load(set(qrec.game_id))
    market=active_quotes(calendar)
    rows=[];missing=Counter(); counts=Counter(); played_games=set(); book_receipts={}
    market_namemap=defaultdict(set)
    for pid, display in names.items():
        label=abbrev(display) if isinstance(display,str) else ""
        if label:
            market_namemap[label].add(pid)
    for g,(day,a,h) in sorted(calendar.items(),key=lambda z:z[1][0]):
        season=g[:4]
        official=None
        if season=="2026":
            try:
                meta,kick,gbyards,gbplayed,gbref=gamebook(g)
                fin=D.actual_game(g)
                if (int(meta["home_final"]),int(meta["visitor_final"]))==(fin["home_pts"],fin["away_pts"]):
                    official=({h:meta["home_abbr"],a:meta["visitor_abbr"]},gbyards,gbplayed)
                    book_receipts[g]=gbref
            except (ValueError,TypeError,KeyError,IndexError,FileNotFoundError):
                counts["candidate_gamebook_unavailable_or_invalid"]+=1
        def past_ids(t):
            return [i for _,i in sorted((dt,old) for dt,old in plays[(season,t)] if dt<day)[-5:]]
        historical = {t:set().union(*(act[(i,t)]|seen[(i,t)] for i in past_ids(t))) for t in (a,h)}
        namecounts=Counter(name(names.get(pid)) for pid in historical[a] | historical[h])
        for t in (a,h):
            prev_ids=past_ids(t)
            enroll=historical[t]
            actual=act[(g,t)] | seen[(g,t)]
            book_keys={}
            if official:
                codes,yards,played=official
                book_keys={label:pid for pid in (enroll|actual)
                           if (label:=abbrev(names.get(pid,""))) and label in played[codes[t]]
                           and sum(abbrev(names.get(x,""))==label for x in (enroll|actual))==1}
                for (code,label),yy in yards.items():
                    if code!=codes[t]:
                        continue
                    if label not in book_keys and len(market_namemap.get(label,()))==1:
                        found=next(iter(market_namemap[label]))
                        if pos.get(found) in SKILL:
                            book_keys[label]=found
                    if label in book_keys:
                        actual.add(book_keys[label])
            pid_to_book={pid:label for label,pid in book_keys.items()}
            def settled(pid):
                key=(g,t,pid)
                py=pbp.get(key,(0,0))[1]
                if official and pid in pid_to_book:
                    official_yards=official[1].get((official[0][t],pid_to_book[pid]),0)
                    return (official_yards,"official_gamebook_plus_pbp") if official_yards==py else (None,"official_gamebook_pbp_disagree")
                if key in stats:
                    wy=stats[key][1]
                    return (wy,"weekly_stats_plus_pbp") if wy==py else (None,"weekly_stats_pbp_disagree")
                if py == 0 and pid in act[(g,t)]:
                    return 0,"verified_offensive_snap_and_pbp_zero"
                return None,"no_second_outcome_source"
            played_games.add(g)
            for pid in actual-enroll:
                y,_=settled(pid)
                counts["out_of_census_active"]+=1
                for n in PTS: missing[f"{season}:{n}+"]+=int(y is not None and y>=n)
            for pid in sorted(enroll):
                k=(g,t,pid)
                if pid not in actual:
                    counts["pregame_enrolled_but_no_verified_actual_appearance"]+=1
                    continue
                ground,outcome_basis=settled(pid)
                if ground is None:
                    counts[outcome_basis]+=1
                    continue
                counts[outcome_basis]+=1
                active_prior=[i for i in prev_ids if pid in act[(i,t)] or pid in seen[(i,t)]]
                # Lagged receiving rows have to match both trusted sources to enter the feature aggregate.
                consistent=[i for i in active_prior if stats.get((i,t,pid),(0,0))==pbp.get((i,t,pid),(0,0))]
                counts["prior_active_rows_with_stat_conflict"]+=len(active_prior)-len(consistent)
                nt=sum(pbp.get((i,t,pid),(0,0))[0] for i in consistent); yd=sum(pbp.get((i,t,pid),(0,0))[1] for i in consistent)
                legacy_target_mean=target.get(k)
                prior_target_mean=nt / len(consistent) if len(consistent)>=2 else None
                # The low-volume criteria are an OR. The minimum communicates
                # the gate without erasing either estimate from the evidence.
                available_means=[v for v in (legacy_target_mean,prior_target_mean) if v is not None]
                p=min(available_means) if available_means else None
                basis=[key for key,val in (("legacy_q101_integrated_target_mean",legacy_target_mean),
                       ("verified_prior_active_game_mean",prior_target_mean)) if val is not None and val==p]
                nm_id=name(names.get(pid))
                price="active" if nm_id and namecounts[nm_id]==1 and nm_id in market[g] else "unknown"
                hist={"recent_targets":nt if consistent else None,"recent_receiving_yards":yd if consistent else None,"n_prior_games":len(consistent),
                      "routes_recent":None,"routes_previous":None,"route_dropbacks_recent":None,"route_dropbacks_previous":None,
                      "personnel_recent_active":None}
                out=evaluate_player(prior_targets=p,price_status=price,history=hist,defense=None,legacy=preds.get(k))
                rows.append(dict(game_id=g,season=season,team=t,player_id=pid,price_status=price,target_basis=basis,prior_targets=p,
                                 legacy_target_mean=legacy_target_mean,prior_target_mean=prior_target_mean,prior_game_ids=consistent,y=ground,outcome_basis=outcome_basis,cohort=out["cohort"],radar=out["flag"],reasons=out["reasons"],legacy=preds.get(k)))
    seasons=sorted({x["season"] for x in rows})
    reports={}
    for season in ["all",*seasons]:
        block=[x for x in rows if season=="all" or x["season"]==season]
        cohorts=sorted({x["cohort"] for x in block})
        reports[season]={"games":len({r["game_id"] for r in block}),"rows":len(block),"price_status":dict(Counter(x["price_status"] for x in block)),
                         "all":metrics(block),"cohorts":{c:metrics([x for x in block if x["cohort"]==c]) for c in cohorts}}
    print(json.dumps({"status":"RETROSPECTIVE_UNPROMOTED","projection_ready":False,"weeks_13_to_16_used":False,
                      "legacy_probability_basis":"published q101 empirical reconstruction; no probabilities for unmodeled players; logloss clipped to 0.005/0.995",
                      "market_basis":"authenticated raw positive quote only; no verified-no-line census in the admitted archive",
                      "sources":{str(p):sha(p) for p in (Q,QUOTE,*raw_archives,*SNAPS.values(),*STAT.values())},
                      "implementation":{str(p):sha(p) for p in (Path(__file__),Path("engines/breakout_radar.py"))},
                      "unknown_route_or_scheme_trigger_for_all_rows":True,
                      "archive_candidate_games":int(qrec.game_id.nunique()),"source_final_candidate_games":len(calendar),
                      "official_gamebook_receipts":book_receipts,
                      "actual_positive_outside_enrollment":missing,"coverage_counts":counts,"reports":reports,"rows":rows},indent=2,allow_nan=False))
if __name__=="__main__":main()

