import sys, numpy as np, pandas as pd
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V
d25=pd.read_parquet('d2025.parquet').assign(season=2025); d26=pd.read_parquet('d2026_lines2.parquet').assign(season=2026)
for d in (d25,d26):
    for p in ('WR','TE','RB'): d['is_'+p]=(d.pos==p).astype(float)
    d['ln_rec']=np.log1p(d.rec_line.fillna(0)); d['ln_rush']=np.log1p(d.rush_line.fillna(0))
    d['rb_rush']=d.is_RB*d.ln_rush; d['rb_rec']=d.is_RB*d.ln_rec; d['wr_rec']=d.is_WR*d.ln_rec; d['te_rec']=d.is_TE*d.ln_rec
cols=sorted(set(d25.columns)&set(d26.columns))
DIB=['dib_secondary','dib_front','dib_lb_checkdown']; MK=['prop_yds_line','prop_vs_base','has_prop']; CH=F.BASE+V.VOL+V.EFF
PL=['rb_rush','rb_rec','wr_rec','te_rec','has_prop']
def run(f,pool,test,weeks):
    h=[]
    for wk in weeks:
        te=test[test.week==wk]; tr=test[test.week<wk]
        if pool is not None: tr=pd.concat([pool[cols],tr[cols]])
        p=M.predict(M.fit(tr,f),te); h.append(M.score_week(te,p,10)['hits'])
    return sum(h),h
for n,f in {'cand':CH+DIB,'cand+props':CH+DIB+MK,'cand+poslines':CH+DIB+PL,'champ+poslines':CH+PL,'usage+mkt+poslines':F.BASE+['implied_tt','wp_pre']+PL}.items():
    print(n,'| 2026 in-season',run(f,None,d26,range(9,15)),'| 2026 pooled w/ 2025',run(f,d25,d26,range(9,15)),'| 2025 in-season',run(f,None,d25,range(9,19)))
