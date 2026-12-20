import pandas as pd,numpy as np
R='data/historical/nflverse/'
files={2018:'pbp_2018',2019:'pbp_2019',2020:'pbp_2020',2021:'pbp_2021',2022:'pbp_2022',2023:'pbp_2023',2024:'play_by_play_2024',2025:'pbp_2025',2026:'pbp_2026_w1_14_pulled_20261216T0051ET'}
fr=[];hs=[]
for s,f in files.items():
    d=pd.read_parquet(R+f+'.parquet',columns=['game_id','season','week','season_type','qtr','posteam','receiver_player_id','receiving_yards','two_point_attempt','total_home_score','total_away_score'])
    d=d[d.season_type=='REG']
    h=d[d.qtr<=2].groupby('game_id').agg(h=('total_home_score','max'),a=('total_away_score','max')).reset_index(); hs.append(h)
    r=d[d.receiver_player_id.notna()&(d.two_point_attempt!=1)].copy(); r['h2']=np.where(r.qtr>=3,r.receiving_yards.fillna(0),0); r['h1']=np.where(r.qtr<=2,r.receiving_yards.fillna(0),0)
    fr.append(r.groupby(['season','week','game_id','receiver_player_id'],as_index=False).agg(h1=('h1','sum'),h2=('h2','sum'),yds=('receiving_yards',lambda x:x.fillna(0).sum())))
P=pd.concat(fr).sort_values(['receiver_player_id','season','week']); H=pd.concat(hs)
g=P.groupby(['receiver_player_id','season'])
P['n_prior']=g.cumcount(); P['base']=g.yds.transform(lambda x:x.shift().expanding().mean()); P['b2']=g.h2.transform(lambda x:x.shift().expanding().mean())
P=P[P.n_prior>=4].merge(H,on='game_id'); P['hm']=(P.h-P.a).abs(); P['hp']=P.h+P.a
P['r2']=P.h2-P.b2
def ci(x):
    x=np.asarray(x); m=x.mean(); se=x.std(ddof=1)/np.sqrt(len(x)); return f"{m:+.1f} (CI {m-1.96*se:+.1f}..{m+1.96*se:+.1f}, n={len(x)})"
for lo,hi in [(35,55),(55,200)]:
  mid=P[(P.base>=lo)&(P.base<hi)]
  for name,sub in [('dev 2018-23',mid[mid.season<=2023]),('held-out 2024-26',mid[mid.season>=2024])]:
    live=(sub.hm<=7)&(sub.hp>=24)
    print(f'base {lo}-{hi}',name,'HALFTIME close (<=7) + 24+ pts: 2nd-half yds vs own 2nd-half avg',ci(sub[live].r2),'| other',ci(sub[~live].r2))
