"""Descriptive dual-board evidence from a cutoff-pinned nflverse play ledger.

Uses existing spatial taxonomy; never certifies roster, tracking or official totals.
No projection or numerical weights are changed. Null charting is not zero.
"""
from __future__ import annotations
from datetime import datetime
import hashlib, json
from pathlib import Path
from engines.spatial.zones import ZONES, RUSH_LANES, zone_index, rush_lane_index


def timestamp(s):
    d=datetime.fromisoformat(s.replace('Z','+00:00'))
    if d.tzinfo is None: raise ValueError('offset required')
    return d


def build(pbp_path, provenance_path, *, game_id, cutoff, qb_ids, player_ids):
    import pandas as pd
    raw=Path(pbp_path).read_bytes(); p=json.loads(Path(provenance_path).read_bytes())
    season,week,away,home=game_id.split('_'); at=timestamp(cutoff)
    if hashlib.sha256(raw).hexdigest()!=p['sha256'] or timestamp(p['pulled_utc'])>at:
        raise ValueError('PBP provenance hash or cutoff mismatch')
    if int(season)!=p['season'] or max(p['weeks_present'])>=int(week):
        raise ValueError('PBP evidence contains evaluation week')
    d=pd.read_parquet(pbp_path)
    if d.week.ge(int(week)).any() or not d.season.eq(int(season)).all(): raise ValueError('future or wrong season PBP')
    # Official-attempt indicators; include unknown target direction/depth and kneels.
    # Penalty nullification is encoded in nflverse attempt flags, no drop of actual attempts.
    passes=d[d.pass_attempt.eq(1) & ~d.sack.eq(1)].copy()
    passes['zone']=[ZONES[i] for i in zone_index(passes.pass_location,passes.air_yards)]
    rush=d[d.rush_attempt.eq(1)].copy(); rush['lane']=[RUSH_LANES[i] for i in rush_lane_index(rush.run_location,rush.run_gap)]
    def windows(x):
        ids=x[['game_id','week']].drop_duplicates().sort_values(['week','game_id']).game_id.tolist()
        return {label:(ids if n is None else ids[-n:]) for label,n in [('season',None),('last5',5),('last7',7)]}
    def count(x,c):return int(x[c].eq(1).sum())
    def total(x,c):
        if x.empty:return 0
        return int(x[c].sum()) if x[c].notna().any() else None
    def average(x,c):return float(x[c].mean()) if x[c].notna().any() else None
    def pass_cells(x):
        out=[]
        for key in ZONES:
            z=x[x.zone.eq(key)]; a=len(z); targets=int(z.receiver_player_id.notna().sum()); catches=count(z,'complete_pass')
            yards=total(z,'passing_yards'); out.append(dict(zone=key,attempts=a,targets=targets,catches=catches,yards=yards,air_yards=total(z,'air_yards'),yac=total(z,'yards_after_catch'),td=count(z,'pass_touchdown'),interceptions=count(z,'interception'),explosive_receptions=int(z.receiving_yards.ge(20).sum()),ypa=yards/a if a and yards is not None else None,completion_pct=catches/a if a else None,epa=average(z,'epa')))
        return out
    def rush_cells(x):
        out=[]
        for key in RUSH_LANES:
            z=x[x.lane.eq(key)]; c=len(z); y=total(z,'rushing_yards'); out.append(dict(lane=key,carries=c,yards=y,ypc=y/c if c and y is not None else None,explosive=int(z.rushing_yards.ge(10).sum()),stuff=int(z.rushing_yards.le(0).sum()),td=count(z,'rush_touchdown'),epa=average(z,'epa')))
        return out
    def profiles(x,fn):return {k:{'game_ids':ids,'cells':fn(x[x.game_id.isin(ids)])} for k,ids in windows(x).items()}
    def script(q):
        return {label:{'attempts':len(z),'targets':int(z.receiver_player_id.notna().sum()),'catches':count(z,'complete_pass'),'yards':total(z,'receiving_yards')} for label,z in [('neutral',q[q.score_differential.between(-7,7)]),('leading14',q[q.score_differential.ge(14)]),('trailing14',q[q.score_differential.le(-14)])]}
    res={}
    for team in [away,home]:
        op=passes[passes.posteam.eq(team)]; de=passes[passes.defteam.eq(team)]; run=rush[rush.posteam.eq(team)]; rd=rush[rush.defteam.eq(team)]
        qid=qb_ids.get(team); q=op[op.passer_player_id.eq(qid)]
        res[team]={'defense_pass':profiles(de,pass_cells),'defense_rush':profiles(rd,rush_cells),'qb':{'player_id':qid,'profiles':profiles(q,pass_cells),'scope':'actual QB attempts; sacks not attempts'},'players':{}}
        for pid in player_ids.get(team,[]):
            a=op[op.receiver_player_id.eq(pid)]; b=run[run.rusher_player_id.eq(pid)]
            res[team]['players'][pid]={'receiving':profiles(a,pass_cells),'rushing':profiles(b,rush_cells),'receiving_script':script(a),'red_zone_targets':{str(i):int(a.yardline_100.le(i).sum()) for i in (20,10,5)},'red_zone_carries':{str(i):int(b.yardline_100.le(i).sum()) for i in (20,10,5)}}
    return {'schema':'ghost6-dual-board-pbp-research/1','game_id':game_id,'evidence_cutoff_utc':cutoff,'source':p,'scope':'nflverse descriptive directional play ledger; official total reconciliation and current lineup attestation still required','research_only':True,'production_weight':0.0,'teams':res}


