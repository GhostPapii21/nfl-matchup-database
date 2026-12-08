"""Defensive and breakout evidence gate tests, never fictional sack-side."""
import unittest
from tools.defender_prop_opportunity import score_game
from tools.walkforward_breakout_research import summarize
from tools.five_game_pass_protection_audit import analyze
class DefensiveTests(unittest.TestCase):
 def test_sack_prob_and_pressure_side_fail_closed(self):
  board={"game":{"game_id":"TEST","date":"2026-11-29"},
   "sides":{"A":{"offense":"A","defense":"B",
      "qb":{"player":"Test","this_season":{"all":{"sack_rate":.05,"int":2,"attempts":120}}},
      "defenders":{"pass_rush":[{"player":"Edge 1","games":5,"pressures":20,"sacks":3}],
         "coverage":[{"player":"Corner 1","targets":20,"interceptions":2}]}}}}
  x=score_game(board)["sides"][0]
  self.assertEqual(x["sack_candidates"][0]["pressure_origin"],"UNKNOWN_NO_ALIGNMENT")
  self.assertIsNone(x["sack_candidates"][0]["defender_sack_probability"])
  self.assertIsNone(x["sack_candidates"][0]["specific_side_edge"])
  self.assertIsNone(x["interception_candidates"][0]["individual_interception_probability"])
 def test_no_field_position_to_pressure_direction(self):
  doc={"header":{"competitions":[{"status":{"type":{"name":"STATUS_FINAL"}}}]},
    "drives":{"previous":[{"team":{"abbreviation":"IND"},"plays":[
      {"id":"a","period":{"number":1},"clock":{"displayValue":"1:02"},
       "type":{"text":"Sack"},"statYardage":-8,"text":"D.Jones sacked at IND 24 for -8 yards (J.Clowney)."},
      {"id":"b","type":{"text":"Pass Incompletion"},
       "text":"D.Jones pass incomplete short left to A.Player."}]}]}}
  x=analyze("IND","2026-11-19","HOU",doc)
  self.assertEqual(x["sacks_allowed"],1)
  self.assertEqual(x["sack_events"][0]["pass_rush_entry_side"],"UNKNOWN_UNCHARTED")
  self.assertEqual(x["sack_events"][0]["blocker_beaten"],"UNKNOWN_UNCHARTED")
  self.assertEqual(x["pass_target_direction"]["left"],1)
 def test_breakout_counter_as_documented(self):
  test=[{"type":"receivers","outcome_80rec_or_100rush":1,"volume_signal":1},
        {"type":"receivers","outcome_80rec_or_100rush":0,"volume_signal":1},
        {"type":"receivers","outcome_80rec_or_100rush":1,"volume_signal":0}]
  x=summarize(test,"receivers","volume_signal")
  self.assertEqual((x["true_positive"],x["false_positive"],x["false_negative"]),(1,1,1))
  self.assertEqual(x["precision"],.5)
if __name__=="__main__":unittest.main()
