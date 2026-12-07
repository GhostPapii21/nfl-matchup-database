"""pbp_log: ESPN text parsing and the nflverse-over-ESPN loader rule. No network."""
import pandas as pd

from postgame_review import pbp_log as L


def _play(pid, typ, text, sy=0, pos="1", per=1, clock="10:00", hs=0, as_=0):
    return {"id": pid, "type": {"text": typ}, "text": text, "statYardage": sy, "period": {"number": per},
            "clock": {"displayValue": clock}, "homeScore": hs, "awayScore": as_, "start": {"team": {"id": pos}, "yardsToEndzone": 60}}


def _summary(plays):
    return {"header": {"competitions": [{"competitors": [{"team": {"id": "1", "abbreviation": "WSH"}}, {"team": {"id": "2", "abbreviation": "TEN"}}],
                                         "status": {"type": {"completed": True}}}]},
            "winprobability": [{"playId": "9001", "homeWinPercentage": 0.25}],
            "drives": {"previous": [{"team": {"id": "1"}, "plays": plays}]}}


IDS = {("WAS", "J.Daniels"): "QB", ("WAS", "T.McLaurin"): "WR", ("WAS", "J.Croskey-Merritt"): "RB", ("WAS", "A.St. Brown"): "X"}


def test_parse_core_play_types():
    js = _summary([
        _play("9001", "Pass Reception", "(Shotgun) J.Daniels pass short right to T.McLaurin to WAS 35 for 8 yards (X.Y).", 8),
        _play("9002", "Pass Interception Return", "J.Daniels pass deep left intended for T.McLaurin INTERCEPTED by A.B at TEN 20.", 15),
        _play("9003", "Rush", " J.Croskey-Merritt up the middle to WAS 27 for 5 yards (I.Oliver).", 5),
        _play("9004", "Penalty", "(Shotgun) J.Daniels pass incomplete deep middle to T.McLaurin (Q.M).PENALTY on TEN-Q.M, Defensive Pass Interference, 20 yards", 20),
        _play("9005", "Passing Touchdown", "J.Daniels pass short left to T.McLaurin for 3 yards, TOUCHDOWN. TWO-POINT CONVERSION ATTEMPT. J.Daniels pass to X is incomplete. ATTEMPT FAILS.", 3, hs=0, as_=6),
        _play("9006", "Rush", "J.Daniels kneels to WAS 30 for -1 yards.", -1),
    ])
    d = L.parse_espn(js, "2026_13_WAS_TEN", 2026, 13, "TEN", "WAS", IDS).set_index("espn_play_id")
    assert d.loc["9001", "receiver_player_id"] == "WR" and d.loc["9001", "complete_pass"] == 1 and d.loc["9001", "yards_gained"] == 8
    assert abs(d.loc["9001", "wp"] - 0.75) < 1e-9                       # away offense: 1 - home win prob
    assert d.loc["9002", "receiver_player_id"] == "WR" and d.loc["9002", "interception"] == 1 and d.loc["9002", "complete_pass"] == 0
    assert d.loc["9003", "rusher_player_id"] == "RB" and d.loc["9003", "rush_attempt"] == 1
    assert d.loc["9004", "play_type"] == "no_play" and d.loc["9004", "pass_attempt"] == 0     # DPI: no target, like nflverse
    assert d.loc["9005", "two_point_attempt"] == 0 and d.loc["9005", "pass_touchdown"] == 1 and d.loc["9005", "td_player_id"] == "WR"
    assert d.loc["9006", "play_type"] == "qb_kneel" and d.loc["9006", "rush_attempt"] == 0
    assert d.loc["9006", "score_differential"] == 6                     # pre-snap, from the offense (WAS, away) view


def test_loader_prefers_nflverse_over_espn(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "LOG", tmp_path)
    w = tmp_path / "2030" / "wk01"; w.mkdir(parents=True)
    pd.DataFrame({"game_id": ["A"], "play_id": [1], "season_type": ["REG"]}).to_parquet(w / "A.nflverse.parquet")
    pd.DataFrame({"game_id": ["A"], "play_id": [99], "season_type": ["REG"]}).to_parquet(w / "A.espn.parquet")
    pd.DataFrame({"game_id": ["B"], "play_id": [2], "season_type": ["REG"]}).to_parquet(w / "B.espn.parquet")
    p = L.load_season(2030)
    assert sorted(zip(p.game_id, p.source)) == [("A", "nflverse"), ("B", "espn_provisional")]
