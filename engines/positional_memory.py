"""Pregame memory for runners, receivers, tight ends, and the defense they faced.

Built only from official game books. A past game can be recalled with the
environment that was already known before that kickoff. Yards before contact,
broken tackles, routes, alignments, and coverage assignments are not in the
books, so those fields are missing rather than zero. A feature is recalled
either way. It changes a forecast only when the later weeks got closer.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from engines.gamebook_intelligence import canon

COMBINED = Path("data/gamebooks/2026/combined")
LANES = (
    ("left end", "left_end", "outside"),
    ("right end", "right_end", "outside"),
    ("left tackle", "left_tackle", "inside"),
    ("right tackle", "right_tackle", "inside"),
    ("left guard", "left_guard", "inside"),
    ("right guard", "right_guard", "inside"),
    ("up the middle", "middle", "inside"),
)
LANE_KEYS = tuple(key for _phrase, key, _side in LANES)
WINDOWS = (3, 5, 7, 10)
HOLDOUT_WEEK = 11
MIN_HOLDOUT = 40
MIN_GAIN = 0.5
MISSING = (
    "yards before contact",
    "yards after contact",
    "broken tackles",
    "missed tackles forced",
    "route participation",
    "true average depth of target",
    "slot versus perimeter alignment",
    "contested catches",
    "coverage assignment",
    "blitz and pressure on the play",
    "box count and defensive front",
    "coach identity beyond the repeated play mix",
    "prior-season games in this game-book file",
)
RUSH_RE = re.compile(
    r"^\([^)]+\)\s+(?:\([^)]+\)\s+)*([A-Z]\.(?:[A-Z]\.)?[A-Za-z'.\-]+)\s+"
    r"(left end|left tackle|left guard|up the middle|right guard|right tackle|right end)\b"
)
PASS_RE = re.compile(
    r"pass (incomplete )?(short|deep) (left|middle|right) to ([A-Z]\.(?:[A-Z]\.)?[A-Za-z'.\-]+)"
)
YARD_RE = re.compile(r"for (-?\d+) yards|for no gain|for no yards")
LANE_BY_PHRASE = {phrase: (key, side) for phrase, key, side in LANES}


def gate_feature(baseline_mae, alternate_mae, n):
    if n < MIN_HOLDOUT or alternate_mae is None or baseline_mae is None:
        return False
    return alternate_mae <= baseline_mae - MIN_GAIN


def _f(value):
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def _mean(values):
    return sum(values) / len(values) if values else None


def parse_rush(description):
    match = RUSH_RE.match(description or "")
    if not match:
        return None
    yards = _yards(description)
    if yards is None:
        return None
    key, side = LANE_BY_PHRASE[match.group(2)]
    return {"player": match.group(1), "lane": key, "side": side, "yards": yards}


def parse_pass(description):
    match = PASS_RE.search(description or "")
    if not match:
        return None
    incomplete = bool(match.group(1))
    yards = 0.0 if incomplete else _yards(description)
    if yards is None:
        return None
    return {
        "player": match.group(4),
        "depth": match.group(2),
        "direction": match.group(3),
        "yards": yards,
        "complete": not incomplete,
    }


def _yards(description):
    match = YARD_RE.search(description or "")
    if not match:
        return None
    if match.group(1) is None:
        return 0.0
    return float(match.group(1))


def red_zone(yardline, offense):
    parts = (yardline or "").split()
    if len(parts) != 2:
        return False
    try:
        number = int(parts[1])
    except ValueError:
        return False
    return canon(parts[0]) != canon(offense) and number <= 20


def _rows(path):
    with Path(path).open(newline="") as handle:
        return list(csv.DictReader(handle))


def _final(rows):
    return [row for row in rows if row.get("scope", "final") in ("", "final") and row.get("is_total") != "true"]


def load_books(root=COMBINED):
    root = Path(root)
    meta = {row["nflverse_game_id"]: row for row in _rows(root / "game_meta.csv")}
    positions = {}
    for row in _rows(root / "lineups.csv"):
        if row["position"] in ("WR", "TE", "RB", "HB", "FB"):
            positions[(row["nflverse_game_id"], canon(row["team_abbr"]), row["player"])] = "RB" if row["position"] in ("RB", "HB", "FB") else row["position"]
    return {
        "meta": meta,
        "positions": positions,
        "rushing": _final(_rows(root / "rushing.csv")),
        "receiving": _final(_rows(root / "receiving.csv")),
        "passing": _final(_rows(root / "passing.csv")),
        "plays": _rows(root / "play_by_play.csv"),
    }


def _blank_player(week, game_id, team, player, position, opponent, roof, weather):
    return {
        "week": week,
        "game_id": game_id,
        "team": team,
        "player": player,
        "position": position,
        "opponent": opponent,
        "roof": roof,
        "weather_observed_after_the_game": weather,
        "rush_yards": 0.0,
        "rush_att": 0.0,
        "rec_yards": 0.0,
        "targets": 0.0,
        "lanes": {key: 0 for key in LANE_KEYS},
        "outside_rushes": 0,
        "inside_rushes": 0,
        "charted_rushes": 0,
        "explosive_rush": {10: 0, 15: 0, 20: 0, 40: 0},
        "explosive_rec": {10: 0, 15: 0, 20: 0, 40: 0},
        "stuff": 0,
        "red_zone_rushes": 0,
        "red_zone_targets": 0,
        "short_targets": 0,
        "deep_targets": 0,
        "quarters": {"1": 0, "2": 0, "3": 0, "4": 0},
    }


def build_appearances(books):
    games = {}
    for game_id, meta in books["meta"].items():
        if not meta.get("week_supplied"):
            continue
        visitor, home = canon(meta["visitor_abbr"]), canon(meta["home_abbr"])
        games[game_id] = {
            "week": int(meta["week_supplied"]),
            "game_id": game_id,
            "opponent": {visitor: home, home: visitor},
            "roof": meta.get("roof") or "",
            "weather": meta.get("game_weather") or "",
        }
    passers = set()
    for row in books["passing"]:
        if _f(row.get("att")) < 1:
            continue
        passers.add((row["nflverse_game_id"], canon(row["team_abbr"]), row["player"]))
    players = {}
    for row in books["rushing"]:
        game = games.get(row["nflverse_game_id"])
        if not game or _f(row.get("att")) < 1 or row.get("player") in ("", "Total", "TEAM"):
            continue
        team = canon(row["team_abbr"])
        key = (row["nflverse_game_id"], team, row["player"])
        listed = books["positions"].get(key)
        if listed == "RB" or (listed is None and key not in passers):
            position = "RB"
        elif listed in ("WR", "TE"):
            position = listed
        else:
            continue
        item = players.setdefault(key, _blank_player(game["week"], game["game_id"], team, row["player"], position, game["opponent"].get(team), game["roof"], game["weather"]))
        item["rush_yards"] += _f(row.get("yds"))
        item["rush_att"] += _f(row.get("att"))
        item["position"] = position
    for row in books["receiving"]:
        game = games.get(row["nflverse_game_id"])
        if not game or _f(row.get("tar")) < 1 or row.get("player") in ("", "Total", "TEAM"):
            continue
        team = canon(row["team_abbr"])
        key = (row["nflverse_game_id"], team, row["player"])
        position = books["positions"].get(key)
        if position not in ("WR", "TE", "RB") and key not in players:
            continue
        item = players.setdefault(key, _blank_player(game["week"], game["game_id"], team, row["player"], position or "WR", game["opponent"].get(team), game["roof"], game["weather"]))
        item["rec_yards"] += _f(row.get("yds"))
        item["targets"] += _f(row.get("tar"))
        if position:
            item["position"] = position
    defense = {}
    for row in books["passing"]:
        game = games.get(row["nflverse_game_id"])
        if not game:
            continue
        team = canon(row["team_abbr"])
        defense_team = game["opponent"].get(team)
        if not defense_team:
            continue
        text = str(row.get("sk_yd") or "")
        sacks = _f(text.split("/", 1)[0]) if "/" in text else 0.0
        bucket = defense.setdefault((row["nflverse_game_id"], defense_team), {"sacks": 0.0, "week": game["week"], "game_id": game["game_id"], "team": defense_team})
        bucket["sacks"] += sacks
    for row in books["plays"]:
        description = row.get("description") or ""
        if "No Play" in description:
            continue
        game = games.get(row["nflverse_game_id"])
        if not game or row.get("row_kind") != "scrimmage":
            continue
        offense = canon(row.get("offense_team") or "")
        if not game["opponent"].get(offense):
            continue
        zone = red_zone(row.get("yardline"), offense)
        quarter = str(row.get("quarter") or "")
        rush = parse_rush(description)
        if rush:
            key = (row["nflverse_game_id"], offense, rush["player"])
            item = players.get(key)
            if item:
                item["lanes"][rush["lane"]] += 1
                item["charted_rushes"] += 1
                item["outside_rushes"] += int(rush["side"] == "outside")
                item["inside_rushes"] += int(rush["side"] == "inside")
                item["stuff"] += int(rush["yards"] <= 0)
                item["red_zone_rushes"] += int(zone)
                if quarter in item["quarters"]:
                    item["quarters"][quarter] += 1
                for mark in (10, 15, 20, 40):
                    item["explosive_rush"][mark] += int(rush["yards"] >= mark)
        thrown = parse_pass(description)
        if thrown:
            key = (row["nflverse_game_id"], offense, thrown["player"])
            item = players.get(key)
            if item:
                item["short_targets"] += int(thrown["depth"] == "short")
                item["deep_targets"] += int(thrown["depth"] == "deep")
                item["red_zone_targets"] += int(zone)
                for mark in (10, 15, 20, 40):
                    item["explosive_rec"][mark] += int(thrown["yards"] >= mark)
    _mark_backfield(players)
    appearances = [row for row in players.values() if row["position"] in ("WR", "TE", "RB") and row["opponent"]]
    return appearances, list(defense.values())


def _mark_backfield(players):
    """Rank the back by carries already on file before this week. This week's carries do not vote."""
    by_team = defaultdict(list)
    for row in players.values():
        if row["position"] == "RB":
            row.setdefault("entered_as", "new")
            row.setdefault("lead_back_changed", False)
            by_team[row["team"]].append(row)
    for rows in by_team.values():
        by_week = defaultdict(list)
        for row in rows:
            by_week[row["week"]].append(row)
        carried = defaultdict(float)
        last_leader = None
        for week in sorted(by_week):
            ordered = sorted(((name, att) for name, att in carried.items() if att > 0), key=lambda item: (-item[1], item[0]))
            leader = ordered[0][0] if ordered else None
            for row in by_week[week]:
                rank = next((index for index, (name, _att) in enumerate(ordered, start=1) if name == row["player"]), None)
                row["entered_as"] = f"RB{rank}" if rank in (1, 2) else ("new" if rank is None else "other")
                row["lead_back_changed"] = bool(last_leader and leader and leader != last_leader)
            if leader:
                last_leader = leader
            for row in by_week[week]:
                carried[row["player"]] += row["rush_att"]


