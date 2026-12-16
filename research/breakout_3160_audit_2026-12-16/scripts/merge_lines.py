import sys,pandas as pd,numpy as np
import os; sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'../../..'))); os.chdir(os.path.join(os.path.dirname(__file__),'../out'))
from engines.matchup12 import edge_layer as E
ko=E.kickoffs(2026)
q=pd.read_csv('../../../data/odds_history/clean/quotes_props.csv.gz',usecols=['game_id','season','week','kickoff_utc','book','market','player','selection','line','alt','snapshot_utc'])
q=q[(q.season==2026)&(q.book=='fanduel')&(q.alt==False)&(q.selection=='over')&q.market.isin(['player_receiving_yards','player_rushing_yards'])]
a=pd.DataFrame({'game_id':q.game_id,'player':q.player,'market':np.where(q.market=='player_receiving_yards','rec_line','rush_line'),'line':q.line,'ts':pd.to_datetime(q.snapshot_utc,utc=True,format='mixed'),'src':'quotes_props'})
h=pd.read_csv('direct_lines_history_2026.csv.gz')
b=pd.DataFrame({'game_id':h.game_id,'player':h.player,'market':np.where(h.market=='receiving_yards','rec_line','rush_line'),'line':h.line,'ts':pd.to_datetime(h.retrieved_utc,utc=True,format='mixed'),'src':'direct_lines'})
x=pd.concat([a,b]); x['ko']=x.game_id.map(ko); x=x[x.ts<x.ko]
x['hrs']=(x.ko-x.ts).dt.total_seconds()/3600
last=x.sort_values('ts').groupby(['game_id','player','market']).tail(1)
last.to_csv('lines_2026_last_prekick.csv',index=False)
last['week']=last.game_id.str[5:7].astype(int)
print(last[last.week>=8].groupby('week').agg(games=('game_id','nunique'),rows=('line','size'),med_hrs=('hrs','median'),p90=('hrs',lambda s:s.quantile(.9)),dl=('src',lambda s:(s=='direct_lines').mean())))
