"""The benchmark's own arithmetic."""
import numpy as np
import pandas as pd
import pytest

from engines.sim_v7 import bias_repair as B
from engines.sim_v7 import walkforward as W
from engines.sim_v7 import walkforward_score as S


def test_grid_crps_matches_the_exact_sample_crps():
    x = np.random.default_rng(1).gamma(3, 20, 20_000)
    assert S.crps(np.quantile(x, W.LEVELS), 75.0) == pytest.approx(B.crps_sample(x, 75.0), rel=0.01)
    assert S.crps(np.full(200, 5.0), 9.0) == pytest.approx(4.0)


def test_told_script_uses_the_draws_nearest_the_real_margin():
    margin = np.arange(-1000, 1000) / 20
    assert W.told_script(margin * 2, margin, 10.0) == pytest.approx(20.0, abs=0.3)


def test_paired_difference_is_zero_for_the_same_forecast():
    a = pd.DataFrame({"gid": ["a", "a", "b"], "ae": [1.0, 2.0, 3.0]})
    assert S.paired(a, a, "ae") == {"diff": 0.0, "lo": 0.0, "hi": 0.0}
    assert S.paired(a, a.assign(ae=a.ae - 1), "ae")["diff"] == -1


def test_a_push_is_not_scored_and_profit_uses_the_real_price():
    rows = {("g", "p", "rec_yds"): dict(actual=50.0, played=True, week=3, role="SKILL",
                                        grid={"mc": np.full(200, 60.0), "gr": np.full(200, 40.0)})}
    line = dict(game_id="g", pid="p", market="rec_yds", book="fanduel", line=50.0, fair_over=0.5, over_dec=1.9, under_dec=1.8)
    assert S.book_rows(rows, pd.DataFrame([line]), "mc").empty
    got = S.book_rows(rows, pd.DataFrame([line | {"line": 45.5}]), "mc").iloc[0]
    assert got.decision == "PASS_MC_GR_DISAGREE" and got.brier == 0 and got.hit == 1 and got.profit == pytest.approx(0.9)
    lost = S.book_rows(rows, pd.DataFrame([line | {"line": 45.5}]), "gr").iloc[0]
    assert lost.hit == 0 and lost.profit == -1


def test_a_book_that_is_not_approved_stops_the_run():
    with pytest.raises(SystemExit):
        S.books({}, pd.DataFrame({"book": ["fanduel", "caesars"]}))
    assert set(S.APPROVED) == {"fanduel", "draftkings", "pinnacle", "betmgm"}


def test_rmse_change_and_interval_coverage():
    a = pd.DataFrame({"gid": ["a", "a", "b"], "se": [9.0, 9.0, 9.0]})
    got = S.paired_rmse(a, a.assign(se=4.0))
    assert got == {"diff": -1.0, "lo": -1.0, "hi": -1.0}
    q = (np.arange(200) + 0.5) / 2                       # uniform on 0 to 100
    rows = {("g", "p", "rec_yds"): dict(actual=v, grid={"mc": q}, told={}) for v in [93.0]}
    one = S.score_rows(rows, list(rows), "mc").iloc[0]
    assert not one.in80 and one.in90 and one.se == pytest.approx((50 - 93) ** 2)


def test_total_and_rush_plus_receiving_are_scored():
    assert {"total", "rush_rec_yds"} <= set(S.EVENTS) and "rush_rec_yds" in S.FLOOR
