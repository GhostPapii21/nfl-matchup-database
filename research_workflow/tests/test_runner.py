import json
import tempfile
from unittest.mock import patch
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


    def test_rejects_packet_when_as_of_equals_kickoff(self):
        from datetime import datetime, timezone
        with self.assertRaises(WorkflowError) as caught:
            _validate_packet(self.packet, self.entry, 2026, 13,
                             datetime(2026, 12, 4, 1, 15, tzinfo=timezone.utc))
        self.assertEqual(caught.exception.classification, "KICKOFF_PASSED")

    def test_rejects_mismatched_packet_index_kickoff(self):
        from datetime import datetime, timezone
        self.entry["kickoff_et"] = "21:00"
        with self.assertRaises(WorkflowError) as caught:
            _validate_packet(self.packet, self.entry, 2026, 13,
                             datetime(2026, 12, 2, 12, tzinfo=timezone.utc))
        self.assertEqual(caught.exception.classification, "GAME_IDENTITY_MISMATCH")

    def test_rejects_result_in_nominally_pregame_packet(self):
        from datetime import datetime, timezone
        self.packet["result"] = {"away": 10, "home": 3}
        with self.assertRaises(WorkflowError) as caught:
            _validate_packet(self.packet, self.entry, 2026, 13,
                             datetime(2026, 12, 2, 12, tzinfo=timezone.utc))
        self.assertEqual(caught.exception.classification, "POSTGAME_PAYLOAD")


class CheckpointTests(unittest.TestCase):
    def test_fingerprint_includes_packet_and_rain_inputs(self):
        from research_workflow import runner
        fingerprints = runner._source_fingerprint()
        for name in ("pregame/packet.py", "pregame/rain_model.py", "research/weather/rain_effects.json"):
            self.assertEqual(len(fingerprints[name]), 64)

    def test_immutable_checkpoint_rejects_different_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "checkpoint.json"
            _atomic_create(target, {"attempt": 1})
            _atomic_create(target, {"attempt": 1})
            with self.assertRaises(WorkflowError) as caught:
                _atomic_create(target, {"attempt": 2})
            self.assertEqual(caught.exception.classification, "CHECKPOINT_CONFLICT")


    def test_rejects_oversize_json_before_parse(self):
        from research_workflow import runner
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "input.json"
            target.write_bytes(b" " * 128)
            with patch.object(runner, "MAX_JSON_BYTES", 64):
                with self.assertRaises(WorkflowError) as caught:
                    runner._load_json(target, "BAD_INPUT")
            self.assertEqual(caught.exception.classification, "INPUT_SIZE_LIMIT")

    def test_conflicting_concurrent_lease_is_bounded(self):
        from research_workflow import runner
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".lock"
            with path.open("a+") as first, path.open("a+") as second:
                runner._lock_until(first, seconds=0)
                with self.assertRaises(WorkflowError) as caught:
                    runner._lock_until(second, seconds=0)
            self.assertEqual(caught.exception.classification, "RUN_BUSY")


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


    def test_run_id_includes_retry_budget_and_completed_result_is_checked(self):
        from research_workflow.runner import ROOT
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            base = Path(tmp)
            game_id = "2026_13_KC_LA"
            packet = base / "packet.json"
            packet.write_text(json.dumps(self.packet(game_id, 13)))
            index = base / "index.json"
            index.write_text(json.dumps({"season": 2026, "games": [
                {"game_id": game_id, "week": 13, "packet": str(packet)},
            ]}))
            kw = dict(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                      index_path=index, out_dir=base / "out")
            first = execute(**kw, max_attempts=1)
            other = execute(**kw, max_attempts=2)
            self.assertNotEqual(first["run_id"], other["run_id"])
            final = kw["out_dir"] / first["run_id"] / "result.json"
            result = json.loads(final.read_text())
            result["projection_ready"] = True
            final.write_text(json.dumps(result))
            with self.assertRaises(WorkflowError) as caught:
                execute(**kw, max_attempts=1)
            self.assertEqual(caught.exception.classification, "CHECKPOINT_CORRUPT")

    def test_rejects_duplicate_or_noncanonical_index_before_creating_run(self):
        from research_workflow.runner import ROOT
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            base = Path(tmp)
            index = base / "index.json"
            for ids, classification in ((["../../outside"], "SCHEMA_MISMATCH"),
                                        (["2026_13_KC_LA"] * 2, "DUPLICATE_GAME_ID")):
                with self.subTest(ids=ids):
                    index.write_text(json.dumps({"season": 2026, "games": [
                        {"game_id": gid, "week": 13, "packet": "unused"} for gid in ids
                    ]}))
                    with self.assertRaises(WorkflowError) as caught:
                        execute(season=2026, week=13, as_of_text="2026-12-02T12:00:00Z",
                                index_path=index, out_dir=base / "out")
                    self.assertEqual(caught.exception.classification, classification)
                    self.assertFalse((base / "out").exists())


if __name__ == "__main__":
    unittest.main()
