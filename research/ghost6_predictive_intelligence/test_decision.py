import unittest
from decision import (
    allocate_beneficiaries, american_implied, build_slip, classify, crps_ensemble,
    devig_multiplicative, evaluate_experiment, expected_value, grade_leg, joint_from_hits,
    paired_rush_receiving, project_receiver, score_forecasts, script_lesson_labels,
    script_robustness, shared_yard_factor, verify_simulation_protocol,
)

KICK = "2026-12-14T18:00:00Z"
FORE = "2026-12-14T15:00:00Z"

def supported(**overrides):
    base = dict(
        player_name="Fixture Primary", forecast_at=FORE, kickoff_at=KICK, verified_player=True,
        memory_recall_present=True, injury_status="refreshed_active", deployment="primary",
        explosive_dependent=False, mechanism_compatible=True, mechanism_quality="measured",
        opportunity_stable=True, opportunity_quality="measured", qb_compatible=True, qb_quality="measured",
        situational_trust=True, situational_quality="measured", personnel_stable=True, personnel_quality="measured",
        script_robust=True, script_quality="measured", countermeasure_removes_mechanism=False, countermeasure_quality="measured",
        engines=[
            dict(id="mc", role="simulation", family="monte_carlo", agrees=True, pregame=True),
            dict(id="spatial", role="simulation", family="spatial", agrees=True, pregame=True),
            dict(id="bias", role="recalibration", family="bias", agrees=True, pregame=True),
        ],
        market=dict(book="fixture", line=64.5, american=-110, snapshot_at="2026-12-14T15:40:00Z", as_of="2026-12-14T16:00:00Z", max_age_minutes=30, identity_matched=True, opposite_american=-110),
        probability=dict(point=0.62, low=0.58, high=0.66),
    )
    base.update(overrides)
    return base

def candidate(cid, name, inp):
    read = classify({**inp, "player_name": name})
    return dict(id=cid, player_name=name, game_id="g", market="receiving_yards", line=64.5, side="over", read=read)

