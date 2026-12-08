"""Regression tests for weekly opportunity-history cuts and deduplication."""
import json,tempfile,unittest
from pathlib import Path
from tools.walkforward_breakout_research import backtest,records
from tools.offensive_role_ceiling_research import sample_role
class WindowTests(unittest.TestCase):
 def test_shards_are_combined_once_without_lookahead(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   b={"game":{"date":"2026-11-29","game_id":"2026_12_A_B","week":12},
      "sides":{"a":{"offense":"A","roles":{"receivers":[
         {"full_name":"A.Wide","log":[{"week":3,"targets":5,"yards":24},{"week":4,"targets":8,"yards":91},
                                     {"week":5,"targets":7,"yards":45}]},
         {"full_name":"A.Wide","log":[{"week":6,"targets":9,"yards":101},
                                     {"week":12,"targets":18,"yards":170}]}],
         "rushers":[]}}}}
   (root/"2026_12_A_B.json").write_text(json.dumps(b))
   pool=records(root,cutoff_week=12)
   self.assertEqual(len(pool),1)
   row=pool[("A","A.Wide","receivers")]
   self.assertEqual([x["week"] for x in row],[3,4,5,6])
   r=backtest(root,cutoff_week=12)
   self.assertEqual(len(r),1)
   self.assertEqual(r[0]["week"],6)
   self.assertEqual(r[0]["features_max_week"],5)
   self.assertEqual(r[0]["volume_signal"],0)
 def test_pregame_research_accepts_next_week_without_exposing_future(self):
  role={"log":[{"week":11,"targets":5,"yards":18},{"week":12,"targets":9,"yards":78},
               {"week":13,"targets":21,"yards":180}]}
  old=sample_role(role,"receivers",cutoff_week=12)
  nextw=sample_role(role,"receivers",cutoff_week=13)
  self.assertEqual(old["n"],1)
  self.assertEqual(nextw["n"],2)
  self.assertEqual(nextw["opps_recent"],[5.,9.])
if __name__=="__main__":unittest.main()
