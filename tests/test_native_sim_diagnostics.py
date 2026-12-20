from tools.native_sim_diagnostics import diagnostics


def test_only_compare_matching_scenarios_and_never_infer_convergence():
    game = "2026_15_BAL_PIT"
    common = {"game_id": game, "scenario": "competitive", "player_id": None,
              "execution_status": "OK", "market": "total_points", "is_residual": False,
              "trial_count": 100, "distribution": {"mean": 44, "sd": 10}}
    rows = [{**common, "method": "mc"},
            {**common, "method": "gr", "distribution": {"mean": 42, "sd": 8}},
            {**common, "method": "bias", "market": "*", "execution_status": "REFUSED_BIAS_CALIBRATION"},
            {**common, "method": "gr", "scenario": "residual"}]
    d = diagnostics(game, {"records": rows})
    c = d["total_points_by_primary_scenario"][1]
    assert c["mc_minus_gr_mean_total"] == 2
    assert c["methods"]["mc"]["approx_sampling_se_mean"] == 1
    assert c["methods"]["bias"]["status"] == "REFUSED_BIAS_CALIBRATION"
    assert d["convergence"].startswith("NOT_TESTED")
    assert not d["projection_ready"]
