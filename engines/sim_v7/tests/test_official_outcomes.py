"""Verify independent PBP-derived player outcomes, never false zeros."""
import pandas as pd
import pytest
from engines.sim_v7.official_outcomes import derive


def _pbp(game_id="2024_01_NO_CIN"):
    base={"game_id":game_id,"season":2024,"qtr":4,
          "pass_attempt":0,"rush_attempt":0,"passer_player_id":None,
          "receiver_player_id":None,"rusher_player_id":None,
          "complete_pass":0,"passing_yards":0,"receiving_yards":0,
          "rushing_yards":0,"pass_touchdown":0,"rush_touchdown":0,
          "no_play":0,"two_point_attempt":0}
    rows=[dict(base) for _ in range(97)]
    rows.append(dict(base,pass_attempt=1,passer_player_id="QB",
                     receiver_player_id="WR",complete_pass=1,
                     passing_yards=24,receiving_yards=24,pass_touchdown=1))
    rows.append(dict(base,pass_attempt=1,passer_player_id="QB",
                     receiver_player_id="WR",complete_pass=0))
    rows.append(dict(base,rush_attempt=1,rusher_player_id="RB",
                     rushing_yards=9,rush_touchdown=1))
    rows.append(dict(base,pass_attempt=1,passer_player_id="QB",
                     receiver_player_id="WR",complete_pass=1,
                     passing_yards=30,receiving_yards=30,no_play=1))
    return pd.DataFrame(rows)


def test_pbp_outcomes_from_independent_plays():
    r=derive(_pbp(),"2024_01_NO_CIN")
    assert r["pbp_rows"]==100
    assert r["player_stats"]["QB"]["pass_att"]==2
    assert r["player_stats"]["QB"]["pass_cmp"]==1
    assert r["player_stats"]["QB"]["pass_yds"]==24
    assert r["player_stats"]["WR"]["targets"]==2
    assert r["player_stats"]["WR"]["receptions"]==1
    assert r["player_stats"]["WR"]["rec_yds"]==24
    assert r["player_stats"]["WR"]["anytime_td"]==1
    assert r["player_stats"]["RB"]["rush_att"]==1
    assert r["player_stats"]["RB"]["rush_yds"]==9
    assert r["player_stats"]["RB"]["anytime_td"]==1
    assert r["zero_player_stats_imputed"] is False


def test_wrong_game_and_missing_columns_refused():
    with pytest.raises(ValueError,match="game missing"):
        derive(_pbp(),"2024_01_WRONG")
    with pytest.raises(ValueError,match="missing PBP columns"):
        derive(_pbp().drop(columns=["receiver_player_id"]),"2024_01_NO_CIN")


def test_never_fabricates_player_without_a_play():
    r=derive(_pbp(),"2024_01_NO_CIN")
    assert "UNPLAYED" not in r["player_stats"]


def test_two_point_plays_excluded():
    d=_pbp()
    d.loc[len(d)]=dict(d.iloc[-1],no_play=0,two_point_attempt=1,
                       passer_player_id="QB",receiver_player_id="WR",
                       passing_yards=22,receiving_yards=22)
    r=derive(d,"2024_01_NO_CIN")
    assert r["player_stats"]["QB"]["pass_yds"]==24
