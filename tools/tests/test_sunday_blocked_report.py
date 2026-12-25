"""Regression for the Render refusal-path Markdown crash on Dec 24."""
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import sunday_full_breakdown as S


class TestBlockedReport(unittest.TestCase):
    def test_cli_blocked_gate_still_writes_reports_and_fails_closed(self):
        game_id = "2026_16_HOU_PHI"
        date = "2026-12-24"
        game = {"game_id": game_id, "path": "synthetic.json",
                "board": {"game": {"home": "PHI", "away": "HOU", "season": 2026,
                                   "week": 16, "date": date}}}
        lessons = {"notes": [], "loader": None, "groups": [], "player": {},
                   "defense": {}, "registry_count": 0, "film": {}, "external": []}
        slip = {"notes": [], "rules": None, "lessons": []}
        gate = types.ModuleType("tools.dual_board_gate")
        gate.prepare = lambda *args, **kwargs: {
            "simulation_ready": False, "research_complete": False,
            "issues": ["TEST_MISSING_EVIDENCE"]}
        gate.native_acceptance = lambda *args: {"accepted": False}
        spatial = types.ModuleType("tools.spatial_v4_gate")
        spatial.load_index = lambda *args: ({}, [])
        with tempfile.TemporaryDirectory() as out, patch.dict(
                "sys.modules", {"tools.dual_board_gate": gate, "tools.spatial_v4_gate": spatial}), \
                patch.object(S, "find_slate", return_value=[game]), \
                patch.object(S, "inventory_layers", return_value={}), \
                patch.object(S, "load_projection_lessons", return_value=lessons), \
                patch.object(S, "load_slip_lessons", return_value=slip), \
                patch.object(S.subprocess, "run") as process:
            rc = S.main(["--date", date, "--out-root", out, "--no-repo-copy"])
            self.assertEqual(rc, 4)
            process.assert_not_called()
            root = Path(out) / f"{date}-SUNDAY"
            doc = json.loads((root / "breakdown.json").read_text())
            self.assertFalse(doc["projection_ready"])
            self.assertFalse(doc["breakdown_complete"])
            self.assertFalse(doc["games"][0]["simulation_acceptance"]["accepted"])
            self.assertEqual(doc["baseline_log"][0]["rc"], 4)
            self.assertIsNone(doc["baseline_log"][0].get("secs"))
            md = (root / "breakdown.md").read_text()
            self.assertIn("Blocked by dual-board evidence gate", md)
            self.assertIn("duration=unreported", md)
            self.assertTrue((root / "layers.json").exists())

            # Older blocked rows can be rendered, and actual measured duration is preserved.
            doc["baseline_log"] = [
                {"game_id": game_id, "rc": 4, "tail": ["Legacy refusal"]},
                {"game_id": "NULL", "rc": 4, "secs": None, "tail": ["Null duration"]},
                {"game_id": "ZERO", "rc": 0, "secs": 0, "tail": []},
                {"game_id": "TEST", "rc": 0, "secs": 1.2, "tail": []},
            ]
            rendered = S.render_md(doc)
            self.assertEqual(rendered.count("rc 4; duration=unreported"), 2)
            self.assertIn("ZERO: rc 0; duration=0s", rendered)
            self.assertIn("TEST: rc 0; duration=1.2s", rendered)
