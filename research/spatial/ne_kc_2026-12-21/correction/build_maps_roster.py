"""NE–KC archived Weeks 1–14 descriptive target-location and rush-direction replay."""
import hashlib, json, os, sys
from pathlib import Path
import numpy as np
import pandas as pd
from engines.spatial.zones import ZONES, RUSH_LANES, zone_index, rush_lane_index
root=Path(os.environ.get('GHOST6_REPO','.')); out=Path(sys.argv[1])
gid='2026_15_NE_KC'
boardpath=root/f'dashboard/data/{gid}.json'
pbpath=root/'data/historical/nflverse/pbp_2026_w1_14_pulled_20261216T0051ET.parquet'
cite=json.loads(pbpath.with_suffix('.provenance.json').read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(pbpath)==cite['sha256']
b=json.loads(boardpath.read_text())
assert (b['game']['game_id'],b['game']['away'],b['game']['home'])==(gid,'NE','KC') and b['result'] is None
assert cite['pulled_utc'] < b['board_built_utc'] < b['weather']['kickoff_utc']
cols='game_id week game_date play_id posteam defteam season_type play_type pass_attempt rush_attempt two_point_attempt sack complete_pass pass_location air_yards yards_after_catch passer_player_id receiver_player_id passing_yards receiving_yards pass_touchdown interception rusher_player_id run_location run_gap rushing_yards rush_touchdown qb_scramble qb_kneel qb_spike success epa down qb_hit game_half fixed_drive no_huddle shotgun third_down_converted third_down_failed'.split()
p=pd.read_parquet(pbpath,columns=cols)
p=p[(p.season_type=='REG') & p.week.between(1,14) & (p.game_date.astype(str)<'2026-12-21')]
assert gid not in set(p.game_id) and not p.duplicated(['game_id','play_id']).any()
live=p[(p.two_point_attempt!=1)&(p.play_type!='no_play')]
pas=live[(live.pass_attempt==1)&(live.sack!=1)].copy()
pas['zone']=np.asarray(ZONES)[zone_index(pas.pass_location, pas.air_yards)]
runs=live[(live.rush_attempt==1)&(live.qb_kneel!=1)].copy()
runs['lane']=np.asarray(RUSH_LANES)[rush_lane_index(runs.run_location,runs.run_gap)]
player=pd.read_parquet(root/'fixtures/players.parquet',columns=['gsis_id','display_name','position_group']).dropna(subset=['gsis_id']).drop_duplicates('gsis_id').set_index('gsis_id')
lookup=player.to_dict('index')
def rate(num,den):
 return round(num/den,6) if den else None
def total(v):
 return float(v.sum()) if v.notna().any() else None
def cell_pass(s,den,games,qb_targets=None):
 n=len(s);t=int(s.receiver_player_id.notna().sum());c=int((s.complete_pass==1).sum());y=total(s.receiving_yards)
 return dict(attempts=n,targets=t,receptions=c,receiving_yards=y,passing_yards=total(s.passing_yards),air_yards=total(s.air_yards),yac=total(s.yards_after_catch),air_charted=int(s.air_yards.notna().sum()),yac_charted=int(s.yards_after_catch.notna().sum()),completion_rate=rate(c,n),share=rate(n,den),share_of_qb_targets_in_zone=rate(t,qb_targets) if qb_targets is not None else None,yards_per_target=rate(y,t) if y is not None else None,yards_per_attempt=rate(y,n) if y is not None else None,yards_per_game=rate(y,games) if y is not None else None,receptions_per_game=rate(c,games),td=int((s.pass_touchdown==1).sum()),int=int((s.interception==1).sum()),explosive_20=int((s.receiving_yards>=20).sum()),success=rate(float(s.success.sum()),int(s.success.notna().sum())),epa=total(s.epa),epa_n=int(s.epa.notna().sum()),measured_pressure=None,verified_shell=None)
def map_pass(d,games,qb=None):
 z={k:cell_pass(d[d.zone==k],len(d),len(games),int((qb.zone==k).to_numpy().sum()) if qb is not None else None) for k in ZONES}
 assert sum(a['attempts'] for a in z.values())==len(d)
 assert sum(a['targets'] for a in z.values())==int(d.receiver_player_id.notna().sum())
 assert sum((a['receiving_yards'] or 0) for a in z.values())==float(d.receiving_yards.sum())
 return {'games':games,'cells':z,'total':cell_pass(d,len(d),len(games))}
def cell_rush(d,den):
 y=total(d.rushing_yards); n=len(d)
 return dict(carries=n,carry_share=rate(n,den),rushing_yards=y,ypc=rate(y,n) if y is not None else None,success=rate(float(d.success.sum()),int(d.success.notna().sum())),explosive_10=int((d.rushing_yards>=10).sum()),explosive_20=int((d.rushing_yards>=20).sum()),stuff_zero_or_less=rate(int((d.rushing_yards<=0).sum()),int(d.rushing_yards.notna().sum())),negative=int((d.rushing_yards<0).sum()),td=int((d.rush_touchdown==1).sum()),scrambles=int((d.qb_scramble==1).sum()),yards_before_contact=None,yards_after_contact=None,blocking_concept=None,box_count=None)
def map_rush(d,games):
 z={k:cell_rush(d[d.lane==k],len(d)) for k in RUSH_LANES}
 assert sum(a['carries'] for a in z.values())==len(d)
 assert sum((a['rushing_yards'] or 0) for a in z.values())==float(d.rushing_yards.sum())
 return {'games':games,'cells':z,'total':cell_rush(d,len(d))}
def games(team):
 return p[(p.posteam==team)|(p.defteam==team)].sort_values(['game_date','game_id']).game_id.drop_duplicates().tolist()
def allow(d,games):
 pos=d.receiver_player_id.map(lambda key:lookup.get(key,{}).get('position_group','unknown'))
 return {k:map_pass(d[pos==k],games) for k in ['WR','TE','RB']}
def named(v):
 roles=['LCB','RCB','NB','FS','SS','WLB','MLB','SLB','LILB','RILB','LDE','LDT','NT','RDT','RDE']
 return {k:{'name':v[k],'source':'pregame board depth chart; nominal role only','assignment_confidence':'schematic','verified_zone':None} for k in roles if k in v}
roster_path=root/'data/historical/nflverse/roster_weekly_2026_pulled_20261221T1109Z.parquet'
rost_source=json.loads(roster_path.with_suffix('.provenance.json').read_text())
assert sha(roster_path)==rost_source['sha256']==b['sources']['rosters']['sha256']
assert rost_source['pulled_utc']<b['board_built_utc']<b['weather']['kickoff_utc']
rost=pd.read_parquet(roster_path,columns=['week','team','position','full_name','gsis_id','status'])
official_out={'00-0039851':'Week 15 Patriots injury report: OUT','00-0040734':'Dec 20 Patriots official downgrade: OUT'}
market={}
lines=root/f'pregame/direct_lines/{gid}.json'
q=json.loads(lines.read_text()); c=q['retrieved_utc']
assert c<b['weather']['kickoff_utc']
for book in ('fanduel','draftkings','betmgm','pinnacle'):
 market[book]={}
 for kind in sorted({r['market'] for r in q['rows'] if r['book']==book}):
  rr=[r for r in q['rows'] if r['book']==book and r['market']==kind]
  by={}
  for r in rr:
   by.setdefault((r.get('player'),r.get('line')),set()).add(str(r.get('side')).lower())
  market[book][kind]={'rows':len(rr),'over_under_pairs':sum({'over','under'}<=s for s in by.values()),'provider_verified_clock_rows':0}
teams={}
baseline={z:cell_pass(pas[pas.zone==z],len(pas),p.game_id.nunique()) for z in ZONES}
for team,opp in [('NE','KC'),('KC','NE')]:
 side=b['sides'][f'{team}_vs_{opp}']; v=side['visual']; QB=b['game']['listed_qbs'][team]
 ids=[k for k,l in lookup.items() if str(l['display_name']).casefold()==QB.casefold() and l['position_group']=='QB']
 assert len(ids)==1, (team,QB,ids)
 qid=ids[0]; g=games(team); og=games(opp)
 candidates=rost[(rost.week==15)&(rost.team==team)&rost.gsis_id.notna()&rost.position.isin(['QB','WR','TE','RB','FB'])].set_index('gsis_id')
 assert candidates.index.is_unique
 identity={k:{'name':r['full_name'],'position':r['position'],'weekly_roster_status':r['status'],'official_out':official_out.get(k),'game_day_status':'out' if k in official_out else 'unknown'} for k,r in candidates.to_dict('index').items()}
 # Report board history without treating practice squad or reserve as an active forecast.
 rt={k for k,x in identity.items() if x['position'] in {'WR','TE','RB','FB'} and x['weekly_roster_status']=='ACT' and not x['official_out']}
 ru={k for k,x in identity.items() if x['position'] in {'RB','FB'} and x['weekly_roster_status']=='ACT' and not x['official_out']}
 win={}
 for win_name,n in [('w01_w14',len(g)),('last10_team_games',10),('last5_team_games',5)]:
  gd=g[-n:]; od=og[-n:]; po=pas[(pas.posteam==team)&pas.game_id.isin(gd)]; de=pas[(pas.defteam==opp)&pas.game_id.isin(od)]; qb=po[po.passer_player_id==qid]
  rr=runs[(runs.posteam==team)&runs.game_id.isin(gd)]; rd=runs[(runs.defteam==opp)&runs.game_id.isin(od)]
  m=map_pass(qb,gd); deny=map_pass(de,od)
  compatibility={}
  for z in ZONES:
   dz=deny['cells'][z]; oz=m['cells'][z]; lz=baseline[z]
   # Descriptive shrinkage: 20 league-average attempts for stability, never a production adjustment.
   ly=lz['yards_per_attempt']; y=dz['receiving_yards']; d=dz['attempts']
   comp=(y+20*ly)/(d+20)-ly if ly is not None and y is not None and d>=15 and z!='UNK' else None
   compatibility[z]={'qb_attempt_share':oz['share'],'qb_attempts':oz['attempts'],'defense_attempts':d,'defense_shrunk_yd_per_attempt_diff':comp,'projection_adjustment':None}
  win[win_name]={'starting_qb':m, 'defense_pass':deny,'defense_rush':map_rush(rd,od),'position_allowed':allow(de,od),
    'receivers':{k:{'name':identity[k]['name'],'position':identity[k]['position'],'gameday_status':identity[k]['game_day_status'],
                     'profile':map_pass(po[po.receiver_player_id==k],gd,qb[qb.receiver_player_id.notna()])} for k in rt},
    'rushers':{k:{'name':identity[k]['name'],'gameday_status':identity[k]['game_day_status'],'profile':map_rush(rr[rr.rusher_player_id==k],gd)} for k in set(ru)|{qid}},
    'compatibility':compatibility}
 teams[team]={'offense':team,'defense':opp,'starting_qb':{'name':QB,'id':qid,'status':'listed; not official game-time confirmation'},'weekly_census':identity,'board_history_not_in_week15_active_candidates':sorted(set(v['receivers'])-rt),'defender_depth_chart':named(v['defense_starters']),'shell_profile_separate':v.get('shell'),'windows':win}
doc={'schema':'spatial-v4-ne-kc-research-replay/2','game_id':gid,'kickoff':b['weather']['kickoff_utc'],'point_in_time_board_utc':b['board_built_utc'],'research_only':True,'projection_ready':False,'spatial_intelligence_complete':False,'execution_class':'RESEARCH_ONLY','production_weight':0,'source':{'code_revision':'d4df00e3f331e3adf072a51d3d82701ebe981d74','board_sha256':sha(boardpath),'pbp':cite,'weekly_roster':rost_source,'identity_sha256':sha(root/'fixtures/players.parquet'),'quote_sha256':sha(lines),'quote_observed_at':c,'quote_provenance':q['source']},'weather_forecast':b['weather'],'taxonomy':{'zones':ZONES,'rush':RUSH_LANES,'scope':'Observed play-by-play descriptions, not route, coverage or tracking measurements.'},'verified_scope':'Internal conservation against pinned PBP. Official current roster, all-player official totals and assignment reconciliation are not attested. No future evidence included.','limits':['Week 15 roster candidates are expanded beyond board leaders. Weekly ACT is not confirmed gameday status. Zero historical qualifying plays is not a zero opportunity forecast. Unknown assignments, opponent strength and role-change effects not modeled.','Per-game QB/player map denominators are team games in each window; QB cells only player attempts in those games.','Quarterback-specific pass locations, not team substitution. Per-receiver cell total includes all QBs; same-QB target share is corrected below.','League shrinkage is descriptive only, not opponent adjusted.','Rush maps exclude kneels; for field direction use gamebook and PBP as separate evidence.'],'sides':teams,'market_audit':market}
# The receiver numerator for a QB-specific share must also be from that passer.
for tm,side in teams.items():
 qid=side['starting_qb']['id']
 for w in side['windows'].values():
  for pid,rec in w['receivers'].items():
   gg=rec['profile']['games']; qbs=pas[(pas.posteam==tm)&(pas.passer_player_id==qid)&pas.game_id.isin(gg)&pas.receiver_player_id.notna()]
   for z,a in rec['profile']['cells'].items():
    dd=qbs[qbs.zone==z]
    a['share_of_qb_targets_in_zone']=rate(int((dd.receiver_player_id==pid).sum()),len(dd))
out.write_text(json.dumps(doc,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n')
print(out,sha(out),len(p),len(pas),len(runs),[(s,len(a['windows']['w01_w14']['receivers'])) for s,a in teams.items()])
