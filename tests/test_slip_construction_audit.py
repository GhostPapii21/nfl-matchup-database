import pytest
from engines.slip_construction_audit import audit, joint_frequency, learning_records

def slip():
    return {"id":"s1","placed_at":"2026-12-01T12:00:00Z","settled_at":"2026-12-01T22:00:00Z","legs":[{"event_id":"g","player_id":"p","market":"rush","direction":"over","line":100,"median":80,"p25":60,"p75":105,"actual":90,"probability":0.3,"result":"loss","forecast_at":"2026-12-01T11:00:00Z","kickoff":"2026-12-01T18:00:00Z"}]}

def test_reach():
    r=audit([slip()])
    assert r["rows"][0]["flags"]==["over_reach_vs_projection"]
    assert r["attribution_fraction"]=={"structure_signal":1}
    assert not r["causal_attribution"]
    assert next(learning_records(r,slip()["settled_at"]))["projection_weight_updates"] is False

def test_joint():
    assert joint_frequency([[True,True],[False,False]])["joint_frequency"]==0.5
    with pytest.raises(ValueError):
        joint_frequency([[True],[True,False]])

def test_chronology():
    s=slip()
    s["legs"][0]["forecast_at"]="2026-12-01T13:00:00Z"
    with pytest.raises(ValueError):
        audit([s])

def test_void():
    s=slip()
    s["legs"][0]["result"]="void"
    assert audit([s])["rows"][0]["outcome"]=="void"

def test_duplicate():
    with pytest.raises(ValueError):
        audit([slip(),slip()])


def test_five_and_six_leg_outcomes_remain_distinct():
    a, b = slip(), slip()
    a["id"], b["id"] = "five", "six"
    a["legs"] *= 5
    b["legs"] *= 6
    summary = audit([a, b])
    assert summary["slip_hit_rate_by_original_leg_count"]["5"]["counts"] == {"loss": 1}
    assert summary["slip_hit_rate_by_original_leg_count"]["6"]["counts"] == {"loss": 1}


def test_future_slips_do_not_raise_earlier_exposure_flags():
    a = slip()
    b = slip()
    b["id"] = "later"
    b["placed_at"] = "2026-12-01T13:00:00Z"
    summary = audit([b, a], exposure_limit=1)
    assert "redundant_exposure" not in summary["rows"][0]["flags"]


def test_joint_archive_requires_matching_game_and_trials():
    from engines.slip_construction_audit import joint_from_archives
    a = dict(game_id="g", execution_id="run", input_hash="sha", method="mc",
             scenario="unconditional", seed=2, trial_ids=[0, 1], hits=[True, False])
    assert joint_from_archives([a, dict(a, hits=[True, True])])["joint_frequency"] == .5
    for invalid in (dict(a, game_id="other"), dict(a, trial_ids=[1, 0]), dict(a, seed=3)):
        with pytest.raises(ValueError, match="share an execution"):
            joint_from_archives([a, invalid])
