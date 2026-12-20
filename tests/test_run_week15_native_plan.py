import hashlib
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

    def test_wrong_plan_pin(self):
        p = self.tmp / "plan.json"
        p.write_text("{}")
        with self.assertRaisesRegex(ValueError, "changed"):
            load_plan(p, "f" * 64, self.src)


if __name__ == "__main__":
    unittest.main()
