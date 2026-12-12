from engines.throw_location_study import locate, summarize


def test_books_mark_throw_location_and_not_a_coverage_shell():
    play = locate("(8:39) (Shotgun) A.Rodgers pass short right to D.Metcalf to ATL 47 for 21 yards.")
    assert play["side"] == "outside"
    assert play["length"] == "short"
    assert play["yards"] == 21
    assert locate("PENALTY on ATL, Neutral Zone Infraction, 5 yards.") is None
    assert locate("(1:00) A.Rodgers pass deep middle to P.Freiermuth for 30 yards.")["side"] == "middle"
    study = summarize(
        [{
            "game_id": "g", "team": "PIT", "receiver": "D.Metcalf",
            "length": "deep", "side": "outside", "yards": 40, "complete": True,
        }],
        [{
            "game_id": "g", "team": "PIT", "player": "D.Metcalf", "position": "WR",
            "big": True, "week": 1,
        }],
    )
    assert study["coverage_shell_available"] is False
    assert study["projection_ready"] is False
    assert study["same_game_location_is_not_a_forecast"] is True
    assert study["groups"]["WR_big"]["deep_yard_share"] == 1
