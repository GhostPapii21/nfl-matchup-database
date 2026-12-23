"""Dropback accounting: whose scramble it is, and attempts + sacks + scrambles = dropbacks."""
import numpy as np
import pandas as pd
import pytest

from engines.sim_v7 import data as D
from engines.sim_v7 import scramble as SC

QB, OTHER = "00-0000001", "00-0000002"


def plays(attempts=300, sacks=20, scrambles=40, qb=QB):
    """nflverse shape: on a scramble passer_player_id is blank and the quarterback is the rusher."""
    base = dict(season=2025, week=1, game_date="2025-10-01", pass_touchdown=0, rush_touchdown=0, yardline_100=50, two_point_attempt=0,
                qb_kneel=0, qb_spike=0, qb_hit=0, complete_pass=0, rushing_yards=0.0, qb_dropback=1, qb_scramble=0, sack=0,
                pass_attempt=1, rush_attempt=0, passer_player_id=qb, rusher_player_id=None, receiver_player_id=None)
    rows = [dict(base, receiver_player_id="r" if i % 20 else None) for i in range(attempts)]
    rows += [dict(base, sack=1)] * sacks
    rows += [dict(base, passer_player_id=None, rusher_player_id=qb, qb_scramble=1, pass_attempt=0, rush_attempt=1,
                  rushing_yards=8.0)] * scrambles
    d = pd.DataFrame(rows)
    d["game_id"] = [f"g{i % 10}" for i in range(len(d))]
    return d


@pytest.fixture
def profile(monkeypatch):
    p = pd.concat([plays(), plays(300, 20, 4, OTHER)], ignore_index=True)
    monkeypatch.setattr(SC, "_pbp_scramble", lambda cutoff: p)
    return SC.qb_scramble_profile(QB, "2025-12-01")


def test_scrambles_are_found_when_the_passer_id_is_blank(profile):
    assert profile["sample"] == "qb"
    assert 0.085 < profile["p_scramble"] < 40 / 360     # 40 of 360, pulled a little toward the league's 44 of 684


def test_simulated_totals_equal_the_profile_rates(profile):
    n, per = 40_000, 38
    out = SC.apply_scramble_to_dropbacks(np.random.default_rng(1), n, np.full(n, per), profile)
    assert out["scrambled"].mean() / per == pytest.approx(profile["p_scramble"], abs=0.002)
    assert out["sacked"].mean() / per == pytest.approx(profile["p_sack"], abs=0.002)
    assert np.array_equal(out["attempts"] + out["sacked"] + out["scrambled"], np.full(n, per))
    assert np.array_equal(out["attempts"], out["thrown"] + out["throwaway"])


def test_two_point_tries_are_not_dropbacks(monkeypatch, tmp_path):
    f = tmp_path / "p.parquet"
    pd.concat([plays(), plays(0, 0, 60).assign(two_point_attempt=1)], ignore_index=True).to_parquet(f)
    monkeypatch.setattr(D, "PBP_FILES", {2025: str(f)})
    monkeypatch.setattr(D, "REPO", "")
    assert len(SC._pbp_scramble.__wrapped__("2025-12-01")) == 360


def test_real_2026_scrambles_have_no_passer_and_are_now_credited():
    p = D.load_pbp()
    s = p[(p.season == 2026) & (p.qb_scramble == 1) & (p.rush_attempt == 1) & (p.two_point_attempt != 1)]
    assert len(s) > 500 and s.passer_player_id.isna().all() and s.rusher_player_id.notna().all()
    qb = s.rusher_player_id.value_counts().index[0]
    assert SC.qb_scramble_profile(qb, "2026-12-20")["p_scramble"] > 0.06
