"""How often a player beat the average he had already built, and what else was true when he did not.

The average uses only earlier games. Weather, sacks, and who played quarterback
describe the game just played. They are not a pregame forecast. A soft defense
is the opponent's earlier games, so that claim can be graded.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from engines.gamebook_intelligence import _stamp, adverse_weather, canon, gate_signal
from engines.learning_memory import HOLDOUT_FRACTION, MAX_SHIFT, SHRINK_K, append_lesson

MIN_PRIOR = 3
SOFT = {
    "WR": "soft_defense_receiver_clears_average",
    "TE": "soft_defense_tight_end_clears_average",
    "RB": "soft_defense_back_clears_average",
}


def _f(value):
    try:
        return float(value or 0)
    except ValueError:
        return 0.0


def _sack(value):
    text = str(value or "0/0")
    if "/" in text:
        count, yards = text.split("/", 1)
        return _f(count), _f(yards)
    return 0.0, _f(text)


def _final(rows):
    return [row for row in rows if row.get("scope", "final") in ("", "final") and row.get("is_total") != "true"]


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def load_box_scores(root="data/gamebooks/2026"):
    games = []
    for path in sorted(Path(root).glob("wk*/2026_*/parsed/game_meta.csv")):
        parsed = path.parent
        meta = next(csv.DictReader(path.open(newline="")))
        week = int(meta["week_supplied"] or parsed.parent.name.split("_")[1])
        listed_teams = set()
        positions = {}
        lineup = parsed / "lineups.csv"
        if lineup.exists():
            for row in csv.DictReader(lineup.open(newline="")):
                positions[(row["team_abbr"], row["player"])] = row["position"]
        skill = []
        quarterbacks = []
        passing = parsed / "passing.csv"
        if passing.exists():
            for row in _final(list(csv.DictReader(passing.open(newline="")))):
                listed_teams.add(row["team_abbr"])
                sacks, sack_yards = _sack(row.get("sk_yd"))
                if _f(row.get("att")) < 8:
                    continue
                quarterbacks.append({
                    "team": canon(row["team_abbr"]),
                    "player": row["player"],
                    "yards": _f(row.get("yds")),
                    "attempts": _f(row.get("att")),
                    "sacks": sacks,
                    "sack_yards": sack_yards,
                    "interceptions": _f(row.get("int")),
                })
        rushing = parsed / "rushing.csv"
        if rushing.exists():
            for row in _final(list(csv.DictReader(rushing.open(newline="")))):
                listed_teams.add(row["team_abbr"])
                position = positions.get((row["team_abbr"], row["player"]), "")
                if position in ("RB", "HB", "FB") and _f(row.get("att")) >= 5:
                    skill.append({
                        "team": canon(row["team_abbr"]), "player": row["player"], "position": "RB",
                        "yards": _f(row.get("yds")), "volume": _f(row.get("att")),
                    })
        receiving = parsed / "receiving.csv"
        if receiving.exists():
            for row in _final(list(csv.DictReader(receiving.open(newline="")))):
                listed_teams.add(row["team_abbr"])
                position = positions.get((row["team_abbr"], row["player"]), "")
                if position not in ("WR", "TE") or _f(row.get("tar")) < 2:
                    continue
                skill.append({
                    "team": canon(row["team_abbr"]), "player": row["player"], "position": position,
                    "yards": _f(row.get("yds")), "volume": _f(row.get("tar")),
                })
        listed = sorted(canon(team) for team in listed_teams)
        opponent = {listed[0]: listed[1], listed[1]: listed[0]} if len(listed) == 2 else {}
        games.append({
            "week": week,
            "game_id": parsed.parent.name,
            "kickoff": _stamp(week, meta.get("date_iso")),
            "adverse": adverse_weather(meta),
            "skill": skill,
            "quarterbacks": quarterbacks,
            "opponent": opponent,
        })
    return games


def _grade_soft(examples, signal_id):
    ordered = sorted(examples, key=lambda row: (row["week"], row["game_id"]))
    weeks = sorted({row["week"] for row in ordered})
    if len(weeks) < 3:
        return None
    hold_weeks = set(weeks[-max(1, int(round(len(weeks) * HOLDOUT_FRACTION))):])
    by_week = defaultdict(list)
    for row in ordered:
        by_week[row["week"]].append(row)
    seen = []
    scored = []
    for week in weeks:
        if len(seen) >= 8:
            for game in by_week[week]:
                gap = game["opponent_prior"] - game["league_prior"]
                shrink = game["prior_n"] / (game["prior_n"] + SHRINK_K)
                shift = max(-MAX_SHIFT, min(MAX_SHIFT, shrink * gap / 100.0))
                y = 1 if game["cleared"] else 0
                probability = min(0.98, max(0.02, 0.5 + shift))
                scored.append({
                    "split": "holdout" if week in hold_weeks else "train",
                    "applicable": gap > 0,
                    "y": y,
                    "brier_baseline": (0.5 - y) ** 2,
                    "brier_candidate": (probability - y) ** 2,
                    "shift": shift,
                    "week": week,
                    "game_id": game["game_id"],
                    "kickoff": game["kickoff"],
                    "features": {"prior_rate": game["opponent_prior"], "league_rate": game["league_prior"]},
                })
        seen.extend(by_week[week])
    return gate_signal(scored, signal_id, "clearance")


def study(root="data/gamebooks/2026"):
    games = load_box_scores(root)
    history = defaultdict(list)
    attempts = defaultdict(float)
    qb_attempts = defaultdict(lambda: defaultdict(float))
    qb_yards = defaultdict(list)
    qb_sacks = defaultdict(list)
    allowed = defaultdict(lambda: defaultdict(list))
    previous_rb1 = {}
    checked = []
    quarterback_rows = []
    depth_changes = []
    for game in sorted(games, key=lambda item: (item["week"], item["game_id"])):
        for team in {row["team"] for row in game["skill"]}:
            candidates = [(player, attempts[(team, player)]) for (owner, player) in list(attempts) if owner == team and attempts[(owner, player)] > 0]
            if not candidates:
                continue
            leader = max(candidates, key=lambda item: item[1])[0]
            old = previous_rb1.get(team)
            if old and old != leader:
                played = next((row for row in game["skill"] if row["team"] == team and row["player"] == leader and row["position"] == "RB"), None)
                depth_changes.append({
                    "week": game["week"],
                    "team": team,
                    "old": old,
                    "new": leader,
                    "new_yards": None if played is None else played["yards"],
                    "new_prior_avg": round(_mean(history[(team, leader)]), 1) if history[(team, leader)] else None,
                })
            previous_rb1[team] = leader
        for row in game["skill"]:
            key = (row["team"], row["player"])
            prior = history[key]
            opponent = game["opponent"].get(row["team"])
            kind = {"WR": "wr", "TE": "te"}.get(row["position"], "rb")
            if len(prior) >= MIN_PRIOR and opponent:
                defense_prior = allowed[opponent][kind]
                league_pool = [value for team_rows in allowed.values() for value in team_rows[kind]]
                if defense_prior and league_pool:
                    rank = None
                    if row["position"] == "RB":
                        mates = [attempts[(row["team"], name)] for (team, name) in attempts if team == row["team"] and attempts[(team, name)] > 0]
                        rank = 1 + sum(1 for value in mates if value > attempts[key])
                    primary = max(qb_attempts[row["team"]].items(), key=lambda item: item[1])[0] if qb_attempts[row["team"]] else None
                    played_qb = [item for item in game["quarterbacks"] if item["team"] == row["team"]]
                    starter = max(played_qb, key=lambda item: item["attempts"]) if played_qb else None
                    checked.append({
                        "position": row["position"],
                        "week": game["week"],
                        "game_id": game["game_id"],
                        "kickoff": game["kickoff"],
                        "player": row["player"],
                        "team": row["team"],
                        "yards": row["yards"],
                        "prior_avg": round(_mean(prior), 1),
                        "cleared": row["yards"] > _mean(prior),
                        "prior_n": len(prior),
                        "opponent_prior": _mean(defense_prior),
                        "league_prior": _mean(league_pool),
                        "adverse": game["adverse"],
                        "replacement_qb": bool(primary and starter and starter["player"] != primary),
                        "rb_rank": rank,
                    })
            history[key].append(row["yards"])
            if row["position"] == "RB":
                attempts[key] += row["volume"]
            if opponent:
                allowed[opponent][kind].append(row["yards"])
        for row in game["quarterbacks"]:
            key = (row["team"], row["player"])
            prior = qb_yards[key]
            if len(prior) >= MIN_PRIOR:
                quarterback_rows.append({
                    "player": row["player"],
                    "team": row["team"],
                    "week": game["week"],
                    "yards": row["yards"],
                    "prior_avg": round(_mean(prior), 1),
                    "cleared": row["yards"] > _mean(prior),
                    "sack_above_own_average": row["sacks"] > _mean(qb_sacks[key]) if qb_sacks[key] else False,
                    "threw_interception": row["interceptions"] > 0,
                    "adverse": game["adverse"],
                })
            qb_yards[key].append(row["yards"])
            qb_sacks[key].append(row["sacks"])
            qb_attempts[row["team"]][row["player"]] += row["attempts"]
    return _summarize(checked, quarterback_rows, depth_changes)


def _share(rows, key):
    if not rows:
        return None
    return round(sum(1 for row in rows if row[key]) / len(rows), 3)


def _gap(misses, clears, test):
    return {
        "share_of_misses": round(sum(1 for row in misses if test(row)) / len(misses), 3) if misses else None,
        "share_of_clears": round(sum(1 for row in clears if test(row)) / len(clears), 3) if clears else None,
    }


def _position_block(rows):
    clears = [row for row in rows if row["cleared"]]
    misses = [row for row in rows if not row["cleared"]]
    block = {
        "games": len(rows),
        "cleared": len(clears),
        "cleared_rate": _share(rows, "cleared"),
        "holdout_rate": _share([row for row in rows if row["week"] >= 11], "cleared"),
        "on_a_miss_more_often_than_a_clear": {
            "hard_defense": _gap(misses, clears, lambda row: row["opponent_prior"] < row["league_prior"]),
            "soft_defense": _gap(misses, clears, lambda row: row["opponent_prior"] > row["league_prior"]),
            "printed_rain_snow_or_15_mph": _gap(misses, clears, lambda row: row["adverse"]),
            "quarterback_was_not_the_prior_leader": _gap(misses, clears, lambda row: row["replacement_qb"]),
        },
    }
    if rows and rows[0]["position"] == "RB":
        rb1 = [row for row in rows if row["rb_rank"] == 1]
        rb2 = [row for row in rows if row["rb_rank"] == 2]
        block["rb1_games"] = len(rb1)
        block["rb2_games"] = len(rb2)
        block["rb1_cleared_rate"] = _share(rb1, "cleared")
        block["rb2_cleared_rate"] = _share(rb2, "cleared")
    return block


def _summarize(checked, quarterbacks, depth_changes):
    lessons = []
    positions = {}
    for position, signal_id in SOFT.items():
        rows = [row for row in checked if row["position"] == position]
        positions[position] = _position_block(rows)
        lesson = _grade_soft(rows, signal_id)
        if lesson is not None:
            lessons.append(lesson)
    qb_clears = [row for row in quarterbacks if row["cleared"]]
    qb_misses = [row for row in quarterbacks if not row["cleared"]]
    comparable = [row for row in depth_changes if row["new_yards"] is not None and row["new_prior_avg"] is not None]
    return {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "rule": "Cleared means this game's yards beat the average of that player's earlier games. At least three earlier games are required. Weather, sacks, interceptions, and the quarterback who played describe that game. Only the opponent's earlier yards allowed is graded as a pregame claim.",
        "positions": positions,
        "quarterback": {
            "games": len(quarterbacks),
            "cleared_rate": _share(quarterbacks, "cleared"),
            "holdout_rate": _share([row for row in quarterbacks if row["week"] >= 11], "cleared"),
            "on_a_miss_more_often_than_a_clear": {
                "sacks_above_his_own_average": _gap(qb_misses, qb_clears, lambda row: row["sack_above_own_average"]),
                "threw_an_interception": _gap(qb_misses, qb_clears, lambda row: row["threw_interception"]),
                "printed_rain_snow_or_15_mph": _gap(qb_misses, qb_clears, lambda row: row["adverse"]),
            },
            "already_graded": "A quarterback with an above-league prior sack rate did not finish under his own passing average often enough. That lesson stays quarantined.",
        },
        "depth_chart": {
            "weeks_the_prior_lead_back_changed": len(depth_changes),
            "changes_with_an_average_to_beat": len(comparable),
            "new_lead_back_cleared_his_own_average": _share([
                {"cleared": row["new_yards"] > row["new_prior_avg"]} for row in comparable
            ], "cleared"),
            "note": "RB1 is whoever had the most rush attempts before that week. A change means a different back held the lead than the week before. This is not an official depth chart.",
        },
        "lessons": lessons,
    }


def engrain_clearance(doc, root="data/gamebooks/2026"):
    result = study(root)
    stored = []
    for lesson in result["lessons"]:
        if lesson["status"] == "active" and lesson["support_n"] <= lesson["oppose_n"]:
            from engines.autonomous_learning import digest
            lesson["status"] = "quarantined"
            lesson["holdout_improved"] = False
            lesson["gradient_reason"] = "more_misses_than_hits"
            lesson["lesson_id"] = digest({"evidence_hash": lesson["evidence_hash"], "status": "quarantined", "reason": "more_misses_than_hits"})
            lesson["evidence_hash"] = digest({"prior": lesson["evidence_hash"], "reason": "more_misses_than_hits"})
        stored.append(append_lesson(doc, lesson))
    result["lessons"] = [
        {
            "signal_id": lesson["signal_id"],
            "status": lesson["status"],
            "support_n": lesson["support_n"],
            "oppose_n": lesson["oppose_n"],
            "holdout_brier_candidate": lesson["holdout_brier_candidate"],
            "holdout_brier_baseline": lesson["holdout_brier_baseline"],
            "projection_ready": False,
        }
        for lesson in stored
    ]
    doc["clearance_study"] = {key: value for key, value in result.items() if key != "lessons"}
    doc["clearance_study"]["lessons"] = result["lessons"]
    doc["projection_ready"] = False
    return result
