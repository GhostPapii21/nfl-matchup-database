"""Non-leaky pregame directional evidence gates."""
import unittest
from tools.pregame_directional_defense import direction,pass_breakdown,run_breakdown,safe_matchup

class DirectionalPregameTests(unittest.TestCase):
 def test_direction_is_pass_destination_not_rush_edge(self):
  self.assertEqual(direction("Deep right"),"right")
  self.assertEqual(direction("Short middle"),"middle")
  self.assertIsNone(direction("sack left tackle beaten"))
 def test_pass_totals_and_weighted_yards(self):
  z=pass_breakdown([{"zone":"Short left","attempts":20,"yards_per_attempt":5,"completion_rate":.5,"explosive":2},
                    {"zone":"Deep left","attempts":10,"yards_per_attempt":15,"completion_rate":.2,"explosive":3},
                    {"zone":"Short right","attempts":10,"yards_per_attempt":8,"completion_rate":.7,"explosive":0}])
  self.assertEqual(z["left"]["attempts"],30)
  self.assertEqual(z["left"]["yards_per_attempt"],8.3333)
  self.assertEqual(z["left"]["explosives"],5)
  self.assertEqual(z["right"]["attempt_share"],.25)
 def test_rush_lane_not_blame(self):
  z=run_breakdown([{"direction":"left tackle","carries":3,"yards":21,"explosive":1}])
  self.assertEqual(z["left tackle"]["ypc"],7)
  self.assertEqual(z["middle"]["carries"],0)
 def test_no_unverified_sack_or_coverage_assignment(self):
  b={"game":{"game_id":"synthetic","date":"2026-11-29"},
     "sides":{"a":{"offense":"AAA","defense":"BBB","qb":{"player":"Test QB"},
          "pass_zones":{"offense":[{"zone":"Short left","attempts":20,"yards_per_attempt":5,"completion_rate":.6}],
                        "defense_allowed":[{"zone":"Short left","attempts":21,"yards_per_attempt":9,"completion_rate":.8}]},
          "defenders":{"coverage":[{"player":"Defender A","position":"CB","targets":12}]},
          "run_game_by_direction":[],"run_defense_by_direction":[]}}}
  x=safe_matchup(b)["sides"][0]
  self.assertEqual(x["pass_rush_entry_side"],"MISSING_CHARTED_PRESSURE_DATA")
  self.assertEqual(x["sack_prop_by_defender"],"REFUSED_INSUFFICIENT_EDGE_PRESSURE_EVIDENCE")
  self.assertEqual(x["defender_coverage_metrics_without_verified_side_assignment"][0]["coverage_side"],"UNKNOWN_NO_ALIGNMENT_CHART")
if __name__=="__main__":unittest.main()