def _rate(count, total):
    return round(count / total, 3) if total else None


def rolling_profile(prior):
    if not prior:
        return None
    window = prior[-13:]
    charted = sum(row["charted_rushes"] for row in window)
    targets = sum(row["targets"] for row in window)
    lanes = {key: sum(row["lanes"][key] for row in window) for key in LANE_KEYS}
    return {
        "appearances": len(window),
        "rush_yards_per_game": round(sum(row["rush_yards"] for row in window) / len(window), 1),
        "rush_att_per_game": round(sum(row["rush_att"] for row in window) / len(window), 1),
        "rec_yards_per_game": round(sum(row["rec_yards"] for row in window) / len(window), 1),
        "targets_per_game": round(targets / len(window), 1),
        "outside_rush_share": _rate(sum(row["outside_rushes"] for row in window), charted),
        "inside_rush_share": _rate(sum(row["inside_rushes"] for row in window), charted),
        "lanes": {key: _rate(value, charted) for key, value in lanes.items()} if charted else None,
        "stuff_rate": _rate(sum(row["stuff"] for row in window), charted),
        "explosive_rush_10_per_game": round(sum(row["explosive_rush"][10] for row in window) / len(window), 2),
        "explosive_rec_10_per_game": round(sum(row["explosive_rec"][10] for row in window) / len(window), 2),
        "deep_target_share": _rate(sum(row["deep_targets"] for row in window), sum(row["short_targets"] + row["deep_targets"] for row in window)),
        "red_zone_rushes_per_game": round(sum(row["red_zone_rushes"] for row in window) / len(window), 2),
        "entered_as": window[-1].get("entered_as"),
        "lead_back_changed": bool(window[-1].get("lead_back_changed")),
        "charted_rush_share": _rate(charted, sum(row["rush_att"] for row in window)),
        "lane_definition": "Outside is an end run in the official book. Tackle, guard, and middle are inside. A missing book line is not zero.",
    }


