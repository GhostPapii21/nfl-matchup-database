"""Offline tests for research-only hurdle (A) and joint RB (C) challengers."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from engines.matchup12 import hurdle_joint_challengers as H
from engines.matchup12.hurdle_joint_eval import calibration_error, metric_bundle


def wr_frame():
    return pd.DataFrame({
        "player_game_id": ["a", "b", "c"],
        "pos": ["WR", "WR", "TE"],
        "exp_team_dropbacks": [36.0, 30.0, 40.0],
        "route_participation": [0.90, 0.70, 0.95],
        "targets_per_route_shrunk": [0.28, 0.15, 0.32],
        "catch_prob": [0.70, 0.60, 0.72],
        "exp_catch_rate_prior": [0.20, 0.05, 0.35],
        "air_yard_share": [0.30, 0.10, 0.40],
        "opp_20plus_rec_rate_allowed": [0.10, 0.05, 0.15],
        "dib_secondary": [0.10, 0.0, 0.20],
        "pressure_deep_interaction": [0.0, 0.0, 0.10],
    })


def rb_frame():
    return pd.DataFrame({
        "player_game_id": ["x", "y"],
        "pos": ["RB", "RB"],
        "exp_team_carries": [27.0, 22.0],
        "carry_share": [0.60, 0.35],
        "exp_team_dropbacks": [33.0, 38.0],
        "rb_target_share": [0.10, 0.20],
        "catch_prob": [0.78, 0.80],
        "game_script_shift": [0.50, -0.50],
        "dib_front": [0.0, 0.10],
        "dib_lb_checkdown": [0.0, 0.10],
    })


def test_governance_cannot_be_loosened():
    for kw in ({"research_only": False}, {"production_weight": 0.1}, {"projection_ready": True}):
        with pytest.raises(ValueError):
            H.ChallengerGovernance(**kw)


def test_model_a_outputs_valid_and_research_only():
    out = H.ModelAHurdleBreakoutChallenger(H.ModelAHurdleConfig(n_sims=400)).predict_frame(wr_frame())
    assert list(out.player_game_id) == ["a", "b", "c"]
    assert out.model_a_breakout_prob.between(0, 1).all()
    assert (out.model_a_exp_rec_yds >= 0).all()
    assert (out.model_a_p90_rec_yds >= out.model_a_exp_rec_yds * 0.4).all()
    assert out.research_only.all()
    assert (out.production_weight == 0.0).all()
    assert (~out.projection_ready).all()
    assert out.model_a_exp_rec_yds.iloc[2] > out.model_a_exp_rec_yds.iloc[1]
    assert "model_a_p_rec_gt_110" not in out.columns  # threshold stored as model_a_p_rec_gt_threshold
    assert out.model_a_p_rec_gt_threshold.between(0, 1).all()


def test_model_c_joint_combined_equals_rush_plus_rec():
    out = H.ModelCJointRBChallenger(H.ModelCJointRBConfig(n_sims=500)).predict_frame(rb_frame())
    assert out.model_c_breakout_prob.between(0, 1).all()
    assert np.allclose(
        out.model_c_exp_combined_yds,
        out.model_c_exp_rush_yds + out.model_c_exp_rec_yds,
        rtol=1e-9,
    )
    assert "model_c_p_rush_gt_60" in out.columns
    assert "model_c_p_combined_and_td" in out.columns
    assert (~out.projection_ready).all()


def test_model_c_script_moves_volume():
    """Positive script should raise expected rush yards vs negative script (same shares)."""
    df = rb_frame()
    df["carry_share"] = 0.5
    df["rb_target_share"] = 0.12
    df["game_script_shift"] = [0.8, -0.8]
    out = H.ModelCJointRBChallenger(H.ModelCJointRBConfig(n_sims=800)).predict_frame(df)
    assert out.model_c_exp_rush_yds.iloc[0] > out.model_c_exp_rush_yds.iloc[1]


def test_deterministic_per_seed():
    a = H.ModelAHurdleBreakoutChallenger(H.ModelAHurdleConfig(n_sims=200)).predict_frame(wr_frame())
    b = H.ModelAHurdleBreakoutChallenger(H.ModelAHurdleConfig(n_sims=200)).predict_frame(wr_frame())
    pd.testing.assert_frame_equal(a, b)
    # Reordered rows still match by player_game_id (per-row seeds)
    shuffled = wr_frame().iloc[::-1].reset_index(drop=True)
    c = H.ModelAHurdleBreakoutChallenger(H.ModelAHurdleConfig(n_sims=200)).predict_frame(shuffled)
    merged = a.merge(c, on="player_game_id", suffixes=("_a", "_b"))
    assert np.allclose(merged.model_a_breakout_prob_a, merged.model_a_breakout_prob_b)


def test_charting_missing_never_treated_as_observed_zero():
    """All-NaN charting column is gated off; missing masks are True."""
    df = wr_frame()
    df["exp_catch_rate_prior"] = np.nan
    df["air_yard_share"] = np.nan
    df["opp_20plus_rec_rate_allowed"] = np.nan
    df["pressure_deep_interaction"] = np.nan
    out = H.ModelAHurdleBreakoutChallenger(H.ModelAHurdleConfig(n_sims=150)).predict_frame(df)
    assert out.missing_exp_catch_rate_prior.all()
    assert out.missing_air_yard_share.all()
    assert out.charting_missing_any.all()
    # Coverage log must show 0 for gated charting features
    cov = out.attrs["feature_coverage"]
    assert cov["exp_catch_rate_prior"] == 0.0
    assert out.attrs["charting_gate_ok"] is False


def test_auditor_rejects_string_as_numeric_coverage():
    df = pd.DataFrame({"f": [1.0, None, "bad"]})
    # Non-charting: per-row missingness (string/NaN), observed 1.0 kept
    v, miss, meta = H.FeatureCoverageAuditor().apply_gated_feature(df, "f", charting=False)
    assert list(miss) == [False, True, True]
    assert list(v) == [1.0, 0.0, 0.0]
    assert meta["coverage"] == pytest.approx(1 / 3)
    # Charting below min_coverage: entire column gated off
    _, miss_c, meta_c = H.FeatureCoverageAuditor(min_coverage=0.85).apply_gated_feature(
        df, "f", charting=True
    )
    assert miss_c.all() and meta_c["gated_off"] is True
    assert H.FeatureCoverageAuditor().audit(df, ["f", "nope"]) == {"f": pytest.approx(1 / 3), "nope": 0.0}


def test_no_independent_marginal_combined_api():
    """Module must not expose a marginal-percentile combined-yards helper."""
    assert not hasattr(H, "combined_from_marginals")
    assert not hasattr(H, "independent_combined_percentile")


def test_score_slate_routes_by_position():
    slate = pd.concat([wr_frame(), rb_frame()], ignore_index=True)
    out = H.score_slate(slate, n_sims=120)
    assert set(out.loc[out.challenger_model.eq("A_hurdle_receiving"), "player_game_id"]) == {"a", "b", "c"}
    assert set(out.loc[out.challenger_model.eq("C_joint_rb"), "player_game_id"]) == {"x", "y"}
    assert out.research_only.all() and (out.production_weight == 0).all() and (~out.projection_ready).all()


def test_calibration_and_metric_bundle():
    y = np.array([0, 1, 1, 0, 1, 0, 0, 1])
    p = np.array([0.1, 0.8, 0.7, 0.2, 0.6, 0.3, 0.15, 0.9])
    ece = calibration_error(y, p, n_bins=4)
    assert 0 <= ece <= 1
    b = metric_bundle(y, p, y_cont=np.ones(8) * 10, pred_cont=np.ones(8) * 9)
    assert b["n"] == 8 and b["mae"] == pytest.approx(1.0)


def test_corr_matrix_positive_definite():
    assert np.linalg.eigvalsh(np.asarray(H.ModelCJointRBConfig().corr_matrix)).min() > 0


def test_map_matchup12_does_not_invent_ox_columns():
    raw = pd.DataFrame({
        "game_id": ["g1"], "player_id": ["p1"], "pos": ["WR"],
        "exp_targets": [7.0], "tgt_share_l7": [0.2], "catch_rate_l7": [0.65],
        "air_share_l7": [0.25], "expl_rate_l7": [0.1], "snap_pct_l3": [0.8],
    })
    mapped = H.map_matchup12_inputs(raw)
    assert "ox_p20_per_target" not in mapped.columns
    assert mapped.air_yard_share.iloc[0] == pytest.approx(0.25)
    assert mapped.catch_prob.iloc[0] == pytest.approx(0.65)
