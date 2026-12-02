from pathlib import Path
from hashlib import sha256
from collections import defaultdict
from datetime import datetime
import json
import sys
if len(sys.argv) != 2:
 raise SystemExit('usage: verify_qb_relocked.py <isolated workspace>')
R=Path(sys.argv[1]).resolve()
REPO=Path(__file__).resolve().parents[2]
def read(p): return json.loads(p.read_text())
def digest(p): return sha256(p.read_bytes()).hexdigest()
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def inv(d):
 if isinstance(d,dict):
  for k,v in d.items():
   if k=='excluded_players_modeled': assert not v,(k,v)
   else: inv(v)
 elif isinstance(d,bool): assert d
out={}
for lock in sorted((REPO/'runs/sunday_qb_scenarios_w13_2026-12-02/inputs').glob('*.json')):
 n=lock.stem; sc=read(lock); g=sc['game_id']; D=R/'results'/n
 x=out[n]={}
 if not (D/'complete').is_file():
  x['status']='INCOMPLETE'; x['stages']=[k for k in ('sim','sp','dooe','feed') if (D/(k+'.ok')).is_file()];continue
 try:
  sim=D/'sim'/f'{g}.sim_v7.json'; sp=D/'sp'/f'{g}.sp.json'; do=D/'dooe'/f'{g}.dooe.json'
  a,b,c=map(read,(sim,sp,do)); f=read(D/'feed'/f'{g}.json')
  z=a['meta']['game']; ids={team:r['player_id'] for team,r in sc['team_qbs'].items()}
  assert z['starter_qb_ids']==ids=={t:v['qb'] for t,v in c['meta']['inputs'].items()}
  assert ids=={t:v["qb"] for t,v in read(D/"sp"/f"{g}.sp_heatmap.json").items()}
  assert z['qb_scenario_file_sha256']==digest(lock)
  assert z['qb_roster_source']['sha256']==sc['roster_snapshot']['sha256']
  assert all(t['probability'] is None and t['selected_player_id']==ids[k] for k,t in z['qb_resolution'].items())
  assert z['cutoff']==sc['source_cutoff']==b['meta']['cutoff']==c['meta']['cutoff']
  assert dt(z['qb_roster_source']['retrieved_utc']) <= dt(sc['as_of'])
  assert digest(sim)==b['meta']['frozen_input_sha256']==c['meta']['frozen_input_sha256']
  assert digest(do)==read(D/'dooe'/f'{g}.dooe_receipt.json')['output_sha256']
  assert f['projection_ready'] is b['meta']['projection_ready'] is c['meta']['projection_ready'] is False
  cells=defaultdict(set); exclusions=set(z['exclude'])
  add=set(z['personnel_scenario']['exclude_add'])
  assert add <= exclusions and not exclusions.intersection(ids.values())
  for row in a['records']:
   if row['method'] not in ('mc','gr'): continue
   assert row['execution_status']=='OK' and row['source_cutoff']==sc['source_cutoff']
   cells[(row['method'],row['scenario'])].add(row['trial_count'])
  assert dict(cells)=={(m,s):{100000} for m in ('mc','gr') for s in ('favorite_controls','competitive','underdog_chases')}
  for engine in b,c:
   assert engine['records'] and all(r['trial_count']==100000 for r in engine['records'])
  assert all(not({r.get('player_id') for r in e['records']}&exclusions) for e in (a,b,c))
  inv(b['meta']['invariants'])
  for rr in c['meta']['per_variant'].values(): inv(rr['invariants'])
  assert all(v in {r['player_id'] for r in f['players']} for v in ids.values())
  x.update(status='VERIFIED_RESEARCH_ONLY',game=g,starter_ids=ids,exclusions=len(exclusions),sim_sha256=digest(sim),sp_sha256=digest(sp),dooe_sha256=digest(do),feed_sha256=digest(D/'feed'/f'{g}.json'),as_of=sc['as_of'])
 except (AssertionError,KeyError,TypeError,FileNotFoundError,ValueError) as e:
  x.update(status='VERIFY_FAILED',reason=repr(e))
print(json.dumps(out,indent=2))
raise SystemExit(0 if len(out)==5 and all(x.get('status')=='VERIFIED_RESEARCH_ONLY' for x in out.values()) else 1)
