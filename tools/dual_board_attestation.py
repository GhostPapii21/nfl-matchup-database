"""Overlay only independently pinned spatial and conditional opportunity evidence."""
import json
from pathlib import Path
from .spatial_v4_gate import audit, load_index, file_bytes, utc, ensure
SCRIPTS={'neutral','leading','trailing','lead14','trail14','blitz','pressure','clean_pocket'}
METRICS={'plays','routes','targets','carries','receptions','receiving_yards','rushing_yards','attempts','completions'}

def opportunities(path,sha,payload,active):
    p=Path(path).resolve(); index=json.loads(file_bytes(p.parent,p.name,sha))
    ensure(index['schema']=='ghost6-reviewed-opportunity-index/1','OPPORTUNITY_INDEX_SCHEMA')
    entry=index['games'][payload['game_id']]; ensure(entry['board_sha256']==payload['source']['sha256'],'OPPORTUNITY_BOARD_HASH')
    d=json.loads(file_bytes(p.parent,entry['path'],entry['sha256']))
    at=utc(payload['evidence_cutoff_utc'])
    ensure(d['schema']=='ghost6-reviewed-opportunity/1' and d['game_id']==payload['game_id'],'OPPORTUNITY_GAME')
    ensure(utc(d['cutoff_utc'])==at and utc(d['kickoff_utc'])==utc(payload['kickoff_utc']),'OPPORTUNITY_CLOCK')
    ensure(set(d['players'])==set(active),'OPPORTUNITY_CENSUS')
    observations={}
    for ref,s in d['sources'].items():
        ensure(s['url'].startswith('https://') and s['publisher'],'OPPORTUNITY_SOURCE')
        ensure(utc(s['window_end'])<=utc(s['published_at'])<=utc(s['observed_at'])<=at,'OPPORTUNITY_FUTURE_SOURCE')
        doc=json.loads(file_bytes(p.parent,s['path'],s['sha256']))
        ensure(doc['schema']=='ghost6-opportunity-observations/1' and doc['game_id']==payload['game_id'],'OPPORTUNITY_SOURCE_SCHEMA')
        observations[ref]=doc['players']
    for pid,person in d['players'].items():
        ensure(person['team']==active[pid]['team'] and person['position']==active[pid]['position'],'OPPORTUNITY_PLAYER_TEAM_ROLE')
        ensure(set(person['conditions'])==SCRIPTS,'OPPORTUNITY_CONDITION_CENSUS')
        role=person['position']; required={'plays','attempts','completions','carries','rushing_yards'} if role=='QB' else ({'plays','routes','targets','carries','receptions','receiving_yards','rushing_yards'} if role in {'RB','FB'} else {'plays','routes','targets','receptions','receiving_yards'})
        for script,cell in person['conditions'].items():
            ensure(cell['source_ref'] in observations,'OPPORTUNITY_NO_SOURCE')
            source=observations[cell['source_ref']][pid][script]
            ensure({k:v for k,v in cell.items() if k!='source_ref'}==source,'OPPORTUNITY_SOURCE_MISMATCH')
            n,values=cell['sample_count'],cell['totals']; ensure(type(n) is int and n>=0 and set(values)<=METRICS and required<=set(values),'OPPORTUNITY_DENOMINATOR')
            if n==0:
                ensure(script!='neutral' and cell.get('missing_reason') and all(v is None for v in values.values()),'OPPORTUNITY_ZERO_SAMPLE')
            else:
                ensure(all(type(v) is int and (k.endswith('_yards') or v>=0) for k,v in values.items()),'OPPORTUNITY_COUNTS')
                for lo,hi in [('receptions','targets'),('targets','routes'),('routes','plays'),('carries','plays'),('completions','attempts'),('attempts','plays')]:
                    if lo in values and hi in values:ensure(values[lo]<=values[hi],'OPPORTUNITY_CONSERVATION')
    return d

