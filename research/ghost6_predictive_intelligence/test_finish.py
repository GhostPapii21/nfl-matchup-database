import unittest

from finish import monday_prices, propose


class FinishTests(unittest.TestCase):
    def test_price_without_probability_has_no_expected_value(self):
        board = {"books": {"retrieved_utc": "2026-12-14T15:01:29Z", "markets": {
            "receiving_yards|DK Metcalf": {"consensus": {"line": 40.5, "no_vig": {"Over": 0.5}}},
            "total": {"consensus": {"line": 44.5}},
        }}}
        report = monday_prices(board, [{"name": "D.Metcalf"}], "2026-12-14T21:08:00Z")
        self.assertEqual(report["slip"], "no_action")
        self.assertFalse(report["ev_computed"])
        self.assertIsNone(report["players"][0]["ev"])
        self.assertEqual(report["players"][0]["quotes"][0]["line"], 40.5)
        self.assertTrue(report["stale_for_a_30_minute_window"])

    def test_extreme_script_moves_only_the_stated_side(self):
        history = {"spreads": {"g": {"home": "JAX", "away": "PIT", "home_spread": -7.5}}, "players": {}, "teams": {}}
        dog = {"week": 12, "team": "PIT", "key": ("a", "x"), "market": "receiving_yards", "point": 50, "game_id": "g"}
        favorite_rush = {"week": 12, "team": "JAX", "key": ("a", "x"), "market": "rushing_yards", "point": 50, "game_id": "g"}
        self.assertAlmostEqual(propose("extreme_game_script", dog, history, {}), 54)
        self.assertAlmostEqual(propose("extreme_game_script", favorite_rush, history, {}), 54)
        self.assertIsNone(propose("extreme_game_script", dict(dog, market="rushing_yards"), history, {}))

    def test_week12_rule_does_not_require_a_week13_row(self):
        self.assertEqual(propose("market_specific_calibration", {"market": "receiving_yards", "point": 10, "week": 12}, {"players": {}, "teams": {}, "spreads": {}}, {"receiving_yards": 2}), 8)


if __name__ == "__main__":
    unittest.main()
