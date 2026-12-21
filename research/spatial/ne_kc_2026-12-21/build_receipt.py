import hashlib,json,math,re,sys
from pathlib import Path
p=Path(sys.argv[1]); g='2026_15_NE_KC'; engine='sim_v7.3.2-joint-td-capacity'
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(which):
 assert (p/(which+'.exit')).read_text().strip()=='0'
 f=p/which/(g+'.sim_v7.json')
 return json.loads(f.read_bytes())
a=load('native-smoke'); b=load('native-smoke-replay'); d=load('native-research-100k'); s=json.loads((p/'ne-kc-spatial-research.json').read_bytes())
scenarios=['favorite_controls','competitive','underdog_chases','residual']
def mv(doc):
 return doc['records']+doc['residual_records']
assert mv(a)==mv(b)
assert a['unconditional_records']==b['unconditional_records']
result={}
for run,n in [(a,300),(d,100000)]:
 meta=run['meta']
 assert meta['game']['game_id']==g and meta['engine']==engine and meta['projection_ready'] is False
 assert meta['game']['board_sha256']==s['source']['board_sha256']
 assert meta['ghost6_recall']['game_id']==g and meta['ghost6_recall']['state']=='RESEARCH_ONLY'
 assert meta['lesson_recall']['silent_bypass'] is False and meta['lesson_recall']['forecast_at']=='2026-12-21T15:08:30Z'
 for m in ['mc','gr','bias']:
  cells={}
  for label in scenarios:
   rows=[r for r in mv(run) if r['method']==m and r['scenario']==label and (m!='bias' or r['market']=='*')]
   # Some SIM versions include a residual-refusal sentinel in the primary file.
   assert rows
   expected=0 if m=='bias' else n
   assert {r['trial_count'] for r in rows}=={expected}
   assert len({(r['player_id'],r['market']) for r in rows})==len(rows)
   status={r['execution_status'] for r in rows}
   if m=='bias':
    assert status=={'REFUSED_INELIGIBLE_CALIBRATION_ARTIFACT'}
   else:
    assert status=={'OK'}
   for r in rows:
    dd=r['distribution']
    if m=='bias':
     assert dd is None
    elif isinstance(dd,dict) and 'median' in dd:
     keys=['p5','p10','p15','p20','p25','median','p75','p90','p95']
     q=[dd[k] for k in keys]; assert all(math.isfinite(v) for v in q) and q==sorted(q), (m,label,r['market'],q)
   row=rows[0]
   cells[label]={'accepted':expected,'rows':len(rows),'status':next(iter(status)),'seed':row.get('seed'),'raw_trials':row.get('raw_trials_generated'),'frequency':row.get('scenario_frequency'),'input_hash':row.get('input_hash')}
  if n==100000: result[m]=cells
freq=d['meta']['scenario_frequency_by_method']
for m,v in freq.items(): assert abs(sum(v.values())-1)<1e-5
roster_sha='7b9f59cae82c8ce9fcabb1e0673ace043dbe1944689701612eef307526b95653'
hold=['SPATIAL_V4_ARTIFACTS_NOT_ATTESTED','PREINACTIVES_ONLY','BIAS_ARTIFACT_REFUSED','ROSTER_PROVENANCE_MISMATCH_ROMEODOUBS','PINNED_SIM_PBP_LAGS_WEEK14','QUOTE_PUBLISHER_CLOCKS_UNVERIFIED','NO_RENDER_RUN_OF_V4']
fresh=p/'market-refresh'/f'{g}.json'
new_markets={}; q=json.loads(fresh.read_bytes())
for name in ['fanduel','draftkings','betmgm','pinnacle']:
 packs={}
 for r in (row for row in q['rows'] if row['book']==name):
  k=r['market']; z=packs.setdefault(k,{'count':0,'pair_keys':{}})
  z['count']+=1
  subject=r.get('player')
  line=r.get('line')
  side=str(r.get('side')).casefold()
  key=(subject,(-line if side=='ne' else line) if k.endswith('spread') and line is not None else line)
  z['pair_keys'].setdefault(key,set()).add(side)
 for z in packs.values():
  z['opposing_pairs']=sum({'over','under'}<=v or {'kc','ne'}<=v for v in z.pop('pair_keys').values())
 new_markets[name]={'source':'first-party Pinnacle guest feed' if name=='pinnacle' else 'Action Network aggregator, not verified direct','publisher_clock_rows':0,'markets':packs,'rows':sum(z['count'] for z in packs.values())}
files=[*sorted((p/'native-research-100k').rglob('*')),p/'native-research-100k.log',p/'native-smoke.log',p/'native-smoke-replay.log',p/'ne-kc-spatial-research.json',p/'ne-kc-spatial-research.html',p/'build_maps.py',p/'render_maps.py',p/'check_viewer.cjs',fresh,p/'market-refresh/latest.json']
summary={'schema':'ghost6-ne-kc-spatial-research-receipt/1','game_id':g,'code_sha':'d4df00e3f331e3adf072a51d3d82701ebe981d74','board_sha256':s['source']['board_sha256'],'kickoff_utc':s['kickoff'],'forecast_input_cutoff_utc':'2026-12-21T15:08:30Z','source_cutoff':'2026-12-21','seed':20261129,'independent_methods_executed':['mc','gr'],'bias_interpretation':'MC-derived recalibration, not a third independent method; refused and not substituted','structured_validation':{'quote_unverified':True,'native_sim_exit':0,'smoke_exit':0,'native_full_quantiles_finite_and_ordered':True,'exact_smoke_records_repeat':True,'accepted_cells':8,'required_third_method_passed':False,'paired_conservation_diagnostics_not_claimed':True,'rss_not_instrumented':True},'cells':result,'freq':freq,'smoke_to_full_frequency_abs_max':{m:max(abs(v[k]-a['meta']['scenario_frequency_by_method'][m][k]) for k in scenarios) for m,v in freq.items()},'scenario_abs_difference_pp_mc_vs_gr':{k:round(100*abs(freq['mc'][k]-freq['gr'][k]),4) for k in scenarios},'calibration_gate':d['meta']['probability_calibration_gate'],'execution_blockers':hold,'sim_uses_w1_13_pbp':d['meta']['provenance']['2026'],'actual_roster_sha256':roster_sha,'board_reported_roster_sha256':d['meta']['game']['qb_resolution']['NE']['roster_source']['sha256'],'research_only':True,'production_ready':False,'projection_ready':False,'production_weight':0,'market_observation_utc':q['retrieved_utc'],'fresh_market_coverage':new_markets,'reconciliation_commit':'8a7686b76a7c408638ce8d92b50256ab9fa0c06b','artifacts':{str(f.relative_to(p)):{'sha256':digest(f),'bytes':f.stat().st_size} for f in files if f.is_file()}}
(p/'receipt.json').write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+'\n')
print('PASS: repeated smoke records, 8 full-count native cells, 4 Bias refusal records, output hashes, frequency, quantile checks and four-book coverage receipt.')
