# Isolated diagnostic: future-known inputs. NEVER used in a pregame forecast.
import sys, numpy as np, pandas as pd
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V
DIB=['dib_secondary','dib_front','dib_lb_checkdown']; CAND=F.BASE+V.VOL+V.EFF+DIB
out={}
for s,end,fn in ((2026,14,'d2026_lines2.parquet'),(2025,18,'d2025.parquet')):
    d=pd.read_parquet(fn); W=range(9,end+1)
    d['o_tgt']=d.targets_game.fillna(0); d['o_car']=d.carries_game.fillna(0); d['o_opps']=d.o_tgt+d.o_car; d['o_snap']=d.snap_pct_game.fillna(0)
    d['o_expl']=d.expl_game.fillna(0)
    # team actual plays
    tp=d.groupby(['week','team']).o_opps.transform('sum'); d['o_team_opps']=tp
    def wf(f):
        h=[];picks=[]
        for w in W:
            tr,te=d[d.week<w],d[d.week==w]; p=M.predict(M.fit(tr,f),te); x=te.join(p).sort_values('p_breakout',ascending=False)
            h.append(int(x.head(10).breakout.sum())); picks.append(x.head(10))
        return sum(h),h,pd.concat(picks)
    base=wf(CAND); print(s,'candidate',base[:2])
    for n,extra in {'+actual targets':['o_tgt'],'+actual carries':['o_car'],'+actual targets+carries':['o_tgt','o_car'],
                    '+actual snap %':['o_snap'],'+team actual opps (script/pace)':['o_team_opps'],'+actual 20+ yd catches':['o_expl'],
                    '+actual tgt+car+20yd':['o_tgt','o_car','o_expl']}.items():
        r=wf(CAND+extra); print(s,n,r[:2])
    # perfect ranking ceiling = breakouts available per week (cap 10)
    bo=d[d.week.isin(W)].groupby('week').breakout.sum(); print(s,'breakouts per week',bo.to_dict(),'perfect',int(np.minimum(bo,10).sum()))
    if s==2026: base[2].to_csv('cand_picks_2026.csv',index=False)
