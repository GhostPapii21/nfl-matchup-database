from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from model_v1.model import Linear, grade, probs, pmf_multipliers

FEAT = Path(__file__).resolve().parents[2] / "data/model_v1/features/game_features.csv"


def test_linear_shrinks_to_market_when_penalty_huge():
    rng = np.random.default_rng(0)
    d = pd.DataFrame({"spread_line": rng.normal(0, 6, 500), "x": rng.normal(0, 1, 500)})
    d["result"] = 0.5 * d.spread_line + 3 * d.x + rng.normal(0, 1, 500)
    m = Linear("spread_line", ["x"], "result", lam=1e9).fit(d)
    assert abs(m.b[1] - 1) < 1e-3 and abs(m.b[2]) < 1e-3
    m = Linear("spread_line", ["x"], "result", lam=1e-6).fit(d)
    assert abs(m.b[2] - 3) < 0.35   # with no shrinkage the feature is learned (per sd of x ~ 1)


def test_grade():
    r = pd.Series({"result": 3.0, "total": 44.0})
    assert grade("spread", "home", -3.0, r) == "push"
    assert grade("spread", "away", 3.0, r) == "push"
    assert grade("spread", "home", -2.5, r) == "win"
    assert grade("total", "over", 43.5, r) == "win" and grade("total", "under", 44.0, r) == "push"
    assert grade("moneyline", "away", np.nan, r) == "lose"


def test_probs_near_even_at_market_mean_and_monotone():
    t = pd.DataFrame({"spread_line": [3.0, -7.0, 6.5] * 50, "result": [3, -10, 7] * 50,
                      "total_line": [44.0] * 150, "total": [41, 47, 44] * 50})
    mult = pmf_multipliers(t)
    row = pd.Series({"spread_line": 6.5, "total_line": 44.5})
    p = probs(6.5, 44.5, row, mult)
    c = p["p_home_cover"] / (1 - p["p_side_push"])
    assert 0.4 < c < 0.6 and 0.4 < p["p_over"] < 0.6   # key numbers skew the pmf, so not exactly 0.5
    assert probs(8.5, 44.5, row, mult)["p_home_cover"] > p["p_home_cover"] > probs(4.5, 44.5, row, mult)["p_home_cover"]


@pytest.mark.skipif(not FEAT.exists(), reason="run python -m model_v1.features first")
def test_features_only_use_earlier_games():
    f = pd.read_csv(FEAT, parse_dates=["kickoff_utc", "feature_asof_utc", "cutoff_utc"])
    f = f.dropna(subset=["feature_asof_utc"])
    assert (f.feature_asof_utc < f.cutoff_utc).all()
    assert (f.cutoff_utc <= f.kickoff_utc).all()
