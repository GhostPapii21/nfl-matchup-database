import csv
import json
from pathlib import Path

import pytest

from engines.gamebook_intelligence import adverse_weather, gate_signal, grade_learned_rows, highlight_next_week, learn_gamebooks
from engines.learning_memory import append_lesson, empty_ledger


def _scored(week, split, y, shift=0.02):
    kickoff = f"2026-10-{week:02d}T17:00:00Z" if week < 32 else "2026-11-20T17:00:00Z"
    baseline = (0.5 - y) ** 2
    candidate = (max(0.02, min(0.98, 0.5 + shift)) - y) ** 2
    return {
        "week": week,
        "split": split,
        "game_id": f"g{week}",
        "applicable": True,
        "y": y,
        "shift": shift,
        "kickoff": kickoff,
        "brier_baseline": baseline,
        "brier_candidate": candidate,
        "features": {"prior_n": 8, "prior_rate": 0.4, "league_rate": 0.1},
    }


def test_aligned_explosive_signal_can_pass_and_reversed_signal_cannot():
    good = [_scored(week, "train", 1) for week in (1, 1, 1, 2, 2, 2, 3, 3, 3)]
    good += [_scored(10, "holdout", 1) for _ in range(4)]
    lesson = gate_signal(good, "named_tackler_on_pass_20_40", "abc")
    assert lesson["status"] == "active"
    assert lesson["projection_ready"] is False
    assert lesson["pregame_safe"] is True
    bad = [_scored(week, "train", 0) for week in (1, 1, 1, 2, 2, 2, 3, 3, 3)]
    bad += [_scored(10, "holdout", 0) for _ in range(4)]
    rejected = gate_signal(bad, "named_tackler_on_pass_20_40", "abc")
    assert rejected["status"] == "quarantined"
    assert rejected["projection_ready"] is False