def pass_display(m):
    return {'status':'reviewed','cells':[dict(zone=z,depth=('behind','short','intermediate','deep')[int(z[1])],lane={'L':'left','M':'middle','R':'right'}[z[0]],catches=v['receptions'],**v) for z,v in m['cells'].items() if z!='UNK'],'unknown':m['cells']['UNK'],'source':m['source_ref'],'windows':m['windows']}

def rush_display(m):
    lanes=dict(zip(('L_end','L_tackle','L_guard','M','R_guard','R_tackle','R_end','UNK'),('left end','left tackle','left guard','middle','right guard','right tackle','right end','unknown')))
    return {'status':'reviewed','cells':[dict(direction=lanes[z],**v,ypc=v['yards']/v['carries'] if v['carries'] else None) for z,v in m['cells'].items() if z!='UNK'],'unknown':m['cells']['UNK'],'source':m['source_ref'],'windows':m['windows']}

def overlay_reviewed(payload,board,raw,*,spatial_index,spatial_index_sha256,opportunity_index=None,opportunity_index_sha256=None,repo=None):
    entries,errors=load_index(spatial_index,spatial_index_sha256); entry=entries.get(payload['game_id'])
    result=audit(board,raw,entry,as_of=payload['evidence_cutoff_utc'],index_errors=errors,repo=repo); payload['spatial_audit']=result
    if not result['complete'] or repo is None:return payload
    root,row=entry; d=json.loads(file_bytes(root,row['path'],row['sha256'])); active={}
    for team,side in d['sides'].items():
        t=payload['teams'][team]; old=t['players']; t['players']={}
        for pid,role in side['active_offense'].items():
            ensure(pid not in active,'REVIEWED_PLAYER_ON_BOTH_TEAMS')
            p=dict(old.get(pid,{'name':pid,'team':team,'player_id':pid}));p['position']=role
            if pid in side['receivers']:p['receiving_zones']=pass_display(side['receivers'][pid])
            if pid in side['rushers']:p['rushing_lanes']=rush_display(side['rushers'][pid])
            t['players'][pid]=active[pid]=p
        qb=side['qb_id']; t['reviewed_spatial']=side
        prev=payload['qb_decisions'][team]
        payload['qb_decisions'][team]={'status':'confirmed','player_id':qb,'candidate_id':qb,'candidate_name':active[qb]['name'],'evidence':side['roster_source'],'history':active[qb].get('quarterbacks')}
        if prev.get('player_id')!=qb or prev.get('status')=='conflict':
            t['offense']['qb']={'player':active[qb]['name'],'player_id':qb,'this_season':None,'last_season':None,'notes':['Prior dashboard QB-specific history invalid for reviewed starter']};t['offense']['opportunity']=None;t['offense']['watch']=None
        t['offense'].get('visual',{}).get('offense_starters',{})['QB']=active[qb]['name']
        payload['teams'][t['opponent']]['defense'].get('visual',{}).get('offense_starters',{})['QB']=active[qb]['name']
        payload['teams'][t['opponent']].setdefault('spatial',{})['defense_zones']=pass_display(side['defense_pass'])
        t['offense']['qb']['zones']=pass_display(side['qb_map'])
        payload['teams'][t['opponent']]['defense']['qb']=t['offense']['qb']
    payload['players']=active
    covered={'independent_provenance','active_roster','quarterback_decision','defensive_zones','qb_zones'}
    payload['missing_data']=[x for x in payload['missing_data'] if not(x['field'] in covered or x['field'].startswith(('receiving_zones.','rushing_lanes.')))]
    if opportunity_index and opportunity_index_sha256:
        try:
            d=opportunities(opportunity_index,opportunity_index_sha256,payload,active); payload['reviewed_opportunity']=d;payload['missing_data']=[x for x in payload['missing_data'] if x['field']!='conditioned_opportunity']
            for pid,p in active.items():p['conditioned_opportunity']=d['players'][pid]['conditions']
        except (OSError,KeyError,ValueError,TypeError,AttributeError) as e:
            payload['missing_data'].append({'team':None,'field':'reviewed_opportunity_invalid','reason':str(e),'required':True})
    payload['data_completeness']='incomplete' if any(x['required'] for x in payload['missing_data']) else 'reviewed'
    return payload
