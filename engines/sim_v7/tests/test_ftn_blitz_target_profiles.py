"""FTN blitz and true CHK checkdowns must use exact game/play identity."""
import pandas as pd
from engines.sim_v7.ftn_blitz_target_profiles import assess,qb_pbp_name

def _fixture():
    common={"season":2026,"week":10,"posteam":"SEA","passer_player_name":"S.Darnold",
            "qb_dropback":1,"two_point_attempt":0,"qb_hit":0,
            "pass_attempt":1,"sack":0,"complete_pass":1,"passing_yards":10,
            "air_yards":4,"epa":.2,"receiver_player_name":"A.Barner",
            "receiver_player_id":"TE"}
    plays=pd.DataFrame([dict(common,game_id="G1",play_id=1),
                        dict(common,game_id="G1",play_id=2,
                             receiver_player_name="J.Smith-Njigba",
                             receiver_player_id="WR",air_yards=12),
                        dict(common,game_id="G1",play_id=3,sack=1,receiver_player_name=None,
                             receiver_player_id=None,pass_attempt=0,passing_yards=0,epa=-2)])
    ftn=pd.DataFrame([
      {"nflverse_game_id":"G1","nflverse_play_id":1,"n_blitzers":1,
       "read_thrown":"CHK","is_screen_pass":False,"date_pulled":"2026-11-28T02:00:00Z","week":10},
      {"nflverse_game_id":"G1","nflverse_play_id":2,"n_blitzers":0,
       "read_thrown":"0","is_screen_pass":False,"date_pulled":"2026-11-28T02:00:00Z","week":10},
      {"nflverse_game_id":"G1","nflverse_play_id":3,"n_blitzers":1,
       "read_thrown":None,"is_screen_pass":False,"date_pulled":"2026-11-28T02:00:00Z","week":10}
    ])
    return plays,ftn

def test_actual_checkdown_not_short_route_and_sack_excluded():
    p,f=_fixture();d=assess(p,f,"Sam Darnold","SEA",2026,12)
    assert d["status"]=="MEASURED_FTN_BLITZ_READS_WITHOUT_PRESSURE_OR_COVERAGE"
    b=d["states"]["blitz"];n=d["states"]["not_blitz"]
    assert b["dropbacks"]==2 and b["sacks"]==1
    assert b["identified_targets"]==1 and b["charted_checkdown_targets"]==1
    assert b["checkdown_destinations"][0]["player"]=="A.Barner"
    assert n["identified_targets"]==1 and n["charted_checkdown_targets"]==0
    assert d["pressure_charted"] is False and d["coverage_charted"] is False

def test_missing_ftn_play_join_is_rejected():
    p,f=_fixture();f=f.iloc[:-1]
    d=assess(p,f,"Sam Darnold","SEA",2026,12)
    assert d["status"]=="INCOMPLETE_FTN_JOIN_OR_INVALID_BLITZ_CHARTING"
    assert d["ftn_play_join_missing"]==1
    assert not d["states"]

def test_future_week_not_joined_to_current_game():
    p,f=_fixture();p.loc[0,"week"]=12
    d=assess(p,f,"Sam Darnold","SEA",2026,12)
    assert d["qb_dropbacks"]==2

def test_general_qb_initials_work():
    assert qb_pbp_name("Mac Jones")=="M.Jones"
    assert qb_pbp_name("Sam Darnold")=="S.Darnold"
    assert qb_pbp_name("C.J. Stroud")=="C.Stroud"
    assert qb_pbp_name("Michael Penix Jr.")=="M.Penix"
