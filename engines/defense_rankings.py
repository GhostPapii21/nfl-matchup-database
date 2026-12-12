"""Rank all 32 defenses by what they allow, and remember the current depth chart.

Rank 1 is the best defense in that column, the fewest yards. A leak rank of 1
is the most yards. Cover 2 and Cover 3 are the public top 25 only. A blank is
not zero. This is memory for the next look at that team. It does not set a
production weight.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

from engines.clearance_study import load_box_scores
from engines.gamebook_intelligence import canon
from engines.player_allowed import load_coverage

SHELLS = Path("research/public_data/statrankings_shells_2026-12-08.csv")
DEPTH = Path("research/public_data/depth_charts_2026_nov24_dec08.csv")
BOARD = Path("research/pregame_board_2026.json")
SIDES = Path("research/defense_sides_2026_w01_w12.json")
EARLY = "2026-11-24T07:02:17Z"
LATE = "2026-12-08T07:00:58Z"
CATEGORIES = (
    ("receiver", "Receivers"),
    ("wr1", "Number-one receiver"),
    ("outside_receiver", "Outside receiver"),
    ("wr3", "Third receiver"),
    ("tight_end", "Tight ends"),
    ("receiving_back", "Receiving backs"),
    ("outside_receiving", "Outside backs who catch"),
    ("inside_receiving", "Inside backs who catch"),
)


def tier(rank):
    """Display band. Top 4 and top 5 sit inside the top 10. Top 15 is 11–15, top 20 is 16–20."""
    if rank <= 4:
        return "top 4"
    if rank <= 5:
        return "top 5"
    if rank <= 10:
        return "top 10"
    if rank <= 15:
        return "top 15"
    if rank <= 20:
        return "top 20"
    return "bottom"


def broader_bands(rank):
    bands = []
    if rank <= 4:
        bands.append("top 4")
    if rank <= 5:
        bands.append("top 5")
    if rank <= 10:
        bands.append("top 10")
    elif rank <= 15:
        bands.append("top 15")
    elif rank <= 20:
        bands.append("top 20")
    else:
        bands.append("bottom")
    return bands


def third_receiver_yards(root="data/gamebooks/2026"):
    """Yards the defense allowed to the receiver who entered third in prior targets."""
    totals = defaultdict(float)
    identified = defaultdict(int)
    history = defaultdict(float)
    for game in sorted(load_box_scores(root), key=lambda item: (item["week"], item["game_id"])):
        grouped = defaultdict(list)
        for row in game["skill"]:
            if row["position"] == "WR":
                grouped[row["team"]].append(row)
        for team, rows in grouped.items():
            defense = game["opponent"].get(team)
            if not defense:
                continue
            ranked = sorted(
                ((player, targets) for (owner, player), targets in history.items() if owner == team and targets >= 8),
                key=lambda item: -item[1],
            )
            if len(ranked) >= 3:
                third = ranked[2][0]
                identified[defense] += 1
                totals[defense] += next((row["yards"] for row in rows if row["player"] == third), 0.0)
            for row in rows:
                history[(team, row["player"])] += row["volume"]
    return {
        team: round(totals[team] / identified[team], 1)
        for team in identified
        if identified[team]
    }


def _shells():
    rows = {}
    for row in csv.DictReader(SHELLS.open(newline="")):
        rows[row["team"]] = {
            "cover_2_pct": float(row["cover_2_pct"]) if row["cover_2_pct"] else None,
            "cover_3_pct": float(row["cover_3_pct"]) if row["cover_3_pct"] else None,
        }
    return rows


def _depth():
    early = defaultdict(dict)
    late = defaultdict(dict)
    for row in csv.DictReader(DEPTH.open(newline="")):
        key = (row["pos_abb"], row["pos_rank"])
        target = early if row["dt"] == EARLY else late
        target[canon(row["team"])][key] = row["player_name"]
    skill = {"QB", "RB", "WR", "TE"}
    skill_home = defaultdict(set)
    for team, now in late.items():
        for (pos, rank), name in now.items():
            if rank == "1" and pos in skill and name:
                skill_home[name].add(team)
    cards = {}
    for team, now in late.items():
        before = early.get(team, {})
        changes = []
        chart_errors = []
        for key, name in sorted(now.items()):
            old = before.get(key)
            if not (old and old != name and key[1] == "1"):
                continue
            entry = {"position": key[0], "was": old, "now": name}
            homes = skill_home.get(name) or set()
            if any(other != team for other in homes):
                chart_errors.append(entry)
            else:
                changes.append(entry)
        def name(pos, rank):
            return now.get((pos, rank))
        cards[team] = {
            "as_of": "2026-12-08",
            "compared_with": "2026-11-24",
            "source": "ESPN depth chart via nflverse",
            "qb": name("QB", "1"),
            "rb1": name("RB", "1"),
            "rb2": name("RB", "2"),
            "wr1": name("WR", "1"),
            "wr2": name("WR", "2"),
            "wr3": name("WR", "3"),
            "te": name("TE", "1"),
            "changes_last_two_weeks": changes,
            "chart_errors": chart_errors,
        }
    return cards


def _explosive():
    document = json.loads(SIDES.read_text())
    out = {}
    for row in document["defenses"]:
        air_10 = air_20 = 0.0
        for side in row["pass"].values():
            air_10 += side["per_game"]["explosive_10_plus"]
            air_20 += side["per_game"]["explosive_20_plus"]
        ground_10 = 0.0
        for side in row.get("rush", {}).values():
            per_game = side.get("per_game") or {}
            ground_10 += per_game.get("explosive_10_plus") or 0
        out[row["defense"]] = {
            "air_10_plus_per_game": round(air_10, 2),
            "air_20_plus_per_game": round(air_20, 2),
            "ground_10_plus_per_game": round(ground_10, 2),
        }
    return out


def build(root="data/gamebooks/2026"):
    board = json.loads(BOARD.read_text())
    coverage = load_coverage()
    shells = _shells()
    depth = _depth()
    explosive = _explosive()
    wr3 = third_receiver_yards(root)
    teams = []
    for row in board["defenses"]:
        team = row["team"]
        allowed = dict(row["allowed"])
        allowed["wr3"] = wr3.get(team)
        sides = {side: row["pass"][side]["yards_per_game"] for side in ("left", "middle", "right")}
        worst_side = max(sides, key=sides.get)
        teams.append({
            "team": team,
            "total": row["total"],
            "allowed": allowed,
            "sides": sides,
            "worst_side": worst_side,
            "worst_side_yards": sides[worst_side],
            "explosive": explosive.get(team, {}),
            "coverage": {**(coverage.get(team) or {}), **(shells.get(team) or {})},
            "depth": depth.get(team),
        })
    by_total = sorted(teams, key=lambda item: item["total"])
    for index, item in enumerate(by_total, start=1):
        item["rank"] = index
        item["tier"] = tier(index)
        item["bands"] = broader_bands(index)
    league = {}
    for field, _label in CATEGORIES:
        values = [item["allowed"][field] for item in teams if item["allowed"].get(field) is not None]
        league[field] = sum(values) / len(values) if values else None
    for field, label in CATEGORIES:
        present = [item for item in teams if item["allowed"].get(field) is not None]
        ordered = sorted(present, key=lambda item: -item["allowed"][field])
        for index, item in enumerate(ordered, start=1):
            yards = item["allowed"][field]
            item.setdefault("categories", {})[field] = {
                "label": label,
                "yards_per_game": yards,
                "league": None if league[field] is None else round(league[field], 1),
                "gap": None if league[field] is None else round(yards - league[field], 1),
                "leak_rank": index,
                "gives_up_a_lot": index <= 10,
            }
        for item in teams:
            if field not in item.get("categories", {}):
                item.setdefault("categories", {})[field] = {
                    "label": label,
                    "yards_per_game": None,
                    "league": None if league[field] is None else round(league[field], 1),
                    "gap": None,
                    "leak_rank": None,
                    "gives_up_a_lot": False,
                }
    for item in teams:
        rows = [row for row in item["categories"].values() if row["yards_per_game"] is not None]
        item["leaks"] = [row["label"] for row in rows if row["gives_up_a_lot"]]
        item["holds"] = [row["label"] for row in rows if row["leak_rank"] is not None and row["leak_rank"] >= 23]
        most = max(rows, key=lambda row: row["yards_per_game"])
        biggest = max(rows, key=lambda row: row["gap"])
        item["most_yards_position"] = most["label"]
        item["most_yards"] = most["yards_per_game"]
        item["biggest_leak"] = biggest["label"]
        item["biggest_leak_gap"] = biggest["gap"]
        item["worst_position"] = biggest["label"]
        item["projection_ready"] = False
    return {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "rank_rule": "Overall rank 1 allows the fewest total yards. Ranks 1–4 are the top four and rank 5 completes the top five. Ranks 1–10 are the top 10. Top 15 is ranks 11–15. Top 20 is ranks 16–20. Bottom is ranks 21–32. A highlighted leak is a top-10 total in that column, so a good defense can still give up a lot to one position.",
        "explosive_rule": "Explosive plays are official-book gains of 10 or more and 20 or more per game, split by air and ground. The side is where that defense has allowed the most pass yards. The position called out is the player type farthest above the league, plus the type with the most raw yards. That count is what the model keeps for the next time this defense plays. It is not a charted blown-coverage note from a highlight.",
        "coverage_rule": "Every rate is a percentage of how often that defense has played the look. Man, zone, one-high, and two-high are Sharp Football on December 1, all 32 teams. Cover 2 and Cover 3 are StatRankings on December 7–8 and only the public top 25. A blank shell was not published. It is not zero, and it is not filled in. The two companies do not chart the same way, so the percentages are not added together.",
        "depth_rule": "Depth charts are the ESPN chart via nflverse, December 8 against November 24, with Los Angeles and Washington mapped to LAR and WSH. That is the published chart with a timestamp, not a club's own printed sheet. Only rank-1 starter changes in that window are listed. A name that is also a skill-position starter on another team in the same snapshot is a chart error, not a roster move.",
        "teams": sorted(teams, key=lambda item: item["rank"]),
    }


def engrain(doc, root="data/gamebooks/2026"):
    ranking = build(root)
    doc["defense_rankings"] = {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "rank_rule": ranking["rank_rule"],
        "explosive_rule": ranking["explosive_rule"],
        "coverage_rule": ranking["coverage_rule"],
        "depth_rule": ranking["depth_rule"],
        "teams": {
            item["team"]: {
                "rank": item["rank"],
                "tier": item["tier"],
                "bands": item["bands"],
                "total": item["total"],
                "leaks": item["leaks"],
                "holds": item["holds"],
                "worst_side": item["worst_side"],
                "worst_side_yards": item["worst_side_yards"],
                "worst_position": item["worst_position"],
                "most_yards_position": item["most_yards_position"],
                "most_yards": item["most_yards"],
                "biggest_leak": item["biggest_leak"],
                "biggest_leak_gap": item["biggest_leak_gap"],
                "explosive": item["explosive"],
                "categories": item["categories"],
                "coverage": {
                    "man_pct": item["coverage"].get("man_pct"),
                    "zone_pct": item["coverage"].get("zone_pct"),
                    "one_high_pct": item["coverage"].get("one_high_pct"),
                    "two_high_pct": item["coverage"].get("two_high_pct"),
                    "cover_2_pct": item["coverage"].get("cover_2_pct"),
                    "cover_3_pct": item["coverage"].get("cover_3_pct"),
                },
                "depth": item["depth"],
            }
            for item in ranking["teams"]
        },
    }
    doc["projection_ready"] = False
    return ranking
