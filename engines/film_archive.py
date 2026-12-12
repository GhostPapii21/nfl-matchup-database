"""Shadow access to the private film archive for the learning loop.

The loop can name every archived week-1-through-12 highlight and the games
that have none. It does not download, watch, or write a lesson or a weight.
Weeks 10, 11 and 12 have no archived film. That gap is reported, not filled.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "research" / "film_archive" / "manifest.json"
GAMES = ROOT / "data" / "historical" / "nflverse" / "games.csv"


def _week(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def load_assets(path=None):
    document = json.loads(Path(path or MANIFEST).read_text())
    return document["assets"]


def scheduled_games(path=None, season=2026, start=1, end=12):
    path = Path(path) if path is not None else GAMES
    if not path.exists():
        return None
    rows = []
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("season") != str(season) or row.get("game_type") not in (None, "", "REG"):
                continue
            week = _week(row.get("week"))
            if week is None or week < start or week > end or not row.get("game_id"):
                continue
            rows.append({
                "game_id": row["game_id"],
                "week": week,
                "away": row["away_team"],
                "home": row["home_team"],
                "away_score": row.get("away_score") or None,
                "home_score": row.get("home_score") or None,
            })
    return rows


def _indexed(manifest_path=None, start=1, end=12):
    by_game = {}
    for asset in load_assets(manifest_path):
        if asset.get("sport") != "nfl" or str(asset.get("season")) != "2026":
            continue
        week = _week(asset.get("week"))
        game_id = asset.get("game_id")
        if week is None or week < start or week > end or game_id in (None, "", "unknown"):
            continue
        slot = by_game.setdefault(game_id, {"week": week, "teams": asset.get("teams"), "assets": []})
        slot["assets"].append({
            "type": asset["type"],
            "asset_name": asset["asset_name"],
            "release_tag": asset["release_tag"],
            "sha256": asset["sha256"],
            "size_bytes": asset["size_bytes"],
        })
    return by_game


def learning_access(manifest_path=None, games_path=None, start=1, end=12):
    """What the learning loop is allowed to know about the archived films."""
    by_game = _indexed(manifest_path, start, end)
    highlights = {
        game_id: slot for game_id, slot in by_game.items()
        if any(asset["type"] == "highlight" for asset in slot["assets"])
    }
    schedule = scheduled_games(games_path, start=start, end=end)
    weeks = list(range(start, end + 1))
    weeks_with = sorted({slot["week"] for slot in highlights.values()})
    missing_ids = []
    if schedule is not None:
        have = set(highlights)
        missing_ids = [row["game_id"] for row in schedule if row["game_id"] not in have]
    return {
        "status": "SHADOW_ONLY",
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "watched": False,
        "lessons_written": 0,
        "weights_changed": False,
        "repo": "GhostPapii21/nfl-film-archive",
        "index": "research/film_archive/manifest.json",
        "weeks_requested": weeks,
        "weeks_with_highlights": weeks_with,
        "weeks_with_no_highlight": [week for week in weeks if week not in weeks_with],
        "highlight_games": len(highlights),
        "highlight_game_ids": sorted(highlights),
        "games_with_any_film": len(by_game),
        "scheduled_games": None if schedule is None else len(schedule),
        "scheduled_games_without_highlight": None if schedule is None else len(missing_ids),
        "missing_highlight_game_ids": missing_ids,
    }


def resolve(game_id, manifest_path=None):
    """Fetch coordinates for one game. Does not download the file."""
    found = _indexed(manifest_path).get(game_id)
    return {
        "game_id": game_id,
        "available": found is not None,
        "has_highlight": bool(found and any(asset["type"] == "highlight" for asset in found["assets"])),
        "film": found,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "watched": False,
    }
