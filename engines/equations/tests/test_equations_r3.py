"""Regression tests for round-3 tier-conditioned W/X (tiers_r3, eq_w3, eq_x3, flags_r3)."""
from __future__ import annotations

import os

import numpy as np
import pytest

from engines.equations import flags_r3 as F, tiers_r3 as TR, eq_w3 as W3, eq_x3 as X3


def test_round3_flags_off_by_default(monkeypatch):
    for k in ("W3", "X3"):
        monkeypatch.delenv(f"NFL_EQ_{k}", raising=False)
        assert F.DEFAULTS_R3[k] is False and F.enabled(k) is False
    monkeypatch.setenv("NFL_EQ_W3", "1")
    assert F.enabled("W3") and not F.enabled("X3")


def test_no_projection_ready_and_no_imports_from_production():
    d = os.path.dirname(F.__file__)
    for f in ("eq_w3.py", "eq_x3.py", "tiers_r3.py", "flags_r3.py"):
        src = open(os.path.join(d, f)).read().replace(" ", "")
        assert "projection_ready=True" not in src
    root = os.path.abspath(os.path.join(d, "..", ".."))
    for sub in ("engines/sim_v7", "engines/spatial", "engines/dooe", "dashboard", "pregame"):
        for dp, _, fs in os.walk(os.path.join(root, sub)):
            for f in fs:
                if f.endswith(".py"):
                    s = open(os.path.join(dp, f), errors="ignore").read()
                    assert "eq_w3" not in s and "eq_x3" not in s and "tiers_r3" not in s, f


@pytest.mark.parametrize("s,a,pos,exp", [
    (0.24, 12.49, "WR", "1A"), (0.30, 12.5, "WR", "1B"), (0.18, 12.5, "WR", "1B"), (0.2399, 9.0, "WR", "2"),
    (0.16, 6.0, "WR", "2"), (0.1599, 6.0, "WR", "3"), (0.15, 6.0, "TE", "2"), (0.1499, 6.0, "TE", "3"),
    (0.17, 13.0, "WR", "2"), (0.05, 3.0, "RB", "3")])
def test_receiver_tier_boundaries(s, a, pos, exp):
    assert TR.receiver_tier(s, a, pos, games=5, targets=30) == exp


def test_missing_metrics_are_U_not_tier3():
    assert TR.receiver_tier(None, 8.0, "WR", 5, 30) == "U"
    assert TR.receiver_tier(0.05, float("nan"), "WR", 5, 30) == "U"
    assert TR.receiver_tier(0.30, 8.0, "WR", 2, 30) == "U"      # too few games
    assert TR.receiver_tier(0.30, 8.0, "WR", 5, 11) == "U"      # too few targets
    assert TR.rb_tier(0.6, None, 0.1, 5, 60) == "U"
    assert TR.rb_tier(0.6, 0.12, 0.05, 2, 60) == "U"


@pytest.mark.parametrize("c,e,t,exp", [(0.55, 0.11, 0.0, "1A"), (0.55, 0.05, 0.10, "1A"), (0.55, 0.109, 0.099, "1B"),
                                       (0.5499, 0.2, 0.2, "2"), (0.38, 0.0, 0.0, "2"), (0.3799, 0.2, 0.2, "3")])
def test_rb_tier_boundaries(c, e, t, exp):
    assert TR.rb_tier(c, e, t, games=5, carries=60) == exp


def test_joint_allocation_never_exceeds_team_targets_and_independent_can():
    rng = np.random.default_rng(1)
    TT = rng.poisson(35, 4000)
    m = np.array([0.30, 0.25, 0.20, 0.15, 0.10])
    k = np.full(5, 30.0)
    J = W3.allocate(rng, TT, m, k, True, 60.0)
    assert (J.sum(1) <= TT).all() and (J >= 0).all()
    I = W3.allocate(rng, TT, m, k, False, 60.0)
    assert (I.sum(1) > TT).any()        # the failure mode the joint draw removes
    assert abs(J[:, 0].mean() / TT.mean() - 0.30 * 0.98 / 1.0) < 0.03


def test_carry_segments_reconcile_with_team_runs():
    rng = np.random.default_rng(2)
    n = 3000
    sc = {"runs": rng.poisson(3.3, (8, n)), "m": np.clip(rng.normal(0, 1.5, (8, n)), -3, 3), "tau": np.arange(8)[:, None] / 8 + 1 / 16 + np.zeros((8, n))}
    m = np.array([0.6, 0.25, 0.05])
    C, other = X3.allocate_segments(rng, sc, m, np.array([25.0, 12.0, 8.0]), ["1B", "2", "3"], {"1B": -0.2, "2": 0.07, "3": 0.05},
                                    {"1B": 2.0, "2": 0.8, "3": -0.4}, 10.0)
    assert np.array_equal(C.sum(1) + other, sc["runs"].sum(0))
    assert (C >= 0).all() and (other >= 0).all()


def test_absent_candidate_gets_zero():
    """A player not in the candidate list is never simulated, and a zero-share candidate gets ~0 targets."""
    rng = np.random.default_rng(3)
    TT = np.full(2000, 35)
    J = W3.allocate(rng, TT, np.array([0.3, 1e-9]), np.array([60.0, 60.0]), True, 60.0)
    assert J[:, 1].mean() < 0.05


class _FakeXS:
    short_pool = np.array([-3.0, -1.0, 0.0, 2.0, 4.0, 7.0, 12.0])
    expl_pool = np.array([13.0, 20.0, 45.0])


def test_rushing_mixture_keeps_negative_gains_and_counts_explosive_once():
    import pandas as pd
    rl = X3.RunLaw(_FakeXS(), pd.DataFrame({"pos": ["RB"], "yards_gained": [3.0], "wt": [1.0], "rusher_player_id": ["x"]}))
    rng = np.random.default_rng(4)
    C = np.full(5000, 1)
    y = rl.draw(rng, C, "nobody", 0.1, np.zeros(5000), np.zeros(5000), 0.0)
    assert (y < 0).mean() > 0.1
    assert abs((y > 12).mean() - 0.1) < 0.02      # explosive share = p_exp, no add-on on top


def test_receiving_law_keeps_zero_and_negative_catches():
    class L(W3.CatchLaw):
        def __init__(self):
            self.neg_pool = {"WR": np.array([-2.0, 0.0])}
            self.pi0 = {"WR": 0.05}
            self.pos_mean, self.pos_cv = {"WR": 12.0}, {"WR": 0.9}
            self.own, self.adot_pos = {}, {"WR": 9.0}
    rng = np.random.default_rng(5)
    R = np.ones(20000, dtype=int)
    for fam in ("gamma", "lognormal"):
        y = L().draw(rng, R, "p", "WR", 9.0, np.zeros(20000), 0.0, 0.02, fam)
        assert 0.03 < (y <= 0).mean() < 0.07 and (y < 0).any()
