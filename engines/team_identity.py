"""What each defense has allowed, and whether that level showed up again.

The team card is permanent memory. A lesson may move a research probability
only when the later weeks still agreed. Nothing here sets projection_ready.
"""
from __future__ import annotations

from engines.gamebook_intelligence import _stamp, gate_signal, score_signal
from engines.learning_memory import append_lesson
from engines.player_allowed import latest_defender_injuries, load_coverage, walk_allowed

PAIRS = (
    ("wr", "receiver_yards_leak_persists", "receiver_yards_strength_persists", "Receivers"),
    ("te", "tight_end_yards_leak_persists", "tight_end_yards_strength_persists", "Tight ends"),
    ("outside_wr", "outside_receiver_leak_persists", "outside_receiver_strength_persists", "Outside receivers"),
    ("wr1", "number_one_receiver_leak_persists", "number_one_receiver_strength_persists", "Number-one receivers"),
    ("receiving_rb", "receiving_back_leak_persists", "receiving_back_strength_persists", "Receiving backs"),
    ("rb_rush", "rush_yards_leak_persists", "rush_yards_strength_persists", "Running backs rushing"),
    ("outside_runner", "outside_runner_leak_persists", "outside_runner_strength_persists", "Outside runners"),
    ("outside_receiving", "outside_receiving_back_leak_persists", "outside_receiving_back_strength_persists", "Outside backs who catch"),
    ("inside_runner", "inside_runner_leak_persists", "inside_runner_strength_persists", "Inside runners"),
    ("inside_receiving", "inside_receiving_back_leak_persists", "inside_receiving_back_strength_persists", "Inside backs who catch"),
    ("pass_left", "pass_left_leak_persists", "pass_left_strength_persists", "Left-side passing"),
    ("pass_middle", "pass_middle_leak_persists", "pass_middle_strength_persists", "Middle passing"),
    ("pass_right", "pass_right_leak_persists", "pass_right_strength_persists", "Right-side passing"),
    ("rush_left", "rush_left_leak_persists", "rush_left_strength_persists", "Left-side rushing"),
    ("rush_middle", "rush_middle_leak_persists", "rush_middle_strength_persists", "Middle rushing"),
    ("rush_right", "rush_right_leak_persists", "rush_right_strength_persists", "Right-side rushing"),
)


def _rows_for(games, field, strength):
    if not games or field not in games[0]:
        return []
    rows = []
    for game in games:
        yards = float(game[field])
        stored = -yards if strength else yards
        rows.append({
            "player_id": game["team"],
            "week": game["week"],
            "game_id": game["game_id"] + ":" + field + (":strength" if strength else ":leak"),
            "stat": stored,
            "volume": 1,
            "rate_numer": stored,
            "rate_denom": 1,
            "kickoff": game["kickoff"],
        })
    return rows


def learn_levels(games, source_sha="team-identity"):
    from engines.autonomous_learning import digest
    lessons = []
    for field, leak_id, strength_id, _label in PAIRS:
        for signal_id, strength in ((leak_id, False), (strength_id, True)):
            scored = score_signal(_rows_for(games, field, strength), signal_id)
            lesson = gate_signal(scored, signal_id, source_sha)
            if lesson is None:
                continue
            if lesson["status"] == "active" and lesson["support_n"] <= lesson["oppose_n"]:
                lesson["status"] = "quarantined"
                lesson["holdout_improved"] = False
                lesson["gradient_reason"] = "more_misses_than_hits"
                lesson["lesson_id"] = digest({
                    "evidence_hash": lesson["evidence_hash"],
                    "status": "quarantined",
                    "reason": "more_misses_than_hits",
                })
                lesson["evidence_hash"] = digest({
                    "prior": lesson["evidence_hash"],
                    "reason": "more_misses_than_hits",
                })
            lessons.append(lesson)
    return lessons


def team_cards(games, lessons, coverage, injuries):
    by_team = {}
    for game in games:
        by_team.setdefault(game["team"], []).append(game)
    league = {}
    for field, _leak, _strength, _label in PAIRS:
        if not games or field not in games[0]:
            continue
        values = [float(game[field]) for game in games]
        league[field] = sum(values) / len(values) if values else 0.0
    status = {lesson["signal_id"]: lesson["status"] for lesson in lessons}
    cards = []
    for team, rows in sorted(by_team.items()):
        weaknesses = []
        strengths = []
        for field, leak_id, strength_id, label in PAIRS:
            if field not in rows[0]:
                continue
            per_game = sum(float(row[field]) for row in rows) / len(rows)
            gap = round(per_game - league[field], 1)
            item = {
                "field": field,
                "label": label,
                "yards_per_game": round(per_game, 1),
                "league_yards_per_game": round(league[field], 1),
                "gap": gap,
            }
            if gap > 0:
                item["signal_id"] = leak_id
                item["lesson_status"] = status.get(leak_id, "not_learned")
                weaknesses.append(item)
            elif gap < 0:
                item["signal_id"] = strength_id
                item["lesson_status"] = status.get(strength_id, "not_learned")
                strengths.append(item)
        weaknesses.sort(key=lambda item: -item["gap"])
        strengths.sort(key=lambda item: item["gap"])
        cards.append({
            "team": team,
            "games": len(rows),
            "weaknesses": weaknesses,
            "strengths": strengths,
            "coverage": coverage.get(team),
            "defender_injuries": injuries.get(team, []),
            "projection_ready": False,
        })
    active = [lesson["signal_id"] for lesson in lessons if lesson["status"] == "active"]
    return {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "what_was_learned": "Each defense remembers the yards it allowed to every player type. That level is the weakness or the strength. A lesson may nudge a research probability by at most three points only when the later weeks still agreed and the hits beat the misses. It does not change a production projection. A leaky defense is not assumed to get leakier than its own average.",
        "coverage_not_a_weight": "Sharp Football's December 1 man, zone, one-high, and two-high rates are remembered. Weekly Cover 2 and Cover 3 were not published, so coverage does not move a forecast.",
        "injuries_not_a_weight": "The latest out or doubtful defenders are remembered. An earlier test already found that two or more defensive absences did not raise the big-receiving rate, so the injury list does not move a forecast.",
        "active_signals": active,
        "lessons": [
            {
                "signal_id": lesson["signal_id"],
                "status": lesson["status"],
                "holdout_n": lesson["holdout_n"],
                "holdout_brier_candidate": lesson["holdout_brier_candidate"],
                "holdout_brier_baseline": lesson["holdout_brier_baseline"],
                "claim": lesson["claim"],
                "projection_ready": False,
            }
            for lesson in lessons
        ],
        "teams": cards,
    }


def engrain(doc, root="data/gamebooks/2026", source_sha="team-identity"):
    _season, games = walk_allowed(root)
    for game in games:
        game["kickoff"] = _stamp(game["week"], None)
    lessons = learn_levels(games, source_sha)
    stored = [append_lesson(doc, lesson) for lesson in lessons]
    identity = team_cards(games, stored, load_coverage(), latest_defender_injuries())
    doc["team_identity"] = {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "active_signals": identity["active_signals"],
        "what_was_learned": identity["what_was_learned"],
        "coverage_not_a_weight": identity["coverage_not_a_weight"],
        "injuries_not_a_weight": identity["injuries_not_a_weight"],
        "lessons": identity["lessons"],
        "teams": {
            card["team"]: {
                "weaknesses": card["weaknesses"][:3],
                "strengths": card["strengths"][:3],
                "coverage": card["coverage"],
                "defender_injuries": card["defender_injuries"],
            }
            for card in identity["teams"]
        },
    }
    doc["projection_ready"] = False
    return identity
