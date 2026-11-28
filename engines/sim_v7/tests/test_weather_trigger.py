"""NWS pregame refresh is timestamped, local, and fails without inventing forecasts."""
from datetime import datetime, timezone
import json
from tools.refresh_game_weather import forecast_at_kickoff, update_one


def _payload():
    return {"properties":{"periods":[
        {"startTime":"2026-11-29T12:00:00-05:00",
         "endTime":"2026-11-29T13:00:00-05:00","temperature":49,
         "windSpeed":"5 to 10 mph","windDirection":"S","shortForecast":"Cloudy",
         "probabilityOfPrecipitation":{"value":30}},
        {"startTime":"2026-11-29T13:00:00-05:00",
         "endTime":"2026-11-29T14:00:00-05:00","temperature":51,
         "windSpeed":"12 to 18 mph","windDirection":"SW",
         "shortForecast":"Rain Showers Likely","probabilityOfPrecipitation":{"value":65}},
        {"startTime":"2026-11-29T14:00:00-05:00",
         "endTime":"2026-11-29T15:00:00-05:00","temperature":49,
         "windSpeed":"16 mph","windDirection":"SW",
         "shortForecast":"Rain","probabilityOfPrecipitation":{"value":80}},
    ]}}


def test_forecast_is_kickoff_aligned_not_previous_hour():
    wx=forecast_at_kickoff(_payload()["properties"]["periods"],
                            "2026-11-29T18:00:00+00:00")
    assert wx["at_kickoff"]["temp_f"]==51
    assert wx["at_kickoff"]["wind_mph"]==18
    assert wx["during_game"]["precip_chance_pct_max"]==80
    assert wx["flags"]==["PRECIP_50_PLUS","WIND_15_PLUS"]


def test_refresh_writes_timestamp_but_does_not_claim_calibration(tmp_path):
    p=tmp_path/"game.json"
    b={"game":{"game_id":"2026_12_NO_CIN","date":"2026-11-29"},
       "weather":{"status":"OK","url":"https://api.weather.gov/gridpoints/ILN/35,38/forecast/hourly",
                  "kickoff_utc":"2026-11-29T18:00:00+00:00",
                  "retrieved_utc":"2026-11-28T12:00:00+00:00"},
       "weather_verdict":{"headline":"OLD"}}
    p.write_text(json.dumps(b))
    result=update_one(p, lambda url:_payload(),
                      now=datetime(2026,11,29,12,tzinfo=timezone.utc))
    assert result["status"]=="REFRESHED"
    new=json.loads(p.read_text())
    assert new["weather"]["retrieved_utc"]=="2026-11-29T12:00:00+00:00"
    assert new["weather"]["refresh_audit"]["model_weather_adjustment"]=="NOT_RECOMPUTED"
    assert "not recomputed" in new["weather_verdict"]["headline"].lower()


def test_invalid_forecast_does_not_overwrite_board(tmp_path):
    p=tmp_path/"game.json"
    b={"game":{"game_id":"TEST","date":"2026-11-29"},
       "weather":{"url":"https://api.weather.gov/gridpoints/ILN/35,38/forecast/hourly",
                  "kickoff_utc":"2026-11-29T18:00:00+00:00"}}
    raw=json.dumps(b)
    p.write_text(raw)
    result=update_one(p,lambda url: {"properties":{"periods":[]}})
    assert result["status"]=="REFUSED"
    assert p.read_text()==raw
