from datetime import datetime, timezone
import json
from pathlib import Path
from engines.sim_v7 import cli

r=Path(__file__).parent
gid='2026_13_LAC_TB'
cut='2026-12-06'
root=r/'lac-results';root.mkdir(exist_ok=True)
ts=root/'as-of'
if not ts.exists():ts.write_text(datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')+'\n')
t=ts.read_text().strip()
p=json.load(open('dashboard/data/'+gid+'.json'))['sources']['rosters']
assert p['sha256']=='83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1'
p['local_path']='data/historical/nflverse/roster_weekly_2026_w1_12_pulled_20261202T1208Z.parquet'
a='00-0036355'; b='00-0040464'; c='00-0034855'
depth='https://www.chargers.com/news/depth-chart-2026-season'
protocol='https://www.chargers.com/news/injury-update-justin-herbert-kimani-vidal-omarion-hampton-fantasy-week-13'
tb='https://www.buccaneers.com/team/depth-chart'
conda='Only if Justin Herbert clears concussion protocol and is eligible to start.'
condb='Only if Herbert is unavailable and D.J. Uiagalelei is named the replacement starter.'
ev=lambda team,pid,status,url,kind,detail,**kw:dict(team_id=team,player_id=pid,position='QB',status=status,source_url=url,
  source_kind=kind,published_at=None,retrieved_at=t,effective_at=t,detail=detail,**kw)
common={'TB':[ev('TB',c,'depth_one',tb,'official_depth_chart','Team depth chart lists Baker Mayfield first; subject to game-day status.',depth_rank=1)],
'LAC':[ev('LAC',a,'scenario',protocol,'official_coach_statement','Team reports Herbert remained in concussion protocol; no game-day clearance established by this source.',condition=conda),
       ev('LAC',b,'scenario',depth,'official_depth_chart','Team lists D.J. Uiagalelei among backups; he started Week 12. This is not confirmation that he starts Week 13.',condition=condb),
       ev('LAC',a,'depth_one',depth,'official_depth_chart','Team lists Herbert first on unofficial Week 13 depth chart.',depth_rank=1)]}
cli.SOURCE_CUTOFF=cut
for name,pid,condition,excluded in [('herbert_cleared',a,conda,[]),('uiagalelei_if_herbert_out',b,condb,[a])]:
 d=root/name;d.mkdir(exist_ok=True)
 lock=dict(schema='simv7-qb-scenario-run/1',scenario_id=name,as_of=t,game_id=gid,source_cutoff=cut,
   roster_snapshot=p,team_evidence=common,team_qbs={'LAC':{'player_id':pid,'mode':'conditional','condition':condition},
   'TB':{'player_id':c,'mode':'expected','condition':'First-listed before game-day check.'}},notes=['Unweighted, never blended. No official final game-day clearance.'])
 person={gid:{'label':name,'exclude_add':excluded,'evidence':[depth,protocol,tb],'workload':{}}}
 for f,obj in [('qb-lock.json',lock),('personnel.json',person)]:
  bts=json.dumps(obj,sort_keys=True,indent=2)+'\n'
  if (d/f).exists(): assert (d/f).read_text()==bts
  else:(d/f).write_text(bts)
 cfg,_=cli.game_config(gid,as_of=t,qb_scenario_file=str(d/'qb-lock.json'))
 assert cfg['starter_qb_ids']=={'LAC':pid,'TB':c}
 print(name,cfg['starter_qb_ids'])
