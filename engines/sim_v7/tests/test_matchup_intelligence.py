"""Matchup intelligence is evidence-aware and never invents CB assignments."""
import json
from pathlib import Path

from engines.sim_v7 import matchup_intelligence as M


def _board():
    return {"game": {"game_id":"2026_12_TEST","away":"AAA","home":"BBB","roof":"outdoors"},
            "weather":{"status":"OK","source":"NWS","retrieved_utc":"2026-11-28T15:00:00Z",
                       "at_kickoff":{"wind_mph":18,"precip_chance_pct":70},
                       "during_game":{"wind_mph_max":20}},
            "sides":{"away":{"offense":"AAA","defense":"BBB",
                "defense_allowed":{"games":8,"wr_rec_yards_pg":125,"te_rec_yards_pg":65,
                                   "rb_rec_yards_pg":40,"rb_receptions_pg":5,"rb_rush_yards_pg":99},
                "coverage_profile":{"coverage_this_season":{"season":2026,"man_rate":.25,"zone_rate":.69},
                                   "pressure_rate":.3,"blitz_this_season":{"blitz_rate":.25}},
                "defenders":{"league":{"yards_per_target":7.17},
                            "coverage":[{"player":"CB 1","position":"CB","targets":29,"yards_per_target":9.0},
                                        {"player":"S 1","position":"S","targets":25,"yards_per_target":6.0}]},
                "pass_zones":{"offense":[{"zone":"Short right","attempts":30,"yards_per_attempt":8.0}],
                              "defense_allowed":[{"zone":"Short right","attempts":40,"yards_per_attempt":7.5}]},
                "run_game_by_direction":[{"direction":"left end","carries":20,"ypc":5.0}],
                "run_defense_by_direction":[{"direction":"left end","carries":21,"ypc":4.8}],
                "qb":{"player":"QB","this_season":{"attempts":230}},
                "opportunity":{"receivers":[{"player":"WR","player_id":"w1","pos":"WR",
                                             "inputs":{"target_share_used":.31},"targets_mean":9}],
                               "rushers":[{"player":"RB","player_id":"r1",
                                           "inputs":{"carry_share_used":.55},"carries_mean":14}]}},
                     "home":{"offense":"BBB"}}}


def test_weather_flags_without_invented_sim_adjustment():
    d=M.build(_board())
    w=d["weather"]
    assert w["status"] == "MEASURED_FORECAST"
    assert len(w["effects"]) == 2
    assert w["sim_weather_consumption"] == "CONTEXTUAL_ONLY_IN_RUN_RECEIPT; NUMERIC_ADJUSTMENT_NOT_APPLIED"
    assert d["projection_ready"] is False


def test_secondary_leakage_not_a_confirmed_field_side():
    d=M.build(_board())
    a=d["sides"]["AAA"]
    assert a["defensive_secondary"][0]["player"] == "CB 1"
    assert a["defensive_secondary"][0]["allowance_signal"] == "potential_vulnerability"
    assert a["defensive_secondary"][0]["field_side"] == "UNAVAILABLE"
    assert a["receiver_defender_assignments"] == "UNAVAILABLE"
    assert a["coverage"]["man_rate"] == .25
    assert a["position_allowances"]["RB_receiving"]["yards_pg"] == 40


def test_small_sample_and_missing_categories_fail_closed():
    b=_board()
    b["weather"]={}
    b["sides"]["away"]["defenders"]["coverage"][0]["targets"]=3
    b["sides"]["away"]["pass_zones"]={"offense":[],"defense_allowed":[]}
    d=M.build(b)
    assert d["gate"] == "PARTIAL_EVIDENCE"
    assert d["sides"]["AAA"]["defensive_secondary"][0]["allowance_signal"] == "not_established"
    assert "pass_zones" in d["sides"]["AAA"]["gaps"]
    assert "weather" in d["sides"]["AAA"]["gaps"]


def test_matchup_report_written_and_labels_not_predictions():
    d=M.build(_board())
    report=M.markdown(d)
    assert "BBB defense" in report
    assert "QB" in report
    assert "WR" in report and "TE" in report and "RB_receiving" in report
    assert "not a wager" in report
    assert "UNAVAILABLE" in report


def test_simulated_player_and_qb_distributions_are_grounded():
    b=_board()
    d=M.build(b)
    records=[
        {"scenario":"unconditional","execution_status":"OK","method":"mc",
         "player_id":"w1","market":"rec_yds","distribution":{"median":68,"p25":42,"p75":91}},
        {"scenario":"unconditional","execution_status":"OK","method":"gr",
         "player_id":"r1","market":"rush_yds","distribution":{"median":33}},
    ]
    M.attach_sim_projections(d,records)
    a=d["sides"]["AAA"]
    wr=next(r for r in a["player_edge_hypotheses"] if r["player_id"]=="w1")
    rb=next(r for r in a["player_edge_hypotheses"] if r["player_id"]=="r1")
    assert wr["simulated"]["mc"]["rec_yds"]["median"]==68
    assert rb["simulated"]["gr"]["rush_yds"]["median"]==33
    assert a["passing_outlook"]["simulated"] == {}  # no verified QB id in synthetic fixture
    assert "median 68 yds" in M.markdown(d)