class DecisionTests(unittest.TestCase):
    def test_prices(self):
        self.assertAlmostEqual(american_implied(-110), 110 / 210)
        self.assertEqual(tuple(round(x, 6) for x in devig_multiplicative(0.524, 0.524)), (0.5, 0.5))
        self.assertAlmostEqual(expected_value(0.55, -110), 0.05)

    def test_mean_is_not_a_read(self):
        read = classify(supported(mechanism_compatible=None, mechanism_quality="missing", opportunity_stable=None, opportunity_quality="missing"))
        self.assertEqual(read["classification"], "insufficient_evidence")
        self.assertNotIn("confidence", read)

    def test_supported_and_bias(self):
        self.assertEqual(classify(supported())["classification"], "high_confidence_supported_read")
        self.assertEqual(classify(supported())["agreeing_simulation_families"], ["monte_carlo", "spatial"])
        bias = classify(supported(engines=[
            dict(id="mc", role="simulation", family="monte_carlo", agrees=True, pregame=True),
            dict(id="bias", role="recalibration", family="bias", agrees=True, pregame=True),
        ]))
        self.assertEqual(bias["classification"], "conditional_read")

    def test_missing_and_stale_and_late(self):
        missing = classify(supported(market=None))
        self.assertEqual(missing["market"]["status"], "missing")
        self.assertIsNone(missing["market"]["ev_at_point"])
        stale_market = dict(supported()["market"])
        stale_market["snapshot_at"] = "2026-12-14T12:00:00Z"
        self.assertEqual(classify(supported(market=stale_market))["market"]["status"], "stale")
        self.assertEqual(classify(supported(forecast_at=KICK))["classification"], "reject")

    def test_classes(self):
        self.assertEqual(classify(supported(deployment="secondary"))["classification"], "secondary_beneficiary")
        self.assertEqual(classify(supported(explosive_dependent=True))["classification"], "volatile_ceiling_candidate")
        self.assertEqual(classify(supported(countermeasure_removes_mechanism=True))["classification"], "suppression_risk")

    def test_slip_and_joint(self):
        good = [candidate("a", "Alpha", supported()), candidate("b", "Bravo", supported())]
        weak = candidate("c", "Charlie", supported(memory_recall_present=False))
        plan = build_slip(dict(candidates=good + [weak, weak, weak], requested_legs=5, spending_limit=25, proposed_stake=10, prior_loss=True, joint_pack=None, combined_american=None))
        self.assertFalse(plan["forced"])
        self.assertEqual(len(plan["returned"]), 2)
        self.assertEqual(plan["status"], "candidates_without_joint")
        self.assertIn("prior loss", plan["text"].lower())
        hits = [[True, True]] * 50 + [[False, False]] * 50
        joint = joint_from_hits(hits)
        self.assertEqual(joint["p_joint"], 0.5)
        self.assertEqual(joint["p_independent"], 0.25)
        priced = build_slip(dict(candidates=good, requested_legs=4, spending_limit=25, proposed_stake=10, prior_loss=False, joint_pack=dict(execution_id="sim", leg_ids=["a", "b"], hits=hits), combined_american=None))
        self.assertEqual(priced["status"], "combination")
        blocked = build_slip(dict(candidates=[good[0]], requested_legs=4, spending_limit=10, proposed_stake=25, prior_loss=False, joint_pack=None, combined_american=None))
        self.assertEqual(blocked["status"], "no_action")

    def test_mechanism_script_allocation_protocol(self):
        self.assertEqual(paired_rush_receiving(None)["status"], "rejected")
        self.assertEqual(paired_rush_receiving([dict(rush=10, rec=40), dict(rush=40, rec=10)])["p50"], 50)
        self.assertIsNone(project_receiver(dict(dropbacks=35, route_participation=0.9, targets_per_route=None, catch_probability=0.7, air_yards_per_catch=8, yards_after_catch=4))["mean"])
        full = project_receiver(dict(dropbacks=35, route_participation=0.8, targets_per_route=0.25, catch_probability=0.7, air_yards_per_catch=8, yards_after_catch=4))
        self.assertEqual(full["targets"], 7)
        self.assertEqual(script_robustness([dict(id="t", historical_rate=None, sample_size=100, source=None, conditional_mean=40)], 20)["status"], "refused")
        self.assertEqual(script_lesson_labels(dict(position="RB", route_rate=0.1, yards_when_leading=90, yards_when_trailing=30)), ["henry_pattern_script_fragile"])
        shares = allocate_beneficiaries([
            dict(id="wr1", role="WR1", route_participation=0.7, targets_per_route=0.2),
            dict(id="wr2", role="WR2", route_participation=0.9, targets_per_route=0.25),
            dict(id="te2", role="TE2", route_participation=None, targets_per_route=None),
        ])["shares"]
        self.assertGreater(shares["wr2"], shares["wr1"])
        self.assertIsNone(shares["te2"])
        report = verify_simulation_protocol(dict(requested_trials=100000, accepted_trials=100000, seed=7, reproducible=True, engines=[dict(id="bias", role="recalibration", family="bias", agrees=True, pregame=True)], paired_rush_receiving=True, combined_from_marginal_percentiles=False, integer_scores=True, probabilities_valid=True, memory_recall=True, provenance=True))
        self.assertFalse(report["execution_valid"])
        self.assertIsNone(report["predictive_valid"])
        applied = set()
        self.assertEqual(shared_yard_factor(1.12, dict(enabled=True, players={"p1": dict(forecast_use="research_adjustment", baseline=100, research_yards=112)}), "p1", "rec_yards", applied), 1.08)
        self.assertEqual(shared_yard_factor(1.12, dict(enabled=True, players={"p1": dict(forecast_use="research_adjustment", baseline=100, research_yards=112)}), "p1", "rec_yards", applied), 1.12)

    def test_replay_grade_challenger(self):
        scored = score_forecasts([
            dict(id="pre-1", engine_id="spatial", market="receiving_yards", forecast_at=FORE, kickoff_at=KICK, point=70, actual=64, probability=None, hit=None),
            dict(id="late-1", engine_id="spatial", market="receiving_yards", forecast_at="2026-12-14T18:05:00Z", kickoff_at=KICK, point=64, actual=64, probability=None, hit=None),
            dict(id="td-1", engine_id="td", market="anytime_touchdown", forecast_at=FORE, kickoff_at=KICK, point=None, actual=1, probability=0.8, hit=True),
        ])
        self.assertEqual(scored["rejected_post_kickoff_ids"], ["late-1"])
        self.assertEqual(scored["by_market"]["receiving_yards"]["mae"], 6)
        self.assertAlmostEqual(scored["by_market"]["anytime_touchdown"]["brier"], 0.04)
        self.assertAlmostEqual(crps_ensemble([0, 2], 1), 0.5)
        lucky = grade_leg(dict(id="leg-1", won=True, assumptions_held=False, probability_was_inside_band=True, correlation_assumed_independent=False, failure_flags={"incorrect_beneficiary": True}))
        self.assertEqual(lucky["outcome"], "favorable_variance")
        base = dict(id="exp-1", hypothesis="mixture", baseline_id="frozen-1", train_game_ids=["g1"], holdout_game_ids=["g2"], evaluated=False, recommendation=None, rejection_reason=None)
        first = evaluate_experiment(base, dict(holdout_metric=10, baseline_holdout_metric=12, market_baseline_metric=11, unrelated_regression=False, ablation_done=True))
        self.assertEqual(first["recommendation"], "promote")
        second = evaluate_experiment(first, dict(holdout_metric=1, baseline_holdout_metric=12, market_baseline_metric=11, unrelated_regression=False, ablation_done=True))
        self.assertIn("repeat_holdout", second["rejection_reason"])

if __name__ == "__main__":
    unittest.main()
