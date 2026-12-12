from engines.clearance_study import _position_block


def test_clearing_is_above_the_players_own_earlier_average():
    rows = [
        {"position": "WR", "week": 4, "cleared": True, "opponent_prior": 80, "league_prior": 70, "adverse": False, "replacement_qb": False, "rb_rank": 1},
        {"position": "WR", "week": 12, "cleared": False, "opponent_prior": 40, "league_prior": 70, "adverse": True, "replacement_qb": True, "rb_rank": 1},
    ]
    block = _position_block(rows)
    assert block["cleared_rate"] == 0.5
    assert block["on_a_miss_more_often_than_a_clear"]["printed_rain_snow_or_15_mph"]["share_of_misses"] == 1
    assert block["on_a_miss_more_often_than_a_clear"]["printed_rain_snow_or_15_mph"]["share_of_clears"] == 0
    assert block["on_a_miss_more_often_than_a_clear"]["hard_defense"]["share_of_misses"] == 1
