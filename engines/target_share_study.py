"""Target share from the official books.

Same-game share describes the game. It is not a forecast. Prior share uses
only earlier games. Weeks 11-12 are the check. A different quarterback is the
passer with the most attempts that game when he is not the passer's season
leader. Nothing here is projection ready.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

from engines.big_game_study import canon, load_performances
from engines.player_tier_study import _percentile

OUT_PATH = Path("research/target_share_2026_w01_w12.json")


def _rate(hits, total):
    if total <= 0:
        return None
    return round(hits / total, 4)


def _mean(values):
    values = [value for value in values if value is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 4)


def _gap(high, low):
    if high[1] < 8 or low[1] < 8:
        return None
    return high[0] / high[1] - low[0] / low[1]


def _pattern(train_high, train_low, hold_high, hold_low):
    train = _gap(train_high, train_low)
    hold = _gap(hold_high, hold_low)
    holds = bool(train and hold and train > 0 and hold > 0)
    return {
        "train_high_hits": train_high[0],
        "train_high_n": train_high[1],
        "train_low_hits": train_low[0],
        "train_low_n": train_low[1],
        "holdout_high_hits": hold_high[0],
        "holdout_high_n": hold_high[1],
        "holdout_low_hits": hold_low[0],
        "holdout_low_n": hold_low[1],
        "train_gap": None if train is None else round(train, 4),
        "holdout_gap": None if hold is None else round(hold, 4),
        "status": "pattern_holds_on_holdout" if holds else "pattern_failed_or_too_small",
        "projection_ready": False,
    }


def load_attempts(root):
    attempts = {}
    leaders = {}
    for path in Path(root).glob("wk*/2026_*/parsed/passing.csv"):
        game_id = path.parents[1].name
        by_team = defaultdict(list)
        for row in csv.DictReader(path.open(newline="")):
            if row.get("scope") not in ("", "final") or row.get("is_total") == "true":
                continue
            by_team[canon(row["team_abbr"])].append((row["player"], float(row["att"] or 0)))
        for team, pairs in by_team.items():
            attempts[(game_id, team)] = sum(att for _name, att in pairs)
            if pairs:
                leaders[(game_id, team)] = max(pairs, key=lambda item: item[1])
    return attempts, leaders


def _with_share(performances, attempts, leaders):
    season = defaultdict(lambda: defaultdict(float))
    for (game_id, team), (name, att) in leaders.items():
        season[team][name] += att
    primary = {team: max(counts, key=counts.get) for team, counts in season.items() if counts}
    rows = []
    for row in performances:
        if row["position"] not in ("WR", "TE", "RB"):
            continue
        att = attempts.get((row["game_id"], row["team"]), 0)
        if att < 15:
            continue
        leader = leaders.get((row["game_id"], row["team"]))
        leader_name, leader_att = leader if leader else ("", 0)
        rows.append({
            "week": int(row["week"]),
            "game_id": row["game_id"],
            "team": row["team"],
            "opponent": row["opponent"],
            "player": row["player"],
            "position": row["position"],
            "targets": row["targets"],
            "receiving_yards": row["receiving_yards"],
            "big": bool(row["big"]),
            "opportunity": bool(row["opportunity"] or row["big"]),
            "team_attempts": att,
            "share": row["targets"] / att,
            "primary_qb": leader_name == primary.get(row["team"]) and leader_att >= 10,
            "quarterback": leader_name,
        })
    return rows


def _prior_bands(rows):
    history = defaultdict(list)
    labeled = []
    for week in range(1, 13):
        qualified = {}
        for key, past in history.items():
            targets = sum(item["targets"] for item in past)
            if len(past) < 2 or targets < 8:
                continue
            att = sum(item["team_attempts"] for item in past)
            qualified[key] = targets / att if att else 0.0
        cuts = {}
        for position in ("WR", "TE", "RB"):
            pool = [share for (pos, _player), share in qualified.items() if pos == position]
            if len(pool) < 6:
                continue
            cuts[position] = (_percentile(pool, 0.33), _percentile(pool, 0.67))
        for row in rows:
            if row["week"] != week:
                continue
            share = qualified.get((row["position"], row["player"]))
            item = dict(row)
            item["prior_share"] = None if share is None else round(share, 4)
            item["share_band"] = None
            if share is not None and row["position"] in cuts:
                low, high = cuts[row["position"]]
                item["share_band"] = "high" if share >= high else "low" if share < low else "mid"
            item["split"] = "holdout" if week >= 11 else "train"
            labeled.append(item)
        for row in rows:
            if row["week"] == week:
                history[(row["position"], row["player"])].append(row)
    return labeled


def _count(rows, position, split, band, outcome="big"):
    chosen = [
        row for row in rows
        if row["position"] == position and row["split"] == split and row["share_band"] == band and row["opportunity"]
    ]
    hits = sum(row[outcome] for row in chosen)
    return hits, len(chosen)


def _qb_changes(rows):
    grouped = defaultdict(lambda: {"primary": [], "other": []})
    for row in rows:
        if row["position"] not in ("WR", "TE"):
            continue
        grouped[(row["team"], row["position"], row["player"])]["primary" if row["primary_qb"] else "other"].append(row)
    players = []
    for (team, position, player), item in grouped.items():
        if len(item["primary"]) < 3 or len(item["other"]) < 2:
            continue
        primary_share = _mean(row["share"] for row in item["primary"])
        if primary_share is None or primary_share < 0.15:
            continue
        other_share = _mean(row["share"] for row in item["other"])
        primary_yards = _mean(row["receiving_yards"] for row in item["primary"])
        other_yards = _mean(row["receiving_yards"] for row in item["other"])
        players.append({
            "team": team,
            "position": position,
            "player": player,
            "primary_games": len(item["primary"]),
            "other_qb_games": len(item["other"]),
            "primary_share": primary_share,
            "other_qb_share": other_share,
            "share_delta": round(other_share - primary_share, 4),
            "primary_yards": primary_yards,
            "other_qb_yards": other_yards,
            "yards_delta": round(other_yards - primary_yards, 1),
            "pregame_feature": False,
            "projection_ready": False,
        })
    players.sort(key=lambda row: (row["team"], row["position"], row["player"]))
    return players


def _same_game(rows):
    described = {}
    for position in ("WR", "TE"):
        for flag, name in ((True, "big"), (False, "other")):
            chosen = [row for row in rows if row["position"] == position and bool(row["big"]) == flag and row["targets"] >= 1]
            described[f"{position}_{name}"] = {
                "games": len(chosen),
                "mean_share": _mean(row["share"] for row in chosen),
                "mean_targets": _mean(row["targets"] for row in chosen),
                "mean_yards": _mean(row["receiving_yards"] for row in chosen),
                "mean_yards_per_target": _mean(row["receiving_yards"] / row["targets"] for row in chosen if row["targets"]),
                "forecast": False,
            }
    backs = [row for row in rows if row["position"] == "RB" and row["targets"] >= 1]
    for name, chosen in (
        ("at_least_12_percent", [row for row in backs if row["share"] >= 0.12]),
        ("under_12_percent", [row for row in backs if row["share"] < 0.12]),
    ):
        described[f"RB_receiving_{name}"] = {
            "games": len(chosen),
            "mean_receiving_yards": _mean(row["receiving_yards"] for row in chosen),
            "games_with_30_plus": sum(row["receiving_yards"] >= 30 for row in chosen),
            "forecast": False,
        }
    return described


def study_rows(performances, attempts, leaders):
    current = _with_share(performances, attempts, leaders)
    labeled = _prior_bands(current)
    patterns = {}
    for position in ("WR", "TE", "RB"):
        patterns[f"{position}_prior_share_high_versus_low"] = _pattern(
            _count(labeled, position, "train", "high"),
            _count(labeled, position, "train", "low"),
            _count(labeled, position, "holdout", "high"),
            _count(labeled, position, "holdout", "low"),
        )
    changes = _qb_changes(current)
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "same_game_share_is_not_a_forecast": True,
        "definition": "share is player targets divided by team pass attempts on the final book line",
        "same_game": _same_game(current),
        "patterns": patterns,
        "quarterback_changes": changes,
        "labeled_games": len(labeled),
    }


def summary_for_ledger(study):
    deltas = [row["share_delta"] for row in study["quarterback_changes"]]
    yard_deltas = [row["yards_delta"] for row in study["quarterback_changes"]]
    return {
        "research_only": True,
        "projection_ready": False,
        "film_used_as_pregame_feature": False,
        "same_game_share_is_not_a_forecast": True,
        "patterns": study["patterns"],
        "players_with_a_different_quarterback": len(study["quarterback_changes"]),
        "mean_share_delta_with_other_qb": _mean(deltas),
        "mean_yards_delta_with_other_qb": _mean(yard_deltas),
    }


def write_study(root="data/gamebooks/2026", dest=OUT_PATH):
    _games, performances = load_performances(root)
    attempts, leaders = load_attempts(root)
    study = study_rows(performances, attempts, leaders)
    Path(dest).write_text(json.dumps(study, indent=2, sort_keys=True))
    return study
