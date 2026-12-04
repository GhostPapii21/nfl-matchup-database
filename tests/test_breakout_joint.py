import numpy as np
import pytest

from engines.breakout_joint import PlayerPrior, conditional_tail, simulate_breakout


PRIORS = [
    PlayerPrior("alpha", "available", 8, .65, 12, 8),
    PlayerPrior("depth", "conditional_available", 1, .55, 13, 8),
    PlayerPrior("fixed", "available", 3, .6, 9, 0),
    PlayerPrior("inactive", "unavailable", 50),
    PlayerPrior("unknown", "unknown", None),
    PlayerPrior("role_missing", "available", None),
    PlayerPrior("OTHER", "available", 2),
]


def run(**kw):
    return simulate_breakout(PRIORS, concentration=25, seed=13, **kw)


def test_attempt_budget_and_role_evidence():
    attempts = np.resize([0, 18, 29, 45], 7000)
    no_target = np.minimum(attempts, 2)
    result = run(team_attempts=attempts, no_target_attempts=no_target)
    np.testing.assert_array_equal(sum(d.targets for d in result.baseline.values()), attempts - no_target)
    np.testing.assert_array_equal(result.no_target_attempts, no_target)
    assert result.player_status["unknown"] == "availability_unknown"
    assert result.player_status["role_missing"] == "role_unknown"
    assert "role_missing" not in result.baseline and "unknown" not in result.baseline
    assert not result.baseline["inactive"].targets.any()
    assert result.player_status["depth"] == "modeled_conditional"
    assert result.baseline["depth"].targets.mean() > 0
    assert result.baseline["OTHER"].yards is None
    depth = result.baseline["depth"]
    assert np.all(depth.receptions <= depth.targets)
    assert np.all(depth.yards[depth.receptions == 0] == 0)
    tail = conditional_tail(depth, min_targets=8, min_yards=50)
    assert 0 < tail["conditioning_draws"] < 7000
    assert tail["yards_given_target_tail"] is not None
    assert conditional_tail(depth, min_targets=99, min_yards=50)["yards_given_target_tail"] is None


def test_correlated_fixed_budget_and_positive_depth_tail():
    result = run(team_target_budgets=np.full(20000, 32))
    a, b = (result.baseline[k] for k in ("alpha", "depth"))
    assert np.cov(a.targets, b.targets)[0, 1] < 0
    assert 1.9 < b.targets.mean() < 2.7
    assert np.var(b.targets) > b.targets.mean()
    assert np.cov(b.targets, b.yards)[0, 1] > 0


@pytest.mark.parametrize("fraction", [0, .55, 1])
def test_paired_suppression_conserves_budget_and_changes_only_named_recipients(fraction):
    budgets = np.full(7000, 34)
    plain = run(team_target_budgets=budgets)
    result = run(team_target_budgets=budgets, suppress_player_id="alpha",
                 suppress_fraction=fraction, redistribution_weights={"depth": 3, "fixed": 1})
    a, b = result.baseline, result.counterfactual
    for name in a:
        for attr in ("targets", "receptions", "yards"):
            np.testing.assert_array_equal(getattr(a[name], attr), getattr(plain.baseline[name], attr))
    np.testing.assert_array_equal(sum(x.targets for x in b.values()), budgets)
    for attr in ("targets", "receptions", "yards"):
        assert np.all(getattr(b["alpha"], attr) <= getattr(a["alpha"], attr))
        for name in ("depth", "fixed"):
            assert np.all(getattr(b[name], attr) >= getattr(a[name], attr))
    np.testing.assert_array_equal(a["OTHER"].targets, b["OTHER"].targets)
    if fraction:
        extra = (b["depth"].targets - a["depth"].targets).sum()
        released = (a["alpha"].targets - b["alpha"].targets).sum()
        assert 0.73 < extra / released < 0.77
    if fraction == 1:
        assert not b["alpha"].yards.any()


def test_invalid_or_unattributed_inputs_refused():
    with pytest.raises(ValueError, match="explicit"):
        run(team_attempts=[24])
    with pytest.raises(ValueError, match="not exceed"):
        run(team_attempts=[24], no_target_attempts=[25])
    with pytest.raises(ValueError, match="both"):
        run(team_attempts=[24], team_target_budgets=[23])
    with pytest.raises(ValueError, match="nonnegative integer"):
        run(team_target_budgets=[.3])
    with pytest.raises(ValueError, match="OTHER"):
        simulate_breakout(PRIORS[:-1], concentration=25, seed=13, team_target_budgets=[25])
    with pytest.raises(ValueError, match="recipient"):
        run(team_target_budgets=[24], suppress_player_id="alpha", suppress_fraction=.1,
            redistribution_weights={"unknown": 1})
