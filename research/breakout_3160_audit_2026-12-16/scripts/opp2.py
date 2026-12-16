import sys, numpy as np, pandas as pd
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V
DIB=['dib_secondary','dib_front','dib_lb_checkdown']; CAND=F.BASE+V.VOL+V.EFF+DIB
END={2025:18,2026:14}
def wf(d,f,W):
    h=[]
    for w in W:
        tr,te=d[d.week<w],d[d.week==w]; p=M.predict(M.fit(tr,f),te); h.append(int(te.assign(s=p.p_breakout.values).nlargest(10,'s').breakout.sum()))
    return sum(h),h
for s in (2025,2026):
    d=pd.read_parquet(f'd{s}_ftn.parquet')
    # team conservation: player expected targets rescaled so the team's listed players sum to the team's predicted targets
    # (team predicted targets = team_plays_pred * L7 team pass share proxy: sum of players' tgt_pg_l7 vs plays)
    g=d.groupby(['week','team'])
    tsum=g.exp_targets.transform('sum'); l7sum=g.tgt_pg_l7.transform('sum')
    d['cons_tgt']=d.exp_targets*(l7sum/tsum.clip(lower=1))
    d['cons_car']=d.exp_carries*(g.car_pg_l7.transform('sum')/g.exp_carries.transform('sum').clip(lower=1))
    d['cons_share_tgt']=d.exp_targets/tsum.clip(lower=1); d['cons_share_car']=d.exp_carries/g.exp_carries.transform('sum').clip(lower=1)
    # rank within team (alpha receiver / bell cow)
    d['tgt_rank_team']=g.exp_targets.rank(ascending=False); d['car_rank_team']=g.exp_carries.rank(ascending=False)
    d['is_alpha']=((d.tgt_rank_team==1)&(d.pos!='RB')|(d.car_rank_team==1)&(d.pos=='RB')).astype(float)
    W=range(9,END[s]+1)
    print(s,'cand',wf(d,CAND,W)[0],'| +conservation',wf(d,CAND+['cons_tgt','cons_car'],W)[0],'| +team shares',wf(d,CAND+['cons_share_tgt','cons_share_car'],W)[0],'| +alpha flag',wf(d,CAND+['is_alpha'],W)[0])