def _defense_game_rows(appearances, sacks):
    grouped = {}
    for row in appearances:
        bucket = grouped.setdefault((row["game_id"], row["opponent"]), {
            "week": row["week"], "game_id": row["game_id"], "team": row["opponent"],
            "wr_yards": 0.0, "te_yards": 0.0, "rb_rush_yards": 0.0, "rb_rec_yards": 0.0,
            "outside_rushes": 0, "charted_rushes": 0, "explosive_rush_10": 0, "explosive_rec_10": 0,
        })
        if row["position"] == "WR":
            bucket["wr_yards"] += row["rec_yards"]
            bucket["explosive_rec_10"] += row["explosive_rec"][10]
        elif row["position"] == "TE":
            bucket["te_yards"] += row["rec_yards"]
        elif row["position"] == "RB":
            bucket["rb_rush_yards"] += row["rush_yards"]
            bucket["rb_rec_yards"] += row["rec_yards"]
            bucket["outside_rushes"] += row["outside_rushes"]
            bucket["charted_rushes"] += row["charted_rushes"]
            bucket["explosive_rush_10"] += row["explosive_rush"][10]
    for row in sacks:
        bucket = grouped.setdefault((row["game_id"], row["team"]), {
            "week": row["week"], "game_id": row["game_id"], "team": row["team"],
            "wr_yards": 0.0, "te_yards": 0.0, "rb_rush_yards": 0.0, "rb_rec_yards": 0.0,
            "outside_rushes": 0, "charted_rushes": 0, "explosive_rush_10": 0, "explosive_rec_10": 0,
        })
        bucket["sacks"] = row["sacks"]
    for bucket in grouped.values():
        bucket.setdefault("sacks", 0.0)
    return list(grouped.values())


