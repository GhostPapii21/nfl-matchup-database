"""Standard-library regression test for regular/postseason schedule discovery."""
from datetime import date
import unittest

import pandas as pd

from pregame.build_packets import DEFAULT_DAYS, SUPPORTED_GAME_TYPES, pick_games


class ScheduleSelectionTests(unittest.TestCase):
    def setUp(self):
        rows = [
            ("regular", "REG", 18, "2027-01-03", "Sunday"),
            ("wild-card", "WC", 19, "2027-01-10", "Sunday"),
            ("division", "DIV", 20, "2027-01-17", "Sunday"),
            ("conference", "CON", 21, "2027-01-24", "Sunday"),
            ("super-bowl", "SB", 22, "2027-02-07", "Sunday"),
            ("preseason", "PRE", 0, "2027-01-11", "Monday"),
            ("tuesday-reschedule", "REG", 18, "2027-01-05", "Tuesday"),
        ]
        self.games = pd.DataFrame([
            dict(game_id=gid, season=2026, game_type=kind, week=week, gameday=day,
                 weekday=weekday, gametime="13:00", home_score=None)
            for gid, kind, week, day, weekday in rows
        ])

    def test_tuesday_reschedule_is_not_filtered_out(self):
        selected = pick_games(self.games, season=2026, today=date(2027, 1, 4),
                              week=18, weekdays="all")
        self.assertEqual(list(selected.game_id), ["tuesday-reschedule"])
        self.assertIn("Tuesday", DEFAULT_DAYS)

    def test_every_postseason_round_is_selectable(self):
        for week, game_id in ((19, "wild-card"), (20, "division"),
                              (21, "conference"), (22, "super-bowl")):
            with self.subTest(game_id=game_id):
                selected = pick_games(self.games, season=2026, today=date(2027, 1, 4),
                                      week=week, weekdays="all")
                self.assertEqual(list(selected.game_id), [game_id])
        self.assertNotIn("PRE", SUPPORTED_GAME_TYPES)


if __name__ == "__main__":
    unittest.main()
