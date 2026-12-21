import hashlib,json,sys
from pathlib import Path
import pandas as pd
path=Path(sys.argv[1]); board=Path(sys.argv[2]); out=Path(sys.argv[3])
b=json.loads(board.read_text()); source=b['sources']['ngs_rushing']
sha=hashlib.sha256(path.read_bytes()).hexdigest()
assert sha==source['sha256'] and path.stat().st_size==source['bytes']
d=pd.read_parquet(path)
keys=['week','rush_attempts','rush_yards','expected_rush_yards','rush_yards_over_expected','avg_time_to_los','percent_attempts_gte_eight_defenders']
doc={'code':'stat_inventory_only','game_id':'2026_15_NE_KC','source_manifest':source,'independent_readback_sha256':sha,'reobserved_utc':(path.parent/'observed.txt').read_text().strip(),'spatial_assignment_level':'weekly_player_aggregate_only','tracking_trajectories_obtained':0,'season_rollup_not_used_in_splits':True,'projection_ready':False,'production_weight':0.0,'players':{}}
for ident,name,cohorts in [
 ('00-0038134','Kenneth Walker III',{'pre_injury':[1,2,3,4,6,7,8,9],'post_return':[13,14]}),
 ('00-0041013','Emmett Johnson',{'starter':[10,11,12],'backup':[1,2,3,4,6,7,8,9,13,14]})]:
 s=d[(d.season==2026)&(d.season_type=='REG')&(d.team_abbr=='KC')&d.player_gsis_id.eq(ident)&d.week.between(1,14)]
 rows=s[keys].sort_values('week').round(5).to_dict('records')
 splits={}
 for lab,wks in cohorts.items():
  sub=s[s.week.isin(wks)]
  a=int(sub.rush_attempts.sum())
  splits[lab]={'rows':len(sub),'weeks':sorted(int(w) for w in sub.week),'candidate_weeks_without_ngs_row':sorted(set(wks)-set(int(w) for w in sub.week)),
               'rush_attempts':a if a else None,'rush_yards':int(sub.rush_yards.sum()) if a else None,
               'expected_rush_yards':round(float(sub.expected_rush_yards.sum()),3) if a else None,
               'yards_over_expected':round(float(sub.rush_yards_over_expected.sum()),3) if a else None,
               'attempt_weighted_time_to_los_s':round(float((sub.avg_time_to_los*sub.rush_attempts).sum()/a),3) if a else None,
               'attempt_weighted_eight_in_box_pct':round(float((sub.percent_attempts_gte_eight_defenders*sub.rush_attempts).sum()/a),3) if a else None}
 doc['players'][name]={'player_id':ident,'weekly_rows':rows,'splits':splits}
k=doc['players']['Kenneth Walker III']['splits']
assert [(k[x]['rush_attempts'],k[x]['rush_yards']) for x in k]==[(159,872),(39,119)]
j=doc['players']['Emmett Johnson']['splits']
assert (j['starter']['rush_attempts'],j['starter']['rush_yards'])==(62,278) and j['backup']['rush_yards'] is None
out.write_text(json.dumps(doc,indent=2,allow_nan=False)+'\n')
print(sha,json.dumps({k:v['splits'] for k,v in doc['players'].items()},indent=2))
