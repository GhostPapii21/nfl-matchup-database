import csv
from pathlib import Path

from engines.film_archive import learning_access, resolve

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "research" / "film_archive" / "manifest.json"


def test_learning_loop_can_name_week_1_through_9_highlights_and_the_gap_after():
    access = learning_access(MANIFEST)
    assert access["status"] == "SHADOW_ONLY"
    assert access["projection_ready"] is False
    assert access["film_used_as_pregame_feature"] is False
    assert access["watched"] is False
    assert access["lessons_written"] == 0
    assert access["weights_changed"] is False
    assert access["weeks_with_highlights"] == [1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert access["weeks_with_no_highlight"] == [10, 11, 12]
    assert access["highlight_games"] == 58
    assert access["scheduled_games"] == 179
    assert access["scheduled_games_without_highlight"] == 179 - 58
    assert "2026_13_CAR_MIN" not in access["highlight_game_ids"]


def test_resolve_returns_a_highlight_without_downloading_it():
    found = resolve("2026_01_BUF_HOU", MANIFEST)
    assert found["available"] is True
    assert found["has_highlight"] is True
    assert found["watched"] is False
    assert found["film"]["assets"]
    assert found["projection_ready"] is False


def test_a_week_12_game_is_a_reported_gap_not_a_filled_one(tmp_path):
    schedule = tmp_path / "games.csv"
    with schedule.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, ["game_id", "season", "week", "game_type", "away_team", "home_team"])
        writer.writeheader()
        writer.writerow({"game_id": "2026_12_ATL_MIN", "season": "2026", "week": "12", "game_type": "REG", "away_team": "ATL", "home_team": "MIN"})
    access = learning_access(MANIFEST, schedule)
    assert access["weeks_with_no_highlight"] == [10, 11, 12]
    assert access["missing_highlight_game_ids"] == ["2026_12_ATL_MIN"]
    assert resolve("2026_12_ATL_MIN", MANIFEST)["available"] is False
