from datetime import datetime, timezone

from engines.sim_v7.weather_context import build_weather_context


def board(**weather):
    return {"game": {"roof": "outdoors"}, "weather": {
        "status": "OK", "source": "NWS", "url": "https://api.weather.gov/example",
        "retrieved_utc": "2026-12-11T11:00:00Z", "kickoff_utc": "2026-12-11T20:00:00Z",
        "at_kickoff": {"temp_f": 30, "wind_mph": 16, "precip_chance_pct": 65},
        "during_game": {"wind_mph_max": 18}, **weather,
    }}


def test_fresh_weather_is_hashed_and_flagged_but_not_numerically_applied():
    result = build_weather_context(board(), now=datetime(2026, 12, 11, 12, tzinfo=timezone.utc))
    assert result["status"] == "AVAILABLE_FRESH"
    assert set(result["risk_flags"]) == {"PRECIP_50_PLUS", "WIND_15_PLUS", "COLD_32_OR_BELOW"}
    assert result["simulation_use"] == "INPUT_HASH_AND_CONTEXT"
    assert result["numeric_adjustment"] == "NOT_APPLIED_UNVALIDATED"
    assert result["forecast_sha256"]


def test_weather_changes_run_identity():
    now = datetime(2026, 12, 11, 12, tzinfo=timezone.utc)
    first = build_weather_context(board(), now=now)
    changed = board()
    changed["weather"]["at_kickoff"]["wind_mph"] = 5
    second = build_weather_context(changed, now=now)
    assert first["forecast_sha256"] != second["forecast_sha256"]


def test_stale_and_missing_weather_are_explicit():
    now = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)
    assert build_weather_context(board(), now=now)["status"] == "AVAILABLE_STALE"
    missing = board(status="FAILED", at_kickoff={})
    assert build_weather_context(missing, now=now)["status"] == "MISSING"


def test_indoor_game_is_not_assigned_outdoor_weather_risks():
    indoor = board()
    indoor["game"]["roof"] = "dome"
    result = build_weather_context(indoor, now=datetime(2026, 12, 11, 12, tzinfo=timezone.utc))
    assert result["status"] == "INDOOR_NOT_APPLICABLE"
    assert result["risk_flags"] == []


def test_nonfinite_weather_values_are_ignored():
    payload = board()
    payload["weather"]["at_kickoff"]["wind_mph"] = float("nan")
    payload["weather"]["during_game"]["wind_mph_max"] = "Infinity"
    result = build_weather_context(payload, now=datetime(2026, 12, 11, 12, tzinfo=timezone.utc))
    assert set(result["risk_flags"]) == {"PRECIP_50_PLUS", "COLD_32_OR_BELOW"}
