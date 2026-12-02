import json
import tempfile
import unittest
from pathlib import Path

from tools.sim_quantile_archive import _records, export, ingest


class QuantileArchiveTests(unittest.TestCase):
    def test_ingest_preserves_only_available_quantiles_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            artifact = root / "sample.sim_v7.json"
            artifact.write_text(json.dumps({"meta": {"game": {"game_id": "G1"}, "seed": 7}, "records": [{
                "method": "mc", "scenario": "base", "player_id": "p1", "market": "rec_yds", "trial_count": 1000,
                "distribution": {"p5": 2, "p50": 20, "p95": 40, "mean": 20, "sd": 8},
                "line_probabilities": [{"line": 19.5, "p_over": .5, "p_under": .5, "p_push": 0}],
                "seed": 7, "source_cutoff": "2026-11-01", "input_hash": "abc", "calibration_status": "uncalibrated"
            }] }))
            db = root / "archive.sqlite"
            self.assertEqual(ingest([artifact], db), 1)
            self.assertEqual(ingest([artifact], db), 0)
            rows = list(_records(artifact))
            self.assertEqual(rows[0]["p01"], None)
            self.assertEqual(rows[0]["p05"], 2)
            self.assertEqual(rows[0]["p50"], 20)
            self.assertEqual(rows[0]["p99"], None)
            self.assertEqual(json.loads(rows[0]["p_over_json"]), {"19.5": .5})
            self.assertEqual(rows[0]["raw_samples_status"], "NOT_STORED")
            self.assertEqual(export(db, root / "archive.json", root / "archive.csv"), 1)

    def test_dooe_variant_records_keep_variant_and_trial_count(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "x.dooe.json"
            path.write_text(json.dumps({"meta": {"game_id": "G", "trials_per_variant": 100}, "records": [{
                "team": "KC", "method": "V3_dynamic", "scenario": "unconditional", "distribution": {"p05": 1, "p50": 2, "p95": 3, "trials": 100}
            }]}))
            r = next(_records(path))
            self.assertEqual(r["method"], "V3_dynamic")
            self.assertEqual(r["trial_count"], 100)

    def test_case_study_sp_and_sim_summaries_are_retained(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "x.case_study.json"
            path.write_text(json.dumps({"game_id":"G", "cutoff":"2026-11-01", "trials_per_method":100,
                "players":[{"player_id":"p1","team":"KC","markets":{"rec_yds":{"sp":{"p05":1,"p50":20,"p95":40,"mean":20}, "sim_v7_mc":{"p05":2,"p50":22,"p95":42,"mean":22}}}}]}))
            rows = list(_records(path))
            self.assertEqual([x["method"] for x in rows], ["sp", "sim_v7_mc"])
            self.assertEqual(rows[0]["scenario"], "unconditional_summary")
            self.assertEqual(rows[0]["trial_count"], 100)
            self.assertIsNone(rows[0]["p99"])


if __name__ == "__main__":
    unittest.main()
