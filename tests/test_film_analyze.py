import json

from engines.film_analyze import analyze, last_scorebug


def test_last_scorebug_uses_only_a_readable_line():
    text = "Frame at 797.07 seconds: Vikings 15, Lions 12, 4:41 4th."
    assert last_scorebug(text) == {"away": "MIN", "away_pts": 15, "home": "DET", "home_pts": 12}
    assert last_scorebug("Players on the field. Score not readable. Seahawks 29, Bears 15.") is None


def test_three_phases_leave_a_week_12_game_unanalyzed(tmp_path):
    watched = tmp_path / "watched"
    watched.mkdir()
    (watched / "2026_08_MIN_DET.json").write_text(json.dumps({
        "game_id": "2026_08_MIN_DET",
        "week": 8,
        "teams": "MIN@DET",
        "sha256": "abc",
        "watched": True,
        "frames": [{"t": 1, "sha256": "f"}],
        "observation": "Scorebug readable: Vikings 15, Lions 19.",
        "projection_ready": False,
        "lesson_written": False,
    }))
    schedule = [
        {"game_id": "2026_08_MIN_DET", "week": 8, "away": "MIN", "home": "DET", "away_score": "15", "home_score": "19"},
        {"game_id": "2026_12_ATL_MIN", "week": 12, "away": "ATL", "home": "MIN", "away_score": "14", "home_score": "28"},
    ]
    # The week-8 id is not in the real highlight manifest, so it is ignored.
    report = analyze(schedule, watched)
    assert [row["phase"] for row in report["phases"]] == [1, 2, 3]
    assert report["phases"][2]["weeks"] == [9, 12]
    assert report["phases"][2]["games_with_no_film"] == 1
    assert report["lesson_written"] is False
    assert report["weights_changed"] is False
    assert report["projection_ready"] is False
    assert all(row["game_id"] != "2026_12_ATL_MIN" for row in report["games"])
