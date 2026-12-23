"""Synthetic inputs test contract and chronology, not historical forecast claims."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from ghost6.core import Ghost6Error, iso, utcnow
from ghost6.dual_board_learning import *
from ghost6.intake import external_lessons_for
from ghost6.memory import MemoryStore


def serial(d):
    raw = json.dumps(d, sort_keys=True).encode()
    return raw, hashlib.sha256(raw).hexdigest()


class DualBoardLearningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.tmp.name) / "state", writer="test")
        game = {"game_id": "2025_01_HOU_PHI", "away":"HOU", "home":"PHI", "season":2025, "week":1,
                "kickoff_utc":"2025-09-07T18:00:00Z"}
        self.pre = {**game, "schema":SCHEMA, "evidence_cutoff_utc":"2025-09-07T15:00:00Z",
                    "renderer_versions":VERSIONS.copy(), "forecasts":{"00-1234567":{"team":"HOU","metrics":{"carries":12, "rush_yds":60,"targets":None}}}}
        self.final = {**game, "schema":ACTUAL_SCHEMA, "status":"final",
                      "players":{"00-1234567":{"team":"HOU","metrics":{"carries":15,"rush_yds":50,"targets":2}}}}
    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()
    def ingest(self, **overrides):
        pre, psha = serial(self.pre)
        actual, asha = serial(self.final)
        args = dict(pregame_bytes=pre, pregame_sha256=psha, pregame_published_at="2025-09-07T16:00:00Z",
                    actual_bytes=actual, actual_sha256=asha, actual_published_at="2025-09-07T22:00:00Z",
                    source_ref="https://example.invalid/official-test-fixture")
        args.update(overrides)
        return ingest_postgame(self.store, **args)
    def test_pair_idempotent_and_preserved(self):
        before = serial(self.pre)
        result = self.ingest()
        self.assertEqual(result["paired_players"], 1)
        self.assertEqual(result["created"], 4)
        self.assertEqual(self.ingest()["created"], 0)
        self.assertEqual(before, serial(self.pre))
        f = self.store.query("dual_board_pregame")[0]["body"]["payload"]
        self.assertEqual(f, self.pre)
        c = self.store.query("dual_board_comparison")[0]["body"]["comparisons"][0]["comparisons"]
        self.assertEqual(c["rush_yds"]["error"], -10)
        self.assertNotIn("targets", c)
        self.assertTrue(self.store.verify()["ok"])
    def test_no_leakage_and_recall(self):
        self.ingest()
        self.assertFalse(external_lessons_for(self.store, ["HOU"], "2025-09-07T23:00:00Z"))
        from datetime import timedelta
        future = iso(utcnow() + timedelta(days=1))
        rows = external_lessons_for(self.store, ["HOU"], future)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["body"]["numeric_weight"], 0)
        self.assertFalse(external_lessons_for(self.store, ["PHI"], future))
    def test_bad_hash_or_clock_fails_without_writes(self):
        for kwargs in [{"actual_sha256":"bad"}, {"pregame_published_at":"2025-09-07T18:00:00Z"}, {"actual_published_at":"2025-09-07T17:00:00Z"}]:
            with self.assertRaises(Ghost6Error):
                self.ingest(**kwargs)
        self.assertEqual(self.store.counts(), {})
    def test_bad_player_and_wrong_game_fails(self):
        row = self.final["players"].pop("00-1234567")
        self.final["players"]["name"] = row
        with self.assertRaises(Ghost6Error):
            self.ingest()
        self.final["players"] = {"00-1234567":row}
        self.final["home"] = "BUF"
        with self.assertRaises(Ghost6Error):
            self.ingest()
    def test_missing_original_not_graded(self):
        self.pre.pop("forecasts")
        result = self.ingest()
        self.assertEqual(result["paired_players"], 0)
        self.assertFalse(self.store.query("external_lesson"))
        self.assertTrue(result["evidence_gaps"])
    def test_bad_renderer_and_nonfinal_rejected(self):
        self.pre["renderer_versions"]["rushing"] = "wrong"
        with self.assertRaises(Ghost6Error):
            self.ingest()
        self.pre["renderer_versions"] = VERSIONS.copy()
        self.final["status"] = "live"
        with self.assertRaises(Ghost6Error):
            self.ingest()
    def test_bad_spatial_accounting_rejected(self):
        for x in ("le","lt","lg","mid","rg","rt","re","unknown"):
            self.final["players"]["00-1234567"]["metrics"]["rush_lane_"+x] = 0
        with self.assertRaises(Ghost6Error):
            self.ingest()
