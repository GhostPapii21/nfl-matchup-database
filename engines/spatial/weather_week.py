"""Task 7: game-specific NWS forecasts for one week (reuses pregame.weather; adds gusts, QPF, humidity from the NWS
gridpoint raw layers). Indoor games are labelled, retractable roofs are flagged UNCONFIRMED (no free official roof
feed), and nothing is filled when NWS does not answer. This module only REPORTS weather: the validated wind>=15 mph
effect (research/mnf_audit_2026-11-30/env_backtest.py) stays the only weather adjustment; nothing new is applied.

    python -m engines.spatial.weather_week --season 2026 --week 13 --out runs/ext/weather_w13.json
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone

import pandas as pd

from pregame.weather import STADIUM, _get, forecast, kickoff_utc

from .data import REPO

RETRACTABLE = {"ATL", "ARI", "DAL", "HOU", "IND"}       # home venues with a movable roof
KMH_TO_MPH = 0.621371


def _iso_dur(s):
    t, _, d = s.partition("/")
    start = datetime.fromisoformat(t).astimezone(timezone.utc)
    m = re.match(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?)?", d)
    days, hours = int(m.group(1) or 0), int(m.group(2) or 0)
    return start, start + timedelta(days=days, hours=hours)


def _layer(props, name, ko, conv=lambda v: v):
    vals = []
    for v in (props.get(name) or {}).get("values", []):
        a, b = _iso_dur(v["validTime"])
        if a < ko + timedelta(hours=3, minutes=30) and b > ko - timedelta(minutes=59) and v["value"] is not None:
            vals.append(conv(v["value"]))
    return vals


def week(season: int, wk: int) -> dict:
    g = pd.read_csv(os.path.join(REPO, "data/historical/nflverse/games.csv"))
    g = g[(g.season == season) & (g.week == wk)]
    out = {"retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "source": "api.weather.gov (US National Weather Service), hourly forecast + gridpoint raw layers",
           "games": {}}
    for r in g.itertuples(index=False):
        roof = r.roof if isinstance(r.roof, str) else ""
        rec = {"stadium": r.stadium, "stadium_id": r.stadium_id, "surface": r.surface, "kickoff_et": f"{r.gameday} {r.gametime}",
               "roof_listed": roof or None,
               "roof_status": ("fixed dome" if roof == "dome" else "retractable: open/closed UNCONFIRMED until team announces"
                               if r.home_team in RETRACTABLE else roof or "unknown")}
        site = "Home" if str(getattr(r, "location", "Home")) == "Home" else str(getattr(r, "location", ""))
        f = forecast(r.home_team, roof, site, r.gameday, r.gametime)
        rec["forecast"] = f
        if f.get("status") == "OK":
            try:
                lat, lon = STADIUM[r.home_team]
                grid = _get(f"https://api.weather.gov/points/{lat},{lon}")["properties"]["forecastGridData"]
                props = _get(grid)["properties"]
                ko = kickoff_utc(str(r.gameday), str(r.gametime))
                gust = _layer(props, "windGust", ko, lambda v: v * KMH_TO_MPH)
                sus = _layer(props, "windSpeed", ko, lambda v: v * KMH_TO_MPH)
                qpf = _layer(props, "quantitativePrecipitation", ko)
                rh = _layer(props, "relativeHumidity", ko)
                wd = _layer(props, "windDirection", ko)
                rec["gridpoint"] = {"url": grid, "sustained_wind_mph_max": round(max(sus), 1) if sus else None,
                                    "gust_mph_max": round(max(gust), 1) if gust else None,
                                    "wind_dir_deg": wd[:4], "qpf_mm_total": round(sum(qpf), 2) if qpf else None,
                                    "humidity_pct_max": max(rh) if rh else None}
            except Exception as e:
                rec["gridpoint"] = {"status": f"UNAVAILABLE: {type(e).__name__}: {str(e)[:100]}"}
            w = f["during_game"]["wind_mph_max"]
            rec["applied_adjustment"] = ("existing validated wind>=15 mph rule applies (team rec yds -17, catch rate -1.8 pt)"
                                         if w >= 15 else "none (no validated effect below 15 mph sustained)")
        out["games"][r.game_id] = rec
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    d = week(a.season, a.week)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(d, open(a.out, "w"), indent=1, default=str)
    for gid, r in d["games"].items():
        f = r["forecast"]
        print(gid, r["roof_status"], f.get("status"), f.get("during_game"), r.get("gridpoint", {}).get("gust_mph_max"))


if __name__ == "__main__":
    main()
