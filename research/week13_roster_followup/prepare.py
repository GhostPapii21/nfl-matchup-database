"""Reproducible isolated CAR–MIN research overlay; no changes to original forecast."""
import argparse, json, hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from personnel.ledger import Evidence, PersonnelPlayer, build_snapshot

GAME='2026_13_CAR_MIN'
CAR='https://www.panthers.com/news/panthers-place-xavier-legette-on-ir-activate-jonathon-brooks'
MIN='https://www.vikings.com/news/jauan-jennings-waived-cody-white-claimed-roster-moves-2026'
BROOKS='00-0039344'
ITEMS=[
 ('00-0039342','CAR','WR','Xavier Legette','ir',False,CAR,'2026-12-02T18:00:00Z'),
 (BROOKS,'CAR','RB','Jonathon Brooks','active',True,CAR,'2026-12-02T18:00:00Z'),
 ('00-0036259','MIN','WR','Jauan Jennings','released',False,MIN,'2026-11-30T22:40:00Z'),
 ('00-0035891','MIN','WR','Cody White','active',False,MIN,'2026-11-30T22:40:00Z'),
]
sha=lambda x:hashlib.sha256(x).hexdigest()
parse=lambda t:datetime.fromisoformat(t.replace('Z','+00:00'))
def dump(p,x): p.write_text(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False)+'\n')
def main():
 a=argparse.ArgumentParser()
 a.add_argument('--board',type=Path,required=True)
 a.add_argument('--original',type=Path,required=True)
 a.add_argument('--output',type=Path,required=True)
 a.add_argument('--as-of',required=True)
 k=a.parse_args()
 original=k.original.read_bytes(); p=json.loads(original)
 assert p['game']['game_id']==GAME
 assert parse(k.as_of) < datetime.fromisoformat(p['game']['date']+'T'+p['game']['kickoff_et']).replace(tzinfo=ZoneInfo('America/New_York'))
 assert k.board.read_bytes() in (original,) or sha(k.board.read_bytes())==json.loads((k.output/'preparation.json').read_text())['overlay_board_sha256']
 changes=[]
 for side in p['sides'].values():
  for x in side.get('offense_injuries',[]):
   if x.get('player')!='Jonathon Brooks':continue
   assert x.get('espn')=='Injured Reserve' and not x.get('game_status'), 'refusing to override separate game designation'
   changes.append({'player_id':BROOKS,'field':'espn','previous':x['espn'],'value':'Active',
    'scope':'roster activation only. Not game-day active status or workload.', 'source_url':CAR})
   x['espn']='Active'
   x['espn_comment']='Official roster activation supersedes stale IR. Game-day availability and workload remain unknown.'
 assert len(changes)==1
 rows=[]
 for pid,team,pos,name,status,returning,url,published in ITEMS:
  ev=[Evidence(f'{pid}-roster','roster_status',status,url,'official_team_transaction',published,k.as_of,published,'high')]
  roster_time='2026-12-02T12:08:54Z'
  for field,value in [('team_id',team),('position',pos),('display_name',name)]:
   ev.append(Evidence(f'{pid}-{field}',field,value,'https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.parquet','pinned_weekly_roster',roster_time,k.as_of,roster_time,'high',source_sha256='83463e8791ea80ea34177bb3cf7256d6800c156ecaf453508e6c11910cc945e1'))
  availability='ir' if status=='ir' else 'unknown'
  if availability=='ir':
   ev.append(Evidence(f'{pid}-availability','availability','ir',url,'official_team_transaction',published,k.as_of,published,'high'))
  if returning:
   ev += [Evidence(f'{pid}-return','returning_from_injury',True,url,'official_team_transaction',published,k.as_of,published,'high')]
  rows.append(PersonnelPlayer(pid,team,pos,display_name=name,roster_status=status,availability=availability,returning_from_injury=True if returning else None,evidence=tuple(ev)))
 snapshot=build_snapshot(rows,as_of=k.as_of).to_dict()
 dump(k.board,p)
 dump(k.output/'personnel.json',{GAME:{'label':'Official transactions overlay; no workload or inactive assumptions',
     'ledger_snapshot':snapshot, 'evidence':[CAR,MIN],'workload':{}}})
 dump(k.output/'preparation.json',{'game_id':GAME,'as_of':k.as_of,'original_board_sha256':sha(original),
    'overlay_board_sha256':sha(k.board.read_bytes()),'ledger_fingerprint':snapshot['fingerprint'],
    'changes':changes,'snapshot_scope':'four verified transactions only; not a full census',
    'projection_ready':False})
if __name__=='__main__': main()
