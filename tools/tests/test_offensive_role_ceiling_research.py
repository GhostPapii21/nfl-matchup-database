"""Offensive upside diagnostic: role opportunities, actual timing, and no hindsight."""
import copy
import unittest
from tools.offensive_role_ceiling_research import high_quantile, sample_role, make_game
class OffensiveUpsideTests(unittest.TestCase):
 def test_retro_result_never_includes_week12(self):
  role={"log":[{"week":9,"targets":4,"yards":20},{"week":10,"targets":7,"yards":40},
    {"week":11,"targets":8,"yards":44},{"week":12,"targets":20,"yards":200}]}
  r=sample_role(role,"receivers")
  self.assertEqual(r["n"],3)
  self.assertEqual(r["opp_p80"],8)
  self.assertEqual(r["yard_p80"],44)
 def test_scenario_high_not_probability_or_mean_override(self):
  b={"game":{"game_id":"2026_12_TEST","date":"2026-11-29"},
    "sides":{"T":{"offense":"T","defense":"D","qb":{"player":"Backup","this_season":{"all":{"dropbacks":1}}},
     "defense_allowed":{"wr_rec_yards_pg":210,"explosive_pass_pg":5},
     "roles":{"receivers":[{"full_name":"YAC Guy","games":3,"avg_depth_of_target":1.1,
       "log":[{"week":9,"targets":4,"yards":18},{"week":10,"targets":6,"yards":33},{"week":11,"targets":7,"yards":32}]}],
        "rushers":[]},
     "opportunity":{"receivers":[{"player":"YAC Guy","pos":"WR","yards_mean":23,
       "targets_mean":3.0}],"rushers":[]}}}}
  r=make_game(b)["teams"][0]["all_players"][0]
  self.assertEqual(r["baseline_mean"],23)
  self.assertGreaterEqual(r["hypothetical_high_yards"],23)
  self.assertFalse(r["hypothetical_high_is_calibrated_probability"])
  self.assertIn("QB_SMALL_OR_MISSING_DROPBACK_SAMPLE",r["alerts"])
  self.assertIn("CURRENT_OFFICIAL_INACTIVES_NOT_VERIFIED",r["alerts"])
  self.assertIn("HIDDEN_ROLE_BREAKOUT_REQUIRES_QB_ROUTE_EVIDENCE",r["alerts"])
 def test_segmented_player_history_and_latest_baseline(self):
  board={"game":{"game_id":"2026_12_TEST","date":"2026-11-29"},
    "sides":{"t":{"offense":"ATL","defense":"MIN","qb":{"player":"Q","this_season":{"all":{"dropbacks":150}}},
    "defense_allowed":{},"roles":{"receivers":[],"rushers":[
      {"full_name":"Back","games":5,"log":[{"week":3,"carries":12,"yards":50},{"week":4,"carries":17,"yards":89},{"week":5,"carries":16,"yards":70}]},
      {"full_name":"Back","games":8,"log":[{"week":9,"carries":19,"yards":90},{"week":10,"carries":23,"yards":112},{"week":11,"carries":20,"yards":121}]}]},
     "opportunity":{"receivers":[],"rushers":[{"player":"Back","yards_mean":50,"carries_mean":12},
                                                {"player":"Back","yards_mean":86,"carries_mean":18}]}}}}
  arr=make_game(board)["teams"][0]["all_players"]
  self.assertEqual(len(arr),1)
  self.assertEqual(arr[0]["baseline_mean"],86)
  self.assertEqual(arr[0]["prior_five_tracked"]["n"],5)
  self.assertEqual(arr[0]["prior_five_tracked"]["opps_recent"],[17.0,16.0,19.0,23.0,20.0])
 def test_early_logs_no_data_does_not_fabricate_ceiling(self):
  r=sample_role({"log":[]},"rushers")
  self.assertIsNone(r["opp_p80"])
  self.assertIsNone(r["yard_p80"])
if __name__=="__main__":unittest.main()
