"""How rain and wind change team passing and rushing (pbp 2018, 2020, 2022, 2026 wk1-12; game-time weather text).

  python -m combined_card.weather_check

Each team-game's passing/rushing is compared with the same team's average in its other games that season.
Note: this is actual game weather, not the forecast, and it does not test whether the betting line already moved
for the weather.
"""
import pandas as pd, numpy as np, glob
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
fs=[str(ROOT / f) for f in ['data/historical/nflverse/pbp_2018.parquet','data/historical/nflverse/pbp_2020.parquet','data/historical/nflverse/pbp_2022.parquet','data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet']]
cols=['game_id','season','week','posteam','roof','wind','temp','weather','pass_attempt','rush_attempt','qb_scramble','passing_yards','rushing_yards','rusher_player_id','season_type']
rows=[]
for f in fs:
    p=pd.read_parquet(f,columns=[c for c in cols if c!='season'])
    rows.append(p)
p=pd.concat(rows); p=p[p.season_type=='REG'] if 'season_type' in p else p
p['season']=p.game_id.str[:4].astype(int)
p['wx']=p.weather.fillna('').str.lower()
p['rain']=p.wx.str.contains('rain|snow|shower|drizzle')
r=p[(p.rush_attempt==1)&(p.qb_scramble!=1)]
g=p.groupby(['game_id','season','posteam']).agg(roof=('roof','first'),wind=('wind','first'),temp=('temp','first'),rain=('rain','max'),
   pass_att=('pass_attempt','sum'),pass_yds=('passing_yards','sum')).reset_index()
rr=r.groupby(['game_id','posteam']).agg(rush_att=('rush_attempt','sum'),rush_yds=('rushing_yards','sum')).reset_index()
g=g.merge(rr,on=['game_id','posteam'])
g=g[g.posteam.notna()]
for c in ['pass_att','pass_yds','rush_att','rush_yds']:
    s=g.groupby(['season','posteam'])[c].transform('sum'); n=g.groupby(['season','posteam'])[c].transform('count')
    g[c+'_rel']=g[c]/((s-g[c])/(n-1))-1
out=g.roof.isin(['outdoors','open'])
g['bucket']=np.select([~out, out&(g.wind>=15)&g.rain, out&(g.wind>=15), out&g.rain, out],['dome/closed','wind15+ & rain','wind15+ dry','rain, wind<15','outdoor calm'],'?')
res=g.groupby('bucket').agg(n=('game_id','count'),**{c:(c+'_rel','mean') for c in ['pass_att','pass_yds','rush_att','rush_yds']})
se=g.groupby('bucket')[['pass_yds_rel','rush_yds_rel']].sem()
print(res.round(3)); print((se*1.96).round(3))
print(g.season.value_counts().sort_index())
