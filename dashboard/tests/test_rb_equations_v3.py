"""Regression tests for the V3 RB equations (2026-12-05 audit). Safeguards from the spec, section 17."""
import subprocess, sys, unittest
import numpy as np
from dashboard import rb_equations as R

BV = [np.array(v, float) for v in ([-3, -1], [0], [1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 12, 14], [15, 18], [20, 30, 39], [40, 55, 80])]
P9 = [0.08, 0.1, 0.32, 0.22, 0.12, 0.08, 0.035, 0.035, 0.01]
IDS = [("A", "G", "s", "rbg", "r1"), ("B", "G", "s", "rbg", "r1"), ("C", "G", "s", "rbg", "r1")]


class V3(unittest.TestCase):
    def test_not_ready_and_beta_zero(self):
        self.assertFalse(R.PROJECTION_READY)
        self.assertEqual(R.FITTED["beta_vulnerability"], 0.0); self.assertEqual(R.FITTED["theta_early"], 0.0)

    def test_eb_effect_no_double_baseline(self):
        self.assertAlmostEqual(R.eb_effect(30, 100, 200), 0.1)
        with self.assertRaises(ValueError): R.eb_effect(1, -1, 5)
        with self.assertRaises(ValueError): R.eb_effect(float("nan"), 1, 5)

    def test_matchup_ypc_requires_conserved_lane_weights(self):
        with self.assertRaises(ValueError): R.matchup_ypc([4] * 7, [0.2] * 7, 0, 0, 0, 0)
        self.assertAlmostEqual(R.matchup_ypc([4.0] * 7, [1 / 7] * 7, 0, 10, 0, 10), 4.0)

    def test_lane_mix_sums_to_one(self):
        w = R.lane_mix([5, 0, 3, 20, 2, 0, 1], [30, 20, 25, 80, 25, 20, 30], [1 / 7] * 7, gamma=0.25, defense_faced_share=[.1, .1, .2, .3, .1, .1, .1])
        self.assertAlmostEqual(sum(w), 1.0); self.assertTrue(all(x > 0 for x in w))

    def test_buckets_coherent(self):
        p = R.bucket_probs_from_logits([0.1 * i for i in range(9)])
        self.assertAlmostEqual(sum(p), 1.0)
        e = R.exceedance(p); self.assertTrue(all(a >= b for a, b in zip(e, e[1:])))
        with self.assertRaises(ValueError): R.exceedance([0.5] * 9)
        p2 = R.bucket_probs_from_logits([1000, 0, 0, 0, 0, 0, 0, 0, -1000]); self.assertAlmostEqual(sum(p2), 1.0)  # no overflow

    def test_field_cap(self):
        y = R.sample_carry_yards(np.random.default_rng(1), [0] * 8 + [1.0], BV, 12, 500)
        self.assertTrue((y <= 12).all())

    def test_active_shares(self):
        s = R.active_shares([0.6, 0.3, 0.1], [False, True, True]); self.assertEqual(s[0], 0); self.assertAlmostEqual(sum(s), 1)
        with self.assertRaises(ValueError): R.active_shares([0.6, 0, 0], [False, True, True])
        self.assertAlmostEqual(R.recency_share([0.0, 1.0], half_life=1.0), 2 / 3)

    def test_simulation_conservation_identity_and_seed(self):
        args = (IDS, 22, 5, [0.6, 0.3, 0.1], [0.5, 0.3, 0.2], [False, True, True], [P9] * 3, BV, [0, 0, 4, 6, 9, 15])
        a = R.simulate_rb_game(np.random.default_rng(7), *args, n_trials=300)
        b = R.simulate_rb_game(np.random.default_rng(7), *args, n_trials=300)
        self.assertTrue(np.array_equal(a["rush_yards"], b["rush_yards"]))
        self.assertTrue((a["carries"].sum(0) == a["carry_budget"]).all()); self.assertTrue((a["targets"].sum(0) == a["target_budget"]).all())
        self.assertEqual(a["carries"][0].sum(), 0); self.assertEqual(a["targets"][0].sum(), 0)
        self.assertTrue(np.allclose(a["combined"], a["rush_yards"] + a["rec_yards"]))
        with self.assertRaises(ValueError):
            R.simulate_rb_game(np.random.default_rng(7), [IDS[0], ("B", "H", "s", "rbg", "r1"), IDS[2]], *args[1:], n_trials=10)
        with self.assertRaises(ValueError):
            R.simulate_rb_game(np.random.default_rng(7), IDS, float("inf"), *args[2:], n_trials=10)

    def test_threshold_probs_push(self):
        t = R.threshold_probs([50, 60, 60, 70], line=60)
        self.assertAlmostEqual(t["p_push"], 0.5); self.assertAlmostEqual(t["p_over"] + t["p_under"] + t["p_push"], 1)
        self.assertAlmostEqual(R.threshold_probs([50, 60, 70], line=59.5)["p_push"], 0)

    def test_market_flags(self):
        self.assertIn("ROLE_PROMOTION", R.market_flags(40, 63.5, 0.3, 0.7))
        self.assertIn("AVG_ABOVE_LINE_CHECK_SUPPRESSION", R.market_flags(107, 89.5, 0.7, 0.7))

    def test_import_has_no_production_side_effects(self):
        code = ("import sys, dashboard.rb_equations; bad=[m for m in sys.modules if m.startswith(('engines','dashboard.opportunity','dashboard.build'))];"
                "print(bad); assert not bad")
        self.assertEqual(subprocess.run([sys.executable, "-c", code], capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
