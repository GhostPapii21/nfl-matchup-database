from engines.target_share_study import study_rows


def _player(week, name, targets, yards, attempts=30, qb="Starter"):
    return {
        "week": week,
        "game_id": f"2026_{week:02d}_X_Y",
        "team": "SEA",
        "opponent": "SF",
        "player": name,
        "position": "WR",
        "targets": targets,
        "receiving_yards": yards,
        "big": yards >= 80,
        "opportunity": True,
    }


def test_prior_share_ignores_the_current_game_and_is_not_ready():
    performances = []
    for week, yards in ((1, 40), (2, 40), (3, 100)):
        performances.append(_player(week, "Star", 10, yards))
        for name, targets in (("A", 8), ("B", 6), ("C", 4), ("D", 3), ("E", 2)):
            performances.append(_player(week, name, targets, 20))
    attempts = {("2026_%02d_X_Y" % week, "SEA"): 30 for week in (1, 2, 3)}
    leaders = {key: ("Starter", 30) for key in attempts}
    study = study_rows(performances, attempts, leaders)
    assert study["projection_ready"] is False
    assert study["same_game_share_is_not_a_forecast"] is True
    assert study["patterns"]["WR_prior_share_high_versus_low"]["projection_ready"] is False
