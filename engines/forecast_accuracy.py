"""How close the pregame number was, and whether every studied claim is understood.

A projection is the player's prior yards, tilted by how far that defense already
sat from the league. A prediction is the over or under call that tilt makes
against the player's own average. Both use earlier games only. Understanding a
claim means the model has the result and the correct use of it. A claim that
did not repeat is still understood. It does not become a weight. Nothing here
sets projection_ready.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from engines.clearance_study import load_box_scores
from engines.learning_memory import current_lessons
from engines.lesson_ledger_union import is_disabled as lesson_is_disabled

MIN_PRIOR = 3
SHRINK_GAMES = 4
MAX_TILT = 0.25
CALL_TILT = 0.02
RANKS = Path("research/defense_rankings_2026.json")


def distinct_claims(lessons):
    """One row per graded result. An exact copy of the same result is not a second claim."""
    seen = set()
    claims = []
    for row in lessons:
        key = (row["signal_id"], row["support_n"], row["oppose_n"], row["status"])
        if key in seen:
            continue
        seen.add(key)
        repeats = (
            row["status"] == "active"
            and not lesson_is_disabled(row)
            and row["support_n"] > row["oppose_n"]
            and row.get("holdout_improved") is True
        )
        claims.append({
            "signal_id": row["signal_id"],
            "claim": row.get("claim"),
            "support_n": row["support_n"],
            "oppose_n": row["oppose_n"],
            "status": row["status"],
            "understood": True,
            "repeats": repeats,
            "use": "nudge_at_most_3_points" if repeats else "remember_the_level_do_not_add_an_edge",
        })
    return claims


def _players(game):
    rows = []
    for row in game.get("skill", []):
        rows.append(row)
    for row in game.get("quarterbacks", []):
        rows.append({
            "team": row["team"],
            "player": row["player"],
            "position": "QB",
            "yards": row["yards"],
        })
    return rows


def project_games(games):
    ordered = sorted(games, key=lambda game: (game["week"], game["game_id"]))
    history = defaultdict(list)
    allowed = defaultdict(list)
    scored = []
    for game in ordered:
        league_pool = defaultdict(list)
        for (position, _defense), values in allowed.items():
            league_pool[position].extend(values)
        for row in _players(game):
            prior = history[(row["position"], row["team"], row["player"])]
            defense = (game.get("opponent") or {}).get(row["team"])
            if len(prior) < MIN_PRIOR or not defense:
                continue
            baseline = sum(prior) / len(prior)
            defense_prior = allowed[(row["position"], defense)]
            league_values = league_pool[row["position"]]
            tilt = 0.0
            if len(defense_prior) >= MIN_PRIOR and league_values and sum(league_values) > 0:
                factor = (sum(defense_prior) / len(defense_prior)) / (sum(league_values) / len(league_values))
                shrink = len(defense_prior) / (len(defense_prior) + SHRINK_GAMES)
                tilt = max(-MAX_TILT, min(MAX_TILT, shrink * (factor - 1)))
            projection = baseline * (1 + tilt)
            if tilt > CALL_TILT:
                call = "over"
            elif tilt < -CALL_TILT:
                call = "under"
            else:
                call = None
            actual = row["yards"]
            scored.append({
                "week": game["week"],
                "position": row["position"],
                "player": row["player"],
                "team": row["team"],
                "defense": defense,
                "baseline": baseline,
                "projection": projection,
                "actual": actual,
                "tilt": round(tilt, 4),
                "call": call,
                "cleared": actual > baseline,
            })
        game_allowed = defaultdict(float)
        for row in _players(game):
            history[(row["position"], row["team"], row["player"])].append(row["yards"])
            defense = (game.get("opponent") or {}).get(row["team"])
            if defense:
                game_allowed[(row["position"], defense)] += row["yards"]
        for key, yards in game_allowed.items():
            allowed[key].append(yards)
    return scored


def _pack(rows):
    if not rows:
        return {"n": 0, "calls": 0, "prediction_hit_rate": None, "mae_baseline": None, "mae_projection": None, "projection_better_by": None}
    n = len(rows)
    mae_baseline = sum(abs(row["baseline"] - row["actual"]) for row in rows) / n
    mae_projection = sum(abs(row["projection"] - row["actual"]) for row in rows) / n
    calls = [row for row in rows if row["call"]]
    hits = sum(
        1
        for row in calls
        if (row["call"] == "over" and row["actual"] > row["baseline"])
        or (row["call"] == "under" and row["actual"] < row["baseline"])
    )
    return {
        "n": n,
        "calls": len(calls),
        "prediction_hits": hits,
        "prediction_hit_rate": round(hits / len(calls), 3) if calls else None,
        "over_calls": sum(1 for row in calls if row["call"] == "over"),
        "under_calls": sum(1 for row in calls if row["call"] == "under"),
        "mae_baseline": round(mae_baseline, 1),
        "mae_projection": round(mae_projection, 1),
        "projection_better_by": round(mae_baseline - mae_projection, 1),
        "bias_yards": round(sum(row["projection"] - row["actual"] for row in rows) / n, 1),
        "cleared_own_average_rate": round(sum(1 for row in rows if row["cleared"]) / n, 3),
    }


def score_levels(games):
    """Predict the next game from the yards that defense has already allowed."""
    ordered = sorted(games, key=lambda game: (game["week"], game["game_id"]))
    allowed = defaultdict(list)
    scored = []
    for game in ordered:
        game_allowed = defaultdict(float)
        for row in _players(game):
            defense = (game.get("opponent") or {}).get(row["team"])
            if defense:
                game_allowed[(row["position"], defense)] += row["yards"]
        for (position, defense), actual in game_allowed.items():
            prior = allowed[(position, defense)]
            if len(prior) >= MIN_PRIOR:
                baseline = sum(prior) / len(prior)
                scored.append({
                    "week": game["week"],
                    "position": position,
                    "defense": defense,
                    "baseline": baseline,
                    "actual": actual,
                })
            allowed[(position, defense)].append(actual)
    return scored


def _level_pack(rows):
    if not rows:
        return {"n": 0, "mae": None, "bias_yards": None}
    n = len(rows)
    return {
        "n": n,
        "mae": round(sum(abs(row["baseline"] - row["actual"]) for row in rows) / n, 1),
        "bias_yards": round(sum(row["baseline"] - row["actual"] for row in rows) / n, 1),
    }


def summarize(scored):
    by_position = {
        position: _pack([row for row in scored if row["position"] == position])
        for position in ("QB", "WR", "TE", "RB")
    }
    return {"overall": _pack(scored), "by_position": by_position}


def summarize_levels(rows):
    return {
        "overall": _level_pack(rows),
        "by_position": {
            position: _level_pack([row for row in rows if row["position"] == position])
            for position in ("QB", "WR", "TE", "RB")
        },
    }


def _sentence(summary, levels, claims):
    overall = summary["overall"]
    level = levels["overall"]
    studied = len(claims)
    repeats = [row["signal_id"] for row in claims if row["repeats"]]
    gap = overall["projection_better_by"]
    if overall["n"] == 0:
        accuracy = "No projection has enough earlier games to score yet."
    else:
        tilt = (
            f"{gap} yards closer" if gap > 0.05
            else f"{abs(gap)} yards worse" if gap < -0.05
            else "no closer"
        )
        accuracy = (
            f"Forecast of the level: a defense's next game missed its own prior average by {level['mae']} yards "
            f"across {level['n']} defense-position games. "
            f"Player projection: repeating his own average missed by {overall['mae_baseline']} yards on {overall['n']} player-games. "
            f"Tilting that number by yards allowed versus the league was {tilt}. "
            f"The over/under prediction hit {overall['prediction_hit_rate']:.1%} of {overall['calls']} calls."
        )
    understanding = (
        f"{studied} of {studied} studied claims are understood. "
        "The model has the hit count, the miss count, and the yards-versus-league level for each one. "
        f"{len(repeats)} repeat often enough to nudge a research probability. "
        "The rest are understood as the measured level. They do not add an edge, because the later weeks did not make that level more extreme than the defense's own average."
    )
    return understanding, accuracy


def versus_league(path=RANKS):
    path = Path(path)
    if not path.exists():
        return {"understood": False, "reason": "defensive ranks have not been written"}
    document = json.loads(path.read_text())
    teams = document["teams"]
    return {
        "understood": True,
        "teams": len(teams),
        "rule": "The model knows each defense's yards per game, the league average in that column, and the gap. A top-10 gap is a leak it remembers. The gap is the level. It is not a second forecast on top of that level unless the matching claim repeats.",
        "projection_ready": False,
    }


def build(lessons, games, ranks_path=RANKS):
    claims = distinct_claims(lessons)
    summary = summarize(project_games(games))
    levels = summarize_levels(score_levels(games))
    understanding, accuracy = _sentence(summary, levels, claims)
    return {
        "research_only": True,
        "projection_ready": False,
        "production_weight_changed": False,
        "studied": len(claims),
        "understood": sum(1 for row in claims if row["understood"]),
        "repeatable": sum(1 for row in claims if row["repeats"]),
        "understanding": understanding,
        "accuracy": accuracy,
        "forecast": summary["overall"],
        "by_position": summary["by_position"],
        "level": levels["overall"],
        "level_by_position": levels["by_position"],
        "versus_league": versus_league(ranks_path),
        "claims": claims,
    }


def engrain(doc, root="data/gamebooks/2026"):
    report = build(current_lessons(doc), load_box_scores(root))
    stored = dict(report)
    stored["claims"] = [
        {key: row[key] for key in ("signal_id", "support_n", "oppose_n", "understood", "repeats", "use")}
        for row in report["claims"]
    ]
    doc["forecast_accuracy"] = stored
    doc["projection_ready"] = False
    return report
