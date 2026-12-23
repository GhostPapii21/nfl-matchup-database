import os,sys,json,glob,collections,re,gzip
import numpy as np, pandas as pd
os.chdir('/workspace/tmp/v732-cal-worktree')
pd.set_option('display.width',220,'display.max_columns',50,'display.max_rows',200)

from multiprocessing import Pool
S='/tmp/ghost6_audit_scripts/'; R='/tmp/ghost6_audit_replay/'; O='/tmp/v732/'; OUT='calibration/outputs/v732/inputs/'; os.makedirs(OUT,exist_ok=True)
inv={'rec_yds':'recyds','receptions':'rec','rush_yds':'rushyds'}
J=pd.read_parquet(O+'J.parquet'); A=pd.read_parquet(O+'A.parquet'); E=pd.read_parquet(O+'E.parquet')
# entry quote: earliest two-sided quote at the same book inside 72h of kickoff, at least 3h before the last one
W=pd.read_parquet(O+'oos_snaps.parquet'); W=W[(W.ko-W.pull)<=pd.Timedelta('72h')].sort_values('pull'); e=W.drop_duplicates(['gid','book','mk','nk']); l=W.drop_duplicates(['gid','book','mk','nk'],keep='last')
e=e.merge(l[['gid','book','mk','nk','pull']],on=['gid','book','mk','nk'],suffixes=('','_l')); e=e[(e.pull_l-e.pull)>=pd.Timedelta('3h')]
e=e[['gid','book','mk','nk','line','po','pu','pull']].rename(columns={'line':'e_line','po':'e_po','pu':'e_pu','pull':'e_pull'}); J=J.merge(e,on=['gid','book','mk','nk'],how='left'); print('entry coverage OOS',J[J.src=='oos'].e_line.notna().mean())
def pr(x,l):
    o,u=(x>l).mean(),(x<l).mean(); return o/(o+u) if o+u>0 else .5
def ent(g):
    X={m:np.load(f'{R}{g}.{m}.npz') for m in('mc','gr','bias')}; out=[]
    for i,r in J[(J.gid==g)&J.e_line.notna()].iterrows():
        k=f'{r.pid}|{inv[r.mk]}'; p=[pr(X[m][k] if k in X[m] else np.zeros(9),r.e_line) for m in X]; out.append((i,*p))
    return out
if __name__=='__main__':
    with Pool(4) as p: q=[y for x in p.map(ent,sorted(J[J.e_line.notna()].gid.unique())) for y in x]
    q=pd.DataFrame(q,columns=['i','e_mc','e_gr','e_bias']).set_index('i'); J=J.join(q)
    J['y']=np.where(J.actual>J.line,1.,np.where(J.actual<J.line,0.,np.nan)); A['y']=np.where(A.actual>A.line,1.,np.where(A.actual<A.line,0.,np.nan)); A['mk']='alt_rush_yds'; A['pu']=np.nan
    J['quote_utc']=J['pull'].astype(str) if 'pull' in J else ''
    C=['gid','season','week','src','book','mk','pid','name','role','line','po','pu','y','actual','mc','gr','bias','share_cv']
    J=J.sort_values(['gid','mk','pid','book']); J[C+['quote_utc','e_line','e_po','e_pu','e_pull','e_mc','e_gr','e_bias']].round(5).to_csv(OUT+'props.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    A['src']=A.src.where(A.src=='oos','dev26'); A.sort_values(['gid','pid','book','line'])[C].round(5).to_csv(OUT+'alt_rush.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    G=pd.read_parquet(O+'GT.parquet'); 
    for c in C:
        if c not in G: G[c]=np.nan
    G['pid']=G.pid.fillna(G.gid.str.split('_').str[3]); G[C].round(5).to_csv(OUT+'games.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    TH={'rec_yds':15,'receptions':1.5,'rush_yds':15,'pass_yds':0}
    keys=set(zip(J.gid,J.pid,J.mk))|{(a,b,'rush_yds') for a,b in zip(A.gid,A.pid)}; pri=np.array([(a,b,c) in keys for a,b,c in zip(E.game_id,E.pid,E.market)])
    rel=(np.maximum(E.mc_med,E.b_l10)>=E.market.map(TH))&~((E.role=='QB')&(E.market=='rush_yds')); E=E[rel|pri].copy(); E['relevant']=rel[rel|pri]
    lv=np.concatenate([[0.0005],np.linspace(.0025,.9975,200),[.9995]]); qs=E[[f'q{k}' for k in range(202)]].values; t=(np.arange(100)+.5)/100
    q=np.stack([np.interp(t,lv,r) for r in qs]); isr=(E.market=='receptions').values
    ix=np.searchsorted(lv,t); q[isr]=qs[isr][:,ix]     # integer stat: no interpolation between counts
    B=E[['game_id','season','week','market','pid','name','relevant','actual','med','b_l10med']].rename(columns={'game_id':'gid','market':'mk'}).reset_index(drop=True); B=pd.concat([B,pd.DataFrame(np.round(q,1),columns=[f'q{k:02d}' for k in range(100)])],axis=1).sort_values(['gid','mk','pid'])
    B.to_csv(OUT+'dist.csv.gz',index=False,compression={'method':'gzip','mtime':0}); print(B.groupby(['mk',(B.season==2026)&(B.week>=10)]).size()); print('priced missing dist',len(keys-set(zip(B.gid,B.pid,B.mk)))); print({f:os.path.getsize(OUT+f) for f in os.listdir(OUT)})
