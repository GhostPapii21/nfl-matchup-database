from engines.player_allowed import mark_type_stars, rb_style


def test_back_styles_follow_the_yards_not_the_nickname():
    assert rb_style(0.91, 0.09, 12.4, 40) == "outside_runner"
    assert rb_style(0.74, 0.26, 39.7, 40) == "outside_receiving"
    assert rb_style(0.44, 0.56, 12.6, 40) == "inside_runner"
    assert rb_style(0.48, 0.52, 26.0, 40) == "inside_receiving"
    assert rb_style(0.80, 0.20, 40, 4) == "not_enough_prior"


def test_stars_mark_the_top_group_and_keep_the_yards():
    rows = [{"team": "T%d" % i, "wr1": i, "outside_wr": i, "receiving_rb": 10 - i} for i in range(10)]
    mark_type_stars(rows, top_n=3)
    top = next(row for row in rows if row["team"] == "T9")
    assert any(item["stars"] == 1 and item["yards_per_game"] == 9 for item in top["type_stars"])
    low = next(row for row in rows if row["team"] == "T0")
    assert any(item["stars"] == 3 for item in low["type_stars"])
    assert all(item["stars"] != 1 for item in low["type_stars"])
