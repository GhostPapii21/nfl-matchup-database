"""Where the throws went on big receiving games.

The official play text marks short or deep and left, middle, or right.
It does not mark 1-high, 2-high, man, or zone coverage. A word like zone in
these books is the end zone, the neutral zone, or a landing zone. Nothing
here is projection ready, and the location of a throw in the game being
judged is not a pregame feature.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from engines.big_game_study import canon, load_performances

OUT_PATH = Path("research/throw_location_2026_w01_w12.json")
PASS = re.compile(r"\b([A-Z][A-Za-z]*\.[A-Za-z'\-]+)\s+pass\b")
TO = re.compile(r"\bto\s+([A-Z][A-Za-z]*\.[A-Za-z'\-]+)\b")
YARDS = re.compile(r"for (-?\d+) yards?")


def locate(description):
    if not PASS.search(description) or not TO.search(description):
        return None
    low = description.lower()
    if " short " in f" {low}":
        length = "short"
    elif " deep " in f" {low}":
        length = "deep"
    else:
        return None
    if " left" in low:
        side = "outside"
    elif " right" in low:
        side = "outside"
    elif " middle" in low:
        side = "middle"
    else:
        return None
    complete = "incomplete" not in low and "intercepted" not in low
    yards = 0
    if complete:
        found = YARDS.search(description)
        yards = int(found.group(1)) if found else 0
    return {
        "receiver": TO.search(description).group(1),
        "length": length,
        "side": side,
        "yards": yards,
        "complete": complete,
    }


def _share(part, whole):
    if not whole:
        return None
    return round(part / whole, 4)


def _blank():
    return {"targets": 0, "yards": 0, "outside_targets": 0, "middle_targets": 0, "deep_targets": 0, "outside_yards": 0, "middle_yards": 0, "deep_yards": 0}


def _add(bucket, play):
    bucket["targets"] += 1
    bucket["yards"] += play["yards"]
    bucket[play["side"] + "_targets"] += 1
    bucket[play["side"] + "_yards"] += play["yards"]
    if play["length"] == "deep":
        bucket["deep_targets"] += 1
        bucket["deep_yards"] += play["yards"]


def _row(bucket):
    return {
        "games": bucket.get("games", 0),
        "targets": bucket["targets"],
        "yards": bucket["yards"],
        "outside_target_share": _share(bucket["outside_targets"], bucket["targets"]),
        "middle_target_share": _share(bucket["middle_targets"], bucket["targets"]),
        "deep_target_share": _share(bucket["deep_targets"], bucket["targets"]),
        "outside_yard_share": _share(bucket["outside_yards"], bucket["yards"]),
        "middle_yard_share": _share(bucket["middle_yards"], bucket["yards"]),
        "deep_yard_share": _share(bucket["deep_yards"], bucket["yards"]),
        "forecast": False,
    }


def summarize(plays, performances):
    flags = {}
    for row in performances:
        if row["position"] not in ("WR", "TE"):
            continue
        flags[(row["game_id"], row["team"], row["player"])] = (row["position"], bool(row["big"]), int(row["week"]))
    groups = defaultdict(_blank)
    player_games = defaultdict(lambda: {"big": _blank(), "other": _blank()})
    for play in plays:
        key = (play["game_id"], play["team"], play["receiver"])
        if key not in flags:
            continue
        position, is_big, week = flags[key]
        label = "big" if is_big else "other"
        for name in (f"{position}_{label}",):
            bucket = groups[name]
            bucket["games"] = bucket.get("games", 0)
            _add(bucket, play)
        _add(player_games[(position, play["receiver"])][label], play)
    # game counts
    seen = set()
    for play in plays:
        key = (play["game_id"], play["team"], play["receiver"])
        if key not in flags or key in seen:
            continue
        seen.add(key)
        position, is_big, _week = flags[key]
        name = f"{position}_{'big' if is_big else 'other'}"
        groups[name]["games"] = groups[name].get("games", 0) + 1
    paired = {"players": 0, "deeper_yard_share": 0, "more_middle_yards": 0, "mean_deep_yard_delta": None, "mean_middle_yard_delta": None}
    deep_deltas = []
    middle_deltas = []
    for (position, _player), item in player_games.items():
        if position != "WR" or not item["big"]["yards"] or not item["other"]["yards"]:
            continue
        paired["players"] += 1
        deep_delta = item["big"]["deep_yards"] / item["big"]["yards"] - item["other"]["deep_yards"] / item["other"]["yards"]
        middle_delta = item["big"]["middle_yards"] / item["big"]["yards"] - item["other"]["middle_yards"] / item["other"]["yards"]
        deep_deltas.append(deep_delta)
        middle_deltas.append(middle_delta)
        paired["deeper_yard_share"] += int(deep_delta > 0.05)
        paired["more_middle_yards"] += int(middle_delta > 0.05)
    if deep_deltas:
        paired["mean_deep_yard_delta"] = round(sum(deep_deltas) / len(deep_deltas), 4)
        paired["mean_middle_yard_delta"] = round(sum(middle_deltas) / len(middle_deltas), 4)
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "coverage_shell_available": False,
        "coverage_reason": "official play text has no 1-high, 2-high, man, or zone-coverage call; highlight notes are clip-level and often inferred",
        "same_game_location_is_not_a_forecast": True,
        "groups": {name: _row(bucket) for name, bucket in sorted(groups.items())},
        "same_receiver_big_versus_other": paired,
    }


def load_plays(root):
    plays = []
    for path in Path(root).glob("wk*/2026_*/parsed/play_by_play.csv"):
        game_id = path.parents[1].name
        for row in csv.DictReader(path.open(newline="")):
            if row.get("row_kind") != "scrimmage":
                continue
            found = locate(row["description"])
            if not found:
                continue
            found["game_id"] = game_id
            found["team"] = canon(row["offense_team"])
            plays.append(found)
    return plays


def write_study(root="data/gamebooks/2026", dest=OUT_PATH):
    _games, performances = load_performances(root)
    study = summarize(load_plays(root), performances)
    Path(dest).write_text(json.dumps(study, indent=2, sort_keys=True))
    return study
