"""Verify market-free CAR–MIN research execution evidence."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).parent/'results'
GAME='2026_13_CAR_MIN'
QBS={'CAR':'00-0039150','MIN':'00-0029604'}
CUT='2026-12-06'
EXCLUDED={'00-0039342','00-0036259'}
WATCH={'00-0039344':'Jonathon Brooks','00-0035891':'Cody White','00-0038994':'Jordan Addison'}
read=lambda p:json.loads(p.read_text())
sha=lambda p:sha256(p.read_bytes()).hexdigest()
def invariants(d):
 if isinstance(d,dict):
  for k,v in d.items():
   if k=='excluded_players_modeled': assert not v,(k,v)
   else: invariants(v)
 elif isinstance(d,bool):
  assert d
p=read(ROOT/'preparation.json')
s=ROOT/'sim'/f'{GAME}.sim_v7.json'
sp=ROOT/'sp'/f'{GAME}.sp.json'
dooe=ROOT/'dooe'/f'{GAME}.dooe.json'
feed=ROOT/'feed'/f'{GAME}.json'
a,b,c,d=map(read,(s,sp,dooe,feed))
g=a['meta']['game']; f=sha(s)
receipt=g['personnel_receipt']
assert g['starter_qb_ids']==QBS=={k:x['qb'] for k,x in c['meta']['inputs'].items()}
assert g['board_sha256']==p['overlay_board_sha256'] and g['qb_roster_source']['sha256']=='83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1'
assert receipt['ledger_fingerprint']==p['ledger_fingerprint']
assert g['personnel_scenario']['workload']=={}
assert '00-0039344' in g['returning'] and '00-0039344' not in g['exclude']
assert EXCLUDED<=set(g['exclude'])
assert b['meta']['projection_ready'] is c['meta']['projection_ready'] is d['projection_ready'] is False
assert g['cutoff']==b['meta']['cutoff']==c['meta']['cutoff']==CUT
for x in b,c:
 assert x['meta']['frozen_input_sha256']==f and x['meta']['personnel_receipt']==receipt
 assert x['records'] and all(r['trial_count']==100000 for r in x['records'])
assert read(ROOT/'dooe'/f'{GAME}.dooe_receipt.json')['output_sha256']==sha(dooe)
invariants(b['meta']['invariants'])
for x in c['meta']['per_variant'].values(): invariants(x['invariants'])
counts=defaultdict(set)
for r in a['records']:
 if r['method'] in {'mc','gr'}:
  assert r['execution_status']=='OK'
  counts[(r['method'],r['scenario'])].add(r['trial_count'])
assert dict(counts)=={(m,k):{100000} for m in ('mc','gr') for k in ('favorite_controls','competitive','underdog_chases')}
sets={m:{r.get('player_id') or r.get('gsis') for sec in sections for r in o.get(sec,[])}
 for m,o,sections in [('sim',a,['records','unconditional_records','residual_records']),('sp',b,['records']),('dooe',c,['records']),('feed',d,['players'])]}
assert all(not (ids & set(g['exclude'])) for ids in sets.values())
x={'status':'VERIFIED_RESEARCH_ONLY','game_id':GAME,'source_cutoff':CUT,'as_of':p['as_of'],
 'code_sha':'cb6b9a2292dbeec10c2181091439c716257f8511','original_board_sha256':p['original_board_sha256'],
 'overlay_board_sha256':p['overlay_board_sha256'],'personnel_receipt':receipt,
 'verified_starter_assumptions':QBS,'starter_status':'first listed on team depth charts, not a gameday confirmation',
 'confirmed_transaction_exclusions':sorted(EXCLUDED),'brooks_in_returning_admission':True,
 'still_not_inactive_confirmed':True,'full_player_census_verified':False,
 'trial_counts':{'MC_primary_accepted_each':100000,'GR_primary_accepted_each':100000,'SP_parent_draws':100000,'DOOE_draws_per_variant':100000},
 'files_sha256':{'frozen_sim':f,'spatial':sha(sp),'dooe':sha(dooe),'derived_feed':sha(feed)},
 'watchlist_modeled_presence':{name:{m:pid in ids for m,ids in sets.items()} for pid,name in WATCH.items()},
 'not_in_game_status_or_workload_assumptions':['Brooks activation is roster only','no assumed workload share','Minnesota claim for White is roster only'],
 'projection_ready':False}
print(json.dumps(x,indent=2,sort_keys=True))
