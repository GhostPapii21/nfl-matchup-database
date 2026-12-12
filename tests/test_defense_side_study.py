from engines.defense_side_study import parse_play, summarize


def test_sides_and_explosive_bands_are_counted_for_the_defense():
    assert parse_play("(14:48) J.Warren left tackle to PIT 42 for 12 yards.")["side"] == "left"
    assert parse_play("(12:04) R.Dowdle up the middle to PIT 38 for 16 yards.")["side"] == "middle"
    right = parse_play("(8:39) A.Rodgers pass short right to D.Metcalf for 22 yards. TOUCHDOWN.")
    assert right["kind"] == "pass" and right["side"] == "right" and right["yards"] == 22 and right["touchdown"] is True
    assert parse_play("(5:26) Bi.Robinson left tackle for 1 yard. PENALTY, enforced - No Play.") is None
    study = summarize([
        {"defense": "PIT", "game_id": "g", "kind": "pass", "side": "right", "complete": True, "yards": 22, "touchdown": True},
        {"defense": "PIT", "game_id": "g", "kind": "rush", "side": "left", "complete": True, "yards": 12, "touchdown": False},
        {"defense": "PIT", "game_id": "g", "kind": "rush", "side": "middle", "complete": True, "yards": 16, "touchdown": False},
    ])
    defense = study["defenses"][0]
    assert defense["pass"]["right"]["completions"] == 1
    assert defense["pass"]["right"]["yards_20_plus"] == 1
    assert defense["rush"]["left"]["yards_10_14"] == 1
    assert defense["rush"]["middle"]["yards_15_19"] == 1
    assert study["projection_ready"] is False
    assert study["coverage_shell_available"] is False
