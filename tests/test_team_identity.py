from engines.team_identity import learn_levels, team_cards


def _season():
    games = []
    for week in range(1, 13):
        for index, team in enumerate(("HI", "MID", "LO", "ALSO")):
            games.append({
                "team": team,
                "week": week,
                "game_id": "2026_%02d_%s" % (week, team),
                "kickoff": "2026-09-%02dT17:00:00Z" % (6 + week),
                "wr": 140 if team == "HI" else 40 if team == "LO" else 90,
                "te": 10,
                "outside_wr": 10,
                "wr1": 10,
                "receiving_rb": 10,
                "rb_rush": 10,
                "outside_runner": 10,
                "outside_receiving": 10,
                "inside_runner": 10,
                "inside_receiving": 10,
            })
            games[-1]["wr"] += index
    return games


def test_a_team_above_the_league_is_a_weakness_and_cannot_set_production():
    games = _season()
    lessons = learn_levels(games, "test")
    cards = team_cards(games, lessons, {}, {})
    hi = next(card for card in cards["teams"] if card["team"] == "HI")
    assert hi["weaknesses"][0]["label"] == "Receivers"
    assert hi["weaknesses"][0]["gap"] > 0
    lo = next(card for card in cards["teams"] if card["team"] == "LO")
    assert any(item["label"] == "Receivers" for item in lo["strengths"])
    assert cards["projection_ready"] is False
    assert all(lesson["projection_ready"] is False for lesson in lessons)


def test_constant_games_do_not_invent_an_active_weight_without_a_holdout_edge():
    games = _season()
    for game in games:
        game["wr"] = 80
    lessons = learn_levels(games, "flat")
    assert all(lesson["status"] != "active" for lesson in lessons if lesson["signal_id"] == "receiver_yards_leak_persists")
