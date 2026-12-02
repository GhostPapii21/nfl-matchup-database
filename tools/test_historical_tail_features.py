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
import unittest

import pandas as pd

from tools.historical_tail_features import build_frame


def row(player, **changes):
    base = {
        "game_id": "2026_01_T1_T2", "game_date": "2026-09-10", "week": 1,
        "season": 2026, "posteam": "T1", "defteam": "T2", "play_type": "run",
        "pass_attempt": 0, "complete_pass": 0, "receiver_player_id": None,
        "receiving_yards": None, "air_yards": None, "yards_after_catch": None,
        "rusher_player_id": player, "rushing_yards": 4, "rush_attempt": 1,
        "qb_scramble": 0, "qb_kneel": 0,
    }
    return base | changes


class TailFeatureDataQualityTests(unittest.TestCase):
    def test_scrambles_and_kneels_are_not_designed_rushes(self):
        frame = pd.DataFrame([
            row("qb", qb_scramble=1), row("qb2", qb_kneel=1), row("rb", rushing_yards=12),
        ])
        _, rushing = build_frame(frame, {}, {2026: "source-sha"})
        by_player = {r["player_id"]: r for r in rushing}
        self.assertEqual(by_player["qb"]["scrambles_label"], 1)
        self.assertEqual(by_player["qb"]["designed_rushes_label"], 0)
        self.assertEqual(by_player["qb2"]["kneels_label"], 1)
        self.assertEqual(by_player["qb2"]["designed_rushes_label"], 0)
        self.assertEqual(by_player["rb"]["designed_rushes_label"], 1)
        self.assertEqual(by_player["rb"]["explosive_rushes_label"], 1)

    def test_missing_receiving_measures_remain_missing_not_zero(self):
        frame = pd.DataFrame([row(
            "receiver", play_type="pass", pass_attempt=1, complete_pass=None,
            receiver_player_id="receiver", rushing_yards=None, rush_attempt=0,
        )])
        receiving, _ = build_frame(frame, {}, {2026: "source-sha"})
        self.assertEqual(len(receiving), 1)
        self.assertIsNone(receiving[0]["deep_targets_label"])
        self.assertIsNone(receiving[0]["explosive_targets_label"])
        self.assertIsNone(receiving[0]["receiving_yards_label"])


if __name__ == "__main__":
    unittest.main()
