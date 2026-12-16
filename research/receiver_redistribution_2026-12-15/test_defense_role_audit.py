import unittest
from build_defense_role_audit import build, summarize, METRICS


def row(team, week, role, targets, yards):
    r = dict(defteam=team, week=str(week), role=role, game_id=f"{week}-{team}")
    r.update({k: "0" for k in METRICS})
    r.update(targets=str(targets), rec_yards=str(yards))
    return r


class DefenseRoleAuditTests(unittest.TestCase):
    def test_pregame_excludes_target_and_future_weeks(self):
        rows = [row("DAL", 9, "WR1", 2, 20), row("DAL", 10, "WR1", 4, 80),
                row("DAL", 14, "WR1", 2, 30)]
        views = build(rows)["defenses"]["DAL"]
        self.assertEqual(views["pregame"]["roles"]["WR1"]["yards_per_target"], 10)
        self.assertEqual(views["week1_14_retrospective"]["roles"]["WR1"]["yards_per_target"], 16.25)
        self.assertEqual(views["pregame"]["weeks"], [9])

    def test_zero_targets_and_secondary_buckets(self):
        out = summarize([row("SEA", 1, "WR5", 0, 0)])
        self.assertIsNone(out["WR4+"]["yards_per_target"])
        self.assertEqual(out["WR4+"]["games"], 1)
        self.assertIsNone(out["TE1"]["yards_per_game"])


if __name__ == "__main__":
    unittest.main()
