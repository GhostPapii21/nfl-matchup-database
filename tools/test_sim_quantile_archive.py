import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.sim_quantile_archive import _records, discover_paths, export, ingest, init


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

    def test_median_populates_only_p50_and_source_commit_is_not_guessed(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "source.json"
            path.write_text(json.dumps({"meta": {"game_id": "G", "git_commit": "producer-commit"},
                "records": [{"method": "mc", "distribution": {"median": 13.0, "mean": 14.0}}]}))
            row = next(_records(path))
            self.assertEqual(row["p50"], 13.0)
            self.assertIsNone(row["p05"])
            self.assertEqual(row["git_commit"], "producer-commit")

            doc = json.loads(path.read_text())
            doc["meta"].pop("git_commit")
            path.write_text(json.dumps(doc))
            self.assertIsNone(next(_records(path))["git_commit"])

    def test_rewritten_same_path_creates_new_content_addressed_checkpoint(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "source.json"
            db = root / "archive.sqlite"
            doc = {"records": [{"method": "mc", "distribution": {"median": 1, "mean": 1}}]}
            path.write_text(json.dumps(doc))
            first_sha = next(_records(path))["source_sha256"]
            self.assertEqual(ingest([path], db), 1)
            doc["records"][0]["distribution"] = {"median": 2, "mean": 2}
            path.write_text(json.dumps(doc))
            second_sha = next(_records(path))["source_sha256"]
            self.assertNotEqual(first_sha, second_sha)
            self.assertEqual(ingest([path], db), 1)
            with sqlite3.connect(db) as conn:
                rows = conn.execute("SELECT source_sha256,p50,mean FROM distributions ORDER BY mean").fetchall()
            self.assertEqual(rows, [(first_sha, 1.0, 1.0), (second_sha, 2.0, 2.0)])

    def test_residual_and_unconditional_collections_keep_section_and_mixture_weights(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "three_sections.json"
            base = {"game_id": "G", "method": "mc", "market": "team_points",
                    "distribution": {"median": 3, "mean": 3}, "trial_count": 100}
            doc = {"records": [base | {"scenario": "base", "scenario_frequency": .5}],
                   "residual_records": [base | {"scenario": "residual", "scenario_frequency": .2}],
                   "unconditional_records": [base | {"scenario": "unconditional",
                       "scenario_frequency": {"base": .8, "residual": .2}}]}
            path.write_text(json.dumps(doc))
            rows = list(_records(path))
            self.assertEqual([r["source_section"] for r in rows],
                ["records", "residual_records", "unconditional_records"])
            self.assertEqual([r["record_index"] for r in rows], [0, 0, 0])
            self.assertEqual(rows[2]["scenario_probability"], None)
            self.assertEqual(json.loads(rows[2]["scenario_probabilities_json"]), {"base": .8, "residual": .2})
            db = root / "archive.sqlite"
            self.assertEqual(ingest([path], db), 3)
            self.assertEqual(ingest([path], db), 0)

    def test_legacy_archive_schema_migrates_existing_records(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "legacy.sqlite"
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE distributions (source_sha256 TEXT NOT NULL, source_path TEXT NOT NULL, record_index INTEGER NOT NULL, method TEXT, raw_samples_status TEXT NOT NULL, source_record_json TEXT NOT NULL, PRIMARY KEY(source_sha256,record_index))")
                conn.execute("INSERT INTO distributions VALUES ('sha','source.json',0,'mc','NOT_STORED','{}')")
                from tools.sim_quantile_archive import init
                init(conn)
                migrated = conn.execute("SELECT source_section,method,raw_samples_status FROM distributions").fetchone()
            self.assertEqual(migrated, ("records", "mc", "NOT_STORED"))


    def test_discovers_raw_spatial_excluding_receipts(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "runs" / "week13"
            path.mkdir(parents=True)
            spatial = path / "sample.sp.json"
            spatial.write_text(json.dumps({"records": [
                {"method": "sp", "distribution": {"p15": 8, "p20": 13}},
                {"method": "sp", "execution_status": "REFUSED", "distribution": None}
            ]}))
            (path / "sample.sp_receipt.json").write_text("{}")
            self.assertEqual(discover_paths(Path(td)), [spatial])
            db = path / "archive.sqlite"
            self.assertEqual(ingest([spatial], db), 1)
            self.assertEqual(ingest([spatial], db), 0)
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT p15,p20,p99 FROM distributions").fetchall(), [(8, 13, None)])

    def test_additive_migration_preserves_legacy_source_bytes_and_unknowns(self):
        raw = ['{"distribution":{"p15":1,"p20":2}}', '{"distribution":{"p15":3}}', "bad-json"]
        with sqlite3.connect(":memory:") as conn:
            conn.execute("""CREATE TABLE distributions (
              source_sha256 TEXT, source_section TEXT, record_index INTEGER,
              scenario_probabilities_json TEXT, source_record_json TEXT,
              PRIMARY KEY(source_sha256,source_section,record_index))""")
            conn.executemany("INSERT INTO distributions VALUES ('sha','records',?,'{}',?)", enumerate(raw))
            init(conn); init(conn)
            rows = conn.execute("SELECT p15,p20,source_record_json FROM distributions ORDER BY record_index").fetchall()
        self.assertEqual(rows, [(1, 2, raw[0]), (3, None, raw[1]), (None, None, raw[2])])


if __name__ == "__main__":
    unittest.main()
