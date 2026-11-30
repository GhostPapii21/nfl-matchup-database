import pytest
from tools.research_line_thresholds import thresholds,load
from tools.compare_monday_market_snapshot import _research_over
def test_reference_exact_fd_dk_lines_and_aliases():
    assert thresholds("Jalen Coker","rec_yds")== (44.5,)
    assert thresholds("Chuba Hubbard","rec_yds")== (18.5,19.5)
    assert thresholds("Kenny Gainwell","rush_rec_yds")== (41.5,43.5)
    assert thresholds("Kenneth Gainwell","rush_rec_yds")== (41.5,43.5)
    assert thresholds("Ted Hurst III","anytime_td")== (.5,)
    assert thresholds("Mitchell Evans","anytime_td")== (.5,)
    assert thresholds("Jalen Coker","rec_yds","wrong game")== ()

def test_real_draw_over_probability_lookup_not_interpolation():
    row={"market":"rec_yds","engine":"dooe","p_over":{"44.5":.273}}
    assert _research_over(row,44.5)==pytest.approx(.273)
    assert _research_over(row,45.5) is None
    row={"market":"anytime_td","td_probability":.14}
    assert _research_over(row,.5)==pytest.approx(.14)
    row={"market":"rush_rec_yds","line_probabilities":[{"book":"research_reference","line":43.5,"p_over":.42}]}
    assert _research_over(row,43.5)==pytest.approx(.42)
