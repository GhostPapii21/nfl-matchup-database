"""Auditable SIM V7 weather input contract.

Weather enters run identity and explanation. Numeric weather adjustments remain disabled
until pregame-forecast coefficients pass the approved out-of-sample acceptance gate.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math

SCHEMA = "sim-v7-weather-context/1"
MAX_AGE_HOURS = 12.0
NUMERIC_ADJUSTMENT = "NOT_APPLIED_UNVALIDATED"


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _clean(value):
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            return None
        return stamp.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def build_weather_context(board: dict, *, now: datetime | None = None) -> dict:
    """Return source-preserving weather audit metadata; never changes simulation inputs."""
    weather = board.get("weather") or {}
    game = board.get("game") or {}
    kickoff = weather.get("at_kickoff") or {}
    during = weather.get("during_game") or {}
    roof = str(game.get("roof") or weather.get("roof") or "").strip().lower()
    indoor = roof in {"dome", "closed", "indoor", "retractable_closed"}

    retrieved = _timestamp(weather.get("retrieved_utc"))
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("weather audit clock must be timezone-aware")
    age = ((now.astimezone(timezone.utc) - retrieved).total_seconds() / 3600
           if retrieved else None)
    fresh = age is not None and -0.1 <= age <= MAX_AGE_HOURS

    temp = _number(kickoff.get("temp_f"))
    precip = _number(kickoff.get("precip_chance_pct"))
    wind = _number(kickoff.get("wind_mph"))
    gust = _number(during.get("wind_mph_max"))
    flags = []
    if not indoor:
        if precip is not None and precip >= 50:
            flags.append("PRECIP_50_PLUS")
        if max((v for v in (wind, gust) if v is not None), default=0) >= 15:
            flags.append("WIND_15_PLUS")
        if temp is not None and temp <= 32:
            flags.append("COLD_32_OR_BELOW")

    measured = weather.get("status") == "OK" and bool(kickoff)
    if indoor:
        status = "INDOOR_NOT_APPLICABLE"
    elif not measured:
        status = "MISSING"
    elif fresh:
        status = "AVAILABLE_FRESH"
    else:
        status = "AVAILABLE_STALE"

    source_snapshot = {
        "status": weather.get("status"),
        "source": weather.get("source"),
        "source_url": weather.get("url"),
        "retrieved_utc": weather.get("retrieved_utc"),
        "kickoff_utc": weather.get("kickoff_utc"),
        "roof": roof or None,
        "at_kickoff": _clean(kickoff),
        "during_game": _clean(during),
        "provider_flags": weather.get("flags") or [],
    }
    source_snapshot = _clean(source_snapshot)
    canonical = json.dumps(source_snapshot, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False)
    return {
        "schema": SCHEMA,
        "status": status,
        "source": source_snapshot["source"],
        "source_url": source_snapshot["source_url"],
        "retrieved_utc": source_snapshot["retrieved_utc"],
        "kickoff_utc": source_snapshot["kickoff_utc"],
        "age_hours_at_run": round(age, 3) if age is not None else None,
        "freshness_limit_hours": MAX_AGE_HOURS,
        "roof": roof or None,
        "indoor": indoor,
        "at_kickoff": _clean(kickoff),
        "during_game": _clean(during),
        "risk_flags": flags,
        "forecast_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "simulation_use": "INPUT_HASH_AND_CONTEXT",
        "numeric_adjustment": NUMERIC_ADJUSTMENT,
        "projection_ready": False,
    }
