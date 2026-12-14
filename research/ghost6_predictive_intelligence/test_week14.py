import unittest

from advance import fit_error_groups, qb_error_split, share_series, snap_series
from week14 import box_key, grade_queue, thesis_key


class Week14Tests(unittest.TestCase):
    def test_suffix_and_st_brown_keys(self):
        self.assertEqual(box_key("James Cook III"), thesis_key("J.Cook"))
        self.assertEqual(box_key("Amon-Ra St. Brown"), thesis_key("A.St. Brown"))
        self.assertEqual(box_key("Jaxon Smith-Njigba"), thesis_key("J.Smith-Njigba"))

    def test_other_team_actual_is_not_joined(self):
        theses = {
            "2026_14_IND_PHI": {
                "created_at": "2026-12-13T14:42:46+00:00",
                "kickoff_ts": "2026-12-13T18:00:00+00:00",
                "players": [{"name": "J.Downs", "team": "IND", "pos": "WR", "gsis": "x", "rec_yds": {"mean": 46.5, "p25": 20, "p50": 40, "p75": 60}, "receptions": {"mean": 4}, "rush_yds": {"mean": 0}, "targets": {"mean": 6}}],
            }
        }
        boxes = {
            "2026_14_IND_PHI": ("FINAL", {}),
            "2026_14_KC_CIN": ("FINAL", {("KC", thesis_key("J.Downs")): {"name": "Josh Downs", "team": "KC", "groups": {"receiving": {"YDS": "17", "REC": "2", "TGTS": "3"}}}}),
        }
        graded = grade_queue(theses, boxes)
        downs = next(row for row in graded if row["player"] == "Josh Downs")
        self.assertFalse(downs["graded"])
        self.assertEqual(downs["rows"][0]["match_count"], 0)

    def test_two_games_pool_and_one_game_does_not_blacklist(self):
        report = fit_error_groups({
            ("A.One", "NE", "receiving_yards"): [10.0, 30.0],
            ("B.Two", "NE", "receiving_yards"): [20.0],
        })
        self.assertEqual(report["profiles"] and len(report["profiles"]), 1)
        self.assertEqual(report["insufficient_sample"], 1)
        self.assertFalse(report["blacklist"])
        self.assertFalse(report["profiles"][0]["blacklist"])
        self.assertGreater(report["profiles"][0]["pooled_mae"], 10)
        self.assertLess(report["profiles"][0]["pooled_mae"], 30)

    def test_ambiguous_snap_name_is_withheld_and_week_14_is_excluded(self):
        rows = [
            {"team": "DET", "player": "Jameson Williams", "week": 1, "offense_pct": 0.80, "offense_snaps": 40},
            {"team": "DET", "player": "Jameson Williams", "week": 2, "offense_pct": 0.60, "offense_snaps": 30},
            {"team": "DET", "player": "Jonah Williams", "week": 1, "offense_pct": 1.0, "offense_snaps": 60},
            {"team": "SEA", "player": "Jaxon Smith-Njigba", "week": 1, "offense_pct": 0.90, "offense_snaps": 50},
            {"team": "SEA", "player": "Jaxon Smith-Njigba", "week": 14, "offense_pct": 0.10, "offense_snaps": 5},
            {"team": "SEA", "player": "Jaxon Smith-Njigba", "week": 2, "offense_pct": 0.70, "offense_snaps": 40},
        ]
        series = snap_series(rows)
        self.assertNotIn(("DET", box_key("Jameson Williams")), series)
        self.assertEqual(series[("SEA", box_key("Jaxon Smith-Njigba"))], [0.90, 0.70])

    def test_target_share_uses_the_team_total(self):
        rows = [
            {"game": "2026_01_A_B", "week": 1, "team": "SEA", "player": "J.Smith-Njigba", "amount": 8},
            {"game": "2026_01_A_B", "week": 1, "team": "SEA", "player": "K.Walker", "amount": 2},
            {"game": "2026_02_A_B", "week": 2, "team": "SEA", "player": "J.Smith-Njigba", "amount": 4},
            {"game": "2026_02_A_B", "week": 2, "team": "SEA", "player": "K.Walker", "amount": 4},
        ]
        series = share_series(rows)
        self.assertEqual(series[("SEA", thesis_key("J.Smith-Njigba"))], [0.8, 0.5])

    def test_different_passer_needs_a_real_sample(self):
        observations = [{
            "market": "receiving_yards", "player": "J.Smith-Njigba", "team": "SEA",
            "week": 11, "game_id": "2026_11_X_SEA", "point": 80, "actual": 70,
        }]
        history = {("SEA", thesis_key("J.Smith-Njigba")): [(10, "2026_10_X_SEA")]}
        passers = {("2026_10_X_SEA", "SEA"): thesis_key("S.Darnold"), ("2026_11_X_SEA", "SEA"): thesis_key("D.Lock")}
        split = qb_error_split(observations, passers, history)
        self.assertEqual(split["status"], "insufficient_sample")
        self.assertFalse(split.get("blacklist", False))