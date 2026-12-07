"""PR 211 rule check on three seasons: receiving-yards main-line overs vs defenses allowing 250+ pass yds/g (season to date,
3+ games). Run from the repo root: python research/player_type_splits_2026-12-07/pass_d_250_check.py"""
import sys; sys.path.insert(0,'research/player_type_splits_2026-12-07')
import pandas as pd, numpy as np
from features import load_pbp
p=load_pbp('/tmp/bt')
p['py']=np.where((p.pass_attempt==1)&(p.sack==0)&(p.complete_pass==1),p.yards_gained,0)
d=p.groupby(['game_id','season','week','defteam']).py.sum().reset_index().sort_values(['season','week'])
d['allow']=d.groupby(['season','defteam']).py.transform(lambda s:s.shift(1).expanding().mean())
d['ng']=d.groupby(['season','defteam']).cumcount()
R=pd.read_parquet('/tmp/bt/out/rows_splits.parquet')
R=R.merge(d[['game_id','defteam','allow','ng']].rename(columns={'defteam':'opp'}),on=['game_id','opp'],how='left')
g=R[(R.market=='player_receiving_yards')&(R.ng>=3)&R.actual.notna()]
g=g.copy(); g['over']=(g.actual>g.line).astype(int)
g['bad']=np.where(g.allow>=250,'250+ allowed','<250')
print(g.groupby(['season','bad']).over.agg(['size','mean']).round(3))
print(g[g.week.between(8,12)&(g.season==2026)].groupby('bad').over.agg(['size','mean']).round(3))