def environment(history, before_week, window):
    prior = [row for row in history if row["week"] < before_week]
    rows = prior if window == "season" else prior[-window:]
    if not rows:
        return None
    charted = sum(row["charted_rushes"] for row in rows)
    return {
        "games": len(rows),
        "wr_yards": round(sum(row["wr_yards"] for row in rows) / len(rows), 1),
        "te_yards": round(sum(row["te_yards"] for row in rows) / len(rows), 1),
        "rb_rush_yards": round(sum(row["rb_rush_yards"] for row in rows) / len(rows), 1),
        "rb_rec_yards": round(sum(row["rb_rec_yards"] for row in rows) / len(rows), 1),
        "explosive_rush_10": round(sum(row["explosive_rush_10"] for row in rows) / len(rows), 2),
        "explosive_rec_10": round(sum(row["explosive_rec_10"] for row in rows) / len(rows), 2),
        "sacks": round(sum(row["sacks"] for row in rows) / len(rows), 2),
        "outside_rush_share_faced": _rate(sum(row["outside_rushes"] for row in rows), charted),
    }


def _tilt(baseline, defense_value, league_value, games):
    if not league_value:
        return baseline
    shrink = games / (games + 4)
    gap = max(-0.25, min(0.25, shrink * ((defense_value / league_value) - 1)))
    return baseline * (1 + gap)


