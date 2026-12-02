"""Verify the six research-only refreshes; HOU–PIT is deliberately held."""
import json, re, sys
from pathlib import Path
from hashlib import sha256
from collections import defaultdict
from datetime import datetime
R=Path(sys.argv[1])
read=lambda p:json.loads(p.read_text())
h=lambda p:sha256(p.read_bytes()).hexdigest()
keys=['GB_NO','DET_ATL','JAX_CHI','CIN_CLE','MIA_DEN','WAS_TEN']
def invariants(x):
 if isinstance(x,dict):
  for k,v in x.items():
   if k=='excluded_players_modeled': assert not v,(k,v)
   else: invariants(v)
 elif isinstance(x,bool): assert x
def check(gid):
 d=R/'results'/gid
 if not (d/'complete').is_file(): return {'status':'PENDING','complete_stages':[k for k in ('sim','sp','dooe') if (d/(k+'.ok')).is_file()]}
 plan=read(d/'review.json')
 personnel=read(d/'personnel.json')[gid]
 qbs=plan['expected_qbs']; excluded=set(personnel['exclude_add'])
 p=[d/'sim'/f'{gid}.sim_v7.json',d/'sp'/f'{gid}.sp.json',d/'dooe'/f'{gid}.dooe.json',d/'feed'/f'{gid}.json']
 a,b,c,f=map(read,p)
 g=a['meta']['game']; b0=R/'repo/dashboard/data'/f'{gid}.json'
 assert g['board_sha256']==h(b0)
 assert g['starter_qb_ids']==qbs=={t:x['qb'] for t,x in c['meta']['inputs'].items()}
 assert qbs=={t:x['qb'] for t,x in read(d/'sp'/f'{gid}.sp_heatmap.json').items()}
 assert g['qb_roster_source']['sha256']=='83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1'
 assert g['personnel_scenario']['workload']=={} and g['personnel_scenario']['evidence']==personnel['evidence']
 assert set(g['personnel_scenario']['exclude_add'])==excluded
 assert excluded<=set(g['exclude'])
 assert all(not (excluded & {x.get('player_id') for k in ('records','residual_records','unconditional_records','players') for x in e.get(k,[])}) for e in (a,b,c,f))
 assert g['cutoff']==b['meta']['cutoff']==c['meta']['cutoff']=='2026-12-06'
 assert f['projection_ready'] is b['meta']['projection_ready'] is c['meta']['projection_ready'] is False
 assert h(p[0])==b['meta']['frozen_input_sha256']==c['meta']['frozen_input_sha256']
 assert h(p[2])==read(d/'dooe'/f'{gid}.dooe_receipt.json')['output_sha256']
 for e in (b,c): assert e['records'] and all(x['trial_count']==100000 for x in e['records'])
 cnt=defaultdict(set)
 for x in a['records']:
  if x['method'] in ('mc','gr'):
   assert x['execution_status']=='OK'; cnt[x['method'],x['scenario']].add(x['trial_count'])
 assert dict(cnt)=={(m,s):{100000} for m in ('mc','gr') for s in ('favorite_controls','competitive','underdog_chases')}
 invariants(b['meta']['invariants'])
 for x in c['meta']['per_variant'].values():invariants(x['invariants'])
 assert set(qbs.values())<={x['player_id'] for x in f['players']}
 return {'status':'VERIFIED_RESEARCH_ONLY','as_of':(d/'asof').read_text().strip(),'qbs':qbs,'case':plan['case'],
 'excluded_override_ids':sorted(excluded),'source_urls':plan['source_urls'],'projection_ready':False,
 'trial_counts':{'mc_accepted_each_primary':100000,'gr_accepted_each_primary':100000,'sp_parent_draws':100000,'dooe_draws_per_variant':100000},
 'files_sha256':dict(zip(('frozen_sim','spatial','dooe','feed'),map(h,p)))}
verified={}
for key in keys:
 gid='2026_13_'+key
 try:verified[gid]=check(gid)
 except (AssertionError,FileNotFoundError,TypeError,ValueError,KeyError) as e:verified[gid]={'status':'FAIL','reason':repr(e)}
out={'engine_code_sha':'cb6b9a2292dbeec10c2181091439c716257f8511','games':verified,'projection_ready':False,
'held_without_rerun':{'2026_13_HOU_PIT':'No confirmed projection input change in scope. Boutte availability and usage unresolved; Stroud and Rudolph match source evidence.'}}
print(json.dumps(out,sort_keys=True,indent=2))
sys.exit(0 if all(x['status']=='VERIFIED_RESEARCH_ONLY' for x in verified.values()) else 1)
