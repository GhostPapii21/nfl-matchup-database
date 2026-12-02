import unittest

import pandas as pd

from tools.historical_tail_features import build_frame


class TailFeatureLeakageTests(unittest.TestCase):
    def test_pregame_history_excludes_current_and_same_date_games(self):
        rows = []
        for gid, date, yards, opponent in (("g1", "2024-09-01", 80, "A"), ("g2", "2024-09-01", 20, "B"), ("g3", "2024-09-08", 40, "A")):
            rows.append({"game_id":gid,"game_date":date,"week":1,"season":2024,"posteam":"X","defteam":opponent,
                         "play_type":"pass","pass_attempt":1,"complete_pass":1,"receiver_player_id":"p",
                         "receiver_player_name":"P","receiving_yards":yards,"air_yards":10,"yards_after_catch":yards-10,
                         "rusher_player_id":None,"rushing_yards":None,"rush_attempt":0,"pass_touchdown":0})
        rec, _ = build_frame(pd.DataFrame(rows), {}, "sourcehash")
        by_game = {row["game_id"]:row for row in rec}
        self.assertIsNone(by_game["g1"]["pregame_receiving_yards_label_last10_mean"])
        self.assertIsNone(by_game["g2"]["pregame_receiving_yards_label_last10_mean"])
        self.assertEqual(by_game["g3"]["pregame_receiving_yards_label_last10_mean"], 50)
        self.assertNotEqual(by_game["g3"]["pregame_receiving_yards_label_last10_mean"], 40)


if __name__ == "__main__":
    unittest.main()
