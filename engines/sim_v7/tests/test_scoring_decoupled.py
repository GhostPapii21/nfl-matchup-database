"""Points come from limited chances; the yardage shock follows them and never the other way round."""
import numpy as np
import pytest

from engines.sim_v7 import data as D
from engines.sim_v7 import engine as E
from engines.sim_v7 import scoring as S

N = 200_000


def draw(td=2.6, fg=1.7, seed=1):
    return S.draw_scores(np.random.default_rng(seed), td, fg, N)


def test_means_are_kept_and_chances_limit_the_total():
    td, fg = draw()
    assert td.mean() == pytest.approx(2.6, abs=0.02) and fg.mean() == pytest.approx(1.7, abs=0.02)
    assert (td + fg).max() <= S.SCORING_CHANCES


def test_a_very_high_mean_still_fits_its_chances():
    td, fg = draw(9.0, 2.0)
    assert td.mean() == pytest.approx(9.0, abs=0.03) and fg.mean() == pytest.approx(2.0, abs=0.03)


@pytest.mark.parametrize("bad", [(-1, 1), (float("nan"), 1), (1, float("inf"))])
def test_bad_means_are_refused(bad):
    with pytest.raises(ValueError):
        draw(*bad)


def test_margin_spread_is_near_real_games():
    a, b = (7 * t + 3 * f for t, f in (draw(seed=1), draw(seed=2)))
    assert 11.5 < (a - b).std() < 13.5    # 2024-26 margin misses against the closing spread: 11.9 to 12.6


def test_yardage_shock_has_mean_one_and_follows_points():
    td, fg = draw()
    e = S.efficiency_shock(np.random.default_rng(3).standard_normal(N), 7.0 * td + 3 * fg, 0.20)
    assert e.mean() == pytest.approx(1.0, abs=0.01)
    assert np.corrcoef(e, 7 * td + 3 * fg)[0, 1] == pytest.approx(S.POINTS_YARDS_LINK, abs=0.03)
    assert np.isfinite(S.efficiency_shock(np.zeros(50), np.full(50, 20.0), 0.2)).all()


def test_live_simulation_margin_and_yards_per_attempt_link():
    c = {t: D.team_context(t, "2025-12-08") for t in ("CIN", "NO")}
    plans = {"CIN": E.mc_team_plan(c["CIN"], c["NO"], 25.0), "NO": E.mc_team_plan(c["NO"], c["CIN"], 20.0)}
    X = E.mc_batch(c, plans, 30_000, np.random.default_rng(1))
    assert 11.0 < (X["CIN|pts"] - X["NO|pts"]).std() < 14.0
    qb = c["CIN"].players.gsis.iloc[0]
    ypa = X[f"{qb}|passyds"] / np.maximum(X[f"{qb}|att"], 1)
    assert 0.25 < np.corrcoef(ypa, X["CIN|pts"])[0, 1] < 0.65    # real games: .60
