import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from ghost6 import intake, recall
from ghost6.memory import MemoryStore
from ghost6.core import Ghost6Error


class ReconciledIntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = "research/intake.json"
        self.file = self.root / self.path
        self.file.parent.mkdir()
        self.doc = {
            "schema_version": "research_intake_reconciled_v1",
            "created_at_utc": "2026-12-15T17:00:00Z",
            "source_cutoff_utc": "2026-12-15T17:00:00Z",
            "forecast_status": "research_only", "numerical_weight": 0,
            "notes": [{"id": "sf-role", "teams": ["SF", "LAC"],
                       "status": "research_only", "claim": "Role affects opportunity",
                       "verified_finding": "Targets varied", "caveats": "Small sample",
                       "available_at": "2026-12-15T17:00:00Z"}]}
        self.file.write_text(json.dumps(self.doc))
        for obj in (patch.object(intake, "ROOT", self.root),
                    patch.object(intake, "RECONCILED_INTAKES", [self.path]),
                    patch.object(intake, "git_last_commit_time", return_value="2026-12-15T18:00:00Z")):
            obj.start()
            self.addCleanup(obj.stop)
        self.state = self.root / "state"

    def test_persistence_recall_and_deduplication(self):
        store = MemoryStore(self.state)
        self.assertEqual(intake.ingest_reconciled_intakes(store)["records_created"], 1)
        self.assertEqual(intake.ingest_reconciled_intakes(store)["records_created"], 0)
        with patch.object(intake, "git_last_commit_time", return_value="2026-12-16T01:00:00Z"):
            self.assertEqual(intake.ingest_reconciled_intakes(store)["records_created"], 0)
        store.close()
        store = MemoryStore(self.state)
        try:
            game = SimpleNamespace(teams=("SF", "LAC"))
            self.assertEqual(recall._external(store, game, "2026-12-15T17:30:00Z"), [])
            # Even after the source commit, a later ingestion cannot be backdated.
            self.assertEqual(recall._external(store, game, "2026-12-16T00:00:00Z"), [])
            rows = recall._external(store, game, "2099-01-01T00:00:00Z")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["numeric_weight"], 0)
            self.assertEqual(rows[0]["activation_status"], "quarantined")
            self.assertEqual(rows[0]["caveats"], "Small sample")
            self.assertEqual(recall._external(store, SimpleNamespace(teams=("BUF",)), "2099-01-01T00:00:00Z"), [])
        finally:
            store.close()

    def test_rejects_unsafe_and_duplicate_records(self):
        store = MemoryStore(self.state)
        try:
            self.doc["numerical_weight"] = 1
            self.file.write_text(json.dumps(self.doc))
            with self.assertRaises(Ghost6Error):
                intake.ingest_reconciled_intakes(store)
            self.doc["numerical_weight"] = 0
            self.doc["notes"].append(dict(self.doc["notes"][0]))
            self.file.write_text(json.dumps(self.doc))
            with self.assertRaises(Ghost6Error):
                intake.ingest_reconciled_intakes(store)
            self.assertEqual(store.keys("external_lesson"), [])
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
