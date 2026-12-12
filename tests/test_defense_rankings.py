from engines.defense_rankings import broader_bands, tier


def test_the_best_defenses_are_the_top_band_and_the_leakiest_are_the_bottom():
    assert tier(1) == "top 4"
    assert tier(4) == "top 4"
    assert tier(5) == "top 5"
    assert tier(6) == "top 10"
    assert tier(10) == "top 10"
    assert tier(11) == "top 15"
    assert tier(15) == "top 15"
    assert tier(16) == "top 20"
    assert tier(20) == "top 20"
    assert tier(21) == "bottom"
    assert tier(32) == "bottom"
    assert broader_bands(1) == ["top 4", "top 5", "top 10"]
    assert broader_bands(5) == ["top 5", "top 10"]
    assert broader_bands(12) == ["top 15"]
    assert broader_bands(32) == ["bottom"]


def test_a_blank_cover_shell_stays_blank():
    from engines.defense_rankings import _shells

    shells = _shells()
    assert shells["SEA"]["cover_2_pct"] == 37.0
    assert shells["TB"]["cover_3_pct"] == 37.9
    assert shells["TB"]["cover_2_pct"] is None
    assert shells["CLE"]["cover_2_pct"] is None
    assert shells["CLE"]["cover_3_pct"] is None
    assert shells["KC"]["cover_2_pct"] is None


def test_depth_charts_cover_every_team_and_ignore_a_cross_team_name():
    from engines.defense_rankings import _depth

    cards = _depth()
    assert len(cards) == 32
    assert cards["LAR"]["qb"]
    assert cards["WSH"]["qb"]
    errors = cards["CLE"]["chart_errors"]
    assert any(row["now"] == "Justin Jefferson" for row in errors)
    assert all(row["now"] != "Justin Jefferson" for row in cards["CLE"]["changes_last_two_weeks"])
