from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engines.sim_v7.gr_workload import reallocate_replay
from engines.spatial.sim import simulate_team
from engines.spatial.tests.test_spatial import synth
from personnel.ledger import PersonnelError
from personnel.workload import mask_zero_td, probabilities


def test_absolute_shares_relative_to_skill_pool_and_exact_zero():
    baseline = np.array([[.2, .3, .4, .1], [.3, .1, .5, .1]])
    out = probabilities(baseline, ["QB", "A", "B", "OTHER"],
                        {"A": {"carry_share": .55}, "B": {"carry": 0}}, "carry", qb="QB")
    assert np.allclose(out.sum(1), 1)
    assert np.allclose(out[:, 0], baseline[:, 0])
    assert np.allclose(out[:, 1] / (1 - out[:, 0]), .55)
    assert (out[:, 2] == 0).all()
    assert mask_zero_td(np.array([.4, .4, .2]), ["A", "B"],
                        {"B": {"carry": 0}}, "carry")[1] == 0
    with pytest.raises(PersonnelError, match="infeasible"):
        probabilities(np.array([.2,.5,.3]), ["A","B","OTHER"],
                      {"A":{"target_share":.6},"B":{"target_share":.6}}, "target")


def test_spatial_draws_respect_absolute_target_and_skill_carry_share():
    spec = synth()
    spec.canonical_workload = {"p0": {"target_share": .42}, "p1": {"target_share": 0},
                               "r0": {"carry_share": .48}, "r1": {"carry_share": 0}}
    out = simulate_team(spec, np.zeros(2500), 77)
    assert np.array_equal(out["targets"].sum(1), out["N_pass"])
    assert np.array_equal(out["carries"].sum(1), out["N_rush"])
    assert out["targets"][:, 0].sum() / out["N_pass"].sum() == pytest.approx(.42, abs=.01)
    assert out["carries"][:, 0].sum() / out["N_rush"].sum() == pytest.approx(.48, abs=.01)
    for key in ("targets", "rec", "rec_td", "carries", "rush_td"):
        assert not out[key][:, 1].any()


def test_gr_replay_conserves_counts_with_identical_canonical_semantics():
    n = 3000
    P = pd.DataFrame([("q","QB"),("a","SKILL"),("b","SKILL")], columns=["gsis","role"])
    H = pd.DataFrame([("q",0,1),("a",6,8),("b",12,5)], columns=["gsis","tgt","car"])
    resource = dict(a=np.array([5.,8.]), b=np.array([3.,6.]))
    ctx = SimpleNamespace(team="KC", players=P, pgame=H, games=pd.DataFrame({"pa":[22],"tagged_targets":[20],"ra":[20]}),
                          rec_yards=resource, rush_yards=resource)
    ones = lambda x: np.full(n,x,dtype=np.int32)
    data = {"q|att": ones(30), "q|cmp": ones(20), "q|passtd": ones(2), "q|car": ones(3),
            "a|rushtd": ones(1), "b|rushtd": ones(0)}
    reallocate_replay(data, ctx, ones(25), {"a":{"target_share":.42,"carry_share":.48},
                      "b":{"target_share":0,"carry_share":0}}, np.random.default_rng(77), canonical=True, replay_targets=ones(27))
    assert data["a|tgt"].mean() / 27 == pytest.approx(.42, abs=.01)
    assert (data["q|att"] == 30).all() and (data["KC|team_targets"] == 27).all()
    assert data["a|car"].mean() / 22 == pytest.approx(.48, abs=.01)
    assert not any(data[f"b|{k}"].any() for k in ("tgt","rec","rectd","car","rushtd"))
    for key, other, count in [("tgt","targets",27),("rec","receptions",20),
                               ("rectd","receiving_td",2),("car","carries",22),("rushtd","rush_td",1)]:
        assert ((data["a|"+key]+data["b|"+key]+data["KC|other_"+other])==count).all()
