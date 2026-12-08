"""No invented pass-rush leak side or defender shadow assignments."""
import unittest
from tools.live_directional_audit import inspect

def sample(game="SEA_SF"):
 def play(id,txt,type,y=0):
  return {"id":id,"type":{"text":type},"statYardage":y,"text":txt,
          "period":{"number":1},"clock":{"displayValue":"10:00"}}
 return {"drives":{"previous":[{"team":{"abbreviation":"SF"},"plays":[
  play("1","M.Jones pass short middle to G.Kittle to SEA 39 for 9 yards (E.Jones).","Pass Reception",9),
  play("2","M.Jones pass incomplete deep left to M.Evans (J.Love).","Pass Incompletion",0),
  play("3","M.Jones sacked at SF 24 for -8 yards (D.Hall).","Sack",-8),
  play("4","C.McCaffrey left tackle to SEA 35 for 14 yards (D.Hall).","Rush",14),
 ]}]},"header":{"competitions":[{"status":{"type":{"name":"STATUS_IN_PROGRESS"}}}]}}

class DirectionalTests(unittest.TestCase):
 def test_no_invented_sack_edge(self):
  r=inspect(sample(),"SEA_SF")["by_offense"]["SF"]
  self.assertEqual(r["sacks"]["count"],1)
  self.assertEqual(r["sacks"]["offensive_line_side_beaten"],"UNKNOWN_UNCHARTED")
  self.assertEqual(r["pass_destinations"]["middle/short"]["completed"],1)
  self.assertEqual(r["pass_destinations"]["left/deep"]["incomplete"],1)
  self.assertEqual(r["rush_lanes"]["left tackle"]["yards"],14)
 def test_named_tackle_is_not_shadow_defender(self):
  r=inspect(sample(),"SEA_SF")["by_offense"]["SF"]
  self.assertEqual(r["pass_destinations"]["middle/short"]["tacklers_named_not_coverage"]["E.Jones"],1)
  self.assertNotIn("coverage_defender",r["pass_destinations"]["middle/short"])
if __name__=="__main__":unittest.main()
