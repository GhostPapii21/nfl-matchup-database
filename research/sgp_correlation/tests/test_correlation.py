import numpy as np, pytest
from scipy import stats
from research.sgp_correlation import correlation as C


def test_lift_independent_is_near_one():
    r = np.random.default_rng(1); a = r.random(200000) < .5; b = r.random(200000) < .4
    assert abs(C.event_lift(a, b) - 1) < 0.02


def test_lift_perfect_positive():
    a = np.array([1, 0, 1, 0, 1, 0]); assert C.event_lift(a, a) == pytest.approx(2.0)
    assert C.phi(a, a) == pytest.approx(1.0)


def test_tetrachoric_roundtrip():
    for rho in (-0.4, 0.0, 0.3, 0.7):
        ta = tb = stats.norm.ppf(1 - 0.5)
        pab = C._bvn_both_above(ta, tb, rho)
        assert C.tetrachoric_rho(0.5, 0.5, pab) == pytest.approx(rho, abs=1e-3)


def test_tetrachoric_unequal_marginals():
    pab = C._bvn_both_above(stats.norm.ppf(1 - .3), stats.norm.ppf(1 - .6), 0.5)
    assert C.tetrachoric_rho(.3, .6, pab) == pytest.approx(0.5, abs=1e-3)


def test_copula_two_leg_matches_bvn_and_independence():
    p = [.5, .5]; R = np.array([[1, .5], [.5, 1]])
    out = C.gaussian_copula_joint(p, R, n=400000)
    assert out["p_joint"] == pytest.approx(1 / 3, abs=4 * out["se"] + 1e-3)  # P(both>0) = 1/4 + asin(.5)/(2 pi) = 1/3
    ind = C.gaussian_copula_joint([.5, .4, .3], np.eye(3), n=400000)
    assert ind["p_joint"] == pytest.approx(.06, abs=5 * ind["se"])


def test_nearest_psd_fixes_incoherent_pairwise_matrix():
    R = np.array([[1, .9, -.9], [.9, 1, .9], [-.9, .9, 1]])  # not PSD
    assert np.linalg.eigvalsh(R).min() < 0
    R2 = C.nearest_psd_corr(R); assert np.linalg.eigvalsh(R2).min() > -1e-9 and np.allclose(np.diag(R2), 1)


def test_joint_from_shared_draws_exact_and_independent_streams():
    g = np.random.default_rng(2).normal(size=100000)  # shared game state
    d = {"a": g + np.random.default_rng(3).normal(size=100000), "b": g + np.random.default_rng(4).normal(size=100000)}
    sh = C.joint_from_draws(d, [("a", ">", 0), ("b", ">", 0)])
    assert sh["lift"] > 1.2  # shared state -> positive dependence
    ind = {"a": np.random.default_rng(5).normal(size=100000), "b": np.random.default_rng(6).normal(size=100000)}
    assert abs(C.joint_from_draws(ind, [("a", ">", 0), ("b", ">", 0)])["lift"] - 1) < 0.03  # separate streams -> independence
    with pytest.raises(ValueError): C.joint_from_draws({"a": np.zeros(3), "b": np.zeros(4)}, [("a", ">", 0), ("b", ">", 0)])


def test_sgp_edge_math():
    r = C.sgp_edge(0.40, 3.0, p_joint_se=0.0, min_edge=0.03)
    assert r["ev"] == pytest.approx(0.2) and r["qualifies"]
    r2 = C.sgp_edge(0.40, 3.0, p_joint_se=0.05, min_edge=0.03)  # conservative p=.35 -> EV .05
    assert r2["ev_conservative"] == pytest.approx(0.05) and r2["qualifies"]
    r3 = C.sgp_edge(0.34, 2.9, p_joint_se=0.0, min_edge=0.03)  # EV -.014
    assert not r3["qualifies"]
    assert C.american_to_decimal(+150) == pytest.approx(2.5) and C.american_to_decimal(-200) == pytest.approx(1.5)


def leg(player, team, role, market, side="over"): return dict(player=player, team=team, role=role, market=market, side=side)


def test_screen_flags_banned_redundant_and_conflicts():
    v = C.screen_legs([leg("Q", "A", "QB1", "pass_yds")]); assert any("banned" in x for x in v)
    v = C.screen_legs([leg("W", "A", "R1", "rec_yds"), leg("W", "A", "R1", "receptions")]); assert any("redundant" in x for x in v)
    v = C.screen_legs([leg("B", "A", "RB1", "rush_yds"), leg("T", "A", "TEAM", "team_pass_attempts")]); assert any(x.startswith("C1") for x in v)
    v = C.screen_legs([leg("B", "A", "RB1", "rush_yds"), leg("B2", "B", "RB1", "rush_yds")]); assert any(x.startswith("C4") for x in v)
    v = C.screen_legs([leg("W", "A", "R1", "rec_yds"), dict(player=None, team="A", role="GAME", market="total", side="under")]); assert any(x.startswith("C5") for x in v)
    assert C.screen_legs([leg("W", "A", "R1", "rec_yds"), leg("B", "A", "RB1", "rush_yds")]) == []


def test_game_log_matrix_shape_and_sign():
    import pandas as pd
    r = np.random.default_rng(7); g = r.normal(size=500)
    df = pd.DataFrame({"x": g + r.normal(size=500) * .5, "y": g + r.normal(size=500) * .5, "z": -g + r.normal(size=500) * .5})
    names, m, n = C.game_log_corr_matrix(df, ["x", "y", "z"])
    assert n == 500 and m[0, 1] > .5 and m[0, 2] < -.5 and np.allclose(np.diag(m), 1)
