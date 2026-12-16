"""Audit archived PBP/FTN availability; not a pregame feature or roster census."""
import hashlib
import json
import sys
from pathlib import Path
import pandas as pd

ROOT=Path(sys.argv[1])
files=['data/historical/nflverse/pbp_2026_w1_12_pulled_20261201T1507Z.parquet','data/historical/nflverse/charting/ftn_charting_2026.parquet','fixtures/players.parquet']
paths=[ROOT/x for x in files]
hashes={f:hashlib.sha256(p.read_bytes()).hexdigest() for f,p in zip(files,paths)}
p=pd.read_parquet(paths[0],columns=['game_id','play_id','season_type','week','posteam','receiver_player_id','pass_attempt','sack','two_point_attempt','play_type','complete_pass','yards_after_catch'])
f=pd.read_parquet(paths[1],columns=['nflverse_game_id','nflverse_play_id','read_thrown','is_contested_ball','is_catchable_ball']).rename(columns={'nflverse_game_id':'game_id','nflverse_play_id':'play_id'})
r=pd.read_parquet(paths[2],columns=['gsis_id','position_group']).dropna(subset=['gsis_id']).drop_duplicates()
r=r[~r.gsis_id.duplicated(keep=False)]
q=p[p.season_type.eq('REG') & p.pass_attempt.eq(1) & ~p.sack.eq(1) & ~p.two_point_attempt.eq(1) & ~p.play_type.eq('no_play') & p.receiver_player_id.notna()].merge(f,how='left',on=['game_id','play_id'],validate='one_to_one',indicator=True)
q=q.merge(r,how='left',left_on='receiver_player_id',right_on='gsis_id',validate='many_to_one')
q['position']=q.position_group.where(q.position_group.isin(['RB','TE','WR']),'OTHER_OR_UNKNOWN')
q['target']=True
q['chart']=q['_merge'].eq('both')
q['catch']=q.complete_pass.eq(1)
q['yac_eligible']=q['catch'] & q.yards_after_catch.notna()
q['yac_sum']=q.yards_after_catch.where(q.yac_eligible,0)
q['contest_known']=q.is_contested_ball.notna()
q['catchable_known']=q.is_catchable_ball.notna()
q['contest_opportunity']=q.is_contested_ball.eq(True) & q.is_catchable_ball.eq(True)
q['contest_reception']=q.contest_opportunity & q['catch']
read=q.read_thrown.astype('string').str.strip().str.upper()
q['recognized_nonzero_read_code']=read.isin(['1','2','SD','CHK','DES'])
q["raw_read_code_0"]=read.eq("0").fillna(False)
q['read_CHK']=read.eq('CHK').fillna(False)
q['read_DES']=read.eq('DES').fillna(False)
keys=['target','chart','catch','yac_eligible','yac_sum','contest_known','catchable_known','contest_opportunity','contest_reception','recognized_nonzero_read_code','raw_read_code_0','read_CHK','read_DES']
g=q.groupby(['posteam','position'],sort=True)[keys].sum()
assert q.posteam.nunique()==32 and q.posteam.notna().all()
assert (g.contest_reception<=g.contest_opportunity).all() and (g.yac_eligible<=g['catch']).all()
g.to_csv('week12-direct-opportunities.csv')
out={'inputs_sha256':hashes,'weeks':sorted(map(int,q.week.unique())),'teams':32,'totals':{k:int(v) for k,v in g.sum().items()},'read_counts':{str(k):int(v) for k,v in read.value_counts(dropna=False).items()},'projection_ready':False,'production_weight':0,'raw_rows_exported':0,'unknown':['slot_alignment','routes','separation','pass_pro','contact','post_week12_coverage']}
Path('week12-direct-opportunities-receipt.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out))
