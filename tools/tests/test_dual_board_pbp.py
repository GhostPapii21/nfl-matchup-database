import json, hashlib, tempfile, unittest
from pathlib import Path
import pandas as pd
from tools.dual_board_pbp import build

class ResearchMaps(unittest.TestCase):
    def test_attempt_and_lane_conservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); f=d/'p.parquet'; p=d/'p.json'
            base=dict(season=2026,week=15,game_id='2026_15_AAA_BBB',posteam='AAA',defteam='BBB',pass_attempt=0,sack=0,rush_attempt=0,pass_location=None,air_yards=None,receiver_player_id=None,passer_player_id='q',rusher_player_id='r',complete_pass=0,passing_yards=None,receiving_yards=None,yards_after_catch=None,pass_touchdown=0,interception=0,epa=0.1,run_location=None,run_gap=None,rushing_yards=None,rush_touchdown=0,score_differential=0,yardline_100=20)
            rows=[dict(base,pass_attempt=1,sack=1),dict(base,pass_attempt=1,pass_location='left',air_yards=6.,complete_pass=1,receiver_player_id='r',passing_yards=9.,receiving_yards=9.,yards_after_catch=3.),dict(base,pass_attempt=1),dict(base,rush_attempt=1,run_location='left',run_gap='guard',rushing_yards=4.),dict(base,rush_attempt=1,rushing_yards=-2.)]
            pd.DataFrame(rows).to_parquet(f); prov=dict(sha256=hashlib.sha256(f.read_bytes()).hexdigest(),pulled_utc='2026-12-22T19:00:00Z',season=2026,weeks_present=[15]);p.write_text(json.dumps(prov))
            q=build(f,p,game_id='2026_16_AAA_BBB',cutoff='2026-12-22T21:00:00Z',qb_ids={'AAA':'q','BBB':None},player_ids={'AAA':['r'],'BBB':[]})
            a=q['teams']['AAA']['qb']['profiles']['season']['cells']; self.assertEqual(sum(c['attempts'] for c in a),2); self.assertEqual(next(c['attempts'] for c in a if c['zone']=='UNK'),1)
            b=q['teams']['AAA']['players']['r']['rushing']['season']['cells']; self.assertEqual(sum(c['carries'] for c in b),2);self.assertEqual(sum(c['yards'] or 0 for c in b),2)
            with self.assertRaises(ValueError):build(f,p,game_id='2026_15_AAA_BBB',cutoff='2026-12-22T21:00:00Z',qb_ids={},player_ids={})
            with self.assertRaises(ValueError):build(f,p,game_id='2026_16_AAA_BBB',cutoff='2026-12-21T21:00:00Z',qb_ids={},player_ids={})
if __name__=='__main__': unittest.main()