def ablate(appearances, defense_rows):
    by_defense = defaultdict(list)
    for row in sorted(defense_rows, key=lambda item: (item["week"], item["game_id"])):
        by_defense[row["team"]].append(row)
    by_player = defaultdict(list)
    for row in sorted(appearances, key=lambda item: (item["week"], item["game_id"], item["player"])):
        by_player[(row["team"], row["player"])].append(row)
    specs = (
        ("WR", "rec_yards", "wr_yards"),
        ("TE", "rec_yards", "te_yards"),
        ("RB", "rush_yards", "rb_rush_yards"),
    )
    results = []
    for position, stat, allowed in specs:
        for window in WINDOWS:
            base_errors = []
            alt_errors = []
            hold_base = []
            hold_alt = []
            for games in by_player.values():
                played = [row for row in games if row["position"] == position]
                for index, game in enumerate(played):
                    prior = played[:index]
                    if len(prior) < 3 or not game["opponent"]:
                        continue
                    if stat == "rush_yards" and game["rush_att"] < 5:
                        continue
                    if stat == "rec_yards" and game["targets"] < 2:
                        continue
                    baseline = sum(row[stat] for row in prior) / len(prior)
                    env = environment(by_defense[game["opponent"]], game["week"], window)
                    league_values = [
                        row[allowed]
                        for history in by_defense.values()
                        for row in history
                        if row["week"] < game["week"]
                    ]
                    league = _mean(league_values)
                    if not env or league in (None, 0):
                        continue
                    projection = _tilt(baseline, env[allowed], league, env["games"])
                    actual = game[stat]
                    pair = (abs(baseline - actual), abs(projection - actual))
                    if game["week"] >= HOLDOUT_WEEK:
                        hold_base.append(pair[0])
                        hold_alt.append(pair[1])
                    else:
                        base_errors.append(pair[0])
                        alt_errors.append(pair[1])
            train_base = _mean(base_errors)
            train_alt = _mean(alt_errors)
            base_mae = _mean(hold_base)
            alt_mae = _mean(hold_alt)
            trained = gate_feature(train_base, train_alt, len(base_errors))
            confirmed = gate_feature(base_mae, alt_mae, len(hold_base))
            accepted = trained and confirmed
            results.append({
                "position": position,
                "stat": stat,
                "window": window,
                "train_n": len(base_errors),
                "train_mae_baseline": None if train_base is None else round(train_base, 2),
                "train_mae_environment": None if train_alt is None else round(train_alt, 2),
                "holdout_n": len(hold_base),
                "holdout_mae_baseline": None if base_mae is None else round(base_mae, 2),
                "holdout_mae_environment": None if alt_mae is None else round(alt_mae, 2),
                "accepted": accepted,
                "forecast_use": "adjust_the_prior_average" if accepted else "recall_only",
            })
    return results


def choose_features(results):
    """Pick the window on the earlier weeks. The later weeks only confirm it. They do not shop for a winner."""
    chosen = {}
    for row in results:
        if not row["accepted"]:
            continue
        current = chosen.get(row["position"])
        if current is None or row["train_mae_environment"] < current["train_mae_environment"]:
            chosen[row["position"]] = row
    for row in results:
        row["chosen"] = bool(chosen.get(row["position"]) and chosen[row["position"]]["window"] == row["window"])
        if row["accepted"] and not row["chosen"]:
            row["forecast_use"] = "same_signal_not_stacked"
    return chosen


