"""Group receivers, tight ends, and backs by what they had already done.

Tiers and usage types use only games before the current week. A player is not
labeled from the game being judged. Weeks 11-12 are the check. Nothing here
is projection ready.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from engines.big_game_study import load_performances

OUT_PATH = Path("research/player_tiers_2026_w01_w12.json")
POSITIONS = ("WR", "TE", "RB")


def _percentile(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    index = (len(ordered) - 1) * q
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    frac = index - low
    return ordered[low] * (1 - frac) + ordered[high] * frac


def _rate(hits, total):
    if total <= 0:
        return None
    return round(hits / total, 4)


def _prior_line(history, position):
    games = len(history)
    targets = sum(row["targets"] for row in history)
    rush_attempts = sum(row.get("rush_attempts") or 0 for row in history)
    rec_yards = sum(row["receiving_yards"] for row in history)
    rush_yards = sum(row["rush_yards"] for row in history)
    yards = rec_yards if position in ("WR", "TE") else rec_yards + rush_yards
    return {
        "games": games,
        "yards_per_game": yards / games,
        "targets_per_game": targets / games,
        "yards_per_target": rec_yards / targets if targets else 0.0,
        "rush_yards_per_game": rush_yards / games,
        "rush_attempts": rush_attempts,
        "targets": targets,
    }


def _qualified(line, position):
    if line["games"] < 2:
        return False
    if position in ("WR", "TE"):
        return line["targets"] >= 8
    return line["rush_attempts"] >= 12 or line["targets"] >= 6


def _usage(line, position, medians):
    if position in ("WR", "TE"):
        volume = line["targets_per_game"] >= medians["targets"]
        explosive = line["yards_per_target"] >= medians["ypt"]
        if volume and explosive:
            return "volume_and_explosive"
        if volume:
            return "volume"
        if explosive:
            return "explosive"
        return "low_usage"
    ground = line["rush_yards_per_game"] >= medians["rush"]
    receiving = line["targets_per_game"] >= medians["targets"]
    if ground and receiving:
        return "rush_and_receiving"
    if receiving:
        return "receiving"
    if ground:
        return "ground"
    return "low_usage"


def _tier(ypg, cuts):
    if ypg >= cuts["high"]:
        return "A"
    if ypg >= cuts["mid"]:
        return "B"
    return "C"


def classify(performances, holdout_weeks=(11, 12)):
    by_week = defaultdict(list)
    for row in performances:
        if row["position"] in POSITIONS:
            by_week[int(row["week"])].append(row)
    history = defaultdict(list)
    labeled = []
    cuts_seen = defaultdict(list)
    for week in sorted(by_week):
        qualified = {}
        for key, games in history.items():
            position, _player = key
            line = _prior_line(games, position)
            if _qualified(line, position):
                qualified[key] = line
        cuts = {}
        medians = {}
        for position in POSITIONS:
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
            cuts_seen[position].append({"week": week, **cuts[position], "players": len(pool)})
        for row in by_week[week]:
            key = (row["position"], row["player"])
            line = qualified.get(key)
            item = {
                "week": week,
                "split": "holdout" if week in holdout_weeks else "train",
                "game_id": row["game_id"],
                "team": row["team"],
                "opponent": row["opponent"],
                "player": row["player"],
                "position": row["position"],
                "big": bool(row["big"]),
                "opportunity": bool(row["opportunity"] or row["big"]),
                "receiving_yards": row["receiving_yards"],
                "rush_yards": row["rush_yards"],
                "targets": row["targets"],
                "receptions": row["receptions"],
                "tier": None,
                "usage": None,
                "prior_yards_per_game": None if line is None else round(line["yards_per_game"], 1),
                "prior_games": 0 if line is None else line["games"],
            }
            if line is not None and row["position"] in cuts:
                item["tier"] = _tier(line["yards_per_game"], cuts[row["position"]])
                item["usage"] = _usage(line, row["position"], medians[row["position"]])
            if item["opportunity"]:
                labeled.append(item)
        for row in by_week[week]:
            history[(row["position"], row["player"])].append(row)
    return labeled, cuts_seen


def _bump(bucket, hit):
    hits, n = bucket
    return hits + int(hit), n + 1


def _gap(left, right):
    if left[1] < 8 or right[1] < 8:
        return None
    return left[0] / left[1] - right[0] / right[1]


def _pattern(train_a, train_c, hold_a, hold_c):
    train = _gap(train_a, train_c)
    hold = _gap(hold_a, hold_c)
    holds = bool(train and hold and train > 0 and hold > 0)
    return {
        "train_high_hits": train_a[0],
        "train_high_n": train_a[1],
        "train_low_hits": train_c[0],
        "train_low_n": train_c[1],
        "holdout_high_hits": hold_a[0],
        "holdout_high_n": hold_a[1],
        "holdout_low_hits": hold_c[0],
        "holdout_low_n": hold_c[1],
        "train_gap": None if train is None else round(train, 4),
        "holdout_gap": None if hold is None else round(hold, 4),
        "status": "pattern_holds_on_holdout" if holds else "pattern_failed_or_too_small",
        "projection_ready": False,
    }


def _patterns(labeled):
    groups = defaultdict(lambda: {"train": {"A": (0, 0), "C": (0, 0)}, "holdout": {"A": (0, 0), "C": (0, 0)}})
    usage = defaultdict(lambda: defaultdict(lambda: {"train": (0, 0), "holdout": (0, 0)}))
    for row in labeled:
        if row["tier"] in ("A", "C"):
            bucket = groups[row["position"]][row["split"]]
            bucket[row["tier"]] = _bump(bucket[row["tier"]], row["big"])
        if row["usage"]:
            use = usage[row["position"]][row["usage"]]
            use[row["split"]] = _bump(use[row["split"]], row["big"])
    out = {}
    for position, bucket in groups.items():
        out[f"{position}_tier_A_versus_C"] = _pattern(
            bucket["train"]["A"], bucket["train"]["C"], bucket["holdout"]["A"], bucket["holdout"]["C"]
        )
    for position, kinds in usage.items():
        low = kinds.get("low_usage")
        if not low:
            continue
        for kind, bucket in kinds.items():
            if kind == "low_usage":
                continue
            out[f"{position}_{kind}_versus_low_usage"] = _pattern(
                bucket["train"], low["train"], bucket["holdout"], low["holdout"]
            )
    out["same_defense_tier_A_versus_C"] = _same_defense(labeled)
    return out


def _same_defense(labeled):
    cells = defaultdict(lambda: {"A": (0, 0), "C": (0, 0)})
    for row in labeled:
        if row["tier"] not in ("A", "C") or not row["opponent"]:
            continue
        cell = cells[(row["opponent"], row["position"], row["split"])]
        cell[row["tier"]] = _bump(cell[row["tier"]], row["big"])
    total = {"train": {"A": (0, 0), "C": (0, 0)}, "holdout": {"A": (0, 0), "C": (0, 0)}}
    for (_opponent, _position, split), cell in cells.items():
        if cell["A"][1] < 2 or cell["C"][1] < 2:
            continue
        for tier in ("A", "C"):
            total[split][tier] = (total[split][tier][0] + cell[tier][0], total[split][tier][1] + cell[tier][1])
    return _pattern(total["train"]["A"], total["train"]["C"], total["holdout"]["A"], total["holdout"]["C"])


def _defenses(labeled):
    cells = defaultdict(lambda: {"big": 0, "n": 0, "players": set()})
    for row in labeled:
        if not row["tier"]:
            continue
        key = (row["opponent"], row["position"], row["tier"], row["usage"])
        cell = cells[key]
        cell["n"] += 1
        cell["big"] += int(row["big"])
        if row["big"]:
            cell["players"].add(row["player"])
    rows = []
    for (opponent, position, tier, usage), cell in cells.items():
        if cell["big"] < 2 and cell["n"] < 4:
            continue
        rows.append({
            "opponent": opponent,
            "position": position,
            "tier": tier,
            "usage": usage,
            "big_games": cell["big"],
            "opportunities": cell["n"],
            "rate": _rate(cell["big"], cell["n"]),
            "players": sorted(cell["players"]),
            "repeats": cell["big"] >= 3,
            "projection_ready": False,
        })
    rows.sort(key=lambda row: (-row["big_games"], row["opponent"], row["position"], row["tier"]))
    return rows


def _players(labeled):
    players = defaultdict(lambda: {"position": "", "teams": set(), "big": 0, "tier_A_entries": 0, "opponents": []})
    for row in labeled:
        if not row["big"]:
            continue
        item = players[(row["position"], row["player"])]
        item["position"] = row["position"]
        item["teams"].add(row["team"])
        item["big"] += 1
        item["tier_A_entries"] += int(row["tier"] == "A")
        item["opponents"].append({"week": row["week"], "opponent": row["opponent"], "tier_before_game": row["tier"], "usage_before_game": row["usage"]})
    rows = []
    for (position, player), item in players.items():
        if item["big"] < 3:
            continue
        rows.append({
            "player": player,
            "position": position,
            "teams": sorted(item["teams"]),
            "big_games": item["big"],
            "big_games_entered_as_tier_A": item["tier_A_entries"],
            "opponents": item["opponents"],
            "projection_ready": False,
        })
    rows.sort(key=lambda row: (-row["big_games"], row["position"], row["player"]))
    return rows


def study_rows(performances):
    labeled, cuts = classify(performances)
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "method": "tier and usage come from prior games only; A is the top third of prior yards per game at that position that week, C is the bottom third",
        "cuts_by_week": cuts,
        "patterns": _patterns(labeled),
        "defenses": _defenses(labeled),
        "repeat_players": _players(labeled),
        "labeled_games": len(labeled),
        "classified_games": sum(1 for row in labeled if row["tier"]),
        "games": labeled,
    }


def summary_for_ledger(study):
    repeats = [row for row in study["defenses"] if row["repeats"]]
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "method": study["method"],
        "patterns": study["patterns"],
        "repeat_players": [
            {key: row[key] for key in ("player", "position", "teams", "big_games", "big_games_entered_as_tier_A")}
            for row in study["repeat_players"]
        ],
        "defenses_with_3_or_more": repeats,
        "classified_games": study["classified_games"],
    }


def write_study(root="data/gamebooks/2026", dest=OUT_PATH):
    _games, performances = load_performances(root)
    study = study_rows(performances)
    dest = Path(dest)
    dest.write_text(json.dumps(study, indent=2, sort_keys=True))
    return study
