import os,sys,json,glob,collections,re,gzip
import numpy as np, pandas as pd
os.chdir('/workspace/tmp/v732-cal-worktree')
pd.set_option('display.width',220,'display.max_columns',50,'display.max_rows',200)

from multiprocessing import Pool
S='/tmp/ghost6_audit_scripts/'; R='/tmp/ghost6_audit_replay/'; O='/tmp/v732/'
inv={'rec_yds':'recyds','receptions':'rec','rush_yds':'rushyds'}
def nk(n):
    n=re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?','',str(n).lower().replace('.',' ').replace("'",'').replace('-',' ')); t=n.split(); return (t[0][0]+'|'+''.join(t[1:])) if len(t)>1 else n
P=pd.read_parquet(S+'P2.parquet'); P=P[P.market.isin(['rec_yds','receptions','rush_yds','pass_yds'])]; P['nk']=P.name.map(nk)
c=P.drop_duplicates(['game_id','pid']).groupby(['game_id','nk']).pid.nunique(); amb=set(c[c>1].index)
Z=pd.read_parquet(O+'quotes.parquet'); Z['amb']=[(a,b) in amb for a,b in zip(Z.gid,Z.nk)]
K=['game_id','week','season','team','opp','pid','name','role','market','actual','played','nk','b_l10','b_l10med','b_sea','mc_med','f_share5']
J=Z.merge(P[K].rename(columns={'game_id':'gid','market':'mk'}).drop(columns=['week','season']),on=['gid','nk','mk'],how='left')
J['season']=J.gid.str[:4].astype(int); print('match by src/week'); print(J.assign(m=J.pid.notna(),p=J.played.fillna(False).astype(bool)).groupby('src').agg(n=('gid','size'),matched=('m','mean'),played=('p','mean'),amb=('amb','sum')))
print(J[(J.src=='oos')].assign(m=J.pid.notna()).groupby('week').m.agg(['size','mean']))
J=J[J.pid.notna()&J.played.fillna(False).astype(bool)&~J.amb]
A=pd.concat([pd.read_parquet(O+'oos_alt.parquet')[['gid','book','nk','line','px','po']].assign(src='oos'),pd.read_parquet(O+'dev_alt.parquet')[['gid','book','nk','line','px','po']].assign(src='dev26')]); A['mk']='rush_yds'; A=A.merge(P[K].rename(columns={'game_id':'gid','market':'mk'}).drop(columns=['week','season']),on=['gid','nk','mk'],how='inner'); A=A[A.played.fillna(False).astype(bool)&~pd.Series([(a,b) in amb for a,b in zip(A.gid,A.nk)],index=A.index)]
QG=np.concatenate([[0.0005],np.linspace(.0025,.9975,200),[.9995]])
E=P[P.played.fillna(False).astype(bool)]
def pr(x,l):
    o,u=(x>l).mean(),(x<l).mean(); return o/(o+u) if o+u>0 else .5
def one(g):
    if not os.path.exists(f'{R}{g}.mc.npz'): return None
    X={m:np.load(f'{R}{g}.{m}.npz') for m in('mc','gr','bias')}; meta=json.load(open(f'{R}{g}.json')); X={m:dict(X[m]) for m in X}
    def smp(pid,mk):
        k=f"{pid}|{dict(inv,pass_yds='passyds')[mk]}"; return {m:X[m].get(k,np.zeros(4000,np.float32)) for m in X}
    a=[];b=[];q=[]
    for i,r in J[J.gid==g][['pid','mk','line']].iterrows(): s=smp(r.pid,r.mk); a.append((i,*[pr(s[m],r.line) for m in('mc','gr','bias')]))
    for i,r in A[A.gid==g][['pid','mk','line']].iterrows(): s=smp(r.pid,r.mk); b.append((i,*[pr(s[m],r.line) for m in('mc','gr','bias')]))
    for i,r in E[E.game_id==g][['pid','market']].iterrows(): s=smp(r.pid,r.market); mix=np.concatenate([s[m] for m in s]); q.append((i,np.median(mix),*np.quantile(mix,QG).astype(np.float32)))
    h,v=meta['home'],meta['away']; gm=dict(gid=g)
    for m in X:
        x=X[m]; H=x[f'{h}|q1']+x[f'{h}|q2']-x[f'{v}|q1']-x[f'{v}|q2']; M=x[f'{h}|pts']-x[f'{v}|pts']; T=x[f'{h}|pts']+x[f'{v}|pts']; o,u=(H>0).mean(),(H<0).mean(); gm[f'h1_{m}']=o/(o+u); gm[f'M_{m}']=np.quantile(M,np.linspace(.0025,.9975,200)); gm[f'T_{m}']=np.quantile(T,np.linspace(.0025,.9975,200))
        for l in np.arange(-24,24.5,.5): gm[f'c_{m}_{l}']=pr(M,l)
    gm['home'],gm['away'],gm['am'],gm['at']=h,v,meta['pts'][h]-meta['pts'][v],meta['pts'][h]+meta['pts'][v]; gm['imp']=(meta['implied'] or {}).get(h,np.nan)-(meta['implied'] or {}).get(v,np.nan)
    return a,b,q,gm
if __name__=='__main__':
    gs=sorted(set(P.game_id)); 
    with Pool(5) as p: res=[x for x in p.map(one,gs,chunksize=4) if x]
    a=pd.DataFrame([y for x in res for y in x[0]],columns=['i','mc','gr','bias']).set_index('i'); b=pd.DataFrame([y for x in res for y in x[1]],columns=['i','mc','gr','bias']).set_index('i')
    J=J.join(a,how='inner'); A=A.join(b,how='inner'); J['ens']=J[['mc','gr','bias']].mean(axis=1); A['ens']=A[['mc','gr','bias']].mean(axis=1)
    # usage share stability, prior 5 games only
    L=pd.read_parquet(S+'log.parquet'); L=L[L.offense_pct>0] if 'offense_pct' in L else L; L=L.sort_values('ord'); by={k:v for k,v in L.groupby('gsis')}
    def cv(pid,gid,mk):
        h=by.get(pid); o=int(gid[:4])*100+int(gid[5:7])
        if h is None: return np.nan
        h=h[h.ord<o].tail(5); 
        if len(h)<4: return np.nan
        s=(h.car/h.t_car if mk=='rush_yds' else h.tgt/h.t_att).values; return s.std()/s.mean() if s.mean()>0 else np.nan
    for X in (J,A): X['share_cv']=[cv(p,g,m) for p,g,m in zip(X.pid,X.gid,X.mk)]; X['week']=X.gid.str[5:7].astype(int); X['season']=X.gid.str[:4].astype(int)
    J.to_parquet(O+'J.parquet'); A.to_parquet(O+'A.parquet')
    q=pd.DataFrame([y for x in res for y in x[2]]).set_index(0); q.columns=['med']+[f'q{k}' for k in range(202)]; E.join(q,how='inner').drop(columns=['b_l5']).to_parquet(O+'E.parquet')
    pd.DataFrame([x[3] for x in res]).to_pickle(O+'G.pkl'); print(len(J),len(A),len(q),len(res)); print(J.groupby(['src','mk']).agg(n=('gid','size'),g=('gid','nunique'),pm=('pid','nunique'))); print(A.groupby('src').gid.agg(['size','nunique']))
