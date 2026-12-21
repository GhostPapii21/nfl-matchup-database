"""Regression tests for the 2026-12-21 Bias repair: integrity gate, joint TD capacity, QB fallback, thin priors."""
import numpy as np
import pandas as pd
import pytest

from engines.sim_v7 import bias_repair as B
from engines.sim_v7 import calibration_gate as CG
from engines.sim_v7 import engine as E


class _Ctx:
    def __init__(self, team, players):
        self.team = team
        self.players = pd.DataFrame(players)


def _ctxs():
    return {"AAA": _Ctx("AAA", {"gsis": ["q", "w"], "role": ["QB", "SKILL"]})}


def _draws(n=4):
    z = np.zeros(n)
    X = {"q|att": z + 30, "q|cmp": z + 20, "q|passtd": z + 1, "q|car": z + 2, "q|rushtd": z,
         "w|tgt": z + 8, "w|rec": z + 5, "w|rectd": z + 1, "w|car": z, "w|rushtd": z, "w|rushyds": z,
         "w|recyds": z + 60, "AAA|team_targets": z + 30, "AAA|team_skill_designed": z + 20,
         "AAA|pts": z + 14, "AAA|q1": z + 7, "AAA|q2": z, "AAA|q3": z + 7, "AAA|q4": z}
    return X


def test_integrity_passes_valid_draws():
    assert B.opportunity_integrity(_draws(), _ctxs())["status"] == "PASS"


@pytest.mark.parametrize("key,value,rule", [
    ("w|rec", 9, "rec_exceeds_tgt"), ("q|cmp", 31, "cmp_exceeds_att"), ("w|rectd", 6, "rectd_exceeds_rec"),
    ("w|rushtd", 1, "rushtd_exceeds_car"), ("w|tgt", -1, "negative_or_fractional_count"),
    ("w|rec", 2.5, "negative_or_fractional_count"), ("w|recyds", np.nan, "non_finite"),
    ("AAA|q4", 3, "quarters_do_not_sum_to_points"), ("w|tgt", 31, "player_targets_exceed_team_targets")])
def test_integrity_refuses_impossible_draws(key, value, rule):
    X = _draws()
    X[key] = X[key].copy()
    X[key][1] = value
    res = B.opportunity_integrity(X, _ctxs())
    assert res["status"] == "REFUSED"
    assert rule in {f["rule"] for f in res["failures"]}


def test_integrity_refuses_empty_ragged_and_inactive():
    assert B.opportunity_integrity({}, _ctxs())["status"] == "REFUSED"
    X = _draws()
    X["w|tgt"] = X["w|tgt"][:2]
    assert B.opportunity_integrity(X, _ctxs())["failures"][0]["rule"] == "ragged_or_empty_arrays"
    res = B.opportunity_integrity(_draws(), _ctxs(), excluded={"w"})
    assert "inactive_player_simulated" in {f["rule"] for f in res["failures"]}


def test_capacity_alloc_never_exceeds_capacity_and_conserves_total():
    rng = np.random.default_rng(0)
    n = 5000
    cap = np.column_stack([rng.integers(0, 3, n), rng.integers(0, 2, n), np.full(n, 10**6)])
    total = rng.integers(0, 5, n)
    A, spill = E._capacity_alloc(rng, total, np.array([0.6, 0.3, 0.1]), cap)
    assert (A <= cap).all() and (spill == 0).all()
    assert (A.sum(1) == total).all()


def test_capacity_alloc_spills_when_nothing_fits():
    rng = np.random.default_rng(1)
    A, spill = E._capacity_alloc(rng, np.array([2, 1]), np.array([0.5, 0.5]), np.zeros((2, 2), dtype=np.int64))
    assert (A == 0).all() and spill.tolist() == [2, 1]


def test_crps_sample_matches_definition():
    rng = np.random.default_rng(2)
    x = rng.normal(0, 1, 400)
    a = 0.3
    brute = np.mean(np.abs(x - a)) - 0.5 * np.mean(np.abs(x[:, None] - x[None, :]))
    assert abs(B.crps_sample(x, a) - brute) < 1e-9


