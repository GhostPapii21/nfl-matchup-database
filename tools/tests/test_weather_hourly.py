"""Offline tests for tools/weather_hourly.py (mocked HTTP; no network)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tools import weather_hourly as W

KO = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)
NOW = datetime(2026, 12, 24, 13, 0, tzinfo=timezone.utc)
POINTS = "https://api.weather.gov/points/"
GRID = "https://api.weather.gov/gridpoints/TST/1,1"
HOURLY = GRID + "/forecast/hourly"


def nws_points():
    return {"properties": {"forecastGridData": GRID, "forecastHourly": HOURLY}}


def nws_grid(qpf=(("2026-12-27T18:00:00+00:00/PT6H", 0.0),), snow=0.0, wind=10.0, gust=15.0, temp=5.0):
    def vals(v, unit_scale=1.0):
        return [{"validTime": "2026-12-27T12:00:00+00:00/PT12H", "value": v * unit_scale}]
    return {"properties": {
        "quantitativePrecipitation": {"uom": "wmoUnit:mm", "values": [{"validTime": vt, "value": v} for vt, v in qpf]},
        "snowfallAmount": {"uom": "wmoUnit:mm", "values": vals(snow)},
        "windSpeed": {"uom": "wmoUnit:km_h-1", "values": vals(wind)},
        "windGust": {"uom": "wmoUnit:km_h-1", "values": vals(gust)},
        "temperature": {"uom": "wmoUnit:degC", "values": vals(temp)},
    }}


def nws_hourly(pop=10, text="Cloudy"):
    periods = []
    for h in range(17, 23):
        periods.append({"startTime": f"2026-12-27T{h:02d}:00:00+00:00", "endTime": f"2026-12-27T{h + 1:02d}:00:00+00:00",
                        "temperature": 40, "windSpeed": "5 mph", "probabilityOfPrecipitation": {"value": pop}, "shortForecast": text})
    return {"properties": {"periods": periods}}


def open_meteo(precip=(0.0, 0.0, 0.0, 0.0), snow=(0.0,) * 4, wind=8.0, gust=12.0, temp=40.0, code=3, pop=10):
    # stamps 18,19,20,21 UTC: preceding-hour sums at 19,20,21 cover the 18:00-21:00 window
    times = [f"2026-12-27T{h:02d}:00" for h in (18, 19, 20, 21)]
    p = [0.0, *precip[:3]]
    s = [0.0, *snow[:3]]
    return {"hourly": {"time": times, "precipitation": p, "rain": p, "snowfall": s,
                       "wind_speed_10m": [wind] * 4, "wind_gusts_10m": [gust] * 4, "temperature_2m": [temp] * 4,
                       "weather_code": [code] * 4, "precipitation_probability": [pop] * 4}}


class FakeFetch:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        for prefix, resp in self.routes.items():
            if url.startswith(prefix):
                if isinstance(resp, Exception):
                    raise resp
                return json.loads(json.dumps(resp))
        raise AssertionError("unexpected url " + url)


def both_ok(**kw):
    return FakeFetch({POINTS: nws_points(), HOURLY: kw.get("hourly", nws_hourly()), GRID: kw.get("grid", nws_grid()),
                      "https://api.open-meteo.com/": kw.get("om", open_meteo())})


def assert_contract(doc):
    assert doc["flags_only"] is True
    assert doc["model_multiplier_applied"] is False
    assert doc["projection_ready"] is False
    if "flags" in doc:
        assert set(doc["flags"]) <= set(W.ALL_FLAGS)


def test_live_shape_both_providers_parse_hourly_intensity():
    f = both_ok(grid=nws_grid(qpf=(("2026-12-27T18:00:00+00:00/PT6H", 6.0),)), om=open_meteo(precip=(0.8, 0.9, 0.2)))
    d = W.hourly_weather("PIT", KO, roof="outdoors", game_id="g", fetch=f, now=NOW)
    assert d["status"] == "OK"
    nws = d["providers"]["nws"]
    assert nws["precip_mm_hr_max"] == pytest.approx(1.0)          # 6 mm over a PT6H bucket -> 1 mm/hr average
    assert all(h["native_bucket_hours"] == 6.0 for h in nws["hours"])
    assert d["providers"]["open_meteo"]["precip_mm_hr_max"] == pytest.approx(0.9)
    assert d["intensity_tier"] == "LIGHT_RAIN"
    assert d["reconciled"]["providers_used"] == ["NWS", "Open-Meteo"]
    assert d["provenance"]["urls"] and d["fetched_utc"] == NOW.isoformat(timespec="seconds")
    assert d["window_utc"] == {"start": KO.isoformat(), "end": "2026-12-27T21:00:00+00:00", "hours": 3}
    assert_contract(d)


def test_multihour_wind_gust_temperature_buckets_are_not_divided():
    f = both_ok(grid=nws_grid(wind=40.0, gust=60.0, temp=-10.0), om=open_meteo(wind=5, gust=8, temp=40))
    d = W.hourly_weather("BUF", KO, roof="outdoors", fetch=f, now=NOW)
    nws = d["providers"]["nws"]
    assert nws["wind_mph_max"] == pytest.approx(40.0 * W.KMH_TO_MPH, abs=0.1)
    assert nws["gust_mph_max"] == pytest.approx(60.0 * W.KMH_TO_MPH, abs=0.1)
    assert nws["temp_f_min"] == pytest.approx(14.0, abs=0.1)
    assert "HIGH_WIND" in d["flags"] and "EXTREME_COLD" in d["flags"]


def test_indoor_dome_makes_no_network_calls():
    f = FakeFetch({})
    d = W.hourly_weather("NO", KO, roof="dome", fetch=f, now=NOW)
    assert d["status"] == "INDOOR" and "INDOOR_DOME" in d["flags"]
    assert f.calls == [] and d["provenance"]["network_calls"] == 0
    assert_contract(d)
    d2 = W.hourly_weather("ATL", KO, roof="closed", fetch=f, now=NOW)
    assert d2["status"] == "INDOOR"


def test_retractable_unknown_roof_is_flagged_not_assumed_indoor():
    d = W.hourly_weather("DAL", KO, roof=None, fetch=both_ok(), now=NOW)
    assert d["status"] == "OK" and d["roof_state"] == "RETRACTABLE_UNCONFIRMED"
    assert "ROOF_UNCONFIRMED" in d["flags"]


def test_neutral_site_is_not_mapped():
    f = FakeFetch({})
    d = W.hourly_weather("SF", KO, roof="outdoors", site="Neutral", fetch=f, now=NOW)
    assert d["status"] == "NOT_MAPPED" and "WEATHER_UNAVAILABLE" in d["flags"] and f.calls == []


def test_nws_error_falls_back_to_open_meteo():
    f = FakeFetch({POINTS: TimeoutError("nws timed out"), "https://api.open-meteo.com/": open_meteo(precip=(3.0, 1.0, 0.0))})
    d = W.hourly_weather("PIT", KO, roof="outdoors", fetch=f, now=NOW)
    assert d["status"] == "OK" and d["providers"]["nws"] is None
    assert d["intensity_tier"] == "MODERATE_RAIN" and "SINGLE_SOURCE" in d["flags"]
    assert d["provenance"]["fallback"] == "NWS failed: Open-Meteo only"
    assert "TimeoutError" in d["provenance"]["errors"]["nws"]
    assert_contract(d)


def test_open_meteo_error_falls_back_to_nws():
    f = FakeFetch({POINTS: nws_points(), HOURLY: nws_hourly(), GRID: nws_grid(qpf=(("2026-12-27T18:00:00+00:00/PT3H", 30.0),)),
                   "https://api.open-meteo.com/": OSError("HTTP 503")})
    d = W.hourly_weather("PIT", KO, roof="outdoors", fetch=f, now=NOW)
    assert d["intensity_tier"] == "HEAVY_RAIN" and "SINGLE_SOURCE" in d["flags"]
    assert d["provenance"]["fallback"] == "Open-Meteo failed: NWS only"


def test_nws_qpf_not_covering_window_falls_back():
    f = both_ok(grid=nws_grid(qpf=(("2026-12-27T06:00:00+00:00/PT6H", 2.0),)), om=open_meteo(precip=(0.5, 0.0, 0.0)))
    d = W.hourly_weather("PIT", KO, roof="outdoors", fetch=f, now=NOW)
    assert d["providers"]["nws"] is None and "SINGLE_SOURCE" in d["flags"]
    assert "does not cover" in d["provenance"]["errors"]["nws"]


def test_both_fail_is_weather_unavailable_and_invents_nothing():
    f = FakeFetch({POINTS: OSError("nws down"), "https://api.open-meteo.com/": TimeoutError("om down")})
    d = W.hourly_weather("PIT", KO, roof="outdoors", fetch=f, now=NOW)
    assert d["status"] == "WEATHER_UNAVAILABLE" and d["flags"] == ["WEATHER_UNAVAILABLE"]
    assert d["intensity_tier"] is None and "reconciled" not in d
    assert set(d["provenance"]["errors"]) == {"nws", "open_meteo"}
    assert_contract(d)


def test_high_rain_chance_low_intensity_drizzle_is_not_heavy():
    # 95% chance of rain, but only 0.3 mm/hr: chance must never set the tier.
    f = both_ok(hourly=nws_hourly(pop=95, text="Chance Rain Showers"),
                grid=nws_grid(qpf=(("2026-12-27T18:00:00+00:00/PT1H", 0.3), ("2026-12-27T19:00:00+00:00/PT1H", 0.2),
                                   ("2026-12-27T20:00:00+00:00/PT1H", 0.1))),
                om=open_meteo(precip=(0.2, 0.2, 0.1), pop=90))
    d = W.hourly_weather("PIT", KO, roof="outdoors", fetch=f, now=NOW)
    assert d["providers"]["nws"]["precip_chance_pct_max_context_only"] == 95
    assert d["intensity_tier"] == "LIGHT_RAIN"
    assert "HEAVY_RAIN" not in d["flags"] and "MODERATE_RAIN" not in d["flags"]


def test_low_chance_heavy_intensity_burst_is_heavy():
    f = both_ok(hourly=nws_hourly(pop=30), grid=nws_grid(qpf=(("2026-12-27T19:00:00+00:00/PT1H", 9.0),)),
                om=open_meteo(precip=(0.0, 8.5, 0.0), pop=25))
    d = W.hourly_weather("PIT", KO, roof="outdoors", fetch=f, now=NOW)
    assert d["intensity_tier"] == "HEAVY_RAIN" and "HEAVY_RAIN" in d["flags"]


@pytest.mark.parametrize("rate,tier", [(0.0, "DRY"), (0.05, "DRY"), (0.1, "LIGHT_RAIN"), (2.49, "LIGHT_RAIN"),
                                       (2.5, "MODERATE_RAIN"), (7.6, "HEAVY_RAIN")])
def test_tier_thresholds(rate, tier):
    assert W.rain_tier(rate) == tier


def test_source_disagreement_is_flagged_and_conservative_peak_wins():
    f = both_ok(grid=nws_grid(qpf=(("2026-12-27T18:00:00+00:00/PT1H", 4.0),)), om=open_meteo(precip=(0.0, 0.0, 0.0)))
    d = W.hourly_weather("PIT", KO, roof="outdoors", fetch=f, now=NOW)
    assert "SOURCE_DISAGREEMENT" in d["flags"] and d["intensity_tier"] == "MODERATE_RAIN"


def test_snow_flag_from_open_meteo_code_or_amount():
    f = both_ok(om=open_meteo(precip=(0.5, 0.5, 0.5), snow=(0.4, 0.3, 0.0), code=73))
    d = W.hourly_weather("BUF", KO, roof="outdoors", fetch=f, now=NOW)
    assert "SNOW" in d["flags"]


def test_open_meteo_preceding_hour_alignment():
    # stamp 18:00 covers 17:00-18:00 (before kickoff) and must not count; stamp 22:00 covers 21:00-22:00 (after) too.
    om = open_meteo()
    om["hourly"]["time"] = ["2026-12-27T18:00", "2026-12-27T19:00", "2026-12-27T20:00", "2026-12-27T21:00", "2026-12-27T22:00"]
    for k in ("precipitation", "rain"):
        om["hourly"][k] = [50.0, 0.1, 0.1, 0.1, 50.0]
    for k in ("snowfall", "wind_speed_10m", "wind_gusts_10m", "temperature_2m", "weather_code", "precipitation_probability"):
        om["hourly"][k] = [0.0] * 5
    r = W.open_meteo_window(om, KO, "u")
    assert r["precip_mm_hr_max"] == pytest.approx(0.1)
    assert r["hours_covered"] == 3


def test_kickoff_eastern_convention_matches_pregame_reference():
    pregame_weather = pytest.importorskip("pregame.weather")
    for day, t in (("2026-12-27", "13:00"), ("2026-10-11", "16:25"), ("2026-11-01", "13:00")):
        assert W.kickoff_utc(day, t) == pregame_weather.kickoff_utc(day, t)
    assert W.STADIUM == pregame_weather.STADIUM


def test_duration_parser():
    assert W.parse_duration_hours("PT6H") == 6
    assert W.parse_duration_hours("P1DT2H") == 26
    assert W.parse_duration_hours("PT30M") == 0.5
    with pytest.raises(ValueError):
        W.parse_duration_hours("garbage")


def test_slate_mode_reads_boards_and_keeps_contract(tmp_path):
    boards = tmp_path / "boards"
    boards.mkdir()
    (boards / "2026_16_ARI_NO.json").write_text(json.dumps({"game": {"game_id": "2026_16_ARI_NO", "home": "NO", "date": "2026-12-27",
                                                                   "kickoff_et": "13:00", "roof": "dome", "site": "Home"}, "weather": {"status": "INDOOR"}}))
    (boards / "2026_16_CAR_PIT.json").write_text(json.dumps({"game": {"game_id": "2026_16_CAR_PIT", "home": "PIT", "date": "2026-12-27",
                                                                    "kickoff_et": "13:00", "roof": "outdoors", "site": "Home"},
                                                            "weather": {"kickoff_utc": "2026-12-27T18:00:00+00:00"}}))
    (boards / "2026_15_X.json").write_text(json.dumps({"game": {"date": "2026-12-20"}}))
    f = FakeFetch({POINTS: OSError("down"), "https://api.open-meteo.com/": OSError("down")})
    doc = W.run_slate("2026-12-27", boards=boards, fetch=f, now=NOW)
    assert [g["game_id"] for g in doc["games"]] == ["2026_16_ARI_NO", "2026_16_CAR_PIT"]
    assert doc["counts"] == {"INDOOR": 1, "WEATHER_UNAVAILABLE": 1}
    assert_contract(doc)
    for g in doc["games"]:
        assert_contract(g)


def test_module_never_touches_projection_numbers():
    src = Path(W.__file__).read_text()
    assert "projection_ready = True" not in src and '"projection_ready": True' not in src
    assert '"model_multiplier_applied": True' not in src
    import ast
    tree = ast.parse(src)
    mods = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)] + \
        [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not any(m.split(".")[0] == "pregame" for m in mods)
