import numpy as np
import pandas as pd
import pytest

from sweetspot.board import build_board, make_slips, pick_legs
from sweetspot.confidence import RUNGS, band, break_even, confidence, gap


def test_break_even():
    assert break_even(-110) == pytest.approx(110 / 210)
    assert break_even(150) == pytest.approx(0.4)


def test_gap_capped():
    assert gap(200, 50) == 1.0
    assert gap(0, 50) == -1.0
    assert gap(55, 50) == pytest.approx(0.1)
    assert gap(12, 5) == pytest.approx(0.7)  # denominator floors at 10


def test_bands():
    assert band(0.65) == "60-70% SWEET SPOT"
    assert band(0.75) == "70-80%"
    assert band(0.85) == "80%+"
    assert band(0.55) == "below 60%"


@pytest.mark.parametrize("market", ["rec_yds", "rush_yds", "receptions", "combined_yds"])
def test_ladder_is_monotone(market):
    ks = RUNGS[market]
    p = [confidence(market, 50.5 if market != "receptions" else 4.5, k, 0.5, 52) for k in ks]
    assert all(a > b for a, b in zip(p, p[1:])), p  # deeper step-down = more likely
    assert all(0 < x < 1 for x in p)


def test_engine_and_price_move_confidence_up():
    base = confidence("rec_yds", 60.5, -10, 0.5)
    assert confidence("rec_yds", 60.5, -10, 0.5, engine_median=75) > base
    assert confidence("receptions", 4.5, -1, 0.6) > confidence("receptions", 4.5, -1, 0.5)
    assert confidence("rec_yds", 60.5, -10, 0.6) == pytest.approx(base)  # yards: price term is 0 (2024-25 lines all -110)
    assert confidence("rec_yds", 60.5, -10, None) == pytest.approx(base)


def test_bad_rung():
    with pytest.raises(ValueError):
        confidence("rec_yds", 60.5, -5)
    with pytest.raises(ValueError):
        confidence("pass_yds", 250.5, 0)


def test_board_and_slips():
    R = pd.DataFrame({"game_id": [f"G{i}" for i in range(6)] * 2, "player": [f"P{i}" for i in range(12)],
                      "market": ["rec_yds"] * 6 + ["receptions"] * 6, "line": [55.5] * 6 + [4.5] * 6,
                      "proj_med": [70] * 6 + [5.5] * 6})
    B = build_board(R)
    assert set(B.rung) >= {"line-15", "line-10", "main line", "line+10", "line+15", "line-2", "line-1", "line+1", "line+2"}
    assert (B.threshold >= 1.5).all()
    assert B.confidence.between(0.5, 1).all()
    legs = pick_legs(B, 0.7)
    assert (legs.side == "OVER").all() and (legs.confidence >= 0.7).all()
    assert legs.groupby(["game_id", "player", "market"]).size().max() == 1
    slips = make_slips(legs, 3, 3)
    assert slips and all(len(s) == 3 and s.game_id.nunique() == 3 for s in slips)
    players = np.concatenate([s.player.values for s in slips])
    assert len(players) == len(set(players))
