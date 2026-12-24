"""Regression checks for aware, strictly pregame timestamps."""
import unittest

from sunday.decision.board import build_board
from test_sunday_decision_board import _packet, _thesis, _line


class QuoteTimestampTests(unittest.TestCase):
    def test_invalid_or_unverified_timestamp_never_promotes(self):
        for stamp, kickoff in [
            (None, "2026-11-27T20:00:00Z"),
            ("garbage", "2026-11-27T20:00:00Z"),
            ("2026-11-27T04:26:21", "2026-11-27T20:00:00Z"),
            ("2026-11-27T04:26:21Z", None),
            ("2026-11-27T04:26:21Z", "invalid"),
            ("2026-11-27T15:00:00-05:00", "2026-11-27T20:00:00Z"),
            ("2026-11-27T15:01:00-05:00", "2026-11-27T20:00:00Z"),
        ]:
            with self.subTest(stamp=stamp, kickoff=kickoff):
                report = build_board(_packet(_thesis(), lines=[_line(timestamp_utc=stamp)], kickoff_utc=kickoff))
                self.assertFalse(report["board"]["strong_reads"])
                self.assertFalse(report["board"]["soft_leans"])
                self.assertIsNone(report["market_snapshots"][0]["snapshots"][0]["edge"])

    def test_offset_before_kickoff(self):
        report = build_board(_packet(_thesis(), lines=[_line(timestamp_utc="2026-11-27T21:00:00+02:00")]))
        self.assertEqual(len(report["board"]["strong_reads"]), 1)
        self.assertFalse(report["projection_ready"])
