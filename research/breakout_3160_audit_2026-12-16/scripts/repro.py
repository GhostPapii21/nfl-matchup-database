import sys, time, json, numpy as np, pandas as pd
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import features as F, model as M, volume_efficiency as V, edge_layer as E
PROPC=['rec_line','rush_line','prop_yds_line','prop_vs_base']
def dedup(d):
    d=d.copy(); g=d.groupby(['week','player_id'])
    for c in PROPC: d[c]=g[c].transform('mean')
    return d.drop_duplicates(['week','player_id']).reset_index(drop=True)
t=time.time()
for season,end in ((2026,14),(2025,18)):
    raw=E.add_components(E._features(season,end),season)
    print(season,'rows',len(raw),'dups',raw.duplicated(['week','player_id']).sum(), round(time.time()-t))
    d=dedup(raw); d.to_parquet(f'd{season}.parquet')
    for name,feats in {'usage':F.BASE,'champ':F.BASE+V.VOL+V.EFF,'cand':F.BASE+V.VOL+V.EFF+['dib_secondary','dib_front','dib_lb_checkdown'],
                       'cand_nodedup':None}.items():
        dd=raw if feats is None else d; feats=feats or F.BASE+V.VOL+V.EFF+['dib_secondary','dib_front','dib_lb_checkdown']
        hits=[]
        for w in range(9,end+1):
            tr,te=dd[dd.week<w],dd[dd.week==w]
            p=M.predict(M.fit(tr,feats),te); hits.append(M.score_week(te,p,10)['hits'] if 'hits' in M.score_week(te,p,10) else M.score_week(te,p,10))
        print(season,name,hits if not isinstance(hits[0],(int,np.integer)) else (sum(hits),hits))
