"""Kickoff order for historical replay.

A week number or a calendar date cannot order two games on the same day.
A forecast may be called leakage-free only when every game it uses has a
kickoff time and that kickoff is strictly earlier. projection_ready stays false.
"""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
WEEK_DATE_IS_LEAKAGE_FREE = False


def kickoff_utc(gameday, gametime):
    day = "" if gameday is None else str(gameday).strip()
    clock = "" if gametime is None else str(gametime).strip()
    if not day or clock.lower() in {"", "nan", "none", "nat"}:
        return None
    if len(clock) == 5:
        clock += ":00"
    local = datetime.fromisoformat(f"{day}T{clock}")
    if local.tzinfo is None:
        local = local.replace(tzinfo=ET)
    return local.astimezone(timezone.utc)


def earlier_games(games, gameday, gametime):
    """Return (game_ids, leakage_free).

    games is an iterable of (game_id, gameday, gametime). The forecast game
    itself is not included. A missing forecast kickoff keeps only earlier
    dates and is not leakage-free. A known kickoff keeps only games whose
    own kickoff is earlier, and drops games that have no kickoff time.
    """
    forecast = kickoff_utc(gameday, gametime)
    if forecast is None:
        day = str(gameday)
        return [gid for gid, when, _clock in games if str(when) < day], False
    kept = []
    for gid, when, clock in games:
        kick = kickoff_utc(when, clock)
        if kick is not None and kick < forecast:
            kept.append(gid)
    return kept, True
