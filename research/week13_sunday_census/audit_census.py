import pandas as pd, json, hashlib
from pathlib import Path
from collections import Counter
P=Path('.')
q=P/'sunday-verification'
rost=next(q.glob('repo/data/historical/nflverse/*1208Z.parquet'))
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
R=pd.read_parquet(rost)
R=R[R.week.eq(13)][['team','position','full_name','status','gsis_id']].fillna('')
teams=dict(ARI='azcardinals',ATL='atlantafalcons',BUF='buffalobills',CAR='panthers',CHI='chicagobears',CIN='bengals',CLE='clevelandbrowns',DAL='dallascowboys',DEN='denverbroncos',DET='detroitlions',GB='packers',HOU='houstontexans',JAX='jaguars',LAC='chargers',MIA='miamidolphins',MIN='vikings',NE='patriots',NO='neworleanssaints',NYG='giants',PHI='philadelphiaeagles',PIT='steelers',SEA='seahawks',SF='49ers',TB='buccaneers',TEN='tennesseetitans',WAS='commanders')
alias={'AZ':'ARI','SD':'LAC','WSH':'WAS','JAC':'JAX'}
A=lambda t:alias.get(t,t)
paths=list(q.glob('results/*/feed/*.json'))+list(P.glob('car-min-refresh/**/feed/*.json'))+list(P.glob('week13-seven-review/results/*/feed/*.json'))+[q/f'legacy-feeds/dashboard/engine_feed/2026_13_{g}.json' for g in ['HOU_PIT']]
latest={}
for p in sorted(paths):
 f=json.loads(p.read_text()); game=f['game_id']
 b=json.loads((q/f'repo/dashboard/data/{game}.json').read_text())
 if b['game']['date']!='2026-12-06': continue
 branch=(p.parts[-3] if p.parts[-3]!=game else 'rebuild') if 'legacy-feeds' not in p.parts else 'legacy'
 if p.parts[0]=='car-min-refresh' and branch=='results': branch='car_min_rebuild'
 assert (game,branch) not in latest
 latest[game,branch]=(p,f,b)
assert len(latest)==15 and len({a for a,b in latest})==12,latest.keys()
sources={t:{'roster':f'https://www.{u}.com/team/players-roster/','depth':f'https://www.{u}.com/team/depth-chart','practice':f'https://www.{u}.com/team/injury-report/week/reg-13','transactions':f'https://www.{u}.com/team/transactions/2026'} for t,u in teams.items()}
ed={}
def E(pid,t,state,src): ed[t,pid]=(state,src)
E('00-0039344','CAR','active_verified', 'https://www.panthers.com/news/panthers-place-xavier-legette-on-ir-activate-jonathon-brooks')
E('00-0035891','MIN','active_verified', 'https://www.vikings.com/news/jauan-jennings-waived-cody-white-claimed-roster-moves-2026')
E('00-0041342','CLE','active_verified','https://www.clevelandbrowns.com/team/transactions/2026')
E('00-0038794','CLE','other_team_or_waived_verified','https://www.clevelandbrowns.com/news/browns-activate-rb-raheim-sanders')
E('00-0039373','CLE','other_team_or_waived_verified','https://www.neworleanssaints.com/team/transactions/2026')
E('00-0038551','NO','other_team_or_waived_verified','https://www.neworleanssaints.com/news/saints-roster-moves-week-9-elevations-game-status-browns-2026')
for p in ['00-0037340','00-0041131']: E(p,'CLE','practice_squad_last_elevation_week12','https://www.clevelandbrowns.com/news/browns-activate-rb-raheim-sanders')
E('00-0039518','NO','practice_squad_last_elevation_week12','https://www.neworleanssaints.com/news/saints-roster-moves-week-12-elevations-game-status-bengals-2026')
E('00-0038098','GB','practice_squad_no_week13_elevation_verified',sources['GB']['transactions'])
E('00-0033537','CLE','reserve_verified',sources['CLE']['transactions'])
cases=[]
for (game,branch),(path,f,b) in sorted(latest.items()):
  rows=[]
  rev=('4c748d4d0ead6a0131d7a406cba0a58e6c97c12f' if path.parts[0]=='sunday-verification' and branch!='legacy' else '0f6b5c50ef77b800f57335271244dfe9ecfa0067' if path.parts[0]=='car-min-refresh' else 'df53288053b91a9a6f8ae4aea9246236156d7b7c' if path.parts[0]=='week13-seven-review' else None)
  for s in b['sides'].values():
    t=A(s['offense']); rr={}
    r=R[R.team.map(A).eq(t)]
    for x in r.itertuples():
      if x.position not in ['QB','RB','FB','WR','TE'] or not x.gsis_id: continue
      rec=(x.full_name,x.position,x.status)
      if x.gsis_id in rr and rr[x.gsis_id]!=rec: raise ValueError((game,x.gsis_id))
      rr[x.gsis_id]=rec
    o={str(x['player_id']):(x['player'],k) for k in ['rushers','receivers'] for x in (s.get('opportunity') or {}).get(k,[]) if x.get('player_id')}
    m={x['player_id']:x for x in f['players'] if A(x['team'])==t}
    for pid in sorted(rr.keys()|o.keys()|m.keys()):
      e=ed.get((t,pid))
      name,pos,status=rr.get(pid,(m.get(pid,{}).get('player') or o.get(pid,[''])[0],m.get(pid,{}).get('position') or m.get(pid,{}).get('pos'),None))
      rostst=e[0] if e else {'ACT':'active_snapshot_not_independently_verified','DEV':'practice_squad_snapshot','RES':'reserve_snapshot'}.get(status,'unknown_snapshot_join' if not status else 'other_snapshot_'+status)
      elig='not_eligible_as_of_roster_evidence' if e and e[0] in ('reserve_verified','other_team_or_waived_verified') else 'requires_week13_elevation' if rostst.startswith('practice_squad') else 'reserve_snapshot_verify_transactions' if status=='RES' else 'week13_gameday_unknown'
      role='projected_in_this_feed' if pid in m else 'board_opportunity_not_modeled' if pid in o else 'no_projected_offensive_role'
      rows.append([t,pid,name,pos,status,rostst,elig,role,e[1] if e else None])
  cases.append(dict(game=game,case=branch,path=str(path),execution_publication=rev,feed_sha256=h(path),built_utc=f.get('built_utc'),counts=dict(Counter(x[5]+'|'+x[7] for x in rows)),players=rows))
print(json.dumps(dict(audit_status='provisional_not_certified',projection_ready=False,roster_sha256=h(rost),roster_observed_utc='2026-12-02T12:08:54Z',schedule='https://www.nfl.com/schedules/2026/by-week/week-13',official_team_verification_entrypoints=sources,row_fields=['team','gsis','name','position','pinned_snapshot_status','roster_evidence_status','gameday_eligibility_status','offensive_role_status','official_override_source'],cases=cases),ensure_ascii=False))
