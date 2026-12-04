import numpy as np
import pandas as pd
import pytest

from engines.sim_v7 import target_budget_model as model
from engines.sim_v7.engine import _proxy_target_p, validated_proxy_plan
from engines.trial_targets import partition


def example_plays():
    return pd.DataFrame([
        dict(game_date="2025-01-01", game_id="g", pass_attempt=1, sack=0,
             two_point_attempt=0, posteam="A", defteam="B", qb_hit=hit,
             desc=desc, qb_spike=int(desc=="spike"), complete_pass=cmp,
             receiver_player_id=None)
        for hit, desc, cmp in [(1, "pass batted at line", 0),
                               (0, "spike", 0), (0, "Pass incomplete", 0),
                               (0, "throws the ball away", 0), (1, "Pass complete", 1),
                               (1, "pass tipped at the line", 1)]
    ])


def test_categories_are_exclusive_and_dated_future_data_cannot_change_profile():
    p = example_plays()
    assert model.historical_events(p).sum().to_dict() == dict(
        throwaways=1, spikes=1, batted_passes=1, other_non_targets=0)
    base = model.fit_from_plays(p, "A", "B", "2025-01-02")
    future = p.assign(game_date="2025-01-02", game_id="future", qb_hit=1, desc="pass batted down")
    assert base == model.fit_from_plays(pd.concat([p, future], ignore_index=True), "A", "B", "2025-01-02")
    assert base["league_attempts"] == len(p)


def test_changed_opponent_hit_rate_modifies_team_base():
    plays = example_plays()
    extra = pd.concat([plays.assign(game_id="o", posteam="C", defteam="O", qb_hit=1)]*20)
    all_plays = pd.concat([plays, extra], ignore_index=True)
    a = model.fit_from_plays(all_plays, "A", "B", "2025-01-02")
    b = model.fit_from_plays(all_plays, "A", "O", "2025-01-02")
    assert a["team_base_non_target_rate"] == b["team_base_non_target_rate"]
    assert a["opponent_qb_hit_rate"] < b["opponent_qb_hit_rate"]
    assert a["probability_by_event"]["spikes"] > b["probability_by_event"]["spikes"]


def test_draw_and_writer_enforce_original_target_budget_in_every_trial():
    profile = model.fit_from_plays(example_plays(), "A", "B", "2025-01-02")
    pa = np.arange(0, 200, dtype=int)
    b, other = model.draw(pa, profile, np.random.default_rng(7))
    assert np.array_equal(pa, b + other.sum(axis=1))
    _, arrays = partition(["receiver"], b[:, None], np.zeros_like(b), receiver_target_budget=b,
                          pass_attempts=pa, non_targets=other.sum(1), unclassified_attempts=b*0,
                          **dict(zip(model.EVENTS, other.T)))
    assert np.array_equal(arrays["receiver_target_budget"], b)
    with pytest.raises(ValueError, match="undershoots"):
        partition(["receiver"], [[0]], [0], receiver_target_budget=[1])


def test_suppression_only_moves_share_to_supported_outlets():
    probs = np.array([[.5, .2, .2, .1], [.8, .0, .0, .2]])
    plan = {"target_multipliers": {"primary": .9},
            "scheme_alignment": {"depth": {"11":"slot_proxy"}},
            "available_at_utc": "2025-01-01T22:00:00Z"}
    np.testing.assert_array_almost_equal(_proxy_target_p(probs, ["primary","depth","other"], plan),
                                         [[.45,.25,.2,.1], [.8,.0,.0,.2]])
    with pytest.raises(ValueError, match="cannot override"):
        _proxy_target_p(probs, ["primary","depth","other"], plan, fixed=["primary"])
    assert validated_proxy_plan(plan, "2025-01-02") == plan
    with pytest.raises(ValueError, match="not available"):
        validated_proxy_plan(plan, "2025-01-01")


def test_cli_smoke_runs_share_one_evidence_cutoff(monkeypatch):
    from engines.sim_v7 import cli
    used = []
    def sample(game_id, *, as_of, **kwargs):
        used.append(as_of)
        return {"records": [{"as_of": as_of}]}
    monkeypatch.setattr(cli, "simulate_game", sample)
    assert cli.main(["smoke"]) == 0
    assert len(used) == 2 and used[0] is not None and used[0] == used[1]
