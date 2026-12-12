"""Yards a defense allowed, by the type of player who gained them.

The type is taken from that player's earlier games only. A star is the top
eight defenses in that column. Cover 2 and Cover 3 are not in the public Sharp
table, so the coverage block is man, zone, one-high, and two-high only.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path

from engines.big_game_study import canon
from engines.defense_side_study import parse_play
from engines.pregame_board import _position, _roster_positions, _week_of

TO = re.compile(r"\bto\s+([A-Z][A-Za-z]*\.[A-Za-z'\-]+)\b")
RUSHER = re.compile(
    r"([A-Z][A-Za-z]*\.[A-Za-z'\-]+)\s+(?:left (?:end|tackle|guard)|right (?:end|tackle|guard)|up the middle|scrambles)"
)
COVERAGE_PATH = Path("research/public_data/sharp_coverage_2026-12-01.csv")
INJURY_PATH = Path("research/public_data/injuries_2026.csv")
STYLES = ("outside_runner", "outside_receiving", "inside_runner", "inside_receiving")
DEFENDER = {"CB", "S", "LB", "DE", "DT"}


def rb_style(outside_share, middle_share, receiving_per_game, rush_attempts):
    if rush_attempts < 8:
        return "not_enough_prior"
    if outside_share >= 0.65 and receiving_per_game >= 20:
        return "outside_receiving"
    if outside_share >= 0.65:
        return "outside_runner"
    if middle_share >= 0.40 and receiving_per_game >= 20:
        return "inside_receiving"
    if middle_share >= 0.40:
        return "inside_runner"
    return "mixed"


def mark_type_stars(rows, top_n=8):
    """One star is the WR1 column, two is the outside receiver, three is the receiving back."""
    fields = (("wr1", 1), ("outside_wr", 2), ("receiving_rb", 3))
    for row in rows:
        row["type_stars"] = []
    for field, count in fields:
        ranked = sorted(rows, key=lambda row: row[field], reverse=True)
        if len(ranked) < top_n:
            continue
        cut = ranked[top_n - 1][field]
        for row in rows:
            if row[field] >= cut and row[field] > 0:
                row["type_stars"].append({"stars": count, "field": field, "yards_per_game": row[field]})
    return rows


def _canon_player(week_pos, season_pos, week, team, name):
    position = _position(week_pos, season_pos, week, team, name)
    if position:
        return name, position
    last = name.split(".", 1)[-1]
    found = []
    for (week_key, team_key, player), options in week_pos.items():
        if week_key == str(week) and team_key == team and player.endswith("." + last) and len(options) == 1:
            found.append((player, next(iter(options))))
    unique = {(player, position) for player, position in found}
    if len(unique) == 1:
        return found[0]
    return name, None


def _snapshot(history):
    games = history["games"] or 1
    rush = history["rush"]
    outside = history["rush_out"] / rush if rush else 0
    middle = history["rush_mid"] / rush if rush else 0
    return {
        "targets": history["targets"],
        "receiving_per_game": history["rec"] / games,
        "outside_catch_share": history["rec_out"] / history["rec"] if history["rec"] else 0,
        "style": rb_style(outside, middle, history["rec"] / games, history["rush_att"]),
    }


def walk_allowed(root="data/gamebooks/2026", roster="research/public_data/roster_2026.csv", before_week=None):
    """Season rates plus one row per defense-game. Both use only earlier games for player type."""
    week_pos, season_pos = _roster_positions(roster)
    events = []
    games = defaultdict(set)
    for path in Path(root).glob("wk*/2026_*/parsed/play_by_play.csv"):
        game_id = path.parents[1].name
        week = _week_of(game_id)
        if before_week is not None and week >= before_week:
            continue
        text = list(csv.DictReader(path.open(newline="")))
        teams = {canon(row["offense_team"]) for row in text if row.get("offense_team")}
        for row in text:
            if row.get("row_kind") != "scrimmage":
                continue
            parsed = parse_play(row["description"])
            if not parsed:
                continue
            offense = canon(row["offense_team"])
            others = teams - {offense}
            if len(others) != 1:
                continue
            defense = next(iter(others))
            games[defense].add(game_id)
            if parsed["kind"] == "pass":
                who = TO.search(row["description"]).group(1)
                target = True
            else:
                found = RUSHER.search(row["description"])
                if not found:
                    continue
                who = found.group(1)
                target = False
            player, position = _canon_player(week_pos, season_pos, week, offense, who)
            events.append({
                "week": week, "game_id": game_id, "offense": offense, "defense": defense,
                "player": player, "position": position, "kind": parsed["kind"], "side": parsed["side"],
                "yards": parsed["yards"] if parsed["kind"] == "rush" or parsed["complete"] else 0,
                "target": target and parsed["kind"] == "pass",
                "complete": parsed["kind"] == "pass" and parsed["complete"],
            })
    events.sort(key=lambda item: (item["week"], item["game_id"]))
    history = defaultdict(lambda: {"games": 0, "targets": 0, "rec": 0, "rec_out": 0, "rush": 0, "rush_att": 0, "rush_mid": 0, "rush_out": 0})
    totals = defaultdict(lambda: defaultdict(float))
    by_game = {}
    seen_games = defaultdict(set)
    fields = ("wr", "te", "rb_rec", "rb_rush", "wr1", "outside_wr", "receiving_rb", *STYLES, "mixed", "not_enough_prior", "pass_left", "pass_middle", "pass_right", "rush_left", "rush_middle", "rush_right")
    for event in events:
        key = (event["offense"], event["player"])
        if event["game_id"] not in seen_games[key]:
            if history[key]["games"] or history[key]["targets"] or history[key]["rush_att"]:
                history[key]["games"] += 1
            seen_games[key].add(event["game_id"])
        prior = _snapshot(history[key]) if history[key]["games"] else None
        game_key = (event["defense"], event["game_id"], event["week"])
        bucket = by_game.setdefault(game_key, {field: 0.0 for field in fields})
        if event["complete"] and event["position"] == "WR":
            totals[event["defense"]]["wr"] += event["yards"]
            bucket["wr"] += event["yards"]
            if prior and prior["targets"] >= 8 and history[key]["position"] == "WR":
                if _wr1(history, event["offense"]) == event["player"]:
                    totals[event["defense"]]["wr1"] += event["yards"]
                    bucket["wr1"] += event["yards"]
                if prior["outside_catch_share"] >= 0.65:
                    totals[event["defense"]]["outside_wr"] += event["yards"]
                    bucket["outside_wr"] += event["yards"]
        elif event["complete"] and event["position"] == "TE":
            totals[event["defense"]]["te"] += event["yards"]
            bucket["te"] += event["yards"]
        elif event["position"] == "RB":
            if event["kind"] == "rush":
                totals[event["defense"]]["rb_rush"] += event["yards"]
                bucket["rb_rush"] += event["yards"]
                if prior:
                    totals[event["defense"]][prior["style"]] += event["yards"]
                    bucket[prior["style"]] += event["yards"]
            elif event["complete"]:
                totals[event["defense"]]["rb_rec"] += event["yards"]
                bucket["rb_rec"] += event["yards"]
                if prior and prior["receiving_per_game"] >= 20:
                    totals[event["defense"]]["receiving_rb"] += event["yards"]
                    bucket["receiving_rb"] += event["yards"]
        if event["complete"] and event["kind"] == "pass":
            totals[event["defense"]]["pass_" + event["side"]] += event["yards"]
            bucket["pass_" + event["side"]] += event["yards"]
        elif event["kind"] == "rush":
            totals[event["defense"]]["rush_" + event["side"]] += event["yards"]
            bucket["rush_" + event["side"]] += event["yards"]
        _add(history[key], event)
        history[key]["position"] = event["position"] or history[key].get("position")
    rows = []
    for team, count in games.items():
        games_n = len(count) or 1
        item = {"team": team, "games": games_n}
        for field in fields:
            item[field] = round(totals[team][field] / games_n, 1)
        rows.append(item)
    game_rows = []
    for (team, game_id, week), bucket in by_game.items():
        game_rows.append({"team": team, "game_id": game_id, "week": week, **bucket})
    return mark_type_stars(rows), game_rows


def allowed_by_type(root="data/gamebooks/2026", roster="research/public_data/roster_2026.csv", before_week=None):
    rows, _games = walk_allowed(root, roster, before_week)
    return rows


def _wr1(history, offense):
    best = None
    best_targets = 8
    for (team, player), past in history.items():
        if team != offense or past.get("position") != "WR" or past["targets"] < best_targets:
            continue
        best_targets = past["targets"]
        best = player
    return best


def _add(history, event):
    if event["target"]:
        history["targets"] += 1
    if event["complete"]:
        history["rec"] += event["yards"]
        if event["side"] != "middle":
            history["rec_out"] += event["yards"]
    if event["kind"] == "rush":
        history["rush"] += event["yards"]
        history["rush_att"] += 1
        if event["side"] == "middle":
            history["rush_mid"] += event["yards"]
        else:
            history["rush_out"] += event["yards"]


def load_coverage(path=COVERAGE_PATH):
    rows = {}
    if not Path(path).exists():
        return rows
    for row in csv.DictReader(Path(path).open(newline="")):
        rows[row["team"]] = {
            "man_pct": float(row["man_pct"]),
            "zone_pct": float(row["zone_pct"]),
            "one_high_pct": float(row["middle_closed_pct"]),
            "two_high_pct": float(row["middle_open_pct"]),
            "source": row["source"],
            "updated": row["updated"],
            "cover_2_cover_3_published": False,
        }
    return rows


def latest_defender_injuries(path=INJURY_PATH):
    if not Path(path).exists():
        return {}
    rows = list(csv.DictReader(Path(path).open(newline="")))
    latest = max(int(row["week"]) for row in rows)
    out = defaultdict(list)
    for row in rows:
        if int(row["week"]) != latest or row["position"] not in DEFENDER:
            continue
        if row["report_status"] not in ("Out", "Doubtful"):
            continue
        out[canon(row["team"])].append({
            "player": row["full_name"],
            "position": row["position"],
            "status": row["report_status"],
            "injury": row["report_primary_injury"] or row["practice_primary_injury"],
            "week": latest,
        })
    return dict(out)
