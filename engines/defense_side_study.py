"""What each defense allowed to the left, middle, and right in weeks 1-12.

Counts come from the official play text. A no-play penalty is excluded.
Pass direction is the book's left, middle, or right. Rush direction is left
end/tackle/guard, up the middle, or right end/tackle/guard, including
scrambles. Explosive bands are 10-14, 15-19, and 20-plus. This is a record
of what already happened, not a projection.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from engines.big_game_study import canon

OUT_PATH = Path("research/defense_sides_2026_w01_w12.json")
PASS = re.compile(r"\b[A-Z][A-Za-z]*\.[A-Za-z'\-]+\s+pass\b")
TO = re.compile(r"\bto\s+([A-Z][A-Za-z]*\.[A-Za-z'\-]+)\b")
YARDS = re.compile(r"for (-?\d+) yards?")
RUSH_LEFT = re.compile(r"\b(left (?:end|tackle|guard)|scrambles left)\b", re.I)
RUSH_RIGHT = re.compile(r"\b(right (?:end|tackle|guard)|scrambles right)\b", re.I)
RUSH_MIDDLE = re.compile(r"\b(up the middle|scrambles up the middle)\b", re.I)


def _side_from_pass(description):
    low = f" {description.lower()} "
    if " left" in low:
        return "left"
    if " right" in low:
        return "right"
    if " middle" in low:
        return "middle"
    return None


def _side_from_rush(description):
    if RUSH_LEFT.search(description):
        return "left"
    if RUSH_RIGHT.search(description):
        return "right"
    if RUSH_MIDDLE.search(description):
        return "middle"
    return None


def parse_play(description):
    if "no play" in description.lower():
        return None
    yards_found = YARDS.search(description)
    yards = int(yards_found.group(1)) if yards_found else None
    touchdown = "TOUCHDOWN" in description
    if PASS.search(description) and TO.search(description):
        side = _side_from_pass(description)
        if side is None:
            return None
        low = description.lower()
        complete = "incomplete" not in low and "intercepted" not in low
        return {
            "kind": "pass",
            "side": side,
            "complete": complete,
            "yards": yards if complete and yards is not None else 0,
            "touchdown": touchdown and complete,
        }
    if PASS.search(description) or " punt" in f" {description.lower()} " or description.lower().startswith("penalty"):
        return None
    side = _side_from_rush(description)
    if side is None or yards is None:
        return None
    return {"kind": "rush", "side": side, "complete": True, "yards": yards, "touchdown": touchdown}


def _empty():
    return {
        "plays": 0,
        "completions": 0,
        "yards": 0,
        "touchdowns": 0,
        "yards_10_14": 0,
        "yards_15_19": 0,
        "yards_20_plus": 0,
    }


def _band(bucket, yards):
    if yards >= 20:
        bucket["yards_20_plus"] += 1
    elif yards >= 15:
        bucket["yards_15_19"] += 1
    elif yards >= 10:
        bucket["yards_10_14"] += 1


def _finish(bucket, games):
    explosive_10 = bucket["yards_10_14"] + bucket["yards_15_19"] + bucket["yards_20_plus"]
    explosive_15 = bucket["yards_15_19"] + bucket["yards_20_plus"]
    return {
        **bucket,
        "explosive_10_plus": explosive_10,
        "explosive_15_plus": explosive_15,
        "explosive_20_plus": bucket["yards_20_plus"],
        "per_game": {
            "plays": round(bucket["plays"] / games, 2) if games else None,
            "completions": round(bucket["completions"] / games, 2) if games else None,
            "yards": round(bucket["yards"] / games, 1) if games else None,
            "touchdowns": round(bucket["touchdowns"] / games, 2) if games else None,
            "explosive_10_plus": round(explosive_10 / games, 2) if games else None,
            "explosive_15_plus": round(explosive_15 / games, 2) if games else None,
            "explosive_20_plus": round(bucket["yards_20_plus"] / games, 2) if games else None,
        },
    }


def summarize(plays):
    """plays are dicts with defense, kind, side, complete, yards, touchdown, game_id."""
    totals = defaultdict(lambda: {"pass": defaultdict(_empty), "rush": defaultdict(_empty), "games": set()})
    for play in plays:
        team = totals[play["defense"]]
        team["games"].add(play["game_id"])
        bucket = team[play["kind"]][play["side"]]
        bucket["plays"] += 1
        bucket["yards"] += play["yards"]
        if play["kind"] == "pass" and play["complete"]:
            bucket["completions"] += 1
        if play["touchdown"]:
            bucket["touchdowns"] += 1
        if play["kind"] == "rush" or play["complete"]:
            _band(bucket, play["yards"])
    defenses = []
    for team, item in sorted(totals.items()):
        games = len(item["games"])
        defenses.append({
            "defense": team,
            "games": games,
            "pass": {side: _finish(bucket, games) for side, bucket in sorted(item["pass"].items())},
            "rush": {side: _finish(bucket, games) for side, bucket in sorted(item["rush"].items())},
            "projection_ready": False,
        })
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "coverage_shell_available": False,
        "definition": "per game is the weeks 1-12 total divided by games played; it is a record, not a forecast",
        "explosive_bands": ["10-14", "15-19", "20+"],
        "defenses": defenses,
    }


def load_allowed(root):
    plays = []
    for path in Path(root).glob("wk*/2026_*/parsed/play_by_play.csv"):
        game_dir = path.parents[1]
        game_id = game_dir.name
        rows = list(csv.DictReader(path.open(newline="")))
        teams = {canon(row["offense_team"]) for row in rows if row.get("offense_team")}
        for row in rows:
            if row.get("row_kind") != "scrimmage":
                continue
            parsed = parse_play(row["description"])
            if parsed is None:
                continue
            offense = canon(row["offense_team"])
            others = teams - {offense}
            if len(others) != 1:
                continue
            parsed["defense"] = next(iter(others))
            parsed["game_id"] = game_id
            plays.append(parsed)
    return plays


def summary_for_ledger(study):
    compact = []
    for row in study["defenses"]:
        compact.append({
            "defense": row["defense"],
            "games": row["games"],
            "pass": {
                side: {
                    "per_game_completions": item["per_game"]["completions"],
                    "per_game_yards": item["per_game"]["yards"],
                    "per_game_touchdowns": item["per_game"]["touchdowns"],
                    "per_game_explosive_10_plus": item["per_game"]["explosive_10_plus"],
                    "per_game_explosive_20_plus": item["per_game"]["explosive_20_plus"],
                }
                for side, item in row["pass"].items()
            },
            "rush": {
                side: {
                    "per_game_yards": item["per_game"]["yards"],
                    "per_game_explosive_10_plus": item["per_game"]["explosive_10_plus"],
                    "per_game_explosive_20_plus": item["per_game"]["explosive_20_plus"],
                }
                for side, item in row["rush"].items()
            },
            "projection_ready": False,
        })
    return {
        "research_only": True,
        "projection_ready": False,
        "coverage_shell_available": False,
        "defenses": compact,
    }


def write_study(root="data/gamebooks/2026", dest=OUT_PATH):
    study = summarize(load_allowed(root))
    Path(dest).write_text(json.dumps(study, indent=2, sort_keys=True))
    return study
