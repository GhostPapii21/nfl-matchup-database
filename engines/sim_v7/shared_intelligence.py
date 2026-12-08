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
