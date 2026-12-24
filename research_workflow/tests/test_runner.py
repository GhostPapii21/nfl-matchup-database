import json
import tempfile
import unittest
from pathlib import Path

from research_workflow.runner import (
    WorkflowError,
    _atomic_create,
    _validate_packet,
    execute,
)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.entry = {"game_id": "2026_13_KC_LA", "week": 13}
        self.packet = {
            "generated_utc": "2026-12-01T12:00:00Z",
            "game": {"game_id": "2026_13_KC_LA", "season": 2026, "week": 13,
                     "away": "KC", "home": "LA", "date": "2026-12-03", "kickoff_et": "20:15"},
            "sources": {"pbp": {"status": "OK", "retrieved_utc": "2026-12-01T12:01:00Z"}},
        }

    def test_accepts_packet_and_sources_before_cutoff(self):
        from datetime import datetime, timezone
        _validate_packet(self.packet, self.entry, 2026, 13,
                         datetime(2026, 12, 2, 12, tzinfo=timezone.utc))

    def test_rejects_source_after_cutoff(self):
        from datetime import datetime, timezone
        self.packet["sources"]["pbp"]["retrieved_utc"] = "2026-12-03T00:00:00Z"
        with self.assertRaises(WorkflowError) as caught:
            _validate_packet(self.packet, self.entry, 2026, 13,
                             datetime(2026, 12, 2, 12, tzinfo=timezone.utc))
        self.assertEqual(caught.exception.classification, "AS_OF_VIOLATION")

    def test_rejects_wrong_game_identity(self):
        from datetime import datetime, timezone
        self.packet["game"]["game_id"] = "2026_13_OTHER_GAME"
        with self.assertRaises(WorkflowError) as caught:
            _validate_packet(self.packet, self.entry, 2026, 13,
                             datetime(2026, 12, 2, 12, tzinfo=timezone.utc))
        self.assertEqual(caught.exception.classification, "GAME_IDENTITY_MISMATCH")


class CheckpointTests(unittest.TestCase):
    def test_immutable_checkpoint_rejects_different_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "checkpoint.json"
            _atomic_create(target, {"attempt": 1})
            _atomic_create(target, {"attempt": 1})
            with self.assertRaises(WorkflowError) as caught:
                _atomic_create(target, {"attempt": 2})
            self.assertEqual(caught.exception.classification, "CHECKPOINT_CONFLICT")


class ExecutionTests(unittest.TestCase):
    @staticmethod
    def packet(game_id, week):
        away, home = game_id.split("_")[-2:]
        return {
            "generated_utc": "2026-12-01T12:00:00Z",
            "game": {"game_id": game_id, "season": 2026, "week": week,
                     "away": away, "home": home, "date": "2026-12-03", "kickoff_et": "20:15"},
            "sources": {"pbp": {"status": "OK", "retrieved_utc": "2026-12-01T12:01:00Z"}},
            "teams": {},
        }

    def test_game_failure_isolated_and_resume_is_idempotent(self):
        from research_workflow.runner import ROOT
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            base = Path(tmp)
            packets = base / "pregame" / "packets"
            packets.mkdir(parents=True)
            game_id = "2026_13_KC_LA"
            packet_path = packets / "good.json"
            packet_path.write_text(json.dumps(self.packet(game_id, 13)))
            index = base / "index.json"
            index.write_text(json.dumps({"season": 2026, "games": [
                {"game_id": "2026_13_BAD_GAME", "week": 13,
                 "packet": str(packets / "missing.json")},
                {"game_id": game_id, "week": 13, "packet": str(packet_path)},
            ]}))
            result = execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                             index_path=index, out_dir=base / "out", max_attempts=2)
            self.assertEqual(result["games_expected"], 2)
            self.assertEqual(result["games_checkpointed"], 2)
            self.assertEqual(result["status"], "FAILED")
            by_id = {row["game_id"]: row for row in result["games"]}
            self.assertEqual(by_id["2026_13_BAD_GAME"]["classification"], "MISSING_LOCAL_INPUT")
            self.assertNotEqual(by_id[game_id]["status"], "FAILED")
            self.assertFalse(result["projection_ready"])
            self.assertFalse(result["engine_invoked"])
            same = execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                           index_path=index, out_dir=base / "out", max_attempts=2)
            self.assertEqual(same, result)

    def test_partial_checkpoint_requires_resume_then_finalizes(self):
        from research_workflow.runner import ROOT
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            base = Path(tmp)
            packet_path = base / "packet.json"
            packet_path.write_text(json.dumps(self.packet("2026_13_KC_LA", 13)))
            index = base / "index.json"
            index.write_text(json.dumps({"season": 2026, "games": [
                {"game_id": "2026_13_KC_LA", "week": 13, "packet": str(packet_path)}
            ]}))
            out = base / "out"
            first = execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                            index_path=index, out_dir=out)
            final = out / first["run_id"] / "result.json"
            final.unlink()  # Simulate interruption after the immutable game checkpoint.
            with self.assertRaises(WorkflowError) as caught:
                execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                        index_path=index, out_dir=out)
            self.assertEqual(caught.exception.classification, "RESUME_REQUIRED")
            resumed = execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                              index_path=index, out_dir=out, resume=True)
            self.assertEqual(resumed, first)
            self.assertTrue(final.exists())


class EngineTests(unittest.TestCase):
    def test_a_named_engine_with_trials_is_recorded_and_a_missing_recall_is_not(self):
        import numpy as np
        from research_workflow.runner import ROOT

        def numpy_test_double(packet):
            draws = np.random.default_rng(3).normal(50, 12, size=200)
            return {"engine_id": "numpy-test-double", "trials": int(draws.size), "seed": 3,
                    "mean": float(draws.mean())}

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            base = Path(tmp)
            packet = ExecutionTests.packet("2026_13_KC_LA", 13)
            packet["lesson_recall"] = {"recall_id": "recall-1", "recalled_at": "2026-12-01T11:00:00Z"}
            packet_path = base / "packet.json"
            packet_path.write_text(json.dumps(packet))
            index = base / "index.json"
            index.write_text(json.dumps({"season": 2026, "games": [
                {"game_id": "2026_13_KC_LA", "week": 13, "packet": str(packet_path)}
            ]}))
            result = execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                             index_path=index, out_dir=base / "out",
                             engine=numpy_test_double, require_engine=True)
            self.assertTrue(result["engine_invoked"])
            self.assertEqual(result["games"][0]["engine"]["trials"], 200)
            self.assertEqual(result["games"][0]["engine"]["engine_id"], "numpy-test-double")
            self.assertFalse(result["projection_ready"])

            bare = ExecutionTests.packet("2026_13_BUF_NE", 13)
            bare_path = base / "bare.json"
            bare_path.write_text(json.dumps(bare))
            bare_index = base / "bare-index.json"
            bare_index.write_text(json.dumps({"season": 2026, "games": [
                {"game_id": "2026_13_BUF_NE", "week": 13, "packet": str(bare_path)}
            ]}))
            blocked = execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                              index_path=bare_index, out_dir=base / "blocked",
                              engine=numpy_test_double, require_engine=True)
            self.assertFalse(blocked["engine_invoked"])
            self.assertEqual(blocked["games"][0]["classification"], "MISSING_LESSON_RECALL")


if __name__ == "__main__":
    unittest.main()
