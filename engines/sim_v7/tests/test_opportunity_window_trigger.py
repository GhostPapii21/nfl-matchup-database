"""Five-game opportunity counts include zero-target and missed games by team window."""
from types import SimpleNamespace

import pandas as pd

from engines.sim_v7.opportunity import allocate_means, blend_recent_catch_rate
from engines.sim_v7.opportunity_window import window, shares, target_requirement
from engines.sim_v7.orchestrator_checks import build


def _ctx():
    ids=["g1","g2","g3","g4","g5","g6"]
    return SimpleNamespace(
        team="CIN",cutoff="2026-11-24",game_ids=ids,
        games=pd.DataFrame({"game_id":ids,"pa":[30,40,30,40,30,40],"ra":[20]*6}),
        players=pd.DataFrame([
            {"gsis":"WR1","name":"Test WR","pos":"WR"},
            {"gsis":"RB1","name":"Test RB","pos":"RB"},
        ]),
        pgame=pd.DataFrame([
            {"game_id":"g2","gsis":"WR1","tgt":9,"rec":6,"recyds":80,"car":0,"rushyds":0},
            {"game_id":"g4","gsis":"WR1","tgt":12,"rec":8,"recyds":104,"car":0,"rushyds":0},
            {"game_id":"g5","gsis":"WR1","tgt":8,"rec":4,"recyds":60,"car":0,"rushyds":0},
            {"game_id":"g6","gsis":"WR1","tgt":11,"rec":7,"recyds":112,"car":0,"rushyds":0},
            {"game_id":"g2","gsis":"RB1","tgt":2,"rec":2,"recyds":9,"car":10,"rushyds":37},
            {"game_id":"g3","gsis":"RB1","tgt":0,"rec":0,"recyds":0,"car":12,"rushyds":55},
            {"game_id":"g4","gsis":"RB1","tgt":1,"rec":1,"recyds":8,"car":8,"rushyds":20},
            {"game_id":"g5","gsis":"RB1","tgt":3,"rec":3,"recyds":25,"car":13,"rushyds":44},
            {"game_id":"g6","gsis":"RB1","tgt":1,"rec":0,"recyds":0,"car":7,"rushyds":22},
        ]))


def test_zero_games_and_last_five_denominator():
    w=window(_ctx())
    wr=w["players"]["WR1"]
    assert w["game_ids"]==["g2","g3","g4","g5","g6"]
    assert w["team_pass_attempts"]==180
    assert wr["team_games"]==5 and wr["targets"]==40
    assert wr["targets_per_team_game"]==8.0
    assert wr["zero_target_games"]==1
    assert abs(wr["target_share"]-40/180)<.00001
    assert wr["catch_rate"]==.625
    assert wr["yards_per_catch"]==14.24
    assert len(wr["games"])==5


def test_last_five_changes_simulated_share_upstream():
    c=_ctx()
    recent=shares(c,["WR1"],"target")
    old=allocate_means([(.14,.004)],["WR1"],{"WR1":{"share":.18}})
    new=allocate_means([(.14,.004)],["WR1"],{"WR1":{"share":.18}},
                       recent_five=recent)
    assert new[0][0]>old[0][0]
    assert shares(c,["RB1"],"carry")["RB1"]["share"]==.5
    assert allocate_means([(.14,.004)],["WR1"],{},recent_five={})==[(.14,.004)]


def test_eighty_yard_arithmetic_and_missing_efficiency():
    assert target_requirement(80,.625,14.24)["required_catches"]==6
    assert target_requirement(80,.625,14.24)["required_targets"]==10
    assert target_requirement(80,None,14.24)["status"]=="UNAVAILABLE"


def test_one_trigger_records_all_categories_and_missing_data():
    board={"game":{"game_id":"CIN_TEST","home":"CIN","away":"NO",
                   "kickoff_et":"13:00","home_rest_days":7,"away_rest_days":6},
           "sides":{"b":{"offense":"CIN","offense_produced":{"points_pg":24,
                         "plays_pg":60,"third_down_rate":.4,"red_zone_td_rate":.6},
                         "defense_allowed":{"games":8,"third_down_rate":.37,"red_zone_td_rate":.5},
                         "qb":{"this_season":{"vs_blitz":{"att":10},"no_blitz":{"att":20}}},
                         "coverage_profile":{"coverage_this_season":{"man_rate":.3,"zone_rate":.6},
                              "pressure_rate":.25,"blitz_this_season":{"blitz_rate":.2}},
                         "opportunity":{"receivers":[{"player_id":"WR1"}],"rushers":[{"player_id":"RB1"}]}}}}
    report=build(board,{"CIN":_ctx()},{"weather":{"status":"MISSING"},"sides":{}})
    team=report["teams"]["CIN"]
    assert team["checks"]["recent_five_target_share"]["status"]=="AVAILABLE"
    assert team["checks"]["recent_five_catch_rate"]["status"]=="AVAILABLE"
    assert team["checks"]["offense_personnel_packages"]["status"]=="MISSING"
    assert team["checks"]["receiver_routes_participation"]["status"]=="MISSING"
    assert report["status"]=="PARTIAL_SOURCE_COVERAGE"
    assert report["projection_ready"] is False


def test_five_game_catch_rate_updates_conversion_only_with_sample():
    recent=window(_ctx())["players"]["WR1"]
    changed=blend_recent_catch_rate(.50,recent)
    assert changed>.50
    assert changed<recent["catch_rate"]
    assert blend_recent_catch_rate(.50,{"targets":3,"catch_rate":1.0})==.50
    assert blend_recent_catch_rate(.50,{"targets":25,"catch_rate":None})==.50
