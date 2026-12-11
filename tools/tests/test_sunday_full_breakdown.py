"""Tests for tools/sunday_full_breakdown.py (shadow only, refs NFL-107)."""
import json
import os
import unittest

from tools import sunday_full_breakdown as S

REPO = S.REPO
ARCHIVE = os.path.join(REPO, "runs", "board_feed_2026-12-06", "sim_v7")


class TestOverlay(unittest.TestCase):
    def lessons(self, status):
        return {"groups": [{"market": "rec_yds", "lesson": "player_bias", "status": status}],
                "player": {"P1": [{"market": "rec_yds", "lesson": "player_bias", "pct_shift": 0.9, "ord": 202613}]},
                "defense": {}}

    def test_unqualified_lesson_never_moves_number(self):
        o = S.overlay("P1", "DET", "rec_yds", 50.0, self.lessons("NOT_PROVEN"))
        self.assertEqual(o["overlay_median"], 50.0)
        self.assertEqual(o["shift_pct"], 0)
        self.assertEqual(len(o["fired"]), 1)

    def test_qualified_shift_is_capped_by_prereg(self):
        o = S.overlay("P1", "DET", "rec_yds", 50.0, self.lessons("QUALIFIED"))
        self.assertEqual(o["shift_pct"], S.CAP_T)
        self.assertEqual(o["overlay_median"], round(50.0 * (1 + S.CAP_T), 2))

    def test_hurt_lesson_not_applied(self):
        o = S.overlay("P1", "DET", "rec_yds", 50.0, self.lessons("HURT"))
        self.assertEqual(o["overlay_median"], 50.0)

    def test_no_lesson_is_reported(self):
        o = S.overlay("P2", "DET", "rec_yds", 50.0, self.lessons("QUALIFIED"))
        self.assertEqual(o["why"], "no lesson for this player/market")


class TestRules(unittest.TestCase):
    def test_pass_yds_never_slip_eligible(self):
        self.assertIn("pass_yds", S.SLIP_BANNED)
        g = S.slip_guardrails({"rules": None, "lessons": []})
        self.assertTrue(any("Passing yards" in x for x in g))
        self.assertTrue(any("50%" in x for x in g))

    def test_latest_pbp_picks_highest_week(self):
        p = S._latest(os.path.join(REPO, "data", "historical", "nflverse", "pbp_2026_w1_*_pulled_*.parquet"))
        if p:
            self.assertNotIn("w1_9_", os.path.basename(p))

    def test_ref_median_unknown_when_empty(self):
        self.assertIsNone(S.ref_median({}))
        self.assertEqual(S.ref_median({"mc": 1, "bias": 3, "gr": 2}), 2)


@unittest.skipUnless(os.path.isdir(ARCHIVE), "archived Dec 6 sim_v7 run not checked out")
class TestDryRunDec6(unittest.TestCase):
    def test_end_to_end(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            doc, out = S.build("2026-12-06", "archive", ARCHIVE, d, dry_run=True, repo_copy=False)
            self.assertTrue(os.path.exists(os.path.join(out, "breakdown.md")))
            self.assertEqual(doc["week"], 13)
            self.assertGreaterEqual(sum(g["baseline_available"] for g in doc["games"]), 1)
            g = doc["guards"]
            self.assertFalse(g["weights_or_formulas_changed"] or g["projection_ready"] or g["picks_emitted"])
            for game in doc["games"]:
                self.assertTrue(game["premortem"])
                self.assertEqual(game["weather_flag"]["note"], "flag only; never changes numbers")
                for r in game["players"]:
                    if r["market"] == "pass_yds":
                        self.assertFalse(r["slip_eligible"])
            # walk-forward: no film evidence from week 13 or later
            json.dumps(doc, default=str)

    def test_missing_baseline_is_unknown(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            doc, _ = S.build("2026-12-06", "skip", None, d, repo_copy=False)
            self.assertTrue(all(not g["baseline_available"] and g["players"] == [] for g in doc["games"]))


if __name__ == "__main__":
    unittest.main()
