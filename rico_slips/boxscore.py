"""Fetch actual player stats (and first-half TD scorers) from ESPN's public summary JSON.

Raw JSON is cached under rico_slips/data/boxscores/<date>/<event>.json and never overwritten
unless --refresh is passed for games that were not final when cached.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "data" / "boxscores"
SB = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={date}"
SUM = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={eid}"
ESPN_TO_REPO = {"WSH": "WAS", "LAR": "LA"}


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s.lower())
    return re.sub(r"[^a-z]", "", s)


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "nfl-research-client"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def game_key(event: dict) -> str:
    comp = event["competitions"][0]["competitors"]
    home = next(c for c in comp if c["homeAway"] == "home")["team"]["abbreviation"]
    away = next(c for c in comp if c["homeAway"] == "away")["team"]["abbreviation"]
    return f"{ESPN_TO_REPO.get(away, away)}_{ESPN_TO_REPO.get(home, home)}"


def fetch_day(date: str, refresh: bool = False) -> dict[str, dict]:
    """Return {AWAY_HOME: summary_json} for every game on date (YYYYMMDD)."""
    d = CACHE / date
    d.mkdir(parents=True, exist_ok=True)
    sb = _get(SB.format(date=date))
    out = {}
    for ev in sb.get("events", []):
        key = game_key(ev)
        status = ev["status"]["type"]["name"]
        path = d / f"{key}.json"
        cached = json.loads(path.read_text()) if path.exists() else None
        if cached and (cached.get("_status") == "STATUS_FINAL" or not refresh):
            out[key] = cached
            continue
        if status == "STATUS_SCHEDULED":
            continue
        js = _get(SUM.format(eid=ev["id"]))
        js["_status"] = status
        path.write_text(json.dumps(js))
        out[key] = js
    return out


def player_stats(summary: dict) -> dict[str, dict]:
    """norm_name -> stats dict (receptions, rec_yds, rush_yds, pass_yds, td, td_1h, team)."""
    stats: dict[str, dict] = {}

    def rec(name, team):
        return stats.setdefault(norm_name(name), {"name": name, "team": team, "receptions": 0, "rec_yds": 0,
                                                  "rush_yds": 0, "pass_yds": 0, "rush_td": 0, "rec_td": 0,
                                                  "td_1h": 0, "played": True})

    for tb in summary.get("boxscore", {}).get("players", []):
        team = ESPN_TO_REPO.get(tb["team"]["abbreviation"], tb["team"]["abbreviation"])
        for grp in tb.get("statistics", []):
            keys = grp.get("keys", [])
            for a in grp.get("athletes", []):
                vals = dict(zip(keys, a.get("stats", [])))
                r = rec(a["athlete"]["displayName"], team)

                def num(k):
                    try:
                        return float(vals.get(k, 0) or 0)
                    except ValueError:
                        return 0.0
                if grp["name"] == "passing":
                    r["pass_yds"] = num("passingYards")
                elif grp["name"] == "rushing":
                    r["rush_yds"] = num("rushingYards")
                    r["rush_td"] = num("rushingTouchdowns")
                elif grp["name"] == "receiving":
                    r["receptions"] = num("receptions")
                    r["rec_yds"] = num("receivingYards")
                    r["rec_td"] = num("receivingTouchdowns")
    for sp in summary.get("scoringPlays", []):
        if sp.get("scoringType", {}).get("abbreviation") != "TD" or sp["period"]["number"] > 2:
            continue
        m = re.match(r"^(.+?)\s+\d+\s+Yd", sp.get("text", ""))
        if m:
            k = norm_name(m.group(1))
            if k in stats:
                stats[k]["td_1h"] += 1
    for r in stats.values():
        r["td"] = r["rush_td"] + r["rec_td"]
        r["rush_rec_yds"] = r["rush_yds"] + r["rec_yds"]
    return stats


def final_flags(games: dict[str, dict]) -> dict[str, bool]:
    return {k: v.get("_status") == "STATUS_FINAL" for k, v in games.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    g = fetch_day(a.date, a.refresh)
    for k, v in g.items():
        print(k, v.get("_status"), len(player_stats(v)))
