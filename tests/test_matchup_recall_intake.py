"""Regression tests for time-bounded research intake in pregame recall."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from engines import matchup_recall as recall


class IntakeChronologyTests(unittest.TestCase):
    def test_filters_by_availability_and_source_cutoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            intake = root / "intake"
            intake.mkdir()
            def save(name, data):
                (intake / name).write_text(json.dumps(data))
            save("early.json", {
                "created_at_utc": "2026-12-01T12:00:00Z",
                "notes": [
                    {"teams": ["SF"], "claim": "eligible"},
                    {"teams": ["SF"], "claim": "late", "available_at": "2026-12-18T01:16:00Z"},
                    {"teams": ["SF"], "claim": "future source", "source_cutoff_utc": "2026-12-18T01:16:00Z"},
                    {"teams": ["SF"], "claim": "equal", "available_at": "2026-12-17T20:15:00-05:00"},
                    {"teams": ["SF"], "claim": "naive", "available_at": "2026-12-01T12:00:00"},
                    {"teams": ["DAL"], "claim": "unrelated"},
                ],
            })
            save("missing.json", {"notes": [{"teams": ["SF"], "claim": "unknown"}]})
            cutoff = "2026-12-18T01:15:00Z"
            with patch.object(recall, "ROOT", root), patch.object(recall, "INTAKE", intake):
                self.assertEqual([n["claim"] for n in recall.intake_notes(["SF"], cutoff)], ["eligible"])
                self.assertEqual(recall.intake_notes(["SF"]), [])

    def test_schedule_kickoff_converts_eastern_time(self):
        self.assertEqual(
            recall.kickoff_from_schedule({"gameday": "2026-12-17", "gametime": "20:15"}),
            datetime(2026, 12, 18, 1, 15, tzinfo=timezone.utc),
        )
        with self.assertRaises(ValueError):
            recall.kickoff_from_schedule({"gameday": "2026-12-17", "gametime": ""})
        with self.assertRaises(ValueError):
            recall.kickoff_from_schedule(None)


if __name__ == "__main__":
    unittest.main()
