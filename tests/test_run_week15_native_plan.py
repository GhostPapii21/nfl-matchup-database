import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from tools.run_week15_native_plan import dispatch, load_plan, timestamp

GAME = "2026_15_BAL_PIT"
CLOCK = "2026-12-20T17:00:00Z"


class TestNativePlan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.src = self.tmp / "code"
        boards = self.src / "dashboard" / "data"
        boards.mkdir(parents=True)
        board = boards / (GAME + ".json")
        board.write_bytes(b'{}')
        self.g = {"game": GAME, "kickoff_utc": "2026-12-20T18:00:00Z",
                  "forecast_at": CLOCK, "cutoff": "2026-12-20", "n": 100000,
                  "timeout_seconds": 300, "board_sha256": hashlib.sha256(b"{}").hexdigest()}

    def test_refuses_after_safety_reserve(self):
        g = {**self.g, "kickoff_utc": "2026-12-20T17:04:00Z"}
        r = dispatch([g], self.tmp / "results", self.src,
                     invoke=lambda *a, **k: self.fail("called after deadline"), clock=lambda: timestamp(CLOCK))
        self.assertEqual(r["games"][0]["status"], "REFUSED")

    def test_green_process_without_artifact_does_not_pass(self):
        def fake(args, **kwargs):
            self.assertEqual(args[:4], ["timeout", "--signal=TERM", "--kill-after=5s", "300"])
            return SimpleNamespace(returncode=0)
        r = dispatch([self.g], self.tmp / "results", self.src, invoke=fake, clock=lambda: timestamp(CLOCK))
        self.assertEqual(r["games"][0]["status"], "REFUSED")
        self.assertIn("no receipt", r["games"][0]["reason"])

    def test_source_board_tampering_prevents_engine(self):
        (self.src / f"dashboard/data/{GAME}.json").write_text('{"changed":true}')
        r = dispatch([self.g], self.tmp / "results", self.src,
                     invoke=lambda *a, **k: self.fail("called with changed board"), clock=lambda: timestamp(CLOCK))
        self.assertEqual(r["games"][0]["status"], "REFUSED")

    def test_wrong_game_cannot_claim_acceptance_even_with_green_exit(self):
        report = {"game_id": "2026_15_NO_TB", "schema": "nfl-week15-native-orchestration/1",
                  "accepted": True}
        result = self.dispatch_receipt(report)
        self.assertFalse(result.get("accepted", False))
        self.assertIn("schema or game mismatch", result["reason"])

    def test_child_cannot_claim_acceptance_without_hashed_artifacts(self):
        from tools.week15_native_sim import PRIMARY, SCHEMA, SUFFIX
        report = {"game_id": GAME, "schema": SCHEMA, "accepted": True,
                  "trials_requested": 100000, "completed_before_kickoff": True,
                  "forecast_at": self.g["forecast_at"], "kickoff_utc": self.g["kickoff_utc"],
                  "board_sha256": self.g["board_sha256"], "research_only": True, "projection_ready": False,
                  "stages": {name: {"status": "EXECUTED", "recall_verified": True,
                                    "path": f"{GAME}/{name}.json", "sha256": hashlib.sha256(b"{}").hexdigest()}
                             for name in SUFFIX},
                  "ghost6_recall": {"status": "VERIFIED", "path": f"{GAME}/recall.json",
                                    "sha256": hashlib.sha256(b"{}").hexdigest()},
                  "sim_v7_acceptance": {"status": "EXECUTED", "primary_cells": [
                      {"method": m, "scenario": s, "status": "OK", "trial_count": 100000}
                      for m in ("mc", "gr", "bias") for s in PRIMARY]}}
        missing = self.dispatch_receipt(report)
        self.assertFalse(missing.get("accepted", False))
        self.assertIn("missing or misplaced", missing["reason"])
        found = self.dispatch_receipt(report, artifacts=True)
        self.assertTrue(found["accepted"])
        tampered = self.dispatch_receipt(report, artifacts=True, tamper=True)
        self.assertFalse(tampered.get("accepted", False))
        self.assertIn("hash mismatch", tampered["reason"])

    def dispatch_receipt(self, report, *, artifacts=False, tamper=False):
        out = Path(tempfile.mkdtemp(dir=self.tmp)) / "result"

        def fake(args, **kwargs):
            directory = out / GAME
            directory.mkdir()
            (directory / "native_receipt.json").write_text(json.dumps(report))
            if artifacts:
                for i, row in enumerate([*report["stages"].values(), report["ghost6_recall"]]):
                    (out / row["path"]).write_bytes(b"tampered" if tamper and i == 0 else b"{}")
            return SimpleNamespace(returncode=0)

        return dispatch([self.g], out, self.src, invoke=fake,
                        clock=lambda: timestamp(CLOCK))["games"][0]

    def test_wrong_plan_pin(self):
        p = self.tmp / "plan.json"
        p.write_text("{}")
        with self.assertRaisesRegex(ValueError, "changed"):
            load_plan(p, "f" * 64, self.src)


if __name__ == "__main__":
    unittest.main()
