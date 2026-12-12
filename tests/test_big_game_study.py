from engines.big_game_study import pattern_status, tag_line


def test_tags_mark_the_requested_production_lines():
    assert "receiving_100" in tag_line("WR", 104, 7, 0)
    assert "receiving_80" in tag_line("TE", 86, 5, 0)
    assert "receptions_10" in tag_line("WR", 70, 11, 0)
    assert "receptions_8" in tag_line("TE", 60, 8, 0)
    assert "rushing_100" in tag_line("RB", 20, 3, 112)
    assert "rush_plus_receiving_30" in tag_line("RB", 36, 4, 64)
    assert "rush_plus_receiving_50" in tag_line("HB", 55, 6, 80)
    assert tag_line("WR", 70, 4, 0) == []
    assert tag_line("RB", 20, 2, 40) == []


def test_pattern_must_hold_on_both_splits_and_stays_research_only():
    held = pattern_status((20, 80), (8, 80), (6, 20), (2, 20))
    assert held["status"] == "pattern_holds_on_holdout"
    assert held["projection_ready"] is False
    failed = pattern_status((20, 80), (8, 80), (2, 20), (6, 20))
    assert failed["status"] == "pattern_failed_or_too_small"
    small = pattern_status((2, 4), (1, 4), (1, 3), (1, 3))
    assert small["status"] == "pattern_failed_or_too_small"
    assert small["projection_ready"] is False
