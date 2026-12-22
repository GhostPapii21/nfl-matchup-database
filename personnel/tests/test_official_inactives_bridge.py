import hashlib
import json

import pytest

from personnel.ledger import Evidence, PersonnelError, PersonnelPlayer, build_snapshot
from personnel.scenario_adapter import scenario_from_snapshot
from personnel.official_inactives_bridge import build

G = '2026_15_SEA_PHI'
KO = '2026-12-19T22:00:00Z'
ROSTER = '2026-12-19T19:00:00Z'
FETCH = '2026-12-19T20:45:00Z'
ASOF = '2026-12-19T21:00:00Z'


def case(tmp, mode=None):
    links = {'SEA':'https://www.seahawks.com/news/official-inactives',
             'PHI':'https://www.philadelphiaeagles.com/news/official-inactives'}
    people = []
    clubs = {}
    for n, t in enumerate(links, start=1):
        field = dict(team_id=t, position='WR', display_name=f'First Last{t}',
                     roster_status='ir' if mode == 'reserve' and n == 1 else 'active')
        if field['roster_status'] == 'ir':
            field['availability'] = 'ir'
        if mode in ('qb', 'qb_confirmed') and n == 1:
            field['position'] = 'QB'
        ev = tuple(Evidence(k, k, v, links[t], 'club_roster', ROSTER, ROSTER, ROSTER)
                   for k, v in field.items())
        people.append(PersonnelPlayer(player_id=f'00-{n:07}', **field, evidence=ev))
        if mode == 'ambiguous' and n == 1:
            people.append(PersonnelPlayer(player_id='00-0000099', **field, evidence=ev))
        if mode == 'qb_confirmed' and n == 1:
            starter = dict(team_id=t, position='QB', display_name='Confirmed Starter',
                           roster_status='active', expected_starter=True, official_starter_confirmed=True)
            claim = tuple(Evidence(k, k, v, links[t], 'club_roster', ROSTER, ROSTER, ROSTER)
                          for k, v in starter.items())
            people.append(PersonnelPlayer(player_id='00-0000098', **starter, evidence=claim))
        clubs[t] = {'url':links[t], 'players':[{'name':field['display_name']}],
                    'status':'OK','published_utc':'2026-12-19T20:30:00Z'}
    if mode == 'missing_id':
        clubs['SEA']['players'] = [{'name':'Unknown Person'}]
    if mode == 'one_team':
        clubs.pop('SEA')
    official = dict(schema='official-inactives/1',kickoff_utc=KO,game_id=G,status='OK',
                    retrieved_utc=FETCH,teams=clubs,
                    inactives={t:[p['name'] for p in club['players']] for t,club in clubs.items()})
    b = dict(schema='nfl-same-game-roster/1',game_id=G,kickoff_utc=KO,
             snapshot=build_snapshot(people, as_of='2026-12-20T19:00:00Z' if mode=='future_roster' else ROSTER).to_dict())
    args = dict(game=G,kickoff=KO,as_of='2026-12-19T20:40:00Z' if mode=='future_official' else ASOF)
    for name, d in [('roster',b),('official',official)]:
        f=tmp/(name+'.json')
        f.write_text(json.dumps(d))
        args[name+'_path']=f
        args[name+'_sha256']=hashlib.sha256(f.read_bytes()).hexdigest()
    if mode=='tampered':
        args['official_sha256']='a'*64
    return args


def test_output_is_native_scenario(tmp_path):
    doc = build(**case(tmp_path))[G]
    out = scenario_from_snapshot(doc['ledger_snapshot'], doc, {'PHI','SEA'}, ASOF, KO)
    assert out['exclude_add'] == ['00-0000001','00-0000002']
    assert not out.get('workload') and not out.get('returning_add')
    assert all(p['roster_status']=='active' for p in doc['ledger_snapshot']['players'])


@pytest.mark.parametrize('mode,reason',[('one_team','no team record'),('missing_id','GSIS'),
 ('ambiguous','GSIS'),('reserve','conflict'),('qb','confirmed active starter'),
 ('future_roster','snapshot after run cutoff'),('future_official','after run cutoff'),('tampered','checksum|SHA-256')])
def test_refusals(tmp_path, mode, reason):
    with pytest.raises(PersonnelError, match=reason):
        build(**case(tmp_path, mode))


def test_confirmed_qb_is_neither_changed_nor_excluded(tmp_path):
    doc = build(**case(tmp_path, 'qb_confirmed'))[G]
    out = scenario_from_snapshot(doc['ledger_snapshot'], doc, {'PHI','SEA'}, ASOF, KO)
    assert '00-0000098' not in out['exclude_add']
    assert not out.get('starter_qbs') and not out.get('starter_qb_ids')
