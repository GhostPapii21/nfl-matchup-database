import sys, numpy as np, pandas as pd
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V
D={s:pd.read_parquet(f'd{s}.parquet') for s in (2025,2026)}
END={2025:18,2026:14}
DIB=['dib_secondary','dib_front','dib_lb_checkdown']; MK=['prop_yds_line','prop_vs_base','has_prop']
CH=F.BASE+V.VOL+V.EFF
def wf(s,feats,k=10):
    d=D[s]; h=[]
    for w in range(9,END[s]+1):
        tr,te=d[d.week<w],d[d.week==w]; p=M.predict(M.fit(tr,feats),te); h.append(M.score_week(te,p,k)['hits'])
    return sum(h),h
for s in D: print(s,'has_prop',D[s].has_prop.mean().round(3), D[s][D[s].week>=9].groupby('pos').has_prop.mean().round(2).to_dict())
for n,f in {'cand':CH+DIB,'cand+props':CH+DIB+MK,'champ+props':CH+MK,'usage+props':F.BASE+MK,'usage+market':F.BASE+['implied_tt','wp_pre']+MK}.items():
    print(n, wf(2025,f), wf(2026,f))
