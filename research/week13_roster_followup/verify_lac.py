"""Verify fresh LAC–TB conditional engine receipts without weighting cases."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path


ROOT=Path(__file__).parent/'lac-results'
G='2026_13_LAC_TB'
CUT='2026-12-06'
ROSTER='83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1'
def read(p): return json.loads(p.read_text())
def digest(p): return sha256(p.read_bytes()).hexdigest()
def inv(x):
 if isinstance(x,dict):
  for k,v in x.items():
   if k=='excluded_players_modeled': assert not v,(k,v)
   else: inv(v)
 elif isinstance(x,bool): assert x
report={}
for name,lac in [('herbert_cleared','00-0036355'),('uiagalelei_if_herbert_out','00-0040464')]:
 d=ROOT/name
 lock=read(d/'qb-lock.json')
 s=d/'sim'/f'{G}.sim_v7.json'; sp=d/'sp'/f'{G}.sp.json'; do=d/'dooe'/f'{G}.dooe.json'; feed=d/'feed'/f'{G}.json'
 a,b,c,f=map(read,(s,sp,do,feed))
 cfg=a['meta']['game']; h=digest(s)
 qbs={'LAC':lac,'TB':'00-0034855'}
 assert qbs==cfg['starter_qb_ids']=={t:x['qb'] for t,x in c['meta']['inputs'].items()}
 assert qbs=={t:x['qb'] for t,x in read(d/'sp'/f'{G}.sp_heatmap.json').items()}
 assert cfg['qb_scenario_file_sha256']==digest(d/'qb-lock.json')
 assert all(x['probability'] is None for x in cfg['qb_resolution'].values())
 assert cfg['qb_resolution']['LAC']['selected_mode']=='conditional'
 assert cfg['qb_roster_source']['sha256']==ROSTER
 assert cfg['cutoff']==b['meta']['cutoff']==c['meta']['cutoff']==CUT
 assert h==b['meta']['frozen_input_sha256']==c['meta']['frozen_input_sha256']
 assert digest(do)==read(d/'dooe'/f'{G}.dooe_receipt.json')['output_sha256']
 assert b['meta']['projection_ready'] is c['meta']['projection_ready'] is f['projection_ready'] is False
 cnt=defaultdict(set)
 for x in a['records']:
  if x['method'] in ('mc','gr'):
   assert x['execution_status']=='OK'
   cnt[(x['method'],x['scenario'])].add(x['trial_count'])
 assert dict(cnt)=={(m,k):{100000} for m in ('mc','gr') for k in ('favorite_controls','competitive','underdog_chases')}
 assert all(x['trial_count']==100000 for e in (b,c) for x in e['records'])
 assert b['records'] and c['records']
 inv(b['meta']['invariants'])
 for x in c['meta']['per_variant'].values(): inv(x['invariants'])
 excludes=set(cfg['exclude'])
 assert {'00-0039391'} <= excludes, 'Vidal needs official transaction/injury crosscheck before claiming roster coverage'
 if name=='uiagalelei_if_herbert_out': assert '00-0036355' in excludes
 assert all(not (excludes & {x.get('player_id') for k in ('records','unconditional_records','residual_records') for x in e.get(k,[])}) for e in (a,b,c))
 assert set(qbs.values()) <= {x['player_id'] for x in f['players']}
 report[name]={'game_id':G,'as_of':lock['as_of'],'condition':lock['team_qbs']['LAC']['condition'],
   'qbs':qbs,'source_cutoff':CUT,'roster_sha256':ROSTER,'qb_lock_sha256':digest(d/'qb-lock.json'),
   'frozen_sim_sha256':h,'spatial_sha256':digest(sp),'dooe_sha256':digest(do),'output_feed_sha256':digest(feed),
   'trial_counts':{'MC accepted per primary':100000,'GR accepted per primary':100000,'SP parent draws':100000,'DOOE draws per variant':100000},
   'status':'VERIFIED_RESEARCH_ONLY','game_day_confirmation':False,'scenario_probability':None,'projection_ready':False}
print(json.dumps({'engine_code_sha':'cb6b9a2292dbeec10c2181091439c716257f8511','cases':report,'projection_ready':False},indent=2,sort_keys=True))
