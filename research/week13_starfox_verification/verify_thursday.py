from pathlib import Path
from hashlib import sha256
from collections import defaultdict
from datetime import datetime
import argparse, json, sys
ap=argparse.ArgumentParser(); ap.add_argument('--results',type=Path,default=Path(__file__).parent/'results'); root=ap.parse_args().results
gid='2026_13_KC_LA'; cutoff='2026-12-03'
seen='2026-12-02T21:52:00+00:00'
walker='00-0038134'; kyren='00-0037840'
pinned='83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1'
scripts={'favorite_controls','competitive','underdog_chases'}
def read(p): return json.loads(p.read_text())
def digest(p): return sha256(p.read_bytes()).hexdigest()
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def inv_check(x):
 if isinstance(x, dict):
  for k,v in x.items():
   if k=='excluded_players_modeled': assert not v, (k,v)
   elif k!='script_frequency': inv_check(v)
 elif isinstance(x,bool): assert x
def player(d,p): return any(r.get('player_id')==p for k in ('records','unconditional_records','residual_records') for r in d.get(k,()))
report={'game_id':gid,'mode':'RESEARCH_ONLY','projection_ready':False,'reference_as_of':seen,'verified':{},'issues':{}}
if (root/'code_revisions').exists():
 report['code_revisions']=(root/'code_revisions').read_text().splitlines()
for s in sorted(root.glob('S?_*')):
 if not (s/'complete').exists():
  report['issues'][s.name]='no completed three-engine receipt'
  continue
 try:
  sc=read(s/'personnel.json')[gid]
  vs=s/'sim_v7'/f'{gid}.sim_v7.json'; sp=s/'sp'/f'{gid}.sp.json'; do=s/'dooe'/f'{gid}.dooe.json'
  d, sd, dd=map(read,(vs,sp,do))
  game=d['meta']['game']; ss=game['personnel_scenario']
  assert ss['label']==sc['label'] and ss['exclude_add']==sorted(sc['exclude_add']), ss
  assert ss['workload']==sc['workload'], ss
  assert game['qb_roster_source']['sha256']==pinned
  assert dt(game['qb_roster_source']['retrieved_utc']) <= dt(seen)
  assert all(dt(v['as_of'])==dt(seen) for v in game['qb_resolution'].values() if 'as_of' in v)
  assert game['cutoff']==cutoff
  counts=defaultdict(set)
  for r in d['records']:
   if r.get('method') in ('mc','gr'):
    assert r['execution_status']=='OK',r['execution_status']
    assert r['source_cutoff']==cutoff
    counts[(r['method'],r['scenario'])].add(r['trial_count'])
  assert dict(counts)=={(m,c):{100000} for m in ('mc','gr') for c in scripts}, counts
  fh=digest(vs)
  for model,out in [('spatial',sd),('dooe',dd)]:
   meta=out['meta']
   assert meta['frozen_input_sha256']==fh,(model,meta['frozen_input_sha256'],fh)
   assert meta['projection_ready'] is False and meta['cutoff']==cutoff, model
   assert out['records'] and all(r['trial_count']==100000 for r in out['records']),model
   assert player(out,walker)==(walker not in sc['exclude_add']), (model,'Walker')
   assert player(out,kyren)==(kyren not in sc['exclude_add']), (model,'Kyren')
  assert player(d,walker)==(walker not in sc['exclude_add']), 'SIM V7 Walker'
  assert player(d,kyren)==(kyren not in sc['exclude_add']), 'SIM V7 Kyren'
  inv_check(sd['meta']['invariants'])
  for val in dd['meta']['per_variant'].values(): inv_check(val['invariants'])
  assert read(s/'dooe'/f'{gid}.dooe_receipt.json')['output_sha256']==digest(do)
  spec_hash=sha256(json.dumps(sc,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  report['verified'][s.name]={'scenario_spec_sha256':spec_hash,'canonical_ledger_fingerprint':ss.get('ledger_fingerprint'),
                              'sim_v7_sha256':fh,'spatial_sha256':digest(sp),'dooe_sha256':digest(do),
                              'records':{'SIM V7':len(d['records']),'Spatial':len(sd['records']),'DOOE':len(dd['records'])}}
 except (AttributeError,AssertionError,FileNotFoundError,KeyError,ValueError) as e:
  report['issues'][s.name]=repr(e)[:300]
print(json.dumps(report,indent=2))
sys.exit(0 if len(report['verified'])==6 and not report['issues'] else 1)
