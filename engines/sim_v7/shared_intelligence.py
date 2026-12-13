"""One bounded yard adjustment from shared positional memory.

The sim already tilts yards for opponent rate. A second tilt from the same
defense is double counting, so an accepted positional feature replaces that
tilt instead of stacking on it. The feature is off unless the plan enables it,
and a missing pregame lesson recall stops the run. The move is capped.
projection_ready is never set here.
"""
from __future__ import annotations

MAX_TILT = 0.08


def require_enabled_recall(shared):
    from engines.learning_memory import require_recall
    if not shared or not shared.get("enabled"):
        return None
    return require_recall({
        "lesson_recall": shared.get("lesson_recall"),
        "forecast_at": shared.get("forecast_at"),
        "kickoff": shared.get("kickoff"),
    })


def yard_multiplier(existing, shared, player_id, feature_key, applied):
    """Return the yard factor to use, and the set of (player, feature) pairs already used.

    Keyed per player so a second receiver on the same team still gets his own
    accepted feature; the same player and feature never apply twice.
    """
    if not shared or not shared.get("enabled"):
        return existing, applied
    player = (shared.get("players") or {}).get(player_id) or {}
    if player.get("forecast_use") != "research_adjustment":
        return existing, applied
    key = (player_id, feature_key)
    if key in applied:
        return existing, applied
    baseline = player.get("baseline")
    research = player.get("research_yards")
    if not baseline or research is None or baseline <= 0:
        return existing, applied
    tilt = max(-MAX_TILT, min(MAX_TILT, (research / baseline) - 1))
    applied.add(key)
    return 1.0 + tilt, applied


_PROFILE_KEY = {"WR": "rec_yards_per_game", "TE": "rec_yards_per_game", "RB": "rush_yards_per_game", "FB": "rush_yards_per_game"}


def _week_of(game_id):
    try:
        return int(str(game_id).split("_")[1])
    except (IndexError, ValueError):
        return None


def build_for_game(ctxs, game_id, *, lesson_recall, forecast_at, kickoff, snapshot=None):
    """Shared positional recall for every RB, WR and TE in a protected pregame run.

    Returns ({team: shared_dict}, summary). Every back, receiver and tight end is
    recalled with the opponent defense on file. A player's yard factor moves only
    when his position has a feature that passed the positional memory gate
    (``forecast_use == "research_adjustment"``); otherwise the recall is logged and
    the number is unchanged. The snapshot is refused when it was built with games
    from the week being simulated or later (no look-ahead).
    """
    from engines.gamebook_intelligence import canon
    from engines.positional_memory import _short, load_snapshot, recall_player

    snap = snapshot if snapshot is not None else load_snapshot()
    week = _week_of(game_id)
    summary = {"source": "research/positional_memory_2026.json", "as_of_week": (snap or {}).get("as_of_week"),
               "game_week": week, "enabled": False, "recalled": 0, "unmatched": [], "adjusted": [],
               "chosen_features": [row for row in (snap or {}).get("chosen_features") or [] if row.get("chosen")]}
    if not snap or week is None or not snap.get("as_of_week") or snap["as_of_week"] > week:
        summary["refused"] = "snapshot missing or built with games at/after this week"
        return {}, summary
    teams = list(ctxs)
    out = {}
    for team in teams:
        opp = [t for t in teams if t != team][0]
        players = {}
        pl = ctxs[team].players
        for gsis, name, pos in zip(pl.gsis, pl.name, pl.pos):
            if pos not in _PROFILE_KEY:
                continue
            card = recall_player(snap, canon(team), _short(name), canon(opp))
            if card is None:
                summary["unmatched"].append(f"{team}:{name}")
                continue
            summary["recalled"] += 1
            baseline = (card.get("profile") or {}).get(_PROFILE_KEY[card["position"]])
            players[gsis] = {"forecast_use": card["forecast_use"], "baseline": baseline,
                             "research_yards": card.get("research_yards"), "position": card["position"],
                             "charted": bool(card.get("charted"))}
            if card["forecast_use"] == "research_adjustment":
                summary["adjusted"].append(f"{team}:{name}")
        out[team] = {"enabled": True, "lesson_recall": lesson_recall, "forecast_at": forecast_at,
                     "kickoff": kickoff, "players": players}
    summary["enabled"] = True
    return out, summary
