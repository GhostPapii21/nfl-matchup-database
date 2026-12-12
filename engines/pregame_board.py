"""Pregame board from weeks already played.

Defense tiers, side totals, and player types use only games before the board's
week when a week is supplied. The season board through week 12 is the record
the next pregame can read. It does not set a price and it is not projection ready.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from engines.big_game_study import canon
from engines.defense_side_study import load_allowed, summarize
from engines.player_tier_study import _percentile, _prior_line, _qualified, _tier, _usage

OUT_PATH = Path("research/pregame_board_2026.json")
ROSTER_PATH = Path("research/public_data/roster_2026.csv")
SIDES = ("left", "middle", "right")
TO = re.compile(r"\bto\s+([A-Z][A-Za-z]*\.[A-Za-z'\-]+)\b")
RUSHER = re.compile(
    r"([A-Z][A-Za-z]*\.[A-Za-z'\-]+)\s+(?:left (?:end|tackle|guard)|right (?:end|tackle|guard)|up the middle|scrambles)"
)


def assign_tiers(rows):
    ordered = sorted(rows, key=lambda row: (-row["total"], row["team"]))
    most = max(1, (len(ordered) + 2) // 3)
    least = max(1, (len(ordered) + 2) // 3)
    for index, row in enumerate(ordered):
        if index < most:
            row["tier"] = "most"
        elif index >= len(ordered) - least:
            row["tier"] = "least"
        else:
            row["tier"] = "middle"
    return ordered


def star_sides(rows, top_n=8, rate=0.67):
    """A side gets a star only when it is top-N in yards and in completions, and both stayed over the median."""
    starred = set()
    for side in SIDES:
        by_yards = sorted(rows, key=lambda row: row["pass"][side]["yards_per_game"], reverse=True)[:top_n]
        by_catches = sorted(rows, key=lambda row: row["pass"][side]["completions_per_game"], reverse=True)[:top_n]
        both = {row["team"] for row in by_yards} & {row["team"] for row in by_catches}
        for row in rows:
            if row["team"] not in both:
                continue
            if row["pass"][side]["yards_over_rate"] >= rate and row["pass"][side]["completions_over_rate"] >= rate:
                starred.add((row["team"], side))
                row["pass"][side]["star"] = True
    return starred


def _week_of(game_id):
    return int(str(game_id).split("_")[1])


def _roster_positions(path):
    week_pos = defaultdict(set)
    season_pos = defaultdict(set)
    if not Path(path).exists():
        return week_pos, season_pos
    for row in csv.DictReader(Path(path).open(newline="")):
        if row.get("position") not in ("WR", "TE", "RB", "FB"):
            continue
        position = "RB" if row["position"] == "FB" else row["position"]
        team = canon(row["team"])
        initial = (row.get("football_name") or row.get("first_name") or " ")[:1]
        name = f"{initial}.{row['last_name']}"
        week_pos[(row.get("week"), team, name)].add(position)
        season_pos[(team, name)].add(position)
    return week_pos, season_pos


def _position(week_pos, season_pos, week, team, name):
    options = week_pos.get((str(week), team, name)) or season_pos.get((team, name))
    if options and len(options) == 1:
        return next(iter(options))
    last = name.split(".", 1)[-1]
    found = set()
    for (week_key, team_key, player), options in week_pos.items():
        if week_key == str(week) and team_key == team and player.endswith("." + last):
            found |= options
    if len(found) == 1:
        return next(iter(found))
    return None


def _skill_lines(root, week_pos, season_pos, before_week=None):
    rows = []
    for path in Path(root).glob("wk*/2026_*/parsed"):
        game_id = path.parent.name
        week = _week_of(game_id)
        if before_week is not None and week >= before_week:
            continue
        receiving = {}
        for row in csv.DictReader((path / "receiving.csv").open(newline="")):
            if row.get("scope") not in ("", "final") or row.get("is_total") == "true":
                continue
            receiving[(canon(row["team_abbr"]), row["player"])] = row
        rushing = {}
        for row in csv.DictReader((path / "rushing.csv").open(newline="")):
            if row.get("scope") not in ("", "final") or row.get("is_total") == "true":
                continue
            rushing[(canon(row["team_abbr"]), row["player"])] = row
        for key in set(receiving) | set(rushing):
            team, player = key
            position = _position(week_pos, season_pos, week, team, player)
            if position not in ("WR", "TE", "RB"):
                continue
            rec = receiving.get(key, {})
            rush = rushing.get(key, {})
            rows.append({
                "week": week,
                "game_id": game_id,
                "team": team,
                "player": player,
                "position": position,
                "targets": float(rec.get("tar") or 0),
                "receptions": float(rec.get("rec") or 0),
                "receiving_yards": float(rec.get("yds") or 0),
                "rush_yards": float(rush.get("yds") or 0),
                "rush_attempts": float(rush.get("att") or 0),
            })
    return rows


def _types(lines):
    by_week = defaultdict(list)
    for row in lines:
        by_week[row["week"]].append(row)
    history = defaultdict(list)
    typed = {}
    big = defaultdict(int)
    for week in sorted(by_week):
        qualified = {}
        for key, past in history.items():
            line = _prior_line(past, key[0])
            if _qualified(line, key[0]):
                qualified[key] = line
        cuts = {}
        medians = {}
        for position in ("WR", "TE", "RB"):
            pool = [line for (pos, _player), line in qualified.items() if pos == position]
            if len(pool) < 6:
                continue
            cuts[position] = {
                "mid": _percentile([line["yards_per_game"] for line in pool], 0.33),
                "high": _percentile([line["yards_per_game"] for line in pool], 0.67),
            }
            medians[position] = {
                "targets": _percentile([line["targets_per_game"] for line in pool], 0.5),
                "ypt": _percentile([line["yards_per_target"] for line in pool], 0.5),
                "rush": _percentile([line["rush_yards_per_game"] for line in pool], 0.5),
            }
        for row in by_week[week]:
            line = qualified.get((row["position"], row["player"]))
            tier = usage = None
            prior = None
            if line is not None and row["position"] in cuts:
                tier = _tier(line["yards_per_game"], cuts[row["position"]])
                usage = _usage(line, row["position"], medians[row["position"]])
                prior = round(line["yards_per_game"], 1)
            typed[(row["game_id"], row["team"], row["player"])] = {
                "position": row["position"], "tier": tier, "usage": usage, "prior_yards_per_game": prior,
            }
            big_game = False
            if row["position"] in ("WR", "TE"):
                big_game = row["receiving_yards"] >= 80 or row["receptions"] >= 8
            else:
                big_game = row["rush_yards"] >= 80 or (row["rush_yards"] >= 50 and row["receiving_yards"] >= 30)
            if big_game:
                big[(row["team"], row["player"], row["position"])] += 1
        for row in by_week[week]:
            history[(row["position"], row["player"])].append(row)
    latest = {}
    for (game_id, team, player), info in typed.items():
        week = _week_of(game_id)
        current = latest.get((team, player))
        if current is None or week >= current["week"]:
            latest[(team, player)] = {**info, "week": week, "player": player, "team": team}
    players = []
    for (team, player), info in latest.items():
        if info["tier"] != "A":
            continue
        if info["position"] == "WR" and info["usage"] not in ("volume_and_explosive", "volume"):
            continue
        if info["position"] == "TE" and info["usage"] not in ("volume_and_explosive", "volume"):
            continue
        if info["position"] == "RB" and info["usage"] != "rush_and_receiving":
            continue
        players.append({
            "team": team,
            "player": player,
            "position": info["position"],
            "usage": info["usage"],
            "tier": info["tier"],
            "prior_yards_per_game": info["prior_yards_per_game"],
            "big_games": big[(team, player, info["position"])],
            "edge_profile": True,
            "projection_ready": False,
        })
    players.sort(key=lambda row: (-(row["prior_yards_per_game"] or 0), row["team"], row["player"]))
    return players


def _compact_defense(row):
    def side_block(kind, side):
        item = row[kind].get(side, {})
        per = item.get("per_game", {})
        return {
            "completions_per_game": per.get("completions"),
            "yards_per_game": per.get("yards"),
            "touchdowns_per_game": per.get("touchdowns"),
            "explosive_10_plus": per.get("explosive_10_plus"),
            "explosive_20_plus": per.get("explosive_20_plus"),
        }
    return {
        "team": row["defense"],
        "games": row["games"],
        "pass": {side: side_block("pass", side) for side in SIDES},
        "rush": {side: side_block("rush", side) for side in SIDES},
    }


def _with_rates(compact, plays):
    from statistics import median
    games = defaultdict(lambda: {"y": defaultdict(int), "c": defaultdict(int)})
    for play in plays:
        if play["kind"] != "pass":
            continue
        bucket = games[(play["defense"], play["game_id"])]
        bucket["y"][play["side"]] += play["yards"]
        if play["complete"]:
            bucket["c"][play["side"]] += 1
    med_y = {side: median(bucket["y"][side] for bucket in games.values()) for side in SIDES}
    med_c = {side: median(bucket["c"][side] for bucket in games.values()) for side in SIDES}
    over = defaultdict(lambda: {"y": defaultdict(int), "c": defaultdict(int), "g": 0})
    for (team, _game), bucket in games.items():
        over[team]["g"] += 1
        for side in SIDES:
            if bucket["y"][side] > med_y[side]:
                over[team]["y"][side] += 1
            if bucket["c"][side] > med_c[side]:
                over[team]["c"][side] += 1
    rows = []
    for row in compact:
        team = row["team"]
        games_n = over[team]["g"] or row["games"] or 1
        total_air = 0.0
        total_ground = 0.0
        for side in SIDES:
            y_over = over[team]["y"][side] / games_n
            c_over = over[team]["c"][side] / games_n
            row["pass"][side]["yards_over_rate"] = round(y_over, 2)
            row["pass"][side]["completions_over_rate"] = round(c_over, 2)
            row["pass"][side]["yards_per_game"] = row["pass"][side]["yards_per_game"] or 0
            row["pass"][side]["completions_per_game"] = row["pass"][side]["completions_per_game"] or 0
            row["pass"][side]["star"] = False
            total_air += row["pass"][side]["yards_per_game"] or 0
            total_ground += row["rush"][side]["yards_per_game"] or 0
        row["air"] = round(total_air, 1)
        row["ground"] = round(total_ground, 1)
        row["total"] = round(total_air + total_ground, 1)
        rows.append(row)
    return rows


def build_board(root="data/gamebooks/2026", roster=ROSTER_PATH, before_week=None):
    plays = [play for play in load_allowed(root) if before_week is None or _week_of(play["game_id"]) < before_week]
    study = summarize(plays)
    compact = [_compact_defense(row) for row in study["defenses"]]
    rated = _with_rates(compact, plays)
    assign_tiers(rated)
    stars = sorted(star_sides(rated))
    week_pos, season_pos = _roster_positions(roster)
    players = _types(_skill_lines(root, week_pos, season_pos, before_week))
    from engines.player_allowed import allowed_by_type, latest_defender_injuries, load_coverage
    allowed = {row["team"]: row for row in allowed_by_type(root, roster, before_week)}
    coverage = load_coverage()
    injuries = latest_defender_injuries()
    for row in rated:
        extra = allowed.get(row["team"], {})
        row["allowed"] = {
            "receiver": extra.get("wr"),
            "tight_end": extra.get("te"),
            "running_back_receiving": extra.get("rb_rec"),
            "running_back_rushing": extra.get("rb_rush"),
            "wr1": extra.get("wr1"),
            "outside_receiver": extra.get("outside_wr"),
            "receiving_back": extra.get("receiving_rb"),
            "outside_runner": extra.get("outside_runner"),
            "outside_receiving": extra.get("outside_receiving"),
            "inside_runner": extra.get("inside_runner"),
            "inside_receiving": extra.get("inside_receiving"),
        }
        row["type_stars"] = extra.get("type_stars", [])
        row["coverage"] = coverage.get(row["team"])
        row["defender_injuries"] = injuries.get(row["team"], [])
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "coverage_shell_available": False,
        "coverage_note": "Sharp Football public table, updated December 1, 2026: man, zone, middle closed (one-high), and middle open (two-high). Cover 2 and Cover 3 are not published there. PFF's December 2 article names only Cleveland at 43.6% man and Cincinnati at 27.8% man.",
        "style_note": "Back styles use the player's earlier games. Outside means at least 65% of rush yards went to the ends. Receiving means at least 20 receiving yards a game. Henry's 2026 book yards are 91% to the ends, so he is an outside runner here, not an up-the-middle back.",
        "through": "weeks before %s" % before_week if before_week else "weeks 1-12",
        "learned_holdout": {
            "receiver_tier_a_big_games": "19 of 43 versus 1 of 18 for tier C in weeks 11-12",
            "receiver_prior_share_big_games": "17 of 42 versus 2 of 18 in weeks 11-12",
            "note": "Those rates describe the group. They are not a price for the next game.",
        },
        "defenses": rated,
        "stars": [{"team": team, "side": side} for team, side in stars],
        "players": players,
    }


def summary_for_ledger(board):
    return {
        "research_only": True,
        "projection_ready": False,
        "through": board["through"],
        "stars": board["stars"],
        "top_five": [row["team"] for row in sorted(board["defenses"], key=lambda row: -row["total"]) if row["tier"] == "most"][:5],
        "edge_players": len(board["players"]),
        "learned_holdout": board["learned_holdout"],
    }


def write_board(root="data/gamebooks/2026", dest=OUT_PATH):
    board = build_board(root)
    Path(dest).write_text(json.dumps(board, indent=2, sort_keys=True))
    return board
