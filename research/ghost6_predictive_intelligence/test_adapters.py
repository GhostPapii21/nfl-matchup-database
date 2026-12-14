import json
import tempfile
import unittest
from pathlib import Path

from adapters import (
    adapt_grading_row, learning_handoff, project_back, project_quarterback,
    registered_challengers, reliability_profile,
)


def row(**overrides):
    base = {
        "game_id": "2026_11_PIT_PHI",
        "kind": "player_projection",
        "market_key": "receiving_yards|D.Metcalf",
        "market_type": "receiving_yards",
        "player": "D.Metcalf",
        "player_match": "1 roster match",
        "kickoff_utc": "2026-11-22T18:00:00+00:00",
        "result": None,
        "projection": {
            "kind": "baseline_weighted_mean",
            "pulled_utc": "2026-11-22T12:06:50+00:00",
            "source": "packet.json#matchup.player_baselines",
            "value": 54.4,
            "p50": 47.4,
        },
        "actual": {"value": 40, "source": "nflverse"},
        "model_prob": {"value": "unknown", "source": "unknown"},
        "packet": {"source": "packet.json", "generated_utc": "2026-11-22T12:06:50+00:00"},
    }
    base.update(overrides)
    return base


class AdapterTests(unittest.TestCase):
    def test_unknown_probability_is_not_used(self):
        adapted = adapt_grading_row(row(), "grading/results/x.jsonl", 1)
        self.assertTrue(adapted["accepted"])
        self.assertIsNone(adapted["forecast"]["probability"])
        self.assertEqual(adapted["forecast"]["engine_id"], "baseline_weighted_mean")
        self.assertNotIn("monte_carlo", adapted["forecast"]["engine_id"])

    def test_post_kickoff_and_unknown_actual_are_rejected(self):
        late = adapt_grading_row(row(projection={"kind": "baseline_weighted_mean", "pulled_utc": "2026-11-22T18:00:00+00:00", "value": 1}), "f.jsonl", 2)
        self.assertFalse(late["accepted"])
        self.assertIn("post_kickoff", late["reasons"])
        self.assertTrue(late["id"].startswith("f.jsonl:2:"))
        unknown = adapt_grading_row(row(actual={"value": "unknown"}), "f.jsonl", 3)
        self.assertIn("actual_missing", unknown["reasons"])

    def test_ambiguous_player_and_unmapped_market(self):
        ambiguous = adapt_grading_row(row(player_match="2 roster matches for 'A.St. Brown' on DET"), "f.jsonl", 4)
        self.assertIn("ambiguous_player", ambiguous["reasons"])
        targets = adapt_grading_row(row(market_type="targets"), "f.jsonl", 5)
        self.assertIn("market_not_in_decision_contract", targets["reasons"])

    def test_projectors_do_not_fill_averages(self):
        quarterback = project_quarterback({"dropbacks": 35, "attempts": None, "completion_rate": 0.65, "sack_rate": 0.07, "scramble_rate": 0.05, "designed_rush_rate": 0.02})
        self.assertEqual(quarterback["status"], "incomplete")
        self.assertIsNone(quarterback["mean"])
        back = project_back({"team_rush_opportunities": 25, "carry_share": 0.6, "yards_per_carry": 4.5, "route_participation": 0.4, "targets_per_route": 0.2, "yards_per_target": 6})
        self.assertEqual(back["status"], "incomplete")
        self.assertIsNone(back["mean"])
        self.assertAlmostEqual(back["rush_mean"], 67.5)

    def test_reliability_learning_and_challengers_stay_unclaimed(self):
        profile = reliability_profile({})
        self.assertEqual(profile["status"], "incomplete")
        self.assertFalse(profile["blacklist"])
        handoff = learning_handoff({"game_id": "g", "forecast_id": "f", "classification": None, "actual": 1, "provenance": {}})
        self.assertFalse(handoff["submitted"])
        self.assertIsNone(handoff["lesson_id"])
        self.assertIn("classification", handoff["missing"])
        challengers = registered_challengers()
        self.assertEqual(len(challengers), 10)
        self.assertTrue(all(row["evaluated"] is False and row["recommendation"] is None for row in challengers))

    def test_replay_module_imports(self):
        import replay
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "grading" / "results").mkdir(parents=True)
            (root / "snapshots").mkdir()
            (root / "grading" / "results" / "2026_11_X.jsonl").write_text(json.dumps(row()) + "\n")
            report = replay.build_report(root)
        self.assertEqual(report["rows_scored"], 1)
        self.assertEqual(report["fixture_rows_scored"], 0)
        self.assertEqual(report["player_points"]["by_market"]["receiving_yards"]["n"], 1)
        self.assertIsNone(report["player_points"]["by_market"]["receiving_yards"]["crps"])
        self.assertFalse(report["production_ready"])
        self.assertEqual(report["learning"]["submitted"], 0)


if __name__ == "__main__":
    unittest.main()