def recall_player(snapshot, team, player, defense=None, window="season"):
    card = (snapshot.get("players") or {}).get(f"{team}:{player}")
    if not card:
        return None
    defenses = (snapshot.get("defenses") or {}).get(defense) or {}
    chosen = next((row for row in snapshot.get("chosen_features") or [] if row.get("chosen") and row["position"] == card["position"]), None)
    window_key = str(chosen["window"]) if chosen else window
    opponent = defenses.get(window_key)
    fields = {"WR": ("rec_yards_per_game", "wr_yards"), "TE": ("rec_yards_per_game", "te_yards"), "RB": ("rush_yards_per_game", "rb_rush_yards")}
    research_yards = None
    if chosen and opponent and card["position"] in fields:
        profile_key, env_key = fields[card["position"]]
        league = (snapshot.get("league") or {}).get(env_key)
        if league and opponent.get(env_key) is not None and card["profile"].get(profile_key) is not None:
            research_yards = round(_tilt(card["profile"][profile_key], opponent[env_key], league, opponent["games"]), 1)
    return {
        "player": player,
        "team": team,
        "position": card["position"],
        "profile": card["profile"],
        "past_games": card["past_games"],
        "charted": card.get("charted"),
        "opponent_environment": opponent,
        "research_yards": research_yards,
        "forecast_use": "research_adjustment" if research_yards is not None else "recall_only",
        "projection_ready": False,
        "not_in_the_books": list(MISSING),
    }


_SNAPSHOT = None


def load_snapshot(path="research/positional_memory_2026.json"):
    global _SNAPSHOT
    if _SNAPSHOT is None:
        _SNAPSHOT = json.loads(Path(path).read_text())
    return _SNAPSHOT


def recall(team, player, defense=None, path="research/positional_memory_2026.json"):
    """Read one player and, if asked, the shared defense already on file. No second profile is built."""
    return recall_player(load_snapshot(path), team, player, defense)


def defensive_environment(snapshot, defense, window="season"):
    card = (snapshot.get("defenses") or {}).get(defense)
    if not card:
        return None
    return {"team": defense, "window": window, "environment": card.get(window), "projection_ready": False}


def _public_game(row, defense_history):
    env = environment(defense_history, row["week"], 5)
    return {
        "week": row["week"],
        "opponent": row["opponent"],
        "rush_yards": row["rush_yards"],
        "rush_att": row["rush_att"],
        "rec_yards": row["rec_yards"],
        "targets": row["targets"],
        "roof": row["roof"],
        "weather_observed_after_the_game": row["weather_observed_after_the_game"],
        "opponent_prior_five": env,
    }


PFR_WEEKS = Path("data/historical/postgame_lessons")
NGS_RECEIVING = Path("data/historical/nflverse/charting")
CHARTED_STILL_MISSING = (
    "route participation",
    "slot versus perimeter alignment",
    "coverage assignment on the play",
    "box count and defensive front",
)


def _short(name):
    parts = str(name or "").replace(" Jr.", "").replace(" Sr.", "").replace(" III", "").replace(" II", "").split()
    if len(parts) < 2:
        return None
    return f"{parts[0][0]}.{parts[-1]}"


