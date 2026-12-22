import sys, numpy as np, pandas as pd, json
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V
d25=pd.read_parquet('d2025.parquet'); d26=pd.read_parquet('d2026_lines2.parquet')
cols=sorted(set(d25.columns)&set(d26.columns)); d25=d25[cols]; d26=d26[cols]
DIB=['dib_secondary','dib_front','dib_lb_checkdown']; MK=['prop_yds_line','prop_vs_base','has_prop']; CH=F.BASE+V.VOL+V.EFF
CAND=CH+DIB; MKT=F.BASE+['implied_tt','wp_pre']+MK
lg=lambda p: np.log(np.clip(p,1e-6,1-1e-6)/(1-np.clip(p,1e-6,1-1e-6)))
def probs(f,tr,te): return M.predict(M.fit(tr,f),te).p_breakout
def season(test,prior,weeks):
    R={}
    for w in weeks:
        te=test[test.week==w]; tri=test[test.week<w]; trp=pd.concat([prior,tri]) if prior is not None else tri
        P={'A_cand':probs(CAND,tri,te),'B_cand+props':probs(CAND+MK,tri,te),'C_cand+props_pooled':probs(CAND+MK,trp,te),
           'C2_cand_pooled':probs(CAND,trp,te),'M_market':probs(MKT,tri,te),'M2_market_pooled':probs(MKT,trp,te)}
        P['D_avg(cand,market)']=(lg(P['A_cand'])+lg(P['M_market']))/2
        P['E_avg(cand,market_pooled)']=(lg(P['A_cand'])+lg(P['M2_market_pooled']))/2
        P['G_avg(cand,cand+props_pooled)']=(lg(P['A_cand'])+lg(P['C_cand+props_pooled']))/2
        for k,p in P.items():
            x=te.assign(s=p.values).sort_values('s',ascending=False).head(10)
            R.setdefault(k,[]).append(int(x.breakout.sum()))
    return {k:(sum(v),v) for k,v in R.items()}
# dev: 2025 (prior = none; 2024 features not built) ; test: 2026 with 2025 as prior
dev=season(d25,None,range(9,19)); tst=season(d26,d25,range(9,15))
for k in dev: print(f'{k:32s} 2025 dev {dev[k][0]:3d}/100   2026 {tst[k][0]:2d}/60 {tst[k][1]}')
json.dump({'dev_2025':dev,'test_2026':tst},open('challengers.json','w'))
