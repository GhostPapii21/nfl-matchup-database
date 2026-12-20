import pandas as pd, numpy as np, csv
B='data/gamebooks/2026/wk15/2026_15_{}/parsed/{}.csv'
act={}
for g in ['SEA_PHI','CHI_BUF']:
    for kind,stat in [('receiving','rec_yds'),('rushing','rush_yds')]:
        d=pd.read_csv(B.format(g,kind)); d=d[(d.scope=='final')&(d.is_total==False)]
        for r in d.itertuples(): act[(g,r.player,stat)]=r.yds
def key(name):
    p=name.replace(' III','').replace(' II','').split(); return (p[0][0]+'.'+p[-1]) if not name.startswith('D.J.') else 'D.Moore'
def actual(g,player,stat):
    k=key(player); return act.get((g,k,stat),0.0 if (g,k,'rec_yds' if stat=='rush_yds' else 'rush_yds') in act else np.nan)
rows=[]
for tag,path in [('morning','research/saturday_grading_2026-12-19/legs_morning.csv'),('post_SEA','research/saturday_grading_2026-12-19/legs_post_sea_phi.csv'),('post_CHI','research/saturday_grading_2026-12-19/legs_post_chi_buf.csv')]:
    L=pd.read_csv(path)
    for r in L.itertuples():
        a=actual(r.game,r.player,r.stat)
        if isinstance(r.leg,str):
            if r.leg.startswith('UNDER'): t=float(r.leg.split()[1]); hit=a<t
            else: t=float(r.leg.split('+')[0]); hit=a>=t
        else: hit=np.nan
        main_over = a>r.line if a==a else np.nan
        rows.append(dict(src=tag,game=r.game,player=r.player,stat=r.stat,action=r.action,line=r.line,eng=r.eng,actual=a,leg=r.leg,american=r.american,p=r.p,leg_hit=hit,over_main=main_over,flag=r.flag if isinstance(r.flag,str) else ''))
G=pd.DataFrame(rows); G.to_csv('research/saturday_grading_2026-12-19/graded_all.csv',index=False)
M=G[G.src=='morning']
print(M[['game','player','stat','action','line','eng','actual','leg','p','leg_hit','over_main','flag']].to_string())

def bucket(r):
    if r.action=='NO_ENGINE': return 'no_engine'
    if r.flag: return 'artifact_flag'
    if r.action=='FADE': return 'fade_under'
    if r.p>=0.65: return 'strong_alt_over'
    return 'stepup_flyer'
M=M.copy(); M['bucket']=M.apply(bucket,axis=1)
M.loc[M.player=='Tyrell Shavers','leg_hit']=np.nan  # no stat line: FanDuel voids
print(M.groupby('bucket').agg(n=('leg_hit','count'),hits=('leg_hit','sum'),avg_p=('p','mean')))
for b in ['fade_under']:
    x=M[M.bucket==b]; print(x.groupby('game').leg_hit.agg(['count','sum']))
# main-line direction for AGREE/STEP_UP vs FADE
print('over main by action', M.groupby('action').over_main.agg(['count','sum']))
M['resid']=M.actual-M.eng; print('engine median minus actual (non-artifact):', M[(M.bucket!='artifact_flag')&M.actual.notna()].resid.describe()[['count','mean','50%']])
M.to_csv('research/saturday_grading_2026-12-19/graded_reads.csv',index=False)
