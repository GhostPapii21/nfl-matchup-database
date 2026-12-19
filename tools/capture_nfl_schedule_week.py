"""Write an offline NFL.com week schedule capture in the format sunday/kickoff.py treats as authoritative.

    curl -sS -A "Mozilla/5.0" -o /tmp/week.html https://www.nfl.com/schedules/2026/by-week/week-15
    python tools/capture_nfl_schedule_week.py /tmp/week.html 2026 15 "$(date -u +%Y-%m-%dT%H:%M:%S+00:00)" \
        > data/schedule/nfl_official_schedule_2026_15.json

Each game's kickoff is the first ``dateTime`` after its /games/<away>-at-<home>-<season>-reg-<week> link.
Check the result against data/historical/nflverse/games_*.csv before committing.
"""
import datetime as dt
import hashlib
import json
import re
import sys

NICK = {"49ers": "SF", "chargers": "LAC", "bears": "CHI", "bills": "BUF", "bengals": "CIN", "panthers": "CAR",
        "broncos": "DEN", "raiders": "LV", "browns": "CLE", "giants": "NYG", "colts": "IND", "titans": "TEN",
        "cowboys": "DAL", "rams": "LA", "dolphins": "MIA", "packers": "GB", "falcons": "ATL", "commanders": "WAS",
        "jaguars": "JAX", "texans": "HOU", "jets": "NYJ", "cardinals": "ARI", "lions": "DET", "vikings": "MIN",
        "patriots": "NE", "chiefs": "KC", "ravens": "BAL", "steelers": "PIT", "saints": "NO", "buccaneers": "TB",
        "seahawks": "SEA", "eagles": "PHI"}


def capture(raw: bytes, season: int, week: int, retrieved: str) -> dict:
    h = raw.decode("utf-8", "ignore")
    games = {}
    for m in re.finditer(rf"/games/([a-z0-9]+)-at-([a-z0-9]+)-{season}-reg-{week}\b", h):
        t = re.findall(r'dateTime="([^"]+)"', h[m.start():m.start() + 20000])
        if t:
            gid = f"{season}_{week:02d}_{NICK[m.group(1)]}_{NICK[m.group(2)]}"
            games.setdefault(gid, dt.datetime.fromisoformat(t[0].replace("Z", "+00:00")).isoformat())
    return {"as_of": retrieved, "capture_count": 1, "games": dict(sorted(games.items())), "retrieved_utc": retrieved,
            "season": season, "source": f"https://www.nfl.com/schedules/{season}/by-week/week-{week}",
            "source_bytes": len(raw), "source_sha256": hashlib.sha256(raw).hexdigest(), "week": week}


if __name__ == "__main__":
    path, season, week, retrieved = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    print(json.dumps(capture(open(path, "rb").read(), season, week, retrieved), indent=2))
