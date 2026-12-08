from engines.player_tier_study import classify, study_rows


def _row(week, player, yards, targets=6, opponent="NYG"):
    return {
        "week": week,
        "game_id": f"2026_{week:02d}_{player}",
        "team": "SEA",
        "opponent": opponent,
        "player": player,
        "position": "WR",
        "targets": targets,
        "receptions": 4,
        "receiving_yards": yards,
        "rush_yards": 0,
        "rush_attempts": 0,
        "big": yards >= 80,
        "opportunity": True,
    }


def test_tier_uses_only_earlier_games_and_is_not_a_forecast():
    names = ["A", "B", "C", "D", "E", "F"]
    prior = {"A": 100, "B": 80, "C": 60, "D": 40, "E": 25, "F": 10}
    rows = []
    for week in (1, 2):
        for name, yards in prior.items():
            rows.append(_row(week, name, yards))
    rows.append(_row(3, "A", 5, opponent="DEN"))
    rows.append(_row(3, "F", 120, opponent="DEN"))
    labeled, _cuts = classify(rows)
    week3 = {row["player"]: row for row in labeled if row["week"] == 3}
    assert week3["A"]["tier"] == "A"
    assert week3["A"]["prior_yards_per_game"] == 100
    assert week3["F"]["tier"] == "C"
    assert all(row["tier"] is None for row in labeled if row["week"] == 1)
    study = study_rows(rows)
    assert study["projection_ready"] is False
    assert study["film_used_as_pregame_feature"] is False
