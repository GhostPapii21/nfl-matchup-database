import sys, numpy as np, pandas as pd
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V, edge_layer as E
d=pd.read_parquet('d2026.parquet')
L=pd.read_csv('lines_2026_last_prekick.csv')
w=L.pivot_table(index=['game_id','player'],columns='market',values='line').reset_index(); w.columns.name=None
w['key']=w.game_id+'|'+w.player.map(E._norm); w=w.drop_duplicates('key')
d=d.drop(columns=['rec_line','rush_line']); d['key']=d.game_id+'|'+d['name'].map(E._norm)
d=d.merge(w[['key','rec_line','rush_line']],on='key',how='left').drop(columns='key')
line=d.rec_line.fillna(0)+d.rush_line.fillna(0)
d['has_prop']=(d.rec_line.notna()|d.rush_line.notna()).astype(int)
d['prop_yds_line']=np.where(d.has_prop==1,line,d.yds_l7.fillna(0))
d['prop_vs_base']=np.where(d.has_prop==1,line/d.yds_l7.clip(lower=5).fillna(5),1.0)
d.to_parquet('d2026_lines2.parquet')
print(d[d.week>=8].groupby('week').has_prop.mean().round(2).to_dict())
DIB=['dib_secondary','dib_front','dib_lb_checkdown']; MK=['prop_yds_line','prop_vs_base','has_prop']; CH=F.BASE+V.VOL+V.EFF
for n,f in {'cand':CH+DIB,'cand+props':CH+DIB+MK,'champ+props':CH+MK,'usage+market':F.BASE+['implied_tt','wp_pre']+MK}.items():
    h=[]
    for wk in range(9,15):
        tr,te=d[d.week<wk],d[d.week==wk]; p=M.predict(M.fit(tr,f),te); h.append(M.score_week(te,p,10)['hits'])
    print(n,sum(h),h)
