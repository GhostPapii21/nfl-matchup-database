"""The optional census validates source bytes and cannot affect normal reads."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dashboard import brief


class BreakoutBriefTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.gid = "2026_13_AAA_BBB"
        self.packet = root / "pregame" / "packets" / self.gid / "packet.json"
        self.packet.parent.mkdir(parents=True)
        self.packet.write_bytes(b'{"pinned":"fixture"}')
        board = root / "dashboard" / "data" / f"{self.gid}.json"
        board.parent.mkdir(parents=True)
        board.write_text(json.dumps({"game": {"away":"AAA","home":"BBB","season":2026,
            "date":"2026-12-03","kickoff_et":"20:00","roof":"dome"}, "sides": {}, "weather":{"roof":"dome"}}))
        self.side = root / "sidecar.json"
        self.doc = {"game_id": self.gid, "schema": "nfl-sunday-breakout-sidecar/1",
            "research_only": True, "forecast_changed": False, "projection_ready": False,
            "status": "RESEARCH_PARTIAL", "census_verified": True,
            "packet_sha256": hashlib.sha256(self.packet.read_bytes()).hexdigest(),
            "census": [{"team": team,"player_id":f"id{i}","player":f"Player {i}",
                "availability":"unknown","role_status":"unverified","position":"WR"}
                for team, indexes in (("AAA", range(13)), ("BBB", range(13,26))) for i in indexes]}
        ptr = patch.object(brief, "ROOT", root)
        ptr.start()
        self.addCleanup(ptr.stop)

    def invoke(self, **options):
        self.side.write_text(json.dumps(self.doc))
        kwargs = {"breakout_board": self.side,
                  "breakout_board_sha256": hashlib.sha256(self.side.read_bytes()).hexdigest()} | options
        return brief.build(self.gid, offline=True, inactive={}, **kwargs)

    def test_render_every_row_separately_while_retaining_normal_output(self):
        plain = brief.build(self.gid, offline=True, inactive={})
        out = self.invoke()
        md = brief.to_md(out)
        self.assertIn("Player 25", md)
        self.assertEqual(len(out.pop("breakout_observations")["census"]), 26)
        out["made_utc"] = plain["made_utc"]
        self.assertEqual(out, plain)
        self.assertTrue(md.startswith(brief.to_md(plain)))

    def test_packet_or_sidecar_mismatch_refused(self):
        with self.assertRaisesRegex(ValueError, "size or SHA-256 mismatch"):
            self.invoke(breakout_board_sha256="0"*64)
        self.packet.write_bytes(b'{"changed":"fixture"}')
        with self.assertRaisesRegex(ValueError, "current packet SHA-256"):
            self.invoke()

    def test_wrong_game_refused(self):
        self.doc["game_id"] = "2026_13_BBB_AAA"
        with self.assertRaisesRegex(ValueError, "same-game"):
            self.invoke()

    def test_refused_outcome_never_renders_partial_census(self):
        self.doc["status"] = "REFUSED"
        self.assertEqual(len(self.invoke()["breakout_observations"]["census"]), 26)
        self.doc["census_verified"] = False
        self.assertEqual(self.invoke()["breakout_observations"]["census"], [])

    def test_verified_team_numeric_fields_keep_unavailable_unknown_and_do_not_rank(self):
        rows = self.doc["census"]
        rows[1]["availability"] = "unavailable"
        tail = {"probability": 0.5, "n": 100, "basis": "SAME_SERIES_EMPIRICAL_DRAWS"}
        outputs = [{"game_id": self.gid, "team": "AAA", "player_id": x["player_id"],
                    "availability": x["availability"], "research_only": True, "projection_ready": False,
                    "status": "CANDIDATE", "method": "joint", "scenario": "shell",
                    "rec_yds": {"expected": 48, "p90": 65, "p95": 90,
                                "thresholds_at_least": {"60": tail}}}
                   for x in rows[:13]]
        self.doc["team_results"] = {"AAA": {"status": "RESEARCH_EXECUTED", "breakout_board": {
            "schema": "sim-v7-breakout-board/1", "research_only": True, "projection_ready": False,
            "census_count": 13, "rows": outputs}}}
        out = self.invoke()
        census = out["breakout_observations"]["census"]
        self.assertEqual(census[0]["cases"][0]["rec_yds"]["expected"], 48)
        self.assertEqual(census[0]["cases"][0]["rec_yds"]["thresholds_at_least"]["60"], tail)
        self.assertIsNone(census[1]["cases"][0]["rec_yds"]["expected"])
        self.assertIsNone(census[-1]["cases"][0]["targets"]["expected"])
        self.assertIn("48.00 | 65.00 | 90.00 | 50%", brief.to_md(out))
        self.assertEqual(out["picks"], [])
        outputs.pop()
        with self.assertRaisesRegex(ValueError, "full census"):
            self.invoke()