def charted_profiles(as_of_week, pfr_dir=PFR_WEEKS, ngs_dir=NGS_RECEIVING):
    """Public charted stats per (team, short name), weeks before ``as_of_week`` only.

    PFR advanced stats (nflverse pfr_advstats, stored per week by the play-by-play
    job) give yards before and after contact, broken tackles, and drops. NGS
    receiving gives separation, cushion, intended air yards (aDOT), and YAC over
    expected. These are recalled with the player. They are not a forecast weight:
    an earlier held-out test found none of them improved the sim.
    """
    import glob
    out = defaultdict(lambda: {"pfr_weeks": [], "ngs_weeks": []})
    sums = defaultdict(lambda: defaultdict(float))
    for path in sorted(glob.glob(str(Path(pfr_dir) / "2026_wk*_pfr.csv"))):
        for row in _rows_csv(path):
            if row.get("side") != "offense":
                continue
            week = int(float(row.get("week") or 0))
            if not week or week >= as_of_week:
                continue
            key = (canon(row.get("team")), _short(row.get("pfr_player_name")))
            if not key[1]:
                continue
            acc = sums[key]
            for field in ("carries", "ybc", "yaco", "rush_brk", "rec_brk", "drops"):
                acc[field] += _num(row.get(field))
            out[key]["pfr_weeks"].append(week)
    ngs = sorted(glob.glob(str(Path(ngs_dir) / "ngs_receiving_pulled_*.parquet")))
    if ngs:
        import pandas as pd
        frame = pd.read_parquet(ngs[-1])
        frame = frame[(frame.season == 2026) & (frame.week > 0) & (frame.week < as_of_week)]
        for row in frame.itertuples(index=False):
            key = (canon(row.team_abbr), row.player_short_name)
            acc = sums[key]
            t = float(row.targets or 0)
            if t <= 0:
                continue
            acc["ngs_targets"] += t
            for field in ("avg_separation", "avg_cushion", "avg_intended_air_yards", "avg_yac_above_expectation"):
                value = getattr(row, field)
                if value is not None and value == value:
                    acc[f"w_{field}"] += float(value) * t
                    acc[f"n_{field}"] += t
            out[key]["ngs_weeks"].append(int(row.week))
    profiles = {}
    for key, acc in sums.items():
        card = {"pfr_weeks": sorted(set(out[key]["pfr_weeks"])), "ngs_weeks": sorted(set(out[key]["ngs_weeks"]))}
        if acc.get("carries"):
            card["yards_before_contact_per_carry"] = round(acc["ybc"] / acc["carries"], 2)
            card["yards_after_contact_per_carry"] = round(acc["yaco"] / acc["carries"], 2)
            card["carries_charted"] = int(acc["carries"])
        card["broken_tackles_rush"] = int(acc.get("rush_brk", 0))
        card["broken_tackles_rec"] = int(acc.get("rec_brk", 0))
        card["drops"] = int(acc.get("drops", 0))
        for field in ("avg_separation", "avg_cushion", "avg_intended_air_yards", "avg_yac_above_expectation"):
            if acc.get(f"n_{field}"):
                card[field] = round(acc[f"w_{field}"] / acc[f"n_{field}"], 2)
        if acc.get("ngs_targets"):
            card["ngs_targets"] = int(acc["ngs_targets"])
        profiles[key] = card
    return profiles


def _rows_csv(path):
    with Path(path).open(newline="") as handle:
        return list(csv.DictReader(handle))


