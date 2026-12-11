import ast,collections,hashlib,json,math,re,unicodedata,zipfile
from pathlib import Path
def load(p):return json.loads(Path(p).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def norm(n):return ''.join(c for c in unicodedata.normalize('NFKD',n.casefold()) if c.isalnum()).removesuffix('iii').removesuffix('jr')
methods=('mc','gr')
primary={'favorite_controls','competitive','underdog_chases'}
cells=primary|{'residual'}
rid=48823769967
commit='2028a73e94947d980f11f2efe9a9f4f3c6b9aac5'
source=load('board.json')
assert len(source['board'])==26
raw_board=Path('board.json').read_bytes(); assert hashlib.sha1(f'blob {len(raw_board)}\0'.encode()+raw_board).hexdigest()=='370f7f9e92d2adc2e042bf41e91e8fa928743ab7'
docs={}; info={}
def one(seq): 
 assert len(seq)==1,seq
 return seq[0]
for a in load('gh.json')['artifacts']:
 aid=a['id']; gid=a['name'].removeprefix('breakout-')
 assert a['workflow_run']['id']==rid and a['workflow_run']['head_sha']==commit
 p=Path(str(aid)+'.zip'); s=sha(p.read_bytes()); assert a['digest']=='sha256:'+s
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  raw=z.read(gid+'.sim_v7.json')
  d=json.loads(raw)
  meta=d['meta'];assert meta['game']['game_id']==gid and meta['projection_ready'] is False
  lr=meta['lesson_recall'];assert lr['subject_id']==gid and lr.get('recall_id') and not lr.get('silent_bypass')
  log=z.read('execution.log').decode()
  mcounts={}
  for m,rawcount,dct in re.findall(r'\b(mc|gr): raw=(\d+) accepted=(\{[^\n]+?\}) freq=',log):
   cc=ast.literal_eval(dct);assert set(cc)==cells and all(v==100000 for v in cc.values()) and m not in mcounts
   mcounts[m]={'attempted':int(rawcount),'accepted_by_script':cc}
  assert set(mcounts)==set(methods)
  for m in methods:
   for c in primary:
    rr=[r for r in d['records'] if r['method']==m and r['scenario']==c]
    assert rr and all(r['trial_count']==100000 for r in rr)
  bias={r['scenario']:r['execution_status'] for r in d['records'] if r['scenario'] in primary and r['method']=='bias' and r['market']=='*' and r['trial_count']==0}
  assert set(bias)==primary and not any(r['method']=='bias' for r in d['unconditional_records'])
  roster=collections.defaultdict(list)
  for team,ps in meta['players'].items():
   for v in ps: roster[norm(v['name'])].append((team,v))
  docs[gid]=(roster,d['unconditional_records'])
  info[gid]={'artifact_id':aid,'zip_sha256':s,'sim_json_sha256':sha(raw),'engine':meta['engine'],
    'input_hash':one(sorted({r['input_hash'] for r in d['unconditional_records']})),
    'recall_id':lr['recall_id'],'recall_forecast_at':lr['forecast_at'],'memory_hash':lr['memory_hash'],
    '2026_pbp':meta['provenance']['2026'],'lesson_draw':meta.get('lesson_draw'),
    'simulation_counts':mcounts,'bias_by_primary_script':bias,
    'bias_refusal_reasons':meta['probability_calibration_gate'].get('reasons')}
assert len(info)==9
allrows=[]
for b in source['board']:
 gid, n, k=(b[f] for f in ('game_id','player','market'))
 roster, results=docs[gid]
 ids=roster[norm(n)]
 row={v:b[v] for v in ('game_id','player','market','projection','source','conditional')} | {'player_id':None,'team':None,'native':{},'bias':info[gid]['bias_by_primary_script']}
 if len(ids)!=1:
  row['status']='PLAYER_NOT_IN_NATIVE_CENSUS' if not ids else 'AMBIGUOUS_PLAYER_IN_NATIVE_CENSUS'
 else:
  team,pp=ids[0]; pid=pp['gsis'];row.update(player_id=pid,team=team,native_name=pp['name'],position=pp['pos'])
  for m in methods:
   match=[x for x in results if (x.get('player_id'),x.get('team'),x['market'],x['method'])==(pid,team,k,m)]
   if match:
    rec=one(match)
    assert rec['scenario']=='unconditional' and rec['game_id']==gid and rec['trial_count']==400000 and rec['execution_status']=='OK'
    assert all(math.isfinite(v) for v in rec['distribution'].values())
    row['native'][m]={'mean_minus_intake':round(rec['distribution']['mean']-b['projection'],3),
      **{x:rec[x] for x in ('distribution','audit_threshold_probabilities','line_probabilities','seed','scenario_frequency','trial_count','calibration_status')}}
  row['status']='BOTH_METHODS' if set(row['native'])==set(methods) else 'NATIVE_MARKET_MISSING_FOR_ONE_OR_BOTH_METHODS'
 allrows.append(row)
summary=collections.Counter(x['status'] for x in allrows)
out={'schema':'week14_breakout_artifact_comparison/1','status':'RESEARCH_ONLY','projection_ready':False,
'workflow_run_id':rid,'workflow_sha':commit,'source_board_git_blob':'370f7f9e92d2adc2e042bf41e91e8fa928743ab7',
'source_board_sha256':sha(Path('board.json').read_bytes()),'artifacts':info,'counts':summary,'rows':allrows,
'cautions':['No newly run simulations, production locks, held-out validation or aligned joint draws.',
'Native full-game summaries weight the separate residual bucket with the three primary scripts. Do not combine MC and GR or interpret the native numbers as explicitly injury-conditioned.',
'GR counts may be fractional on this engine family; use reported GR receptions as descriptive only, not integer settlement. A missing player or market is not zero.',
'The archived 2026 PBP source and game-board inputs are as-run, not necessarily current. No official Sunday inactives are being asserted.',
'The game-level experimental lesson adjustments, where recorded, are not a comparison against an unadjusted baseline or a promotion.',
'Line probabilities are archived input-line outputs, not fresh or verified book prices.']}
Path('week14_native_comparison.json').write_text(json.dumps(out,indent=2)+'\n')
lab={'rush_yds':'Rush yards','rec_yds':'Rec yards','rush_rec_yds':'Rush + rec yards','receptions':'Receptions'}
fmt=lambda obj: f"{obj['distribution']['mean']:.1f} ({obj['distribution']['p90']:.1f})" if obj else 'Unavailable'
lines=['# Week 14 player comparison: recovered from the completed replacement run','',
f'[Actions run {rid}](https://github.com/GhostPapii21/nfl-matchup-database/actions/runs/{rid}) · code `{commit}` · research only. No new simulations were run.','',
f"**{summary['BOTH_METHODS']} of {len(allrows)} player-market rows** have both native methods. All nine ZIP digests and archive contents verified. Per method: 2.7 million primary accepted trials across nine games, plus 900,000 separate residual trials. Hosted Bias refused all 27 primary cells.",
'','MC and GR columns give the **unconditional mean (P90)**. The intake column is the board’s original point estimate, not a price or an independently validated benchmark.','',
'| Game | Player | Market | Intake | MC | GR |','|---|---|---|---:|---:|---:|']
for r in allrows:
 lines.append(f"| {r['game_id'][8:].replace('_','–')} | {r['player']}{' ('+r['team']+')' if r['team'] else ''} | {lab.get(r['market'],r['market'])} | {r['projection']} | {fmt(r['native'].get('mc'))} | {fmt(r['native'].get('gr'))} |")
lines+=['','## Coverage and limitations','']+[f'- {x}' for x in out['cautions']]
for r in allrows:
 if r['status']!='BOTH_METHODS':lines.append(f"- {r['player']}, {lab.get(r['market'],r['market'])}: {r['status'].replace('_',' ').lower()}.")
for line in sorted(set(str(x['2026_pbp']['path']) for x in info.values())):lines.append(f'- 2026 native play-by-play input: `{line}`.')
Path('Week-14-native-player-comparison.md').write_text('\n'.join(lines)+'\n')
print(summary, collections.Counter(s for x in info.values() for s in x['bias_by_primary_script'].values()))
print([(r['player'],r['market'],r['status']) for r in allrows if r['status']!='BOTH_METHODS'])
print(collections.Counter(tuple(sorted((k,bool(v.get('production_weight_changed'))) for k,v in (x.get('lesson_draw') or {}).items())) for x in info.values()))
print('\n'.join(lines[8:19]))
