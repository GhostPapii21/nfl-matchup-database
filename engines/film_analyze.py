"""Analyze the highlight watches. Shadow only.

The three watch phases are weeks 1-4, 5-8, and 9-12. A game is analyzed only
when a watch file exists. Weeks 10-12 have no archived highlight, so they stay
unanalyzed. The text already in the watch file is not rewritten, and nothing
here writes a lesson or a weight.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from engines.film_archive import scheduled_games
from engines.film_watch import highlight_queue, watch_status

ROOT = Path(__file__).resolve().parents[1]
WATCHED = ROOT / "research" / "film_archive" / "watched"
PHASES = ((1, 1, 4), (2, 5, 8), (3, 9, 12))
NICK = {
    "cardinals": "ARI", "falcons": "ATL", "ravens": "BAL", "bills": "BUF", "panthers": "CAR",
    "bears": "CHI", "bengals": "CIN", "browns": "CLE", "cowboys": "DAL", "broncos": "DEN",
    "lions": "DET", "packers": "GB", "texans": "HOU", "colts": "IND", "jaguars": "JAX",
    "chiefs": "KC", "rams": "LA", "chargers": "LAC", "raiders": "LV", "dolphins": "MIA",
    "vikings": "MIN", "patriots": "NE", "saints": "NO", "giants": "NYG", "jets": "NYJ",
    "eagles": "PHI", "steelers": "PIT", "seahawks": "SEA", "49ers": "SF", "niners": "SF",
    "buccaneers": "TB", "bucs": "TB", "titans": "TEN", "commanders": "WAS",
}
SCOREBUG = re.compile(
    r"(?:Scorebug readable:|Frame at [\d.]+ seconds:)\s*([A-Za-z0-9 .']+?)\s+(\d+)\s*,\s*([A-Za-z0-9 .']+?)\s+(\d+)",
    re.I,
)


def _team(name):
    key = name.strip().lower().replace(".", "")
    for nick, code in NICK.items():
        if key == nick or key.endswith(" " + nick):
            return code
    return None


def last_scorebug(text):
    for match in reversed(list(SCOREBUG.finditer(text or ""))):
        away_name, away_pts, home_name, home_pts = match.groups()
        away, home = _team(away_name), _team(home_name)
        if away and home:
            return {"away": away, "away_pts": int(away_pts), "home": home, "home_pts": int(home_pts)}
    return None


def _finals(schedule):
    return {row["game_id"]: row for row in schedule}


def _watched_rows(directory):
    rows = []
    for path in sorted(Path(directory).glob("*.json")):
        row = json.loads(path.read_text())
        if row.get("watched") is True and row.get("sha256"):
            rows.append(row)
    return rows


def analyze(schedule=None, watched_dir=None, manifest_path=None):
    schedule = schedule if schedule is not None else scheduled_games()
    watched_dir = Path(watched_dir or WATCHED)
    watched = _watched_rows(watched_dir)
    by_id = {row["game_id"]: row for row in watched}
    highlights = {asset["game_id"]: asset for asset in highlight_queue(manifest_path)}
    games = []
    for game_id, row in sorted(by_id.items()):
        if game_id not in highlights:
            continue
        bug = last_scorebug(row.get("observation") or "")
        final = _finals(schedule).get(game_id) if schedule is not None else None
        agrees = None
        if bug is not None and final is not None and final.get("away_score") not in (None, "") and final.get("home_score") not in (None, ""):
            agrees = (
                bug["away"] == final["away"] and bug["home"] == final["home"]
                and bug["away_pts"] == int(float(final["away_score"]))
                and bug["home_pts"] == int(float(final["home_score"]))
            )
        games.append({
            "game_id": game_id,
            "week": row.get("week"),
            "teams": row.get("teams"),
            "frames": len(row.get("frames") or []),
            "audio_heard": False,
            "last_scorebug": bug,
            "final_score": None if final is None else {
                "away": final["away"], "away_score": final.get("away_score"),
                "home": final["home"], "home_score": final.get("home_score"),
            },
            "last_frame_matches_final": agrees,
        })
    phases = []
    for number, start, end in PHASES:
        slate = [row for row in (schedule or []) if start <= row["week"] <= end]
        filmed = [row for row in slate if row["game_id"] in highlights]
        seen = [row for row in filmed if row["game_id"] in by_id]
        phases.append({
            "phase": number,
            "weeks": [start, end],
            "scheduled_games": len(slate),
            "with_highlight": len(filmed),
            "watched": len(seen),
            "unwatched_highlights": sorted(row["game_id"] for row in filmed if row["game_id"] not in by_id),
            "games_with_no_film": len(slate) - len(filmed),
        })
    checked = [row for row in games if row["last_frame_matches_final"] is not None]
    return {
        "status": "SHADOW_ONLY",
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "lesson_written": False,
        "weights_changed": False,
        "audio_heard": False,
        "phases": phases,
        "watched_games": len(games),
        "scorebug_checked": len(checked),
        "last_frame_matches_final": sum(1 for row in checked if row["last_frame_matches_final"]),
        "last_frame_does_not_match_final": sum(1 for row in checked if row["last_frame_matches_final"] is False),
        "scorebug_note": "A mismatch means the last of the 8 frames is not the final score. It does not mean the final score is wrong.",
        "games": games,
        "weeks_with_no_highlight": watch_status(manifest_path, watched_dir)["weeks_with_no_highlight"],
    }


def analysis_summary(schedule=None, watched_dir=None, manifest_path=None):
    report = analyze(schedule, watched_dir, manifest_path)
    report.pop("games", None)
    return report