def test_anchor_map_is_monotone_and_identity_without_data():
    assert np.allclose(B.fit_anchor_map(np.array([]), 100), B.GRID)
    g = B.fit_anchor_map(np.random.default_rng(3).random(50) ** 2, 25)
    assert (np.diff(g) >= 0).all() and g.min() >= 0 and g.max() <= 1


def test_completed_before_excludes_same_window_games():
    cat = [("early", "2026-12-20", "13:00"), ("late", "2026-12-20", "16:25"), ("prev", "2026-12-14", "13:00"),
           ("snf", "2026-12-20", "20:20")]
    ids, ok = B.completed_before(cat, "2026-12-20", "16:25")
    assert ok and ids == ["prev"]          # 1 pm game not surely final at 4:25 pm kickoff
    ids, _ = B.completed_before(cat, "2026-12-20", "20:20")
    assert set(ids) == {"early", "prev"}   # the 4:25 game may still be running at 8:20 pm


def test_distribution_gate_requires_engine_features_and_validation():
    art = dict(engine="e1", feature_signature=list(B.REPLAY_FEATURES), distribution_status="VALIDATED",
               holdout_scorecard={"markets_significantly_worse": []}, as_of="2026-12-21T12:00:00Z")
    assert CG.distribution_calibration_eligibility(art, "e1", B.REPLAY_FEATURES)["eligible"]
    assert not CG.distribution_calibration_eligibility(art, "e2", B.REPLAY_FEATURES)["eligible"]
    assert not CG.distribution_calibration_eligibility(art, "e1", CG.FEATURES)["eligible"]
    assert not CG.distribution_calibration_eligibility({**art, "distribution_status": "NOT_VALIDATED"}, "e1",
                                                       B.REPLAY_FEATURES)["eligible"]
    assert not CG.distribution_calibration_eligibility(art, "e1", B.REPLAY_FEATURES,
                                                       kickoff_utc="2026-12-21T11:00:00Z")["eligible"]


def test_real_replay_game_has_no_integrity_failures():
    """Exact-engine smoke on a real game whose starting QB was inactive (the RB-as-QB bug)."""
    from engines.sim_v7 import data as D
    D.PBP_FILES[2026] = B.PBP_2026_REPLAY
    import tempfile, json, os
    with tempfile.TemporaryDirectory() as d:
        recs = B.replay_week(2026, 9, d, n=300, log=lambda m: None)
        sea = next(r for r in recs if r["game_id"] == "2026_09_ARI_SEA")
        assert sea["status"] == "OK", sea.get("integrity")
        qbs = [p for p in sea["players"] if p["team"] == "SEA" and p["role"] == "QB"]
        assert len(qbs) == 1 and qbs[0]["pos"] == "QB"
        assert len({p["player_id"] for p in sea["players"]}) == len(sea["players"])
        assert all(r["status"] == "OK" for r in recs)


def test_team_history_ids_only_counts_that_team_before_gameday():
    import pandas as pd
    from engines.sim_v7 import bias_repair as BR
    P = pd.DataFrame(dict(
        posteam=["SEA", "SEA", "LV", "SEA"],
        game_date=["2024-12-01", "2024-12-08", "2025-09-07", "2025-09-07"],
        passer_player_id=["geno", "geno", "geno", "darnold"],
        receiver_player_id=["dk", None, "x", "jsn"],
        rusher_player_id=[None, "walker", None, None]))
    h = BR._team_history_ids(P, "SEA", "LV", "2025-09-07")
    assert h["SEA"] == {"geno", "dk", "walker"}   # same-day game not included
    assert h["LV"] == set()
    # roster rule: a SEA-history player active for LV is excluded from SEA
    active = {"SEA": {"darnold", "walker"}, "LV": {"geno"}}
    excl_sea = h["SEA"] - active["SEA"]
    assert "geno" in excl_sea and "walker" not in excl_sea
