import concurrent.futures as cf, csv, json, hashlib, re, subprocess, sys, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from evaluation.protocol import evaluate

repo=Path.cwd()
ARCHIVE='bddb124fdc6528857926a689e1d40daf977b2d27'
CANDIDATE='41e8387c74d1c11d134adb3ef9e3be572a7cc426'
def git(*a):
    return subprocess.check_output(['git',*a],cwd=repo,text=True).strip()
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(f'blob {len(b)}\x00'.encode()+b).hexdigest()
def time(s):return datetime.fromisoformat(s)
def js(p):return json.loads(p.read_bytes())
def fetch(url,timeout=20):
    req=urllib.request.Request(url,headers={'User-Agent':'NFL-research-archive-audit/1'})
    with urllib.request.urlopen(req,timeout=timeout) as f:return f.read()
def actual_book(r):
    b=fetch(r['official_gamebook_url'])
    assert len(b)==int(r['bytes']) and b.startswith(b'%PDF-') and sha(b)==r['sha256'],r['game_id']
    p=subprocess.check_output(['pdftotext','-f','1','-l','1','-layout','-','-'],input=b).decode()
    m=re.search(r'Date: [A-Za-z]+,\s*(\d\d/\d\d/\d{4}).*?Start Time: (\d{1,2}:\d\d [AP]M) ([ECMP]ST)',p)
    assert m,r['game_id']
    date,h,mz=m.groups();local=datetime.strptime(f'{date} {h}','%m/%d/%Y %I:%M %p')
    observed=local.replace(tzinfo=timezone(timedelta(hours={'EST':-5,'CST':-6,'MST':-7,'PST':-8}[mz])))
    assert observed==time(r['actual_kickoff_utc']),r['game_id']
    q={m.group(1):list(map(int,m.group(2).split())) for m in re.finditer(r'^\s*(VISITOR|HOME):\s+.*?\s{2,}((?:\d+\s+){4,5}\d+)\s*$',p,re.M)}
    h,a=q['HOME'],q['VISITOR'];assert len(h)==len(a) in (5,6) and sum(h[:-1])==h[-1] and sum(a[:-1])==a[-1]
    return {**r,'home_score':h[-1],'away_score':a[-1],'quarters':[[hi,ai] for hi,ai in zip(h[:4],a[:4])]}
def policy_lock_dates(paths):
    from urllib.parse import urlencode
    def lookup(p):
        url='https://api.github.com/repos/GhostPapii21/nfl-matchup-database/commits?'+urlencode({'sha':ARCHIVE,'path':p,'per_page':50})
        try:
            a=json.loads(fetch(url));assert isinstance(a,list) and len(a)==1
            x,=a
            v=x['commit'].get('verification') or {}
            return p,{'sha':x['sha'],'committed_utc':x['commit']['committer']['date'],'github_signature_verified_utc':v.get('verified_at'),'source':url}
        except Exception as e:return p,{'error':type(e).__name__,'source':url}
    with cf.ThreadPoolExecutor(max_workers=4) as x:return dict(x.map(lookup,paths))
def main(out):
    assert git('rev-parse','HEAD')==CANDIDATE
    fs=['evaluation/PROTOCOL_FREEZE.json','evaluation/PRISTINE_EVALUATION_PROTOCOL.json']
    official=list(csv.DictReader((out/'official_gamebooks.tsv').open(),delimiter='\t'))
    assert len(official)==len({r['game_id'] for r in official})==19
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        books={r['game_id']:r for r in ex.map(actual_book,official)}
    ev=evaluate(repo)
    primal=[r for r in ev['games'] if r['status']=='SCORED']
    assert len(primal)==len({r['game_id'] for r in primal})==len(books)
    tree={}
    for l in git('ls-tree','-r',ARCHIVE,'--','snapshots',*fs).splitlines():
        meta,p=l.split('\t',1);tree[p]=meta.split()[2]
    archived=[p for p in tree if p.endswith('/LOCK.json') or p.endswith('/SCORE.json')]
    assert len(archived)==62
    for p in archived+fs:assert blob((repo/p).read_bytes())==tree[p],p
    proven=policy_lock_dates([f"{r['lock']}/LOCK.json" for r in primal])
    rows=[]
    for r in primal:
        game,folder=r['game_id'],r['lock']; p=folder+'/LOCK.json'
        l=js(repo/p); sc=js(repo/folder/'SCORE.json'); f=sc['final']; bk=books[game]
        match=(f['home_score'],f['away_score'])==(bk['home_score'],bk['away_score']) and [f['quarters'][f'q{i}'] for i in range(1,5)]==bk['quarters']
        assert match and time(l['locked_utc'])<time(bk['actual_kickoff_utc'])
        prior=proven[p]; actual=time(bk['actual_kickoff_utc'])
        late='committed_utc' in prior and time(prior['committed_utc'])>=actual
        has_official_score_evidence=(f.get('source')==bk['official_gamebook_url'] and
                                     f.get('source_sha256')==bk['sha256'] and f.get('kickoff_actual_utc')==bk['actual_kickoff_utc'])
        status='REJECTED_POST_KICKOFF_COMMIT' if late else 'NOT_CERTIFIED_STRICT_VALIDATOR_UNAVAILABLE'
        rows.append({'game_id':game,'original_selected_lock':folder,'lock_sha256':sha((repo/p).read_bytes()),
                     'official_source':bk,'score_matches_official_final_and_regulation':match,
                     'score_persisted_official_provenance':has_official_score_evidence,
                     'commit_history':prior,'independent_status':status})
    late=[r['game_id'] for r in rows if r['independent_status']=='REJECTED_POST_KICKOFF_COMMIT']
    assert late==['2026_11_NYJ_LAC'],(late,proven)
    need=ev['min_coverage']['games_scored']; maximum=len(rows)-len(late)
    assert maximum<need and all(blob((repo/p).read_bytes())==tree[p] for p in archived+fs)
    result={'schema':'independent-historical-acceptance-audit/1','result':'FAIL_INSUFFICIENT_PROSPECTIVE_COVERAGE',
            'audit_is_not_unpublished_codex_validator':True,'source_archive':ARCHIVE,'executable_revision':CANDIDATE,
            'projection_ready':False,'protocol_bytes_unchanged':True,'archive_bytes_unchanged':True,
            'legacy_evaluation_status':ev['status'],'legacy_distinct_scored_games':len(rows),'required_games':need,'required_weeks':ev['min_coverage']['weeks'],
            'official_gamebook_bytes_and_result_checked':len(rows),'new_games_certified_strict':0,'strict_count':'NOT_CERTIFIED',
            'upper_bound_fixed_selection_after_confirmed_late_lock':maximum,'minimum_shortfall_at_upper_bound':need-maximum,
            'late_original_selection':late,'alternate_selected':False,'strict_gamebook_provenance_in_original_score_count':sum(r['score_persisted_official_provenance'] for r in rows),
            'separate_PR134_research_scores_included':False,'per_game':rows}
    (out/'STRICT_HISTORICAL_ACCEPTANCE.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='per_game'},indent=2))
if __name__=='__main__':main(Path(sys.argv[1]))
