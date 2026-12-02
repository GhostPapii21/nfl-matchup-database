import pandas as pd

from dashboard import extras as X


def _rost():
    return pd.DataFrame([
        {"team": "LA", "week": 9, "full_name": "Puka Nacua", "position": "WR", "status": "ACT", "status_description_abbr": "A01"},
        {"team": "LA", "week": 12, "full_name": "Puka Nacua", "position": "WR", "status": "RES", "status_description_abbr": "R40"},
        {"team": "LA", "week": 12, "full_name": "Davante Adams", "position": "WR", "status": "RES", "status_description_abbr": "R01"},
        {"team": "LA", "week": 12, "full_name": "Konata Mumpfield", "position": "WR", "status": "ACT", "status_description_abbr": "A01"},
        {"team": "KC", "week": 12, "full_name": "Kenneth Walker III", "position": "RB", "status": "INA", "status_description_abbr": "A01"},
    ])


def test_roster_reserve_uses_latest_week_before_game():
    rv = X.roster_reserve(_rost(), "LA", 13)
    assert rv["Puka Nacua"]["label"] == "Reserve list" and rv["Davante Adams"]["label"] == "Injured Reserve"
    assert "Konata Mumpfield" not in rv
    assert X.roster_reserve(_rost(), "KC", 13) == {}           # a past game-day inactive is not a reserve list
    assert "Puka Nacua" not in X.roster_reserve(_rost(), "LA", 10)


def test_injury_impact_adds_reserve_players_missing_from_reports():
    pk = {"injuries": {"espn_live": [{"player": "Davante Adams", "status": "Injured Reserve", "comment": "hamstring"}]},
          "depth_chart": {}}
    rows = {r["player"]: r for r in X.injury_impact(pk, {"Puka Nacua": 0.9, "Davante Adams": 0.8}, {},
                                                     X.roster_reserve(_rost(), "LA", 13))}
    assert rows["Puka Nacua"]["status_level"] == 3 and rows["Puka Nacua"]["source"] == "weekly_roster"
    assert rows["Davante Adams"]["espn_comment"] == "hamstring"   # the live report wins when it names the player
