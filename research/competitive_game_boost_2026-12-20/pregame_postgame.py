import pandas as pd, numpy as np, glob
R='data/historical/nflverse/'
files={2018:'pbp_2018',2019:'pbp_2019',2020:'pbp_2020',2021:'pbp_2021',2022:'pbp_2022',2023:'pbp_2023',2024:'play_by_play_2024',2025:'pbp_2025',2026:'pbp_2026_w1_14_pulled_20261216T0051ET'}
cols=['game_id','season','week','season_type','posteam','receiver_player_id','receiver_player_name','receiving_yards','complete_pass','pass_attempt','two_point_attempt']
fr=[]
for s,f in files.items():
    d=pd.read_parquet(R+f+'.parquet',columns=[c for c in cols if c!='pass_attempt']+['pass_attempt'])
    d=d[(d.season_type=='REG')&(d.receiver_player_id.notna())&(d.two_point_attempt!=1)]
    g=d.groupby(['season','week','game_id','posteam','receiver_player_id','receiver_player_name'],as_index=False).agg(yds=('receiving_yards',lambda x: x.fillna(0).sum()),tgt=('pass_attempt','sum'))
    fr.append(g)
P=pd.concat(fr).sort_values(['receiver_player_id','season','week'])
# season-to-date baseline strictly before this game (min 4 prior games)
P['n_prior']=P.groupby(['receiver_player_id','season']).cumcount()
P['base']=P.groupby(['receiver_player_id','season']).yds.transform(lambda x: x.shift().expanding().mean())
P['tbase']=P.groupby(['receiver_player_id','season']).tgt.transform(lambda x: x.shift().expanding().mean())
G=pd.read_csv(R+'games.csv'); G=G[G.game_type=='REG'][['game_id','home_team','away_team','spread_line','total_line','result','total']]
P=P.merge(G,on='game_id')
P['abs_spread']=P.spread_line.abs(); P['abs_margin']=P.result.abs()
# implied team total for the receiver's team (spread_line = home minus away expected)
home=P.posteam==P.home_team
P['team_imp']=np.where(home,(P.total_line+P.spread_line)/2,(P.total_line-P.spread_line)/2)
P=P[(P.n_prior>=4)]
P['resid']=P.yds-P.base
P.to_parquet('/tmp/competitive_panel.parquet')
def ci(x):
    x=np.asarray(x); m=x.mean(); se=x.std(ddof=1)/np.sqrt(len(x)); return f"{m:+.1f} (CI {m-1.96*se:+.1f}..{m+1.96*se:+.1f}, n={len(x)})"
mid=P[(P.base>=35)&(P.base<=55)]
for name,sub in [('dev 2018-23',mid[mid.season<=2023]),('held-out 2024-26',mid[mid.season>=2024])]:
    print('==',name)
    pre=(sub.abs_spread<=3.5)&(sub.total_line>=47)
    post=(sub.abs_margin<=8)&(sub.total>=50)
    print(' PREGAME close+high (|spread|<=3.5, total>=47):',ci(sub[pre].resid),' other:',ci(sub[~pre].resid))
    print('   P(beat base by 20+):', f"{(sub[pre].resid>=20).mean():.1%} vs {(sub[~pre].resid>=20).mean():.1%}")
    print(' POSTGAME close+high (|margin|<=8, total>=50):',ci(sub[post].resid),' other:',ci(sub[~post].resid))
    print('   P(beat base by 20+):', f"{(sub[post].resid>=20).mean():.1%} vs {(sub[~post].resid>=20).mean():.1%}")
    # does pregame flag add anything beyond the team implied total?
    X=np.column_stack([np.ones(len(sub)),sub.team_imp-sub.team_imp.mean(),pre.astype(float)])
    b,res,_,_=np.linalg.lstsq(X,sub.resid.values,rcond=None)
    e=sub.resid.values-X@b; s2=e@e/(len(e)-3); se=np.sqrt(np.diag(s2*np.linalg.inv(X.T@X)))
    print(f'   regression resid ~ team implied total + flag: per implied pt {b[1]:+.2f} (se {se[1]:.2f}); close+high flag {b[2]:+.1f} (se {se[2]:.1f})')
# tiers check, held-out pregame
print('== tiers, all seasons, pregame close+high minus other')
for lo,hi in [(15,35),(35,55),(55,75),(75,200)]:
    t=P[(P.base>=lo)&(P.base<hi)]; pre=(t.abs_spread<=3.5)&(t.total_line>=47)
    print(f' base {lo}-{hi}: close+high {t[pre].resid.mean():+.1f} (n={pre.sum()}) vs other {t[~pre].resid.mean():+.1f}')
