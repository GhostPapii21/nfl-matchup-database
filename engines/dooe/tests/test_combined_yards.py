import numpy as np
from engines.dooe.slate import player_series, PLAYER_MARKETS

def test_combined_yards_uses_same_drive_draws_not_sum_of_percentiles():
    o={"p_targets":np.array([[4],[3],[2]]),
       "p_rec":np.array([[2],[1],[1]]),
       "p_rec_yds":np.array([[100.],[0.],[0.]]),
       "p_rec_td":np.zeros((3,1)),
       "p_carries":np.array([[10],[12],[9]]),
       "p_rush_yds":np.array([[0.],[0.],[100.]]),
       "p_rush_td":np.zeros((3,1)),
       "scrambles":np.zeros(3),
       "scr_yds":np.zeros(3),
       "scr_td":np.zeros(3)}
    r=player_series(o,0,0,False)
    assert "rush_rec_yds" in PLAYER_MARKETS
    np.testing.assert_array_equal(r["rush_rec_yds"],np.array([100.,0.,100.]))
    assert np.median(r["rush_rec_yds"]) == 100
    assert np.median(r["rush_yds"]) + np.median(r["rec_yds"]) == 0

def test_player_without_rush_share_has_receiving_yards_as_combined():
    o={"p_targets":np.array([[1],[2]]),
       "p_rec":np.array([[1],[1]]),
       "p_rec_yds":np.array([[12.],[7.]]),
       "p_rec_td":np.zeros((2,1))}
    r=player_series(o,0,None,False)
    np.testing.assert_array_equal(r["rush_rec_yds"],[12,7])
