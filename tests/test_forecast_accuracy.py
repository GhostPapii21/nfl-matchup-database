"""Forecast accuracy uses earlier games only, and every studied claim is understood."""
from engines.forecast_accuracy import distinct_claims, project_games, score_levels, summarize
from engines.learning_memory import current_lessons, load


def _lesson(signal, support, oppose, status, improved):
    return {
        "signal_id": signal,
        "claim": signal,
        "support_n": support,
        "oppose_n": oppose,
        "status": status,
        "holdout_improved": improved,
    }


def test_an_exact_copy_is_not_a_second_claim_and_only_a_real_repeat_counts():
    lessons = [
        _lesson("receiver_yards_leak_persists", 40, 80, "quarantined", False),
        _lesson("receiver_yards_leak_persists", 40, 80, "quarantined", False),
        _lesson("inside_receiving_back_strength_persists", 64, 30, "active", True),
        _lesson("prior_sack_rate_above_league", 10, 4, "active", False),
    ]
    claims = distinct_claims(lessons)
    assert len(claims) == 3
    assert all(row["understood"] for row in claims)
    assert [row["signal_id"] for row in claims if row["repeats"]] == ["inside_receiving_back_strength_persists"]
    assert claims[0]["use"] == "remember_the_level_do_not_add_an_edge"


def test_a_soft_defense_pulls_the_projection_toward_the_yards_it_has_allowed():
    def receiver(team, player, yards):
        return {"team": team, "player": player, "position": "WR", "yards": yards}

    games = []
    for week in (1, 2, 3):
        games.append({
            "week": week,
            "game_id": f"g{week}",
            "opponent": {"AAA": "SOFT", "BBB": "SOFT", "CCC": "HARD"},
            "skill": [receiver("AAA", "Alpha", 40), receiver("BBB", "Other", 90), receiver("CCC", "Low", 15)],
            "quarterbacks": [],
        })
    games.append({
        "week": 4,
        "game_id": "g4",
        "opponent": {"AAA": "SOFT"},
        "skill": [receiver("AAA", "Alpha", 60)],
        "quarterbacks": [],
    })
    scored = project_games(games)
    assert len(scored) == 1
    row = scored[0]
    assert row["projection"] > row["baseline"]
    assert abs(row["projection"] - 60) < abs(row["baseline"] - 60)
    assert row["call"] == "over"
    assert summarize(scored)["overall"]["projection_better_by"] > 0
    levels = score_levels(games)
    soft = [row for row in levels if row["defense"] == "SOFT" and row["week"] == 4]
    assert len(soft) == 1
    assert soft[0]["baseline"] > 40


def test_the_real_ledger_understands_every_studied_claim_and_does_not_promote_a_miss():
    claims = distinct_claims(current_lessons(load("research/learning_memory/ledger.json")))
    # Dec 23 2026: recall now reads one ledger (main + the data/learning-state lessons): 91 distinct claims.
    assert len(claims) == 91
    assert sum(1 for row in claims if row["understood"]) == 91
    repeatable = sorted(row["signal_id"] for row in claims if row["repeats"])
    # The 35 sign-flipped *_comes_back lessons are disabled and never count as repeating.
    assert not any(sig.endswith("_comes_back") for sig in repeatable)
    assert repeatable == ["inside_receiving_back_strength_persists", "inside_runner_strength_persists",
                          "outside_receiving_back_strength_persists", "short_gain_tackler_limits_explosives"]
    assert all(row["use"] == "remember_the_level_do_not_add_an_edge" for row in claims if not row["repeats"])
