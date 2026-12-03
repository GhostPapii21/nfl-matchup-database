import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from datetime import datetime
import sys
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
game='2026_13_KC_LA'; N=100_000; cut='2026-12-03'
outs={'00-0034114','00-0036557','00-0036660','00-0040646','00-0040748','00-0040547'}
watch={'Jalen Royals':'00-0040646','Nate Carter':'00-0040547','Kenneth Walker':'00-0038134','Kyren Williams':'00-0037840',
       'John FitzPatrick':'00-0037306','Andrew Armstrong':'00-0040298','Brennan Presley':'00-0040597',
       'Jack Stoll':'00-0036741','Max Klare':'00-0041510'}
qbs={'KC':'00-0033873','LA':'00-0026498'}
def read(p): return json.loads(p.read_bytes())
def sha(p): return sha256(p.read_bytes()).hexdigest()
def inv(o):
    if isinstance(o,dict):
        for k,v in o.items():
            if k=='excluded_players_modeled': assert not v,(k,v)
            elif k!='script_frequency':inv(v)
    elif isinstance(o,bool): assert o
def ids(d,sections,method=None):
    return {r.get('player_id') or r.get('gsis') for k in sections for r in d.get(k,()) if method is None or r.get('method')==method} - {None}
def verify(s):
    d=s/f'n{N}'; assert (d/'complete').exists(),'no completed four-engine output and feed'
    paths={k:d/sub/f'{game}{ext}.json' for k,sub,ext in [('sim','sim_v7','.sim_v7'),('sp','sp','.sp'),('dooe','dooe','.dooe'),('feed','feed','')]}
    sim,sp,do,feed=(read(f) for f in paths.values())
    g=sim['meta']['game']; r=g['personnel_receipt']; cfg=read(s/'personnel.json')[game]
    assert g['starter_qb_ids']==qbs=={k:v['qb'] for k,v in do['meta']['inputs'].items()}
    assert g['qb_roster_source']['sha256']=='83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1'
    assert r['ledger_fingerprint']==cfg['ledger_snapshot']['fingerprint']
    assert datetime.fromisoformat(r['ledger_as_of'])==datetime.fromisoformat((root/'ASOF').read_text())
    assert g['personnel_scenario']['workload']==cfg['workload']
    excluded=set(g['exclude']); assert outs | set(cfg['exclude_add']) <= excluded
    assert g['cutoff']==cut==sp['meta']['cutoff']==do['meta']['cutoff']
    assert sp['meta']['projection_ready'] is do['meta']['projection_ready'] is feed['projection_ready'] is False
    for x in (sp,do):
        assert x['meta']['frozen_input_sha256']==sha(paths['sim']) and x['meta']['personnel_receipt']==r
        assert x['records'] and all(v['trial_count']==N for v in x['records'])
    assert feed['personnel_binding_complete'] is True and feed['personnel_receipt']==r
    assert feed['source_artifact_sha256']=={'sim_v7':sha(paths['sim']),'spatial':sha(paths['sp']),'dooe':sha(paths['dooe'])}
    assert read(d/'dooe'/f'{game}.dooe_receipt.json')['output_sha256']==sha(paths['dooe'])
    assert read(d/'sp'/f'{game}.sp_receipt.json')['trials']==N
    assert read(d/'dooe'/f'{game}.dooe_receipt.json')['trials_per_variant']==N
    inv(sp['meta']['invariants'])
    for variant in do['meta']['per_variant'].values(): inv(variant['invariants'])
    counts=defaultdict(set)
    for x in sim['records']:
        if x['method'] in {'mc','gr'}:
            assert x['execution_status']=='OK' and x['source_cutoff']==cut
            counts[x['method'],x['scenario']].add(x['trial_count'])
    assert counts=={(m,k):{N} for m in ('mc','gr') for k in ('favorite_controls','competitive','underdog_chases')}
    sets={m:ids(sim,['records','unconditional_records','residual_records'],m) for m in ('mc','gr')}
    for m,x,k in [('spatial',sp,'records'),('dooe',do,'records'),('feed',feed,'players')]: sets[m]=ids(x,[k])
    assert all(not (v & excluded) for v in sets.values()), {m:sorted(v & excluded) for m,v in sets.items()}
    for k in ('Kenneth Walker','Kyren Williams'): assert all((watch[k] in v)==(watch[k] not in cfg['exclude_add']) for v in sets.values()),k
    def mean(rows,method,market,pid):
        vals=[v['distribution']['mean'] for v in rows
              if v['method']==method and v['market']==market and v.get('player_id')==pid
              and v.get('scenario')=='unconditional' and v.get('mode','matchup')=='matchup']
        assert len(vals) in {0,1}, (method,market,pid,vals)
        return vals[0] if vals else None
    workload={method:{player:{market:mean(rows,method,market,pid) for market in ('rush_att','targets')}
                      for player,pid in watch.items() if player in ('Kenneth Walker','Kyren Williams')}
              for method,rows in [('mc',sim['unconditional_records']),('gr',sim['unconditional_records']),('sp',sp['records'])]
              +[(method,do['records']) for method in sorted(do['meta']['per_variant'])]}
    return {'personnel_receipt':r,'mean_opportunities':workload,'sha256':{k:sha(v) for k,v in paths.items()},'personnel_input_sha256':sha(s/'personnel.json'),
            'excluded_ids':sorted(excluded),'modeled_ids':{k:sorted(v) for k,v in sets.items()},
            'watchlist_modeled':{k:{m:v in t for m,t in sets.items()} for k,v in watch.items()},
            'accepted_primary_MC_GR_each':N,'spatial_parent_trials':N,'dooe_trials_per_variant':N}
manifest={'mode':'RESEARCH_ONLY','projection_ready':False,'gameday_inactives_confirmed':False,'full_eligibility_census_verified':False,
          'engine_commit':'cb6b9a2292dbeec10c2181091439c716257f8511','game_id':game,'as_of':(root/'ASOF').read_text().strip(),
          'bias_is_mc_derived':True,'verified':{},'not_verified':{}}
for s in sorted(root.glob('S?_*')):
    try:manifest['verified'][s.name]=verify(s)
    except Exception as e: manifest['not_verified'][s.name]=f'{type(e).__name__}: {e}'
print(json.dumps(manifest,indent=2,sort_keys=True))
valid=manifest['verified']
assert len(valid)==6 and not manifest['not_verified']
for k,n in [('ledger_fingerprint',1),('personnel_scenario_fingerprint',6),('applied_personnel_fingerprint',6)]:
    assert len({x['personnel_receipt'][k] for x in valid.values()})==n
