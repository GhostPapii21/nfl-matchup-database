"""Hourly rain-INTENSITY weather flags for NFL kickoff windows (NWS + Open-Meteo). Flags only.

Replaces rain *chance* (probabilityOfPrecipitation) with rain *intensity* (mm/hr, in/hr) over the
3-hour game window [kickoff, kickoff + 3h). Standalone: lives outside pregame/ and never edits it.
Stadium coordinates and the US-Eastern kickoff convention are copied from pregame/weather.py
(read-only reference) so both agree on location and time.

    python3 -m tools.weather_hourly slate --slate 2026-12-27 --out runs/weather_hourly/w16.json
    python3 -m tools.weather_hourly game --home BUF --kickoff-utc 2026-12-25T21:30:00+00:00 --roof outdoors
    python3 -m tools.weather_hourly game --home BUF --date 2026-12-25 --kickoff-et 16:30

Sources (free, no key):
  * NWS api.weather.gov: /points -> forecastGridData (quantitativePrecipitation, snowfallAmount in mm;
    windSpeed/windGust in km/h; temperature in degC) + forecastHourly (shortForecast, weather text).
    NWS gridpoint precipitation is often a multi-hour bucket (e.g. PT6H). A bucket is spread evenly over
    its hours, so the NWS value is an hourly AVERAGE rate, and its native bucket length is reported.
  * Open-Meteo api.open-meteo.com: hourly precipitation, rain, snowfall (cm), wind_speed_10m,
    wind_gusts_10m, temperature_2m, weather_code. Precipitation/snowfall/gusts are "preceding hour"
    sums, so the value stamped T covers [T-1h, T).

Contract: FLAGS ONLY. Every output carries flags_only=true, model_multiplier_applied=false and
projection_ready=false. Nothing here reads or writes a projection.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "tools-weather-hourly/1"
WINDOW_HOURS = 3

# Copied from pregame/weather.py (read-only reference; pregame/*.py is not modified).
STADIUM = {"ARI": (33.5276, -112.2626), "ATL": (33.7554, -84.4009), "BAL": (39.2780, -76.6227), "BUF": (42.7738, -78.7870), "CAR": (35.2258, -80.8528),
           "CHI": (41.8623, -87.6167), "CIN": (39.0955, -84.5161), "CLE": (41.5061, -81.6995), "DAL": (32.7473, -97.0945), "DEN": (39.7439, -105.0201),
           "DET": (42.3400, -83.0456), "GB": (44.5013, -88.0622), "HOU": (29.6847, -95.4107), "IND": (39.7601, -86.1639), "JAX": (30.3239, -81.6373),
           "KC": (39.0489, -94.4839), "LV": (36.0909, -115.1833), "LAC": (33.9535, -118.3392), "LA": (33.9535, -118.3392), "MIA": (25.9580, -80.2389),
           "MIN": (44.9737, -93.2575), "NE": (42.0909, -71.2643), "NO": (29.9511, -90.0812), "NYG": (40.8135, -74.0745), "NYJ": (40.8135, -74.0745),
           "PHI": (39.9008, -75.1675), "PIT": (40.4468, -80.0158), "SF": (37.4033, -121.9694), "SEA": (47.5952, -122.3316), "TB": (27.9759, -82.5033),
           "TEN": (36.1665, -86.7713), "WAS": (38.9076, -76.8645)}
INDOOR_ROOFS = {"dome", "closed"}
OPEN_ROOFS = {"outdoors", "open"}
# Retractable-roof homes whose boards often carry roof=null ("may be retractable: confirm open or closed").
RETRACTABLE_HOMES = {"ARI", "ATL", "DAL", "HOU", "IND"}

UA = {"User-Agent": "nfl-matchup-research-hourly/1.0 (public analysis; no personal data)", "Accept": "application/geo+json"}
MM_PER_INCH = 25.4
KMH_TO_MPH = 0.621371

# Intensity tiers by peak hourly rate inside the window (mm/hr). AMS/NWS: light < 2.5, moderate 2.5-7.6, heavy > 7.6.
LIGHT_MIN_MM_HR = 0.1
MODERATE_MIN_MM_HR = 2.5
HEAVY_MIN_MM_HR = 7.6
SNOW_MIN_CM_HR = 0.1
HIGH_WIND_MPH = 20.0
HIGH_GUST_MPH = 30.0
EXTREME_COLD_F = 20.0
DISAGREE_RATIO = 3.0

RAIN_FLAGS = ("DRY", "LIGHT_RAIN", "MODERATE_RAIN", "HEAVY_RAIN")
ALL_FLAGS = RAIN_FLAGS + ("SNOW", "HIGH_WIND", "EXTREME_COLD", "INDOOR", "INDOOR_DOME", "ROOF_UNCONFIRMED",
                          "SOURCE_DISAGREEMENT", "SINGLE_SOURCE", "WEATHER_UNAVAILABLE", "NOT_MAPPED")


def contract() -> dict:
    return {"flags_only": True, "model_multiplier_applied": False, "projection_ready": False}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_utc(s) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def kickoff_utc(gameday: str, gametime_et: str) -> datetime:
    """Same US-Eastern rule as pregame/weather.py: EST (UTC-5) from the first Sunday of November to the
    second Sunday of March, EDT (UTC-4) otherwise."""
    d = datetime.fromisoformat(f"{gameday}T{gametime_et}:00")
    nov1 = datetime(d.year, 11, 1); first_sun_nov = nov1 + timedelta(days=(6 - nov1.weekday()) % 7)
    mar1 = datetime(d.year, 3, 1); second_sun_mar = mar1 + timedelta(days=(6 - mar1.weekday()) % 7 + 7)
    dst = second_sun_mar <= d < first_sun_nov
    return (d + timedelta(hours=4 if dst else 5)).replace(tzinfo=timezone.utc)


def http_get_json(url: str, timeout: float = 12.0) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if getattr(r, "status", 200) != 200:
            raise OSError(f"HTTP {r.status} for {url}")
        return json.loads(r.read())


# ---------------------------------------------------------------- NWS grid parsing
_DUR = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?$")


def parse_duration_hours(s: str) -> float:
    m = _DUR.match(s or "")
    if not m:
        raise ValueError(f"bad ISO duration {s!r}")
    d, h, mi = (int(x) if x else 0 for x in m.groups())
    hours = d * 24 + h + mi / 60
    if hours <= 0:
        raise ValueError(f"non-positive ISO duration {s!r}")
    return hours


def expand_grid(values: list, scale: float = 1.0, accumulation: bool = True) -> list[dict]:
    """NWS gridpoint values [{"validTime": "<start>/<dur>", "value": v}] -> hourly slices.
    accumulation=True (QPF, snowfall): a multi-hour bucket total is spread evenly, rate = total / hours.
    accumulation=False (wind, gust, temperature): the bucket value already describes each hour; never divided."""
    out = []
    for item in values or []:
        try:
            start_s, dur_s = str(item["validTime"]).split("/")
            start = parse_utc(start_s)
            hours = parse_duration_hours(dur_s)
        except (KeyError, ValueError):
            continue
        v = item.get("value")
        if start is None or v is None:
            continue
        n = max(1, int(round(hours)))
        for i in range(n):
            s = start + timedelta(hours=i)
            out.append({"start": s, "end": s + timedelta(hours=1), "value": (float(v) * scale / n if (accumulation and n > 1) else float(v) * scale),
                        "bucket_hours": hours, "bucket_total": float(v) * scale})
    return out


def _overlap(a0, a1, b0, b1) -> bool:
    return a0 < b1 and b0 < a1


def window_bounds(kickoff: datetime) -> tuple[datetime, datetime]:
    return kickoff, kickoff + timedelta(hours=WINDOW_HOURS)


def nws_window(points: dict, grid: dict, hourly: dict | None, kickoff: datetime) -> dict:
    w0, w1 = window_bounds(kickoff)
    gp = grid.get("properties") or {}
    qpf = [x for x in expand_grid((gp.get("quantitativePrecipitation") or {}).get("values")) if _overlap(x["start"], x["end"], w0, w1)]
    snow = [x for x in expand_grid((gp.get("snowfallAmount") or {}).get("values")) if _overlap(x["start"], x["end"], w0, w1)]
    wind = [x for x in expand_grid((gp.get("windSpeed") or {}).get("values"), KMH_TO_MPH, accumulation=False) if _overlap(x["start"], x["end"], w0, w1)]
    gust = [x for x in expand_grid((gp.get("windGust") or {}).get("values"), KMH_TO_MPH, accumulation=False) if _overlap(x["start"], x["end"], w0, w1)]
    temp = [x for x in expand_grid((gp.get("temperature") or {}).get("values"), accumulation=False) if _overlap(x["start"], x["end"], w0, w1)]
    if not qpf:
        raise ValueError("NWS gridpoint quantitativePrecipitation does not cover the kickoff window")
    hours = []
    for x in qpf:
        hours.append({"hour_start_utc": x["start"].isoformat(), "precip_mm": round(x["value"], 3),
                      "precip_in": round(x["value"] / MM_PER_INCH, 4), "native_bucket_hours": x["bucket_hours"]})
    pop = []
    text = []
    for p in ((hourly or {}).get("properties") or {}).get("periods") or []:
        s = parse_utc(p.get("startTime"))
        if s is not None and _overlap(s, s + timedelta(hours=1), w0, w1):
            v = (p.get("probabilityOfPrecipitation") or {}).get("value")
            if isinstance(v, (int, float)):
                pop.append(v)
            if p.get("shortForecast"):
                text.append(p["shortForecast"])
    snow_cm = [x["value"] / 10.0 for x in snow]          # NWS snowfallAmount is mm of snow depth
    return {
        "provider": "NWS",
        "urls": {"points": points.get("_url"), "forecastGridData": (points.get("properties") or {}).get("forecastGridData"),
                 "forecastHourly": (points.get("properties") or {}).get("forecastHourly")},
        "hours": hours,
        "hours_covered": len(hours),
        "precip_mm_hr_max": round(max(x["value"] for x in qpf), 3),
        "precip_mm_total": round(sum(x["value"] for x in qpf), 3),
        "snowfall_cm_hr_max": round(max(snow_cm), 3) if snow_cm else None,
        "wind_mph_max": round(max(x["value"] for x in wind), 1) if wind else None,
        "gust_mph_max": round(max(x["value"] for x in gust), 1) if gust else None,
        "temp_f_min": round(min(x["value"] for x in temp) * 9 / 5 + 32, 1) if temp else None,
        "precip_chance_pct_max_context_only": max(pop) if pop else None,
        "short_forecast": sorted(set(text)),
        "snow_in_text": any("snow" in t.lower() for t in text),
        "note": "multi-hour NWS QPF buckets are spread evenly; values are hourly average rates",
    }


def open_meteo_url(lat: float, lon: float) -> str:
    return ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
            "&hourly=precipitation,rain,snowfall,wind_speed_10m,wind_gusts_10m,temperature_2m,weather_code,precipitation_probability"
            "&timezone=UTC&forecast_days=16&wind_speed_unit=mph&temperature_unit=fahrenheit&precipitation_unit=mm" % (lat, lon))


def open_meteo_window(doc: dict, kickoff: datetime, url: str) -> dict:
    w0, w1 = window_bounds(kickoff)
    h = doc.get("hourly") or {}
    times = h.get("time") or []
    rows = []
    for i, t in enumerate(times):
        end = parse_utc(t)
        if end is None:
            continue
        start = end - timedelta(hours=1)            # preceding-hour sums/maxima
        # instant fields (temperature, wind speed, weather code) are valid at the stamp T; include T in [w0, w1)
        instant = w0 <= end < w1
        accum = _overlap(start, end, w0, w1)
        if not (instant or accum):
            continue

        def g(k):
            vals = h.get(k) or []
            v = vals[i] if i < len(vals) else None
            return float(v) if isinstance(v, (int, float)) else None
        rows.append({"stamp_utc": end.isoformat(), "covers": [start.isoformat(), end.isoformat()], "_accum": accum,
                     "precipitation_mm": g("precipitation") if accum else None, "rain_mm": g("rain") if accum else None,
                     "snowfall_cm": g("snowfall") if accum else None, "wind_mph": g("wind_speed_10m") if instant else None,
                     "gust_mph": g("wind_gusts_10m") if accum else None, "temp_f": g("temperature_2m") if instant else None,
                     "weather_code": g("weather_code") if instant else None,
                     "precip_chance_pct_context_only": g("precipitation_probability") if accum else None})
    precip = [r["precipitation_mm"] for r in rows if r["precipitation_mm"] is not None]
    if not precip:
        raise ValueError("Open-Meteo hourly precipitation does not cover the kickoff window")
    snow = [r["snowfall_cm"] for r in rows if r["snowfall_cm"] is not None]
    wind = [r["wind_mph"] for r in rows if r["wind_mph"] is not None]
    gust = [r["gust_mph"] for r in rows if r["gust_mph"] is not None]
    temp = [r["temp_f"] for r in rows if r["temp_f"] is not None]
    codes = [int(r["weather_code"]) for r in rows if r["weather_code"] is not None]
    pop = [r["precip_chance_pct_context_only"] for r in rows if r["precip_chance_pct_context_only"] is not None]
    snow_codes = set(range(71, 78)) | {85, 86}
    for r in rows:
        r.pop("_accum", None)
    return {
        "provider": "Open-Meteo",
        "urls": {"forecast": url},
        "hours": rows,
        "hours_covered": len(precip),
        "precip_mm_hr_max": round(max(precip), 3),
        "precip_mm_total": round(sum(precip), 3),
        "snowfall_cm_hr_max": round(max(snow), 3) if snow else None,
        "wind_mph_max": round(max(wind), 1) if wind else None,
        "gust_mph_max": round(max(gust), 1) if gust else None,
        "temp_f_min": round(min(temp), 1) if temp else None,
        "weather_codes": codes,
        "snow_code": any(c in snow_codes for c in codes),
        "precip_chance_pct_max_context_only": max(pop) if pop else None,
        "note": "precipitation/snowfall/gusts are preceding-hour values: stamp T covers [T-1h, T)",
    }


# ---------------------------------------------------------------- reconciliation + flags
def rain_tier(mm_hr: float) -> str:
    if mm_hr >= HEAVY_MIN_MM_HR:
        return "HEAVY_RAIN"
    if mm_hr >= MODERATE_MIN_MM_HR:
        return "MODERATE_RAIN"
    if mm_hr >= LIGHT_MIN_MM_HR:
        return "LIGHT_RAIN"
    return "DRY"


def _max(*vals):
    v = [x for x in vals if isinstance(x, (int, float))]
    return max(v) if v else None


def _min(*vals):
    v = [x for x in vals if isinstance(x, (int, float))]
    return min(v) if v else None


def reconcile(nws: dict | None, om: dict | None) -> dict:
    ok = [p for p in (nws, om) if p]
    rates = [p["precip_mm_hr_max"] for p in ok]
    peak = max(rates)                       # conservative: the wetter provider sets the tier
    flags = [rain_tier(peak)]
    snow = any((p.get("snowfall_cm_hr_max") or 0) >= SNOW_MIN_CM_HR for p in ok) or any(p.get("snow_in_text") or p.get("snow_code") for p in ok)
    if snow:
        flags.append("SNOW")
    wind = _max(*(p.get("wind_mph_max") for p in ok))
    gust = _max(*(p.get("gust_mph_max") for p in ok))
    if (wind is not None and wind >= HIGH_WIND_MPH) or (gust is not None and gust >= HIGH_GUST_MPH):
        flags.append("HIGH_WIND")
    temp = _min(*(p.get("temp_f_min") for p in ok))
    if temp is not None and temp <= EXTREME_COLD_F:
        flags.append("EXTREME_COLD")
    disagree = False
    if len(ok) == 2:
        hi, lo = max(rates), min(rates)
        disagree = rain_tier(rates[0]) != rain_tier(rates[1]) and (lo < LIGHT_MIN_MM_HR or hi / max(lo, 1e-9) >= DISAGREE_RATIO)
        if disagree:
            flags.append("SOURCE_DISAGREEMENT")
    else:
        flags.append("SINGLE_SOURCE")
    return {
        "intensity_tier": rain_tier(peak),
        "flags": flags,
        "reconciled": {
            "rule": "peak hourly rate = max across available providers (conservative); tier from peak",
            "peak_precip_mm_hr": round(peak, 3),
            "peak_precip_in_hr": round(peak / MM_PER_INCH, 4),
            "wind_mph_max": wind, "gust_mph_max": gust, "temp_f_min": temp,
            "providers_used": [p["provider"] for p in ok],
            "source_disagreement": disagree,
        },
    }


def roof_state(home: str, roof) -> str:
    r = roof.strip().lower() if isinstance(roof, str) else ""
    if r in INDOOR_ROOFS:
        return "INDOOR"
    if r in OPEN_ROOFS:
        return "OUTDOOR"
    return "RETRACTABLE_UNCONFIRMED" if home in RETRACTABLE_HOMES else "OUTDOOR_ASSUMED"


def hourly_weather(home: str, kickoff: datetime, *, roof=None, site: str = "Home", game_id: str | None = None,
                   fetch=http_get_json, now: datetime | None = None) -> dict:
    """Flags-only hourly rain-intensity report for one game. Never raises on provider failure."""
    now = now or utc_now()
    w0, w1 = window_bounds(kickoff)
    base = {"schema": SCHEMA, "game_id": game_id, "home": home, "roof": roof if isinstance(roof, str) else None,
            "site": site, "kickoff_utc": kickoff.isoformat(),
            "window_utc": {"start": w0.isoformat(), "end": w1.isoformat(), "hours": WINDOW_HOURS},
            "fetched_utc": now.isoformat(timespec="seconds"), **contract()}
    state = roof_state(home, roof)
    base["roof_state"] = state
    if state == "INDOOR":
        return {**base, "status": "INDOOR", "flags": ["INDOOR", "INDOOR_DOME"], "intensity_tier": "INDOOR",
                "providers": {}, "provenance": {"network_calls": 0, "reason": "fixed roof / closed roof: outside weather does not reach the field"}}
    if str(site) != "Home" or home not in STADIUM:
        return {**base, "status": "NOT_MAPPED", "flags": ["NOT_MAPPED", "WEATHER_UNAVAILABLE"], "intensity_tier": None,
                "providers": {}, "provenance": {"network_calls": 0, "reason": "neutral or international site: check by hand"}}
    lat, lon = STADIUM[home]
    providers: dict = {"nws": None, "open_meteo": None}
    errors: dict = {}
    calls = []
    points = None
    try:
        purl = f"https://api.weather.gov/points/{lat},{lon}"
        calls.append(purl)
        points = dict(fetch(purl)); points["_url"] = purl
        gurl = points["properties"]["forecastGridData"]
        calls.append(gurl)
        grid = fetch(gurl)
        hourly = None
        try:
            hurl = points["properties"]["forecastHourly"]
            calls.append(hurl)
            hourly = fetch(hurl)
        except Exception as exc:                           # text/PoP context only; intensity comes from the grid
            errors["nws_hourly_context"] = f"{type(exc).__name__}: {str(exc)[:140]}"
        providers["nws"] = nws_window(points, grid, hourly, kickoff)
    except Exception as exc:
        errors["nws"] = f"{type(exc).__name__}: {str(exc)[:140]}"
    om_url = open_meteo_url(lat, lon)
    try:
        calls.append(om_url)
        providers["open_meteo"] = open_meteo_window(fetch(om_url), kickoff, om_url)
    except Exception as exc:
        errors["open_meteo"] = f"{type(exc).__name__}: {str(exc)[:140]}"
    prov = {"network_calls": len(calls), "urls": calls, "errors": errors, "stadium": {"lat": lat, "lon": lon}}
    if not providers["nws"] and not providers["open_meteo"]:
        return {**base, "status": "WEATHER_UNAVAILABLE", "flags": ["WEATHER_UNAVAILABLE"], "intensity_tier": None,
                "providers": providers, "provenance": {**prov, "fallback": "both providers failed: no weather invented"}}
    rec = reconcile(providers["nws"], providers["open_meteo"])
    flags = list(rec["flags"])
    if state == "RETRACTABLE_UNCONFIRMED":
        flags.append("ROOF_UNCONFIRMED")
    fallback = None
    if not providers["nws"]:
        fallback = "NWS failed: Open-Meteo only"
    elif not providers["open_meteo"]:
        fallback = "Open-Meteo failed: NWS only"
    return {**base, "status": "OK", "intensity_tier": rec["intensity_tier"], "flags": flags,
            "reconciled": rec["reconciled"], "providers": providers,
            "provenance": {**prov, "fallback": fallback,
                           "precip_chance_policy": "precipitation probability is recorded as context only and never sets a rain tier"}}


def slate_games(slate: str, boards: Path | None = None) -> list[dict]:
    boards = boards or ROOT / "dashboard" / "data"
    out = []
    for path in sorted(boards.glob("2026_*.json")):
        try:
            b = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        g = b.get("game") or {}
        if g.get("date") != slate:
            continue
        ko = parse_utc((b.get("weather") or {}).get("kickoff_utc"))
        if ko is None and g.get("kickoff_et"):
            ko = kickoff_utc(str(g["date"]), str(g["kickoff_et"]))
        out.append({"game_id": g.get("game_id") or path.stem, "home": g.get("home"), "roof": g.get("roof"),
                    "site": g.get("site") or "Home", "kickoff": ko})
    return out


def run_slate(slate: str, *, boards: Path | None = None, fetch=http_get_json, now=None) -> dict:
    rows = []
    for g in slate_games(slate, boards):
        if g["kickoff"] is None:
            rows.append({"schema": SCHEMA, "game_id": g["game_id"], "status": "WEATHER_UNAVAILABLE",
                         "flags": ["WEATHER_UNAVAILABLE"], "reason": "no kickoff time on board", **contract()})
            continue
        rows.append(hourly_weather(g["home"], g["kickoff"], roof=g["roof"], site=g["site"], game_id=g["game_id"], fetch=fetch, now=now))
    return {"schema": SCHEMA + "/slate", "slate": slate, "generated_utc": (now or utc_now()).isoformat(timespec="seconds"),
            "games": rows, "counts": {s: sum(r["status"] == s for r in rows) for s in sorted({r["status"] for r in rows})},
            **contract()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("slate")
    s.add_argument("--slate", required=True)
    s.add_argument("--boards", type=Path, default=None)
    s.add_argument("--out", type=Path, default=None)
    g = sp.add_parser("game")
    g.add_argument("--home", required=True)
    g.add_argument("--kickoff-utc")
    g.add_argument("--date")
    g.add_argument("--kickoff-et")
    g.add_argument("--roof", default=None)
    g.add_argument("--site", default="Home")
    g.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "slate":
        doc = run_slate(a.slate, boards=a.boards)
    else:
        ko = parse_utc(a.kickoff_utc) if a.kickoff_utc else (kickoff_utc(a.date, a.kickoff_et) if a.date and a.kickoff_et else None)
        if ko is None:
            ap.error("give --kickoff-utc or --date and --kickoff-et")
        doc = hourly_weather(a.home.upper(), ko, roof=a.roof, site=a.site)
    text = json.dumps(doc, indent=2) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
