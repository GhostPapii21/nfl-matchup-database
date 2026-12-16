"""Read-only Week 14 evidence inventory and blueprint research grading, not native settlement."""
import csv, gzip, hashlib, json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import pandas as pd

root=Path(__file__).resolve().parents[2]
out=Path(__file__).resolve().parent
def stamp(s):
    try:
        t=datetime.fromisoformat(s)
        return t if t.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def doc(p): return json.loads(p.read_text())
def num(s):
    try: return float(s)
    except (TypeError, ValueError): return None
def canon(t): return {'LAR':'LA','WSH':'WAS','JAC':'JAX'}.get(t,t)
rpath=root/'data/historical/nflverse/roster_weekly_2026_pulled_20261215T1956Z.parquet'
r=pd.read_parquet(rpath,columns=['gsis_id','espn_id','team','week']).dropna()
ids=defaultdict(set)
for row in r[r.week.eq(14)].itertuples(): ids[(canon(row.team),row.gsis_id)].add(str(row.espn_id))
audit=[]; rows=[]; eligible=[]
metrics={'receiving_yards':('rec_yds','receiving','YDS'),'receptions':('receptions','receiving','REC'),
         'targets':('targets','receiving','TGTS'),'rushing_yards':('rush_yds','rushing','YDS'),
         'carries':('carries','rushing','CAR'),'passing_yards':('pass_yds','passing','YDS')}
for p in sorted(root.glob('pregame/packets/2026_14_*/packet.json')):
    gid=p.parent.name
    b=root/f'data/historical/pbp_log/2026/wk14/{gid}.espn.json.gz'
    box=json.load(gzip.open(b,'rt')); comp=box['header']['competitions'][0]
    teams={canon(q['team']['abbreviation']):int(q['score']) for q in comp['competitors']}
    kickoff=stamp(comp['date']); final=comp['status']['type']['name']=='STATUS_FINAL'
    assert set(teams)==set(gid.split('_')[-2:]) and final and kickoff
    packet=doc(p); assert packet['game']['game_id']==gid
    when=stamp(packet.get('generated_utc'))
    logs=[]
    for l in sorted(root.glob(f'pipeline/ledgers/{gid}.sim100k.json')):
        rep=doc(l); logs.append({'sha256':sha(l),'ran':rep.get('ran'),'ok':rep.get('ok'),'engine':(rep.get('result') or {}).get('engine'),
                                 'checked_utc':rep.get('checked_utc'),'reasons':rep.get('reasons')})
    a=dict(game_id=gid,official_score=teams,kickoff=kickoff.isoformat(),espn_event=comp.get('id'),box_sha256=sha(b),packet_sha256=sha(p),
           packet_generated=packet.get('generated_utc'),packet_timestamp_before_kickoff=bool(when and when<kickoff),sim_reports=logs,
           snapshot_locks=[{'path':str(x.relative_to(root)),'sha256':sha(x)} for x in sorted(root.glob(f'snapshots/{gid}/*/LOCK.json'))],
           blueprint_versions=0)
    audit.append(a)
    aps=defaultdict(list)
    for side in box['boxscore']['players']:
        t=canon(side['team']['abbreviation'])
        for group in side['statistics']:
            for at in group.get('athletes',[]):
                aps[t,str(at['athlete']['id']),group['name']].append(dict(zip(group['labels'],at['stats'])))
    for t in sorted(root.glob(f'data/historical/blueprint_ledger/theses/2026_wk14/{gid}.*.json')):
        d=doc(t); clocks=[stamp(d.get(k)) for k in ('max_data_ts','as_of','created_at')]
        if d['game_id']!=gid or stamp(d['kickoff_ts'])!=kickoff or None in clocks or not clocks[0]<=clocks[1]<=clocks[2]<kickoff:
            eligible.append(dict(path=t.name,status='chronology_or_identity_rejected'));continue
        a['blueprint_versions']+=1
        digest=sha(t); eligible.append(dict(path=t.name,status='declared_time_eligible',sha256=digest))
        def put(person,team,metric,forecast,actual,tags=()):
            if forecast is None: return
            ident=hashlib.sha256(f'{gid}|{digest}|{team}|{person}|{metric}'.encode()).hexdigest()
            rows.append(dict(game_id=gid,forecast_id=ident,thesis_sha256=digest,team=team,player_id=person,metric=metric,
                             forecast_at=d['created_at'],forecast=forecast,actual=actual,error=None if actual is None else forecast-actual,
                             disposition='unknown_actual' if actual is None else 'graded_research_only',tags=';'.join(tags)))
        for team,td in d['teams'].items(): put('TEAM',canon(team),'points',td.get('points',{}).get('mean'),teams.get(canon(team)))
        for person in d['players']:
            team=canon(person['team']); gs=person['gsis']; matched=ids.get((team,gs),set())
            def observed(group,key):
                if len(matched)!=1: return None
                v=aps.get((team,next(iter(matched)),group),[])
                return num(v[0].get(key)) if len(v)==1 else None
            for metric,(key,group,label) in metrics.items(): put(gs,team,metric,person.get(key,{}).get('mean'),observed(group,label),person.get('tags',[]))
            # Sum of means is valid if both are present; it is not a paired quantile or a market probability.
            pm=[person.get(k,{}).get('mean') for k in ('rush_yds','rec_yds')]; am=[observed(k,'YDS') for k in ('rushing','receiving')]
            if None not in pm: put(gs,team,'combined_yards_derived_mean',sum(pm),None if None in am else sum(am),person.get('tags',[]))
assert len(audit)==15
assert len(rows)==len(set(x['forecast_id'] for x in rows))
with (out/'blueprint_grades.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader();w.writerows(rows)
report={'projection_ready':False,'production_weight':0.0,'native_grades_written':0,'roster_sha256':sha(rpath),
        'games':audit,'thesis_versions':eligible,'row_counts':[{'metric':m,'status':s,'count':n} for (m,s),n in sorted(Counter((x['metric'],x['disposition']) for x in rows).items())],
        'limitations':['Latest committed mutable packet is not automatically original or frozen. Engine receipt is distinct from its packet.',
                       'Blueprint creation carries declared clocks; this report does not authenticate independent publication time or native runtime.',
                       'Absent ESPN stat group is unknown, not zero. Multiple blueprint versions are not independent.',
                       'No market settlements, game-script diagnostics, film certifications or ledger writes.']}
(out/'evidence.json').write_text(json.dumps(report,indent=2)+'\n')
print(len(audit),'finals;',sum(x['packet_timestamp_before_kickoff'] for x in audit),'packets with declared pregame timestamp;',sum(x['blueprint_versions'] for x in audit),'theses;',sum(x['disposition']=='graded_research_only' for x in rows),'research grades')
print([(x['game_id'],x['blueprint_versions'],[(l['ran'],l['ok']) for l in x['sim_reports']]) for x in audit])
