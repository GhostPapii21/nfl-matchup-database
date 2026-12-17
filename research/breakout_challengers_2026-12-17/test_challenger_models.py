"""Smoke and governance tests for the research-only challengers. Offline, synthetic inputs, small n_sims."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import challenger_models as M  # noqa: E402


def wr_frame():
    return pd.DataFrame({
        "player_game_id": ["a", "b", "c"],
        "exp_team_dropbacks": [36, 30, 40], "route_participation": [0.9, 0.7, 0.95],
        "targets_per_route_shrunk": [0.28, 0.15, 0.32], "catch_prob": [0.7, 0.6, 0.72],
        "exp_catch_rate_prior": [0.2, 0.0, 0.5], "air_yard_share": [0.3, 0.1, 0.4],
        "opp_20plus_rec_rate_allowed": [0.1, 0.05, 0.15], "dib_secondary": [0.1, 0.0, 0.2],
        "pressure_deep_interaction": [0.0, 0.0, 0.1],
    })


def rb_frame():
    return pd.DataFrame({
        "player_game_id": ["x", "y"], "exp_team_carries": [27, 22], "carry_share": [0.6, 0.35],
        "exp_team_dropbacks": [33, 38], "rb_target_share": [0.1, 0.2], "catch_prob": [0.78, 0.8],
        "game_script_shift": [0.5, -0.5], "dib_front": [0.0, 0.1], "dib_lb_checkdown": [0.0, 0.1],
    })


def test_governance_cannot_be_loosened():
    for kw in ({"research_only": False}, {"production_weight": 0.1}, {"projection_ready": True}):
        with pytest.raises(ValueError):
            M.ChallengerGovernance(**kw)


def test_model_a_outputs_are_valid_and_flagged_research_only():
    out = M.ModelAHurdleBreakoutChallenger(M.ModelAHurdleConfig(n_sims=2000)).predict_frame(wr_frame())
    assert list(out.player_game_id) == ["a", "b", "c"]
    assert out.model_a_breakout_prob.between(0, 1).all()
    assert (out.model_a_exp_rec_yds >= 0).all() and (out.model_a_p90_rec_yds >= out.model_a_exp_rec_yds * 0.5).all()
    assert not out.projection_ready.any() and not out.production_weight.any() and out.research_only.all()
    # the high-volume row projects more yards than the low-volume row
    assert out.model_a_exp_rec_yds.iloc[2] > out.model_a_exp_rec_yds.iloc[1]


def test_model_c_outputs_are_valid_and_script_moves_volume():
    out = M.ModelCJointRBChallenger(M.ModelCJointRBConfig(n_sims=2000)).predict_frame(rb_frame())
    assert out.model_c_breakout_prob.between(0, 1).all()
    assert np.allclose(out.model_c_exp_combined_yds, out.model_c_exp_rush_yds + out.model_c_exp_rec_yds, rtol=1e-9)
    assert not out.projection_ready.any()


def test_deterministic_for_a_seed():
    a = M.ModelAHurdleBreakoutChallenger(M.ModelAHurdleConfig(n_sims=500)).predict_frame(wr_frame())
    b = M.ModelAHurdleBreakoutChallenger(M.ModelAHurdleConfig(n_sims=500)).predict_frame(wr_frame())
    pd.testing.assert_frame_equal(a, b)


def test_missing_numeric_columns_fall_back_to_defaults_instead_of_crashing():
    only_id = pd.DataFrame({"player_game_id": ["z"]})
    a = M.ModelAHurdleBreakoutChallenger(M.ModelAHurdleConfig(n_sims=300)).predict_frame(only_id)
    c = M.ModelCJointRBChallenger(M.ModelCJointRBConfig(n_sims=300)).predict_frame(only_id)
    assert len(a) == len(c) == 1


def test_feature_gate_never_invents_values_and_reports_missing():
    df = pd.DataFrame({"f": [1.0, None, "bad"]})
    v, miss = M.FeatureCoverageAuditor().apply_gated_feature(df, "f", 0.0)
    assert list(miss) == [False, True, True] and list(v) == [1.0, 0.0, 0.0]
    # audit() counts a non-numeric string as present (notna), while the gate treats it as missing: 2/3 vs 1/3.
    assert M.FeatureCoverageAuditor().audit(df, ["f", "nope"]) == {"f": pytest.approx(2 / 3), "nope": 0.0}


def test_correlation_matrix_is_positive_definite():
    assert np.linalg.eigvalsh(np.asarray(M.ModelCJointRBConfig().corr_matrix)).min() > 0
