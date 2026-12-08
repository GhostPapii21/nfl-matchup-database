"""Refresh NWS hourly *forecast input* at game-trigger time; never invent weather.

Runs before SIM V7.3 against writable local staging boards. Public NWS only.
Missing/invalid responses leave the original captured board untouched and are
reported as REFUSED. Existing rain calibration/efficiency is NOT recomputed.
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path


def utc_now():
    return datetime.now(timezone.utc)


def _dt(x):
    try:
        return datetime.fromisoformat(x.replace("Z","+00:00")).astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError):
        return None


def _wind(x):
    nums=[int(a) for a in re.findall(r"\d+",str(x or ""))]
    return max(nums) if nums else None


def forecast_at_kickoff(periods: list, kickoff_utc: str) -> dict:
    kickoff=_dt(kickoff_utc)
    if kickoff is None:
        raise ValueError("official kickoff timestamp missing")
    match=None
    span=[]
    for period in periods:
        start,end=_dt(period.get("startTime")),_dt(period.get("endTime"))
        if start is None or end is None:
            continue
        if start<=kickoff<end:
            match=period
        if start<kickoff+timedelta(hours=4) and end>kickoff:
            span.append(period)
    if not match or not span:
        raise ValueError("NWS hourly periods do not cover kickoff")
    pct=(match.get("probabilityOfPrecipitation") or {}).get("value")
    def pp(x):
        v=(x.get("probabilityOfPrecipitation") or {}).get("value")
        return int(v) if isinstance(v,(int,float)) and 0<=v<=100 else None
    winds=[n for x in span if (n:=_wind(x.get("windSpeed"))) is not None]
    precip=[n for x in span if (n:=pp(x)) is not None]
    temps=[int(x["temperature"]) for x in span if isinstance(x.get("temperature"),(int,float))]
    at={"temp_f":match.get("temperature"),
        "wind_mph":_wind(match.get("windSpeed")),
        "wind_dir":match.get("windDirection"),
        "precip_chance_pct":pp(match),
        "summary":match.get("shortForecast")}
    during={"temp_f_min":min(temps) if temps else None,
            "wind_mph_max":max(winds) if winds else None,
            "precip_chance_pct_max":max(precip) if precip else None}
    flags=[]
    if at["precip_chance_pct"] is not None and at["precip_chance_pct"]>=50:
        flags.append("PRECIP_50_PLUS")
    if during["wind_mph_max"] is not None and during["wind_mph_max"]>=15:
        flags.append("WIND_15_PLUS")
    return {"at_kickoff":at,"during_game":during,"flags":flags}


def update_one(path: Path, fetch, now=None) -> dict:
    b=json.loads(path.read_text())
    gid=(b.get("game") or {}).get("game_id")
    w=b.get("weather") or {}
    url=w.get("url") or ""
    if not url.startswith("https://api.weather.gov/") or "/forecast/hourly" not in url:
        return {"game_id":gid,"status":"UNAVAILABLE",
                "reason":"no NWS hourly endpoint in board","board_changed":False}
    kickoff=w.get("kickoff_utc")
    if not kickoff:
        return {"game_id":gid,"status":"REFUSED",
                "reason":"no kickoff UTC to align hourly forecasts","board_changed":False}
    try:
        raw=fetch(url)
        periods=raw["properties"]["periods"]
        update=forecast_at_kickoff(periods,kickoff)
    except (OSError,KeyError,TypeError,ValueError,TimeoutError) as ex:
        return {"game_id":gid,"status":"REFUSED",
                "reason":type(ex).__name__+": "+str(ex)[:140],"board_changed":False}
    now=now or utc_now()
    old=w.get("retrieved_utc")
    w.update(update)
    w["status"]="OK"
    w["source"]="US National Weather Service hourly forecast (trigger refreshed)"
    w["retrieved_utc"]=now.isoformat()
    w["refresh_audit"]={"status":"REFRESHED","previous_retrieved_utc":old,
                        "new_retrieved_utc":now.isoformat(),"provider":"NWS",
                        "model_weather_adjustment":"NOT_RECOMPUTED"}
    b["weather"]=w
    b["weather_verdict"]={"level":"info",
                          "headline":"Hourly NWS forecast refreshed. Previous historical rain adjustment not recomputed.",
                          "details":[]}
    path.write_text(json.dumps(b,indent=2)+"\n")
    return {"game_id":gid,"status":"REFRESHED","url":url,
            "retrieved_utc":now.isoformat(),"board_changed":True,
            "kickoff":update["at_kickoff"]}


def fetch_nws(url):
    request=urllib.request.Request(url,headers={
        "User-Agent":"NFLMatchupResearch/0.1 (public analysis; no personal data)",
        "Accept":"application/geo+json"})
    with urllib.request.urlopen(request,timeout=9) as response:
        if response.status!=200:
            raise OSError("NWS HTTP "+str(response.status))
        return json.load(response)


def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument("--slate",required=True,help="Board YYYY-MM-DD date")
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args(argv)
    repo=Path(__file__).resolve().parents[1]
    rows=[]
    for path in sorted((repo/"dashboard"/"data").glob("2026_*.json")):
        try:
            b=json.loads(path.read_text())
        except (ValueError,OSError):
            continue
        if (b.get("game") or {}).get("date")==a.slate:
            rows.append(update_one(path,fetch_nws))
    result={"schema":"sim-v73-nws-refresh/1","slate":a.slate,
            "source":"public NWS; immutable evidence from captured UTC timestamps",
            "games":rows,"refreshed":sum(r["status"]=="REFRESHED" for r in rows),
            "projection_ready":False}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"total":len(rows),"refreshed":result["refreshed"],
                      "not_refreshed":[r["game_id"] for r in rows if r["status"]!="REFRESHED"],
                      "audit":str(a.out)}))
    return 0 if len(rows)==10 else 2


if __name__=="__main__":
    raise SystemExit(main())
