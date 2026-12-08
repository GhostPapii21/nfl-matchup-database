from engines.pregame_board import assign_tiers, star_sides


def _side(yards, catches, yards_rate, catch_rate):
    return {
        "yards_per_game": yards,
        "completions_per_game": catches,
        "yards_over_rate": yards_rate,
        "completions_over_rate": catch_rate,
        "star": False,
    }


def test_tiers_and_stars_do_not_become_a_projection():
    rows = []
    for index in range(9):
        rows.append({
            "team": "T%d" % index,
            "total": index,
            "pass": {
                "left": _side(100 - index, 10 - index * 0.1, 0.8, 0.8),
                "middle": _side(10, 2, 0.2, 0.2),
                "right": _side(10, 2, 0.2, 0.2),
            },
        })
    ordered = assign_tiers(rows)
    assert ordered[0]["tier"] == "most"
    assert ordered[-1]["tier"] == "least"
    stars = star_sides(rows, top_n=3, rate=0.67)
    assert ("T0", "left") in stars
    assert all(row["pass"]["middle"]["star"] is False for row in rows)
