"""Polymarket US prices for NFL games: public, free, no account. Read only: this file cannot place an order.

    python -m pregame.polymarket now   --season 2026 --week 16              # save today's prices for the coming games
    python -m pregame.polymarket close --season 2026 --week 15 [--out DIR]  # last price before kickoff for finished games

Covers what the owner bets: passing, rushing, receiving and combined yards, receptions, touchdowns, first half winner,
spreads, totals, and every alternate line. A price of 0.40 means a 40 cent ticket that pays $1.

  yes / no   what each side costs right now (the ask). They add to more than 1; the extra is the gap between buyers and sellers.
  fee        coefficient c. Buying at price p costs another c * p * (1 - p), so about 2.75 cents on a 50 cent ticket at 0.11.
  "30+" is 30 or more, so it equals an over of 29.5 (`line` here is already the .5 number).

Prices are stored with the time they were read, never overwritten, and never used by a projection. Limit is 20 requests a
second; this stays under 15.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://gateway.polymarket.us/v1/"
STORE = ROOT / "data" / "lines" / "polymarket"
TEAM = {"LA": "lar"}
PLAYER = {"football_player_passing_yards": "passing_yards", "football_player_rushing_yards": "rushing_yards", "football_player_receiving_yards": "receiving_yards",
          "football_player_scrimmage_yards": "rush_rec_yards", "football_player_receptions": "receptions", "football_player_touchdowns": "touchdowns",
          "football_player_rushing_attempts": "rush_attempts", "football_player_passing_attempts": "pass_attempts"}
GAME = {"football_team_full_game_winner": "moneyline", "football_team_full_game_spread": "spread", "football_team_full_game_total": "total",
        "football_team_first_half_winner": "1h_winner", "football_team_first_half_spread": "1h_spread", "football_game_first_half_total": "1h_total"}
FIELDS = ["game_id", "market", "player", "line", "title", "yes", "no", "fee", "price_utc", "result", "slug"]
_gate, _last = threading.Lock(), [0.0]


def get(path: str, tries: int = 4) -> dict:
    for n in range(tries):
        with _gate:                                  # one request at a time leaves, 0.07 s apart, whatever the thread count
            time.sleep(max(0.0, _last[0] + 0.07 - time.monotonic()))
            _last[0] = time.monotonic()
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "nfl-research/1"})
            return json.load(urllib.request.urlopen(req, timeout=20))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            if n == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
        time.sleep(2 ** n)
    return {}


def slug(g: dict) -> str:
    return "nfl-{}-{}-{}".format(*(TEAM.get(g[k], g[k].lower()) for k in ("away_team", "home_team")), g["gameday"])


def kickoff(g: dict) -> datetime:
    return datetime.fromisoformat(f"{g['gameday']}T{g['gametime']}").replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)


def rows_of(game_id: str, event: dict, at: str) -> list[dict]:
    out = []
    for m in event.get("markets") or []:
        kind = m.get("sportsMarketType")
        market = PLAYER.get(kind) or GAME.get(kind)
        side = {bool(s.get("long")): s for s in m.get("marketSides") or []}
        if not market or not side.get(True):
            continue
        ask = lambda s: float(s["quote"]["value"]) if s and s.get("quote") else None
        line, who = m.get("line"), None
        if kind in PLAYER:
            hit = re.match(r"(.+?) (\d+)\+ ", m.get("title") or "")
            if not hit:
                continue
            who, line = hit[1], int(hit[2]) - 0.5
        done = m.get("status") == "MARKET_STATUS_RESOLVED" and side[True].get("price") in ("0", "1")
        # A spread's title can name the other team ("Eagles win by over 3.5" on the Texans +3.5 ticket), so say whose ticket "yes" is.
        team, says = (side[True].get("team") or {}).get("name"), side[True].get("description")
        label = f"{team} {says}" if market in ("spread", "1h_spread") else f"{says} to win" if market == "moneyline" else m.get("title")
        if market in ("spread", "1h_spread"):
            line = float(says)
        out.append({"game_id": game_id, "market": market, "player": who, "line": line, "title": label, "yes": ask(side[True]), "no": ask(side.get(False)),
                    "fee": m.get("feeCoefficient"), "price_utc": at, "result": ("yes" if side[True]["price"] == "1" else "no") if done else None, "slug": m["slug"]})
    return out


def last_before(slug_: str, kick: datetime) -> tuple | None:
    """(yes, no, time) of the last stored price in the 20 minutes before kickoff. None when there was none."""
    end = int(kick.timestamp())
    h = get(f"price-history?symbol={slug_}&timestamp.startTimestamp={end - 1200}&timestamp.endTimestamp={end}&fidelity=1").get("history") or []
    h = [x for x in h if x["timestamp"] < end and x.get("longPrice") and x.get("shortPrice")]
    if not h:
        return None
    x = max(h, key=lambda x: x["timestamp"])
    return x["longPrice"], x["shortPrice"], datetime.fromtimestamp(x["timestamp"], timezone.utc).isoformat(timespec="seconds")


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    with gzip.open(part, "wt", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    part.replace(path)


def schedule(season: int, week: int | None) -> list[dict]:
    f = sorted((ROOT / "data/historical/nflverse").glob(f"games_{season}_pulled_*.csv"))[-1]
    return [r for r in csv.DictReader(f.open()) if week is None or int(r["week"]) == week]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["now", "close"])
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--week", type=int)
    ap.add_argument("--game")
    ap.add_argument("--out", type=Path, default=STORE)
    a = ap.parse_args(argv)
    now = datetime.now(timezone.utc)
    games = [g for g in schedule(a.season, a.week) if (not a.game or g["game_id"] == a.game) and (kickoff(g) > now) == (a.cmd == "now")]
    for g in reversed(games) if a.cmd == "close" else games:
        gid, at = g["game_id"], datetime.now(timezone.utc)
        path = a.out / gid / ("close.csv.gz" if a.cmd == "close" else f"{at:%Y%m%dT%H%MZ}.csv.gz")
        if path.exists():
            continue
        rows = rows_of(gid, get(f"events/slug/{slug(g)}").get("event") or {}, at.isoformat(timespec="seconds"))
        if a.cmd == "close":
            rows, kick = [r for r in rows if r["result"]], kickoff(g)
            with ThreadPoolExecutor(10) as pool:
                got = list(pool.map(lambda r: last_before(r["slug"], kick), rows))
            rows = [r | {"yes": p[0], "no": p[1], "price_utc": p[2]} for r, p in zip(rows, got) if p]
        if not rows:
            print(gid, "nothing found", flush=True)
            continue
        write(path, rows)
        print(gid, len(rows), "prices", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
