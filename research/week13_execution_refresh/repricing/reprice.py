import collections as C,csv,datetime as dt,json,re,sys
from hashlib import sha256
from pathlib import Path

BOOKS={'fanduel','draftkings','betmgm','pinnacle'}
M={'rushing_yards':'rush_yds','receiving_yards':'rec_yds','receptions':'receptions'}
root=Path(sys.argv[1]); q=Path(sys.argv[2]); out=Path(sys.argv[3])
digest=lambda p:sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
manifest=read(root/'VERIFIED_CANONICAL_MANIFEST.json')
assert manifest['projection_ready'] is False and len(manifest['verified'])==6 and not manifest['not_verified']
quotes=read(q); stamp=dt.datetime.fromisoformat(quotes['retrieved_utc'])
assert quotes['game_id']=='2026_13_KC_LA' and dt.timedelta()<=dt.datetime.now(dt.timezone.utc)-stamp<dt.timedelta(minutes=20)
name=lambda s:re.sub('[^a-z0-9]','',re.sub(r'\s+(jr\.?|iii|ii|sr\.?)$','',s.lower().strip()))
def book_implied(a):return -a/(100-a) if a<0 else 100/(100+a)
pairs=C.defaultdict(lambda:C.defaultdict(set))
for r in quotes['rows']:
    b,p,m,s,l,a=[r[x] for x in ('book','player','market','side','line','american')]
    if b in BOOKS and p and m in M and s in ('Over','Under'):
        pairs[b,p,m,l][s].add(a)
matched=[(b,p,m,l,*[next(iter(v[s])) for s in ('Over','Under')]) for (b,p,m,l),v in sorted(pairs.items()) if set(v)=={'Over','Under'} and all(len(xs)==1 for xs in v.values())]
assert matched
def from_records(f,kind):
    d=read(f)
    if kind=='sim': rows=d['unconditional_records']
    else: rows=[r for r in d['records'] if r.get('scenario')=='unconditional' and (kind!='sp' or r.get('mode')=='matchup')]
    idx={}
    for r in rows:
        if not r.get('player_id') or not r.get('player_name') or r['market'] not in M.values():continue
        if kind=='sim' and r['method'] not in ('mc','gr'):continue
        k=name(r['player_name']),r['market'],r['method']
        assert k not in idx or idx[k]['player_id']==r['player_id'],k
        if k in idx: raise ValueError(f'duplicate model row {k}')
        idx[k]=r
    return idx
def pricing(r,line):
    if r is None:return 'NO_MODELED_PLAYER_MARKET',None,None,None
    levels=C.defaultdict(set)
    for p in r.get('line_probabilities',[]):
        if p.get('p_over') is not None:levels[float(p['line'])].add(float(p['p_over']))
    for l,p in (r.get('distribution') or {}).get('p_over',{}).items():
        if p is not None:levels[float(l)].add(float(p))
    if any(len(v)!=1 for v in levels.values()):return 'INCONSISTENT_RETAINED_THRESHOLD',None,None,None
    y={l:next(iter(v)) for l,v in levels.items()}
    if line in y:return 'EXACT_RETAINED_THRESHOLD',y[line],y[line],y[line]
    lo=[l for l in y if l<line];hi=[l for l in y if l>line]
    if not lo or not hi:return 'NO_EXACT_THRESHOLD_OR_TWO_SIDED_BOUND',None,None,None
    p0,p1=y[max(lo)],y[min(hi)]
    if not 0<=p1<=p0<=1:return 'INCONSISTENT_RETAINED_THRESHOLD',None,None,None
    return 'BOUNDED_NOT_POINT_PRICED',None,p1,p0
counts=C.Counter(); unique=C.defaultdict(set)
ledger=set()
with (out/'Chiefs-Rams_Research_Repricing.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['quote_observed_utc','scenario','method','book','player','market','line','over_odds','under_odds','book_no_vig_over','pricing_status','model_p_over_exact','model_p_over_low','model_p_over_high','projection_ready'])
    for case,v in sorted(manifest['verified'].items()):
        d=root/case/'n100000'
        paths={'sim':d/'sim_v7/2026_13_KC_LA.sim_v7.json','sp':d/'sp/2026_13_KC_LA.sp.json','dooe':d/'dooe/2026_13_KC_LA.dooe.json'}
        assert all(digest(p)==v['sha256'][k] for k,p in paths.items())
        ledger.add(v['personnel_receipt']['ledger_fingerprint'])
        idx={}
        for k,p in paths.items():idx.update(from_records(p,k))
        for b,p,m,l,o,u in matched:
            i,j=book_implied(o),book_implied(u)
            for method in ['mc','gr','sp','V3_dynamic','V4_full']:
                status,x,lo,hi=pricing(idx.get((name(p),M[m],method)),l)
                counts[status]+=1;unique[status].add((b,p,m,l))
                w.writerow([quotes['retrieved_utc'],case,method,b,p,m,l,o,u,round(i/(i+j),6),status,x,lo,hi,False])
assert len(ledger)==1
receipt={
 'status':'EXECUTED_RESEARCH_ONLY','projection_ready':False,'game_id':quotes['game_id'],'quoted_as_of_utc':quotes['retrieved_utc'],
 'quote_snapshot_sha256':digest(q),'frozen_execution_manifest_sha256':digest(root/'VERIFIED_CANONICAL_MANIFEST.json'),
 'ledger_fingerprint':next(iter(ledger)),'book_props_two_sided':len(matched),'scenarios':sorted(manifest['verified']),
 'checked_model_quote_scenario_combinations':sum(counts.values()),'status_counts':dict(counts),'unique_quote_pairs_by_status':{k:len(v) for k,v in unique.items()},
 'csv_sha256':digest(out/'Chiefs-Rams_Research_Repricing.csv'),
 'notes':['Quotes are publication-venue observations, not game-day inactives or near-kickoff lock.',
          'Pinnacle direct; U.S. book quotes mirrored from public feeds.',
          'Exact saved P(stat > line) only; unseen thresholds are bounded by retained neighbors or left blank. No simulated draw reruns or fitted distributions.',
          'Spatial matchup only; DOOE variants are two views of one engine; MC and GR separate. MC-derived Bias not counted.',
          'No W/X promotion, model blending, picks, frozen-input edit, or threshold override.',
          'Fresh passing and anytime-TD markets were not available in the matched pull. Do not reuse dated quotes as fresh.']}
(out/'REPRICING_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