def test_weather_text_and_unregistered_writer():
    assert adverse_weather({"game_weather": "Rain", "wind_printed": "N 4 mph", "roof": "Outdoor"}) is True
    assert adverse_weather({"game_weather": "Sunny", "wind_printed": "SW 6 mph", "roof": "Sunny"}) is False
    assert adverse_weather({"game_weather": "Rain", "roof": "Closed roof", "wind_printed": ""}) is False
    doc = empty_ledger()
    with pytest.raises(PermissionError):
        append_lesson(doc, {
            "lesson_id": "x", "evidence_hash": "y", "engine": "rushing_yards", "subject_role": "rushing",
            "subject_id": "LEAGUE", "signal_id": "prior_rush_ypc_above_league", "support_n": 1, "oppose_n": 0,
            "week_span": 1, "weight": 0.0, "shrink_k": 8.0, "status": "quarantined", "holdout_improved": False,
            "projection_ready": False,
        })


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_book_names_tackler_and_highlight_is_not_used_on_the_same_game(tmp_path):
    game = tmp_path / "wk01" / "2026_01_ARI_LAC" / "parsed"
    meta = {
        "week_supplied": "1", "date_iso": "2026-09-13", "visitor_abbr": "ARZ", "home_abbr": "LAC",
        "roof": "Sunny", "game_weather": "Sunny", "outdoor_weather": "", "wind_printed": "SW 6 mph",
        "temp_printed": "78",
    }
    _write(game / "game_meta.csv", [meta])
    _write(game / "lineups.csv", [
        {"team_abbr": "ARZ", "player": "T.McBride", "position": "TE", "unit": "offense"},
        {"team_abbr": "LAC", "player": "E.Molden", "position": "CB", "unit": "defense"},
        {"team_abbr": "ARZ", "player": "T.Allgeier", "position": "RB", "unit": "offense"},
    ])
    _write(game / "play_by_play.csv", [
        {"quarter": str(q), "clock": "15:00", "offense_team": "ARZ", "row_kind": "scrimmage", "description": "kick"}
        for q in (1, 2, 3, 4)
    ] + [{
        "quarter": "1", "clock": "14:56", "offense_team": "ARZ", "row_kind": "scrimmage",
        "description": "J.Brissett pass deep right to T.McBride to LAC 43 for 27 yards (E.Molden).",
    }])
    for name, row in {
        "rushing.csv": {"is_total": "false", "team_abbr": "ARZ", "player": "T.Allgeier", "att": "10", "yds": "40"},
        "receiving.csv": {"is_total": "false", "team_abbr": "ARZ", "player": "T.McBride", "tar": "8", "rec": "5", "yds": "60"},
        "passing.csv": {"is_total": "false", "team_abbr": "ARZ", "player": "J.Brissett", "yds": "200"},
        "defense.csv": {"is_total": "false", "team_abbr": "LAC", "player": "E.Molden", "sk": "0"},
    }.items():
        _write(game / name, [row])
    film = tmp_path / "film.json"
    film.write_text(json.dumps({
        "availability": "retrospective extraction; not authenticated historical pregame evidence",
        "rows": [{
            "week": 1, "away": "ARI", "home": "LAC", "kickoff": "2026-09-13T20:00:00Z",
            "published_at": "2026-09-14T03:00:00Z", "video": "abc",
            "analysis": "* **Observed:** Molden beaten after a broken tackle.\n* **Inferred:** blown coverage by somebody else.",
        }],
    }))
    doc = empty_ledger()
    report = learn_gamebooks(doc, tmp_path, film)
    assert report["games_with_q1_through_q4"] == 1
    assert report["film"]["explosive_passes_20_40"] == 1
    assert report["film"]["explosive_passes_20_40_with_named_tackler"] == 1
    assert report["film"]["explosive_20_40_by_receiver_position"]["TE"] == 1
    assert report["film"]["same_game_highlights_used_as_forecast_input"] is False
    assert report["film"]["broken_tackle_counts_of_3_or_4"] == 0
    assert report["film"]["lines_naming_a_lineup_defender"] == 1
    assert report["projection_ready"] is False
    assert report["grading"]["film_used_as_pregame_feature"] is False
    assert all(row["pregame_feature"] is False for row in doc["coverage_checks"])
    games = [{"week": 1, "away": "ARI", "home": "LAC", "game_id": "2026_01_ARI_LAC", "kickoff": "2026-09-13T17:00:00Z"}]
    players = [{
        "week": 2, "game_id": "next", "player_id": "LAC:E.Molden", "player_name": "E.Molden",
        "stat_name": "explosive_20_40", "stat": 0, "team": "LAC",
    }, {
        "week": 1, "game_id": "2026_01_ARI_LAC", "player_id": "LAC:E.Molden", "player_name": "E.Molden",
        "stat_name": "explosive_20_40", "stat": 1, "team": "LAC",
    }]
    built, summary = highlight_next_week(games, players, film)
    by_week = {row["week"]: row["rate_numer"] for row in built}
    assert by_week[1] == 0
    assert by_week[2] == 1
    assert summary["broken_tackle_counts_of_3_or_4"] == 0


def test_book_rows_are_graded_and_film_and_weather_stay_out_of_forecasts():
    features = {
        "signal_id": "named_tackler_on_pass_20_40",
        "prior_n": 4,
        "prior_rate": 0.4,
        "league_rate": 0.1,
        "observed_at": "2026-10-09T15:00:00Z",
        "source_hash": "abc",
        "same_game_film": False,
    }
    row = {
        "player_id": "LAC:E.Molden",
        "game_id": "2026_10_ARI_LAC",
        "y": 1,
        "baseline_p": 0.5,
        "features": features,
        "forecast_at": "2026-10-10T15:00:00Z",
        "kickoff": "2026-10-10T17:00:00Z",
        "engine": "defense",
        "subject_role": "defense",
        "pregame_safe": True,
        "time_basis": "test",
    }
    weather = dict(row)
    weather["pregame_safe"] = False
    weather["features"] = dict(features, signal_id="official_book_adverse_weather")
    doc = empty_ledger()
    out = grade_learned_rows(doc, {
        "named_tackler_on_pass_20_40": [row],
        "official_book_adverse_weather": [weather],
    })
    assert out["graded_pregame_rows"] == 1
    assert out["weather_rows_not_forecast"] == 1
    assert out["film_used_as_pregame_feature"] is False
    assert doc["grades"][0]["projection_ready"] is False
    assert doc["grades"][0]["shift"] == 0
    leaked = dict(row)
    leaked["features"] = dict(features, same_game_film=True)
    with pytest.raises(ValueError, match="same-game film"):
        grade_learned_rows(empty_ledger(), {"named_tackler_on_pass_20_40": [leaked]})
