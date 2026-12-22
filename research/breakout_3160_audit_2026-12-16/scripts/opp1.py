# Phase 2: opportunity elasticity + FTN read-type shares. Oracle rows are diagnostic only.
import sys, glob, numpy as np, pandas as pd
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V, data
DIB=['dib_secondary','dib_front','dib_lb_checkdown']; CAND=F.BASE+V.VOL+V.EFF+DIB
D={2025:pd.read_parquet('d2025.parquet'),2026:pd.read_parquet('d2026_lines2.parquet')}; END={2025:18,2026:14}
def wf(d,f,W):
    h=[]
    for w in W:
        tr,te=d[d.week<w],d[d.week==w]; p=M.predict(M.fit(tr,f),te); h.append(int(te.assign(s=p.p_breakout.values).nlargest(10,'s').breakout.sum()))
    return sum(h)
print('== current opportunity error (wk9+)')
for s,d in D.items():
    x=d[d.week>=9]
    print(s,'targets MAE',round((x.exp_targets-x.targets_game.fillna(0)).abs().mean(),2),'carries MAE (RB)',round((x[x.pos=='RB'].exp_carries-x[x.pos=='RB'].carries_game.fillna(0)).abs().mean(),2))
print('== elasticity: shrink opportunity error by lambda (diagnostic, uses actuals)')
for s,d in D.items():
    W=range(9,END[s]+1); row=[]
    for lam in (0,.25,.5,.75,1):
        e=d.copy(); e['exp_targets']=e.exp_targets+lam*(e.targets_game.fillna(0)-e.exp_targets); e['exp_carries']=e.exp_carries+lam*(e.carries_game.fillna(0)-e.exp_carries)
        e['exp_opps']=e.exp_targets+e.exp_carries
        row.append((lam,wf(e,CAND,W)))
    print(s,row)
# FTN read-type shares, as-of (weeks < w), last 7 games
def ftn_shares(season):
    f=sorted(glob.glob('data/historical/nflverse/ftn_charting_2026_pulled*.parquet'))[-1] if season==2026 else f'data/historical/nflverse/charting/ftn_charting_{season}.parquet'
    c=pd.read_parquet(f)[['nflverse_game_id','nflverse_play_id','read_thrown','is_catchable_ball']]
    p=data.pbp(season); p=p[(p.pass_attempt==1)&(p.sack==0)&p.receiver_player_id.notna()][['game_id','play_id','week','posteam','receiver_player_id']]
    m=p.merge(c,left_on=['game_id','play_id'],right_on=['nflverse_game_id','nflverse_play_id'],how='inner')
    m['first']=(m.read_thrown=='1').astype(int); m['des']=(m.read_thrown=='DES').astype(int); m['chk']=(m.read_thrown=='CHK').astype(int); m['prog']=(m.read_thrown.isin(['2'])).astype(int)
    m['catchable']=m.is_catchable_ball.fillna(False).astype(int)
    pl=m.groupby(['week','posteam','receiver_player_id'])[['first','des','chk','prog','catchable']].sum().reset_index()
    tm=m.groupby(['week','posteam'])[['first','des','chk','prog']].sum().reset_index()
    out=[]
    for w in range(2,19):
        hw=sorted(tm.week[tm.week<w].unique())[-7:]
        if not hw: continue
        a=pl[pl.week.isin(hw)].groupby(['posteam','receiver_player_id']).sum(numeric_only=True).drop(columns='week')
        t=tm[tm.week.isin(hw)].groupby('posteam').sum(numeric_only=True).drop(columns='week')
        a=a.join(t,on='posteam',rsuffix='_t')
        for k in ('first','des','chk','prog'): a[f'sh_{k}']=(a[k]+0.0)/(a[k+'_t']+5)
        a['catchable_rate']=a.catchable/(a[['first','des','chk','prog']].sum(axis=1)+3)
        out.append(a[[c for c in a.columns if c.startswith('sh_')]+['catchable_rate']].reset_index().assign(week=w))
    return pd.concat(out).rename(columns={'posteam':'team','receiver_player_id':'player_id'})
READ=['sh_first','sh_des','sh_chk','sh_prog','catchable_rate']
print('== FTN read-type shares (designed / first read / checkdown / progression)')
for s,d in D.items():
    fs=ftn_shares(s); e=d.merge(fs,on=['team','player_id','week'],how='left')
    for c in READ: e[c]=e[c].fillna(0)
    W=range(9,END[s]+1)
    print(s,'cand',wf(e,CAND,W),'cand+read shares',wf(e,CAND+READ,W),'cand+first+des only',wf(e,CAND+['sh_first','sh_des'],W))
    e.to_parquet(f'd{s}_ftn.parquet')
