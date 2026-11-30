import numpy as np
import pandas as pd
import pytest
from engines.spatial.export_defenses import export,TEAMS
from engines.spatial.zones import ZONES,zone_index,rush_lane_index

def fixture():
    class C:
        cutoff="2026-11-30"
        def __init__(self):
            self.T=pd.DataFrame([
                dict(defteam=t,season=2026,game_id=f"{t}_{g}",game_date=f"2026-11-{g+1:02d}",
                     pass_location=side,air_yards=air,complete_pass=1,receiving_yards=11,pass_touchdown=0)
                for t in sorted(TEAMS) for g in range(10)
                for side,air in (("left",-3),("middle",5),("right",15),("left",27))
            ])
        def def_profiles(self):return {t:np.zeros(13) for t in TEAMS}
    return C()

def test_grid_complete():
    d=export(fixture())
    assert len(d["rows"])==32*13*3
    assert len({r["team"] for r in d["rows"]})==32
    assert set(r["zone"] for r in d["rows"])==set(ZONES)
    assert d["projection_ready"] is False
    assert all(r["coverage_assignment"] is None for r in d["rows"])

def test_missing_team_rejected():
    c=fixture();c.T=c.T[c.T.defteam!="BUF"]
    with pytest.raises(ValueError,match="missing defense BUF"):export(c)

def test_nonfinite_profile_rejected():
    c=fixture();f=c.def_profiles
    def broken():
        x=f();x["ARI"][0]=float("nan");return x
    c.def_profiles=broken
    with pytest.raises(ValueError,match="invalid defensive"):export(c)

def test_unknown_zone():
    assert list(zone_index(["left","middle","right",None],[-1,3,25,7]))==[0,4,11,12]

def test_rush_lane_mapping():
    assert list(rush_lane_index(["left","left","left","middle","right","right","right"],
                               ["end","tackle","guard",None,"guard","tackle","end"]))==list(range(7))
