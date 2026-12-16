import pandas as pd
from engines.matchup12.fine_grid import display_grid

def test_fine_grid():
    depths = [-11,-10,-5,-1,0,4,5,9,10,14,15,19,20,24,25,29,30,None]
    p = pd.DataFrame(dict(week=1, pass_attempt=1, receiver_player_id="p",
        sack=0, two_point_attempt=0, air_yards=depths, pass_location="left",
        receiving_yards=10, complete_pass=1, defteam="SF"))
    p.loc[len(p)] = dict(p.iloc[0], week=2)
    result = display_grid(p, 2, "SF")
    assert result["target_count"] == 18
    assert result["unknown_destination"] == 1
    assert sum(c["targets"] for c in result["cells"]) == 17
    assert sum(c["yards"] or 0 for c in result["cells"]) == 170
    assert len(result["cells"]) == 30
    assert all(c["color"] == "insufficient" for c in result["cells"])
    assert result["numerical_weight"] == 0
