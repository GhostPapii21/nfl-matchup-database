import gzip
import json
import tempfile
import unittest
from pathlib import Path

from engines.learning_quarantine import load_prompt
from engines.sunday_breakdown import _read_json, _style_matchup


class SundayStyleIntegrationTests(unittest.TestCase):
    def test_style_is_explanatory_and_never_adjusts_projection(self):
        doc = {
            "season": 2026, "week_start": 1, "week_end": 13, "source_sha256": "abc",
            "teams": {
                "AAA": {"offense": {"games": 10, "pass_rate": .6, "neutral_pass_rate": .55, "shotgun_dropback_rate": .8,
                                     "under_center_dropback_rate": .2, "pass_location_attempt_share": {"middle": .4},
                                     "pass_depth_attempt_share": {"short": .7}, "script": {}, "explosive_pass_20plus": {"per_pass_play": .1},
                                     "explosive_rush_10plus": {"per_rush_play": .08}, "not_measured": {"play_action": "missing"}},
                          "quarterbacks": [], "running_backs": [], "receivers": [], "receiver_duos": []},
                "BBB": {"defense": {"games": 10, "pass_yards_allowed_per_game": 200, "rush_yards_allowed_per_game": 100,
                                     "pass_location_target_record_share": {}, "run_lane_yards_allowed": {}, "positional_receiving_allowed": {},
                                     "explosive_pass_20plus": {"per_pass_play": .11}, "explosive_rush_10plus": {"per_rush_play": .09},
                                     "sacks_per_dropback_faced": .06, "qb_hits_recorded": 4, "blitz_rate": None,
                                     "blitz_rate_note": "unavailable", "pressure_note": "unavailable", "coverage_note": "unavailable"}},
            },
        }
        view = _style_matchup(doc, "AAA", "BBB")
        self.assertEqual(view["status"], "descriptive_only")
        self.assertEqual(view["projection_effect"], "none")
        self.assertEqual(view["offense"]["shotgun_dropback_rate"], .8)
        self.assertEqual(view["opposing_defense"]["pass_yards_allowed_per_game"], 200)
        self.assertIn("not player-level assignments", view["interpretation_guard"])

    def test_missing_style_is_not_silently_replaced(self):
        view = _style_matchup(None, "AAA", "BBB")
        self.assertEqual(view["status"], "unavailable")
        self.assertEqual(view["projection_effect"], "none")

    def test_schedule_aliases_resolve_to_source_team_ids(self):
        doc = {"season": 2026, "week_start": 1, "week_end": 13, "teams": {
            "WAS": {"offense": {}, "quarterbacks": [], "running_backs": [], "receivers": [], "receiver_duos": []},
            "LA": {"defense": {}},
        }}
        view = _style_matchup(doc, "WSH", "LAR")
        self.assertEqual(view["status"], "descriptive_only")
        self.assertEqual(view["offense"]["source_team_id"], "WAS")

    def test_gzipped_profile_is_read_as_json(self):
        expected = {"teams": {"AAA": {"offense": {}}}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "style.json.gz"
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                json.dump(expected, handle)
            self.assertEqual(_read_json(path), expected)

    def test_original_sunday_lesson_prompt_is_available(self):
        prompt = load_prompt()
        self.assertEqual(prompt["bytes"], len(Path(prompt["path"]).read_bytes()))
        self.assertFalse(prompt["projection_ready"])


if __name__ == "__main__":
    unittest.main()
