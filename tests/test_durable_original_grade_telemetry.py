import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import verify_durable_store as store


class GradeTelemetry(unittest.TestCase):
    key = "original_forecast_grades"

    def test_hash_stable_under_order_but_sensitive_to_same_size_replacement(self):
        rows = [{"grade_id": "a"*64, "content_hash": "f"*64, "score": 1}, {"grade_id": "b"*64, "content_hash": "f"*64, "score": 2}]
        proof = store.original_grade_telemetry({self.key: rows})
        self.assertEqual(proof, store.original_grade_telemetry({self.key: rows[::-1]}))
        replacement = [{"grade_id": "a"*64, "content_hash": "f"*64, "score": 9}, rows[1]]
        self.assertNotEqual(proof[self.key+"_sha256"],
                            store.original_grade_telemetry({self.key: replacement})[self.key+"_sha256"])

    def test_missing_empty_malformed_and_duplicate_are_distinct(self):
        row = {"grade_id": "a"*64, "content_hash": "f"*64}
        cases = [(None, "MALFORMED"), ([], "EMPTY"), ([row, row], "DUPLICATE"),
                 ([{"game_id": "2026_14_MIN_NE"}], "MALFORMED"),
                 ([{"grade_id": "a"*64}], "MALFORMED"),
                 ([row | {"score": float("nan")}], "MALFORMED")]
        self.assertEqual(store.original_grade_telemetry({})[self.key+"_status"], "MISSING")
        for value, status in cases:
            out = store.original_grade_telemetry({self.key: value})
            self.assertEqual(out[self.key+"_status"], status)
            self.assertEqual(out[self.key+"_count"], 0 if status == "EMPTY" else None)

    def test_mark_and_restored_check_expose_telemetry_without_changing_gate(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            ledger, state, continuity = (root / n for n in ("ledger", "state", "continuity"))
            ledger.write_text(json.dumps({self.key: [{"grade_id": "a"*64, "content_hash": "f"*64}]}))
            with patch.multiple(store, LEDGER=ledger, STATES=state, CONT=continuity):
                first = store.mark("github")
                self.assertEqual(first[self.key+"_count"], 1)
                out = store.check("render", token_present=True)
                self.assertEqual(out["now"][self.key+"_sha256"], first[self.key+"_sha256"])
                self.assertEqual(out["continuity_gate"], "FAIL")  # no Render restart evidence