def add_research(payload, repo):
    """Automatically attach a recent cutoff-valid archived source; no gate credit."""
    base=Path(repo)/'data/historical/nflverse'; choices=[]
    for path in base.glob(f"pbp_{payload['season']}_w1_*_pulled_*.provenance.json"):
        try:
            p=json.loads(path.read_bytes()); clock=timestamp(p['pulled_utc'])
            if clock<=timestamp(payload['evidence_cutoff_utc']) and max(p['weeks_present'])<payload['week']:
                choices.append((max(p['weeks_present']),clock,path))
        except (OSError,KeyError,TypeError,ValueError):continue
    if not choices:return payload
    _,_,prov=max(choices); pp=prov.with_suffix('').with_suffix('.parquet')
    # Provenance filename has '.provenance.json'; file from exact documented path.
    pdata=json.loads(prov.read_bytes()); pp=Path(repo)/pdata['file']
    qbs={t:q.get('candidate_id') or q.get('player_id') for t,q in payload['qb_decisions'].items()}
    ids={t:list(v['players']) for t,v in payload['teams'].items()}
    try:
        report=build(pp,prov,game_id=payload['game_id'],cutoff=payload['evidence_cutoff_utc'],qb_ids=qbs,player_ids=ids)
    except (OSError,KeyError,ValueError,TypeError,ImportError) as e:
        payload['missing_data'].append({'team':None,'field':'descriptive_pbp','reason':str(e),'required':False}); return payload
    payload['descriptive_pbp']=report
    # Render these values as source-derived directional research, not attested data.
    def pass_display(cells):
        return [dict(r,depth=('behind','short','intermediate','deep')[int(r['zone'][1])],lane={'L':'left','M':'middle','R':'right'}[r['zone'][0]]) for r in cells if r['zone']!='UNK']
    for t,v in report['teams'].items():
        team=payload['teams'][t]; dp=v['defense_pass']['season']['cells']
        team.setdefault('spatial',{})['defense_zones']={'status':'source-derived research; not official-total attested','cells':pass_display(dp),'unknown':next(x for x in dp if x['zone']=='UNK')}
        qp=v['qb']['profiles']['last7']['cells']; team['offense'].setdefault('qb',{})['zones']={'status':'source-derived candidate QB research; not official lineup proof','cells':pass_display(qp),'player_id':qbs[t],'unknown':next(x for x in qp if x['zone']=='UNK')}
        opp=team['opponent']; payload['teams'][opp]['defense'].setdefault('qb',{})['zones']=team['offense']['qb']['zones']
        for pid,person in v['players'].items():
            m=person['rushing']['last7']['cells']; mapping=dict(zip(RUSH_LANES,['left end','left tackle','left guard','middle','right guard','right tackle','right end','unknown']))
            team['players'][pid]['research_rushing_lanes']={'status':'source-derived; independent official reconciliation pending','cells':[dict(x,direction=mapping[x['lane']]) for x in m if x['lane']!='UNK'],'unknown':next(x for x in m if x['lane']=='UNK')}
    return payload
