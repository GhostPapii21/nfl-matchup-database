import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from dashboard.operational_status import BOOKS, MARKETS, METHODS, load

GID = "2026_15_BAL_PIT"
START = "2026-12-20T18:00:00Z"
FORECAST = "2026-12-20T17:47:00Z"


class TestOperationalBoard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.game = self.root / GID
        self.game.mkdir()

    def write(self, path, body):
        p = self.game / path
        p.write_text(json.dumps(body))
        return {"path": path, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}

    def native(self):
        return {"schema": "nfl-week15-native-orchestration/1", "game_id": GID,
                "kickoff_utc": START, "forecast_at": FORECAST,
                "stages": {m: {"status": "OK", **self.write(m + ".json", {"game_id": GID})}
                           for m in METHODS}}

    def test_empty_archives_do_not_inherit_readiness(self):
        d = load(GID, self.root)
        self.assertFalse(d["projection_ready"])
        self.assertEqual(set(d["statuses"].values()), {"MISSING"})

    def test_batch_markets_are_not_strict_freshness(self):
        self.write("market_audit.json", {"schema": "nfl-market-coverage-audit/1", "game_id": GID, "coverage_completed": True,
                   "books": {b: {m: {"labeled_rows": 20, "strict_rows": 0} for m in MARKETS} for b in BOOKS}})
        d = load(GID, self.root)
        self.assertEqual(d["statuses"]["data_freshness_verified"], "PARTIAL")
        self.assertNotEqual(d["statuses"]["market_coverage_completed"], "VERIFIED")

    def test_execution_distinct_from_acceptance_and_recall(self):
        self.write("native_receipt.json", self.native())
        d = load(GID, self.root)["statuses"]
        self.assertEqual(d["three_simulations_executed"], "VERIFIED")
        self.assertEqual(d["simulation_acceptance_passed"], "PARTIAL")
        self.assertEqual(d["learning_recall_completed"], "MISSING")

    def test_tampering_and_missing_artifact_fail_closed(self):
        n = self.native()
        n["simulation_acceptance_passed"] = True
        self.write("native_receipt.json", n)
        self.write("sim_v7.json", {"changed": True})
        (self.game / "dooe.json").unlink()
        self.assertNotEqual(load(GID, self.root)["statuses"]["simulation_acceptance_passed"], "VERIFIED")

    def test_wrong_game_or_late_forecast_is_not_verified(self):
        n = self.native()
        n["forecast_at"] = "2026-12-20T13:00:00-05:00"
        self.write("native_receipt.json", n)
        self.assertNotEqual(load(GID, self.root)["statuses"]["three_simulations_executed"], "VERIFIED")
        n["game_id"] = "2026_15_SEA_PHI"
        n["forecast_at"] = FORECAST
        self.write("native_receipt.json", n)
        self.assertEqual(load(GID, self.root)["statuses"]["three_simulations_executed"], "MISSING")

    def test_intelligence_is_content_bound_and_never_production(self):
        intel = {"game_id": GID, "kickoff_utc": START, "as_of_utc": FORECAST,
                 "research_only": True, **self.write("claude.json", {"game_id": GID})}
        self.write("intelligence_receipt.json", intel)
        self.assertEqual(load(GID, self.root)["statuses"]["intelligence_inputs"], "VERIFIED")
        self.write("claude.json", {"other": "bytes"})
        self.assertEqual(load(GID, self.root)["statuses"]["intelligence_inputs"], "PARTIAL")
        self.assertFalse(load(GID, self.root)["projection_ready"])


if __name__ == "__main__":
    unittest.main()
