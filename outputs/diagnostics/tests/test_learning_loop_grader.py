import json
import unittest

from diagnostics.learning_loop_grader import (
    GATES, audit_lessons, bayesian_update, bernoulli_kl, domain_score,
    cognitive_digest, make_falsification_record, readiness_report, validate_lesson,
    normalize_legacy_lesson, render_markdown,
)
from diagnostics.backfill_lesson_chronology import migrate_document


class LearningLoopGraderTests(unittest.TestCase):
    def test_missing_gates_and_domain_evidence_fail_closed(self):
        report = readiness_report({"projection_ready": True})
        self.assertEqual(len(report["gates"]), 6)
        self.assertTrue(all(g["status"] == "BLOCKED" for g in report["gates"]))
        self.assertFalse(report["projection_ready"])
        self.assertIsNone(report["intelligence_percent"])

    def test_adapter_and_walk_forward_audits_are_explicit_report_fields(self):
        adapter = [{"signal_id": "short_gain_tackler_limits_explosives",
                    "status": "UNSUPPORTED_INPUT"}]
        oos = {"status": "BLOCKED_NO_ADMITTED_PAIRS", "admitted_pair_count": 0,
               "week14_lessons": [{"id": "w14-hypothesis", "oos_status": "NOT_EVALUATED",
                                   "sample_count": 0, "decision": "KEEP_QUARANTINED"}]}
        report = readiness_report({"adapter_audit": adapter, "independent_oos_audit": oos})
        self.assertEqual(report["adapter_audit"], adapter)
        self.assertEqual(report["independent_oos_audit"], oos)
        md = render_markdown(report)
        self.assertIn("UNSUPPORTED_INPUT", md)
        self.assertIn("BLOCKED_NO_ADMITTED_PAIRS", md)
        self.assertIn("w14-hypothesis", md)

    def test_all_six_gates_need_evidence_references(self):
        gates = {key: {"status": "PASS", "evidence": [f"receipt:{key}"]}
                 for key, _ in GATES}
        report = readiness_report({"gates": gates, "projection_ready": True})
        self.assertTrue(report["gate_7"]["projection_ready_eligible"])
        self.assertTrue(report["projection_ready"])
        gates["G3"] = {"status": "PASS", "evidence": []}
        report = readiness_report({"gates": gates, "projection_ready": True})
        self.assertFalse(report["projection_ready"])

    def test_domain_formula_and_missingness(self):
        scored = domain_score("games_players", {
            "active_wired_valid_lessons": 2, "eligible_valid_lessons": 4,
            "delta_skill": 0.5, "bias_certification": 1,
        }, tau=1.0)
        self.assertEqual(scored["score_percent"], 65.0)
        missing = domain_score("environments", {"active_wired_valid_lessons": 0,
            "eligible_valid_lessons": 0}, tau=1.0)
        self.assertIsNone(missing["score_percent"])
        self.assertIn("bias_certification", missing["missing"])

    def test_lesson_schema_and_activation_chronology(self):
        lesson = {
            "lesson_id": "x", "created_at_utc": "2026-12-01T00:00:00Z",
            "domain": "games_players", "target_engines": ["mc"],
            "target_markets": ["rushing_yards"], "rule_type": "feature_shift",
            "sample_size": 40, "oos_delta": 0.02, "bias_certified": False,
            "status": "active", "evidence_available_at": "2026-12-01T00:00:00Z",
            "training_cutoff": "2026-12-02T00:00:00Z",
            "validation_cutoff": "2026-12-03T00:00:00Z",
            "approved_at": "2026-12-04T00:00:00Z",
            "activated_at": "2026-12-05T00:00:00Z",
            "memory_version": "learning-memory/1",
            "evidence_refs": ["sha256:abc"],
        }
        self.assertEqual(validate_lesson(lesson, kickoff_timestamp="2026-12-06T00:00:00Z"), [])
        self.assertIn("created_after_or_at_kickoff",
                      validate_lesson(lesson, kickoff_timestamp="2026-12-01T00:00:00Z"))
        lesson["activated_at"] = "2026-12-02T00:00:00Z"
        self.assertIn("activation_chronology_invalid", validate_lesson(lesson))

    def test_bayesian_update_penalizes_complexity_and_surprise_is_nonnegative(self):
        simple = bayesian_update(0.5, 2.0)
        complex_ = bayesian_update(0.5, 2.0, complexity_cost=1.0)
        self.assertGreater(simple, complex_)
        self.assertGreaterEqual(bernoulli_kl(0.8, 0.5), 0.0)
        self.assertAlmostEqual(bernoulli_kl(0.5, 0.5), 0.0)

    def test_falsification_record_requires_null_and_confounders(self):
        record = make_falsification_record(hypothesis="H", null_hypothesis="not H",
            confounders=["game script"], regimes={"competitive": {"delta": -1.0}})
        self.assertEqual(record["promotion_status"], "UNASSESSED")
        with self.assertRaises(ValueError):
            make_falsification_record(hypothesis="H", null_hypothesis="", confounders=[], regimes={})

    def test_four_pass_digest_requires_walk_forward_and_regime_replication(self):
        common = dict(facts={"expected": "prior role", "missingness": ["routes"]},
            mechanism="pressure redirects checkdowns", null_hypothesis="script explains targets",
            confounders=["early deficit", "RB injury"],
            regime_results={"neutral": {"independent_games": 30, "delta_skill": 0.02},
                            "trailing": {"independent_games": 25, "delta_skill": 0.01}})
        blocked = cognitive_digest(**common, validation={})
        self.assertEqual(blocked["promotion_recommendation"], "quarantined")
        valid = cognitive_digest(**common, validation={"chronology_valid": True,
            "preregistered_before_evaluation": True, "sample_size": 100,
            "minimum_sample_size": 50, "oos_improved": True, "bias_certified": True})
        self.assertEqual(valid["promotion_recommendation"], "active")
        self.assertFalse(valid["passes"][3]["lesson_status_mutated"])
        common["regime_results"]["neutral"]["delta_skill"] = -0.01
        contradicted = cognitive_digest(**common, validation={"chronology_valid": True,
            "preregistered_before_evaluation": True, "sample_size": 100,
            "minimum_sample_size": 50, "oos_improved": False, "bias_certified": False})
        self.assertEqual(contradicted["promotion_recommendation"], "quarantined")

    def test_lesson_audit_never_activates(self):
        out = audit_lessons([{"lesson_id": "old", "status": "active"}])
        self.assertEqual(out["activations_recommended"], 0)
        self.assertTrue(out["schema_or_chronology_defects"])
        errors = out["schema_or_chronology_defects"][0]["errors"]
        self.assertIn("activation_chronology_incomplete", errors)

    def test_legacy_normalization_does_not_relabel_cutoff_or_keep_unverified_active(self):
        out = normalize_legacy_lesson({"lesson_id": "legacy", "status": "active",
            "evidence_as_of": "2026-11-01T00:00:00Z", "engine": "rushing_yards",
            "support_n": 8, "oppose_n": 2, "holdout_n": 5,
            "holdout_brier_baseline": 0.25, "holdout_brier_candidate": 0.20})
        self.assertIsNone(out["created_at_utc"])
        self.assertEqual(out["legacy_evidence_as_of"], "2026-11-01T00:00:00Z")
        self.assertEqual(out["sample_size"], 10)
        self.assertEqual(out["oos_sample_size"], 5)
        self.assertAlmostEqual(out["oos_delta"], 0.05)
        self.assertEqual(out["status"], "quarantined")
        self.assertEqual(out["legacy_status"], "active")

    def test_backfill_is_non_destructive_and_separates_provenance_from_performance(self):
        source = {"lessons": [{"lesson_id": "legacy-1", "status": "active",
            "signal_id": "old", "engine": "defense", "evidence_as_of": "2026-11-01T00:00:00Z",
            "support_n": 8, "oppose_n": 2, "holdout_n": 5,
            "holdout_brier_baseline": 0.25, "holdout_brier_candidate": 0.20}]}
        original = json.dumps(source, sort_keys=True)
        migrated = migrate_document(source, source_path="chronology.json",
            source_revision="abc123", retrieved_at_utc="2026-12-11T00:00:00Z")
        row = migrated["lessons"][0]
        self.assertEqual(json.dumps(source, sort_keys=True), original)
        self.assertEqual(row["status"], "quarantined")
        self.assertTrue(row["legacy_unverified"])
        self.assertIsNone(row["created_at_utc"])
        self.assertEqual(row["as_of_utc"], "2026-11-01T00:00:00Z")
        self.assertEqual(row["sample_size"], 10)
        self.assertAlmostEqual(row["oos_delta"], 0.05)
        audited = audit_lessons(migrated["lessons"])
        self.assertEqual(audited["schema_provenance_states"], {"LEGACY_UNVERIFIED": 1})
        self.assertEqual(audited["walk_forward_performance_states"],
                         {"RECORDED_NOT_REPRODUCED": 1})
        self.assertEqual(audited["schema_or_chronology_defects"], [])
        corrupted = dict(row, lesson_id="")
        corrupted_audit = audit_lessons([corrupted])
        self.assertEqual(corrupted_audit["schema_provenance_states"], {"LEGACY_INVALID": 1})
        self.assertTrue(corrupted_audit["schema_or_chronology_defects"])

    def test_backfill_refuses_duplicate_ids_and_requires_retrieval_time(self):
        duplicate = {"lessons": [{"lesson_id": "x"}, {"lesson_id": "x"}]}
        with self.assertRaisesRegex(ValueError, "duplicate lesson_id"):
            migrate_document(duplicate, source_path="chronology.json",
                             source_revision="abc", retrieved_at_utc="2026-12-11T00:00:00Z")
        with self.assertRaisesRegex(ValueError, "retrieval timestamp"):
            migrate_document({"lessons": []}, source_path="chronology.json",
                             source_revision="abc")


if __name__ == "__main__":
    unittest.main()