def _num(value):
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def build(root=COMBINED):
    appearances, sacks = build_appearances(load_books(root))
    defense_rows = _defense_game_rows(appearances, sacks)
    by_defense = defaultdict(list)
    for row in sorted(defense_rows, key=lambda item: (item["week"], item["game_id"])):
        by_defense[row["team"]].append(row)
    by_player = defaultdict(list)
    for row in sorted(appearances, key=lambda item: (item["week"], item["game_id"])):
        by_player[(row["team"], row["player"])].append(row)
    as_of = max(row["week"] for row in appearances) + 1
    defenses = {}
    for team, history in sorted(by_defense.items()):
        defenses[team] = {"as_of_week": as_of}
        for window in list(WINDOWS) + ["season"]:
            defenses[team][str(window) if window != "season" else "season"] = environment(history, as_of, window)
    charted = charted_profiles(as_of)
    players = {}
    for (team, player), games in by_player.items():
        kept = [row for row in games if row["position"] in ("WR", "TE", "RB")]
        if len(kept) < 3:
            continue
        profile = rolling_profile(kept)
        players[f"{team}:{player}"] = {
            "team": team,
            "player": player,
            "position": kept[-1]["position"],
            "profile": profile,
            "past_games": [_public_game(row, by_defense[row["opponent"]]) for row in kept[-5:]],
            "charted": charted.get((team, player)),
        }
    ablation = ablate(appearances, defense_rows)
    chosen = choose_features(ablation)
    league = {}
    for field in ("wr_yards", "te_yards", "rb_rush_yards", "rb_rec_yards"):
        values = [row[field] for row in defense_rows]
        league[field] = round(sum(values) / len(values), 1) if values else None
    wr = chosen.get("WR")
    if wr:
        gained = round(wr["holdout_mae_baseline"] - wr["holdout_mae_environment"], 1)
        board_line = (
            f"The model recalls every back, receiver, and tight end with the defense he already faced. "
            f"One adjustment survived: receivers, last {wr['window']} games of yards allowed. "
            f"It was chosen on the earlier weeks and still missed by {gained} fewer yards in weeks 11 and later "
            f"({wr['holdout_n']} games). Tight ends and backs are recalled and do not change the number. Research only."
        )
        forecast_use = f"adjust_receiver_prior_with_last_{wr['window']}"
    else:
        board_line = (
            "The model recalls every back, receiver, and tight end with the opponent, the roof, and what that defense had already allowed. "
            "No defensive window beat the player's own average on both the earlier weeks and weeks 11 and later, so recall does not change the number."
        )
        forecast_use = "recall_only"
    rb_attempts = sum(row["rush_att"] for row in appearances if row["position"] == "RB")
    rb_charted = sum(row["charted_rushes"] for row in appearances if row["position"] == "RB")
    return {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "as_of_week": as_of,
        "source": "official game books, weeks 1 through the last book in the file",
        "interface": "recall(team, player, defense) and defensive_environment(snapshot, defense, window) read one shared defense. Receivers, tight ends, and backs do not keep separate copies. A recalled game uses only what was already known before that kickoff.",
        "missing_not_zero": list(MISSING),
        "charted_public": {
            "sources": ["nflverse pfr_advstats weekly (data/historical/postgame_lessons/2026_wk*_pfr.csv)",
                        "nflverse NGS receiving (data/historical/nflverse/charting/ngs_receiving_pulled_*.parquet)"],
            "fills": ["yards before contact", "yards after contact", "broken tackles", "drops",
                      "separation", "cushion", "intended air yards (aDOT)", "YAC over expected"],
            "still_missing": list(CHARTED_STILL_MISSING),
            "forecast_use": "recall_only",
            "players_with_charted": sum(1 for card in players.values() if card.get("charted")),
        },
        "what_is_remembered": "Each recalled game keeps the opponent, the roof, the printed weather of that game, and what that defense had already allowed over its previous five games. The repeated lane mix is the play mix already on file, not a coach's stated plan. Printed weather describes the game that already happened. It is not a forecast input. A back who is missing from the lineup is still remembered from the rushing table. A quarterback is not labeled a back.",
        "ablation_rule": "A window is chosen only if the earlier weeks already miss by at least half a yard less, on 40 or more player-games, and weeks 11 and later confirm that gain on 40 or more. The later weeks do not pick the window. Nearby windows that also pass are not stacked. A window that misses worse is recall only.",
        "charted_rush_share": _rate(rb_charted, rb_attempts),
        "ablation": ablation,
        "chosen_features": list(chosen.values()),
        "league": league,
        "forecast_use": forecast_use,
        "board_line": board_line,
        "appearances": len(appearances),
        "players_remembered": len(players),
        "defenses": defenses,
        "players": players,
    }


def engrain(doc, root="data/gamebooks/2026"):
    combined = Path(root) / "combined"
    if not (combined / "play_by_play.csv").exists():
        return None
    report = build(combined)
    doc["positional_memory"] = {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "as_of_week": report["as_of_week"],
        "forecast_use": report["forecast_use"],
        "chosen_features": report["chosen_features"],
        "league": report["league"],
        "ablation": report["ablation"],
        "missing_not_zero": report["missing_not_zero"],
        "charted_public": report.get("charted_public"),
        "what_is_remembered": report["what_is_remembered"],
        "interface": report["interface"],
        "players_remembered": report["players_remembered"],
        "defenses": report["defenses"],
    }
    doc["projection_ready"] = False
    return report
