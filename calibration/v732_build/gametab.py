import os,sys,json,glob,collections,re,gzip
import numpy as np, pandas as pd
os.chdir('/workspace/tmp/v732-cal-worktree')
pd.set_option('display.width',220,'display.max_columns',50,'display.max_rows',200)

O='/tmp/v732/'; S='/tmp/ghost6_audit_scripts/'
full=json.load(open(O+'teams.json')); full.update({v:v for v in full.values()}); full.update({'LAR':'LA','WSH':'WAS','JAC':'JAX'})
G=pd.read_pickle(O+'G.pkl'); G['season']=G.gid.str[:4].astype(int);G['week']=G.gid.str[5:7].astype(int)
from glob import glob as gl
pb={2025:'fixtures/week8/phase_walk/src/pbp25.parquet',2026:'data/historical/nflverse/pbp_2026_w1_15_pulled_20261222T1406ET.parquet'}
h1={}
for s,f in pb.items():
    p=pd.read_parquet(f,columns=['game_id','qtr','total_home_score','total_away_score','home_score','away_score','season_type']); x=p[p.qtr<=2].groupby('game_id')[['total_home_score','total_away_score']].max(); h1.update({k:a-b for k,a,b in zip(x.index,x.total_home_score,x.total_away_score)})
G['h1am']=G.gid.map(h1); print('h1 missing',G.h1am.isna().sum()); G['h1_ens']=G[['h1_mc','h1_gr','h1_bias']].mean(axis=1)
sc=pd.concat([pd.read_csv('data/historical/nflverse/games.csv',low_memory=False).query('season==2025'),pd.read_csv(sorted(gl('data/historical/nflverse/games_2026_pulled_*.csv'))[-1])]).drop_duplicates('game_id',keep='last').set_index('game_id')
G['hl']=-G.gid.map(sc.spread_line)
chk=G.merge(sc[['result']],left_on='gid',right_index=True); print('margin check',(chk.am!=chk.result).sum())
sp=pd.read_csv('analysis/x') if False else None
Q=pd.read_parquet(O+'oos_game.parquet'); D=pd.read_parquet(O+'direct_rows.parquet'); D['pull']=pd.to_datetime(D.pull,utc=True,format='ISO8601'); ko=Q.drop_duplicates('gid').set_index('gid').ko; D['ko']=D.gid.map(ko); D=D[(D.pull<D.ko)&D.market.isin(['spread','h1_moneyline'])&(D.px.abs()>=100)].copy(); D['tm']=D.side.map(full); print('unmapped',D.tm.isna().sum())
D['home']=D.gid.str.split('_').str[3]; D['away']=D.gid.str.split('_').str[2]; D=D[D.tm.notna()&((D.tm==D.home)|(D.tm==D.away))]
imp=lambda a: 100/(a+100) if a>0 else -a/(100-a)
D['po']=D.px.map(imp); D['hl']=np.where(D.tm==D.home,D.line,-D.line); D['ha']=np.where(D.tm==D.home,'H','A'); D.loc[D.market=='h1_moneyline','hl']=0.0
w=D.pivot_table(index=['gid','book','market','pull','hl'],columns='ha',values='po',aggfunc='last').dropna().reset_index(); w['hold']=w.H+w.A-1; print(w.groupby(['market','book']).hold.describe().round(3)); w=w[w.hold.between(-.005,.12)]; w['fair']=w.H/(w.H+w.A); w['d']=(w.fair-.5).abs()
sn=w.sort_values('d').drop_duplicates(['gid','book','market','pull']); last=sn.sort_values('pull').drop_duplicates(['gid','book','market'],keep='last')
sn.to_parquet(O+'game_snaps.parquet')
X=last.merge(G,on='gid',suffixes=('','_g')); rows=[]
for r in X.to_dict('records'):
    if r['market']=='spread':
        y=r['am']+r['hl']; ps=[r.get(f"c_{m}_{-r['hl']+0.0}",r.get(f"c_{m}_{float(-r['hl'])}")) for m in('mc','gr','bias')]; mk='spread'
        if r['hl']==0: ps=[r[f'c_{m}_0.0'] for m in('mc','gr','bias')]
    else: y=r['h1am']; ps=[r[f'h1_{m}'] for m in('mc','gr','bias')]; mk='h1_winner'
    rows.append(dict(gid=r['gid'],season=2026,week=r['week'],src='oos',book=r['book'],mk=mk,pid=r['home'],name=r['home'],role='TEAM',line=r['hl'],po=r['H'],pu=r['A'],fair=r['fair'],actual=y,y=1.0 if y>0 else (0.0 if y<0 else np.nan),mc=ps[0],gr=ps[1],bias=ps[2]))
T=pd.DataFrame(rows); T['ens']=T[['mc','gr','bias']].mean(axis=1); print(T.isna().sum().to_dict()); 
# dev rows (no price)
dv=[]
for r in G[(G.season==2025)|(G.week<=9)].to_dict('records'):
    if r['h1am']==r['h1am'] and r['h1am']!=0: dv.append(dict(gid=r['gid'],season=r['season'],week=r['week'],mk='h1_winner',y=float(r['h1am']>0),mc=r['h1_mc'],gr=r['h1_gr'],bias=r['h1_bias']))
    y=r['am']+r['hl']; k=0.0 if r['hl']==0 else -r['hl']
    if y==y and y!=0 and abs(k)<=24: dv.append(dict(gid=r['gid'],season=r['season'],week=r['week'],mk='spread',y=float(y>0),**{m:r[f'c_{m}_{k}'] for m in('mc','gr','bias')}))
V=pd.DataFrame(dv); V['ens']=V[['mc','gr','bias']].mean(axis=1); V['src']='dev'; print(V.groupby('mk').agg(n=('y','size'),y=('y','mean'),p=('ens','mean'))); print(T.groupby(['mk','book']).agg(n=('gid','size'),g=('gid','nunique'),w=('week','nunique')))
pd.concat([V,T]).to_parquet(O+'GT.parquet'); print(T.groupby('mk').agg(y=('y','mean'),p=('ens','mean'),f=('fair','mean')))
