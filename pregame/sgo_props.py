"""SportsGameOdds pull: DraftKings, BetMGM, FanDuel and Caesars NFL player props, alt ladders and TD prices.

    SPORTSGAMEODDS_API_KEY=... python -m pregame.sgo_props

Licensed API (https://sportsgameodds.com, free "Amateur" key: 2,500 objects a month, 10 requests a minute). One pull
asks for upcoming NFL events with open odds and alt lines, a page at a time, and writes:
  pregame/direct_lines/sgo/raw/<stamp>_p<n>.json.gz   exact response bodies (write-once, hashed in the summary)
  pregame/direct_lines/sgo/<game_id>.json             parsed rows for the books we care about (latest pull)
  pregame/direct_lines/sgo/latest.json                summary: events, rows per book/market, quota headers
  pregame/direct_lines/first_seen.csv                 first pull that saw each (game, book, market), shared log
Without a key it prints a notice and exits 0, so the schedule can run before the key exists.
The parser follows the documented odds format (oddID = statID-statEntityID-periodID-betTypeID-sideID, per-book
prices under byBookmaker). Anything it cannot place is still in the raw body.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pregame" / "direct_lines" / "sgo"
BASE = "https://api.sportsgameodds.com/v2/events"
BOOKS = {"draftkings", "betmgm", "fanduel", "caesars", "williamhill"}
# SportsGameOdds statID -> our market name (the names odds_history already uses)
STAT = {"receiving_yards": "receiving_yards", "rushing_yards": "rushing_yards",
        "receiving_receptions": "receptions", "rushing+receiving_yards": "rush_rec_yards",
        "passing_yards": "passing_yards", "receiving_rushing_yards": "rush_rec_yards",
        "rushing_receiving_yards": "rush_rec_yards", "touchdowns": "anytime_td",
        "receiving_touchdowns": "receiving_tds", "rushing_touchdowns": "rushing_tds"}
TEAM_FIX = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}
MAX_PAGES = 6
WINDOW_DAYS = 9      # only games starting within 9 days: keeps the free plan's 2,500 objects a month in budget
PAUSE = 7.0          # free plan: 10 requests a minute


def _get(url, key):
    req = urllib.request.Request(url, headers={"X-Api-Key": key, "Accept": "application/json",
                                               "User-Agent": "nfl-matchup-database"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(), {k.lower(): v for k, v in r.headers.items()}


def american(x):
    try:
        return int(float(str(x).replace("+", "")))
    except (TypeError, ValueError):
        return None


def _abbr(team: dict) -> str | None:
    names = (team or {}).get("names") or {}
    a = names.get("short") or names.get("abbreviation") or (team or {}).get("abbreviation")
    return TEAM_FIX.get(a, a) if a else None


def game_ids() -> dict:
    """(away, home) -> nflverse game_id for unplayed games, from the schedule file in the repo."""
    import csv
    ids = {}
    f = ROOT / "data" / "historical" / "nflverse" / "games.csv"
    if f.exists():
        with f.open() as fh:
            rows = list(csv.DictReader(fh))
        season = max(int(r["season"]) for r in rows)
        for r in rows:
            if int(r["season"]) == season and not r.get("home_score"):
                ids.setdefault((r["away_team"], r["home_team"]), r["game_id"])
    return ids


def parse_event(ev: dict) -> list[dict]:
    rows = []
    players = ev.get("players") or {}
    for oid, o in (ev.get("odds") or {}).items():
        stat = o.get("statID")
        market = STAT.get(stat)
        ent = o.get("statEntityID") or ""
        if not market or o.get("periodID") != "game" or ent in ("home", "away", "all"):
            continue
        bet, side = o.get("betTypeID"), o.get("sideID")
        if bet not in ("ou", "yn") or (bet == "yn" and stat != "touchdowns"):
            continue
        pname = (players.get(ent) or {}).get("name") or ent
        for book, b in (o.get("byBookmaker") or {}).items():
            if book not in BOOKS or not isinstance(b, dict):
                continue
            entries = [b] + [dict(x, alt=True) for x in (b.get("altLines") or []) if isinstance(x, dict)]
            for x in entries:
                if x.get("available") is False:
                    continue
                line = x.get("overUnder")
                try:
                    line = float(line) if line is not None else (0.5 if bet == "yn" else None)
                except ValueError:
                    line = None
                mk = market
                if market == "anytime_td" and line is not None and line >= 1.5:
                    mk = "td_2plus"
                rows.append({"book": "caesars" if book == "williamhill" else book, "market": mk, "player": pname,
                             "player_sgo_id": ent, "side": {"over": "Over", "under": "Under", "yes": "Over",
                                                            "no": "Under"}.get(side, side),
                             "line": line, "american": american(x.get("odds")), "alt": bool(x.get("alt")),
                             "odd_id": oid, "book_updated": x.get("lastUpdatedAt")})
    return rows


def log_first_seen(per_game: dict, now: str) -> None:
    import csv
    path = ROOT / "pregame" / "direct_lines" / "first_seen.csv"
    have = set()
    if path.exists():
        with path.open() as f:
            have = {(r["game_id"], r["book"], r["market"]) for r in csv.DictReader(f)}
    new = sorted({(g, r["book"], r["market"] + ("_alt" if r["alt"] else "")) for g, rows in per_game.items() for r in rows}
                 - have)
    if not new:
        return
    first = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if first:
            w.writerow(["game_id", "book", "market", "first_seen_utc"])
        for g, b, m in new:
            w.writerow([g, f"{b} (sgo)", m, now])


def main() -> int:
    key = os.environ.get("SPORTSGAMEODDS_API_KEY", "").strip()
    if not key:
        print("sgo_props: SPORTSGAMEODDS_API_KEY not set; nothing pulled")
        return 0
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    stamp = now.replace(":", "").replace("-", "")[:15] + "Z"
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    params = {"leagueID": "NFL", "oddsAvailable": "true", "includeAltLines": "true", "includeOpenCloseOdds": "true",
              "bookmakerID": ",".join(sorted(BOOKS)), "limit": "10",
              "startsBefore": (datetime.now(timezone.utc) + timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    events, fetch, cursor, quota = [], [], None, {}
    for page in range(MAX_PAGES):
        q = dict(params, **({"cursor": cursor} if cursor else {}))
        url = f"{BASE}?{urllib.parse.urlencode(q)}"
        try:
            body, hdr = _get(url, key)
        except Exception as e:  # noqa: BLE001 - recorded, never filled in
            fetch.append({"page": page, "error": f"{type(e).__name__}: {e}"[:200]})
            break
        f = OUT / "raw" / f"{stamp}_p{page}.json.gz"
        f.write_bytes(gzip.compress(body, mtime=0))
        fetch.append({"page": page, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                      "file": str(f.relative_to(ROOT))})
        quota = {k: v for k, v in hdr.items() if "ratelimit" in k or "quota" in k or "remaining" in k}
        doc = json.loads(body)
        events += doc.get("data") or []
        cursor = doc.get("nextCursor")
        if not cursor:
            break
        time.sleep(PAUSE)
    ids = game_ids()
    per_game, unmatched = {}, []
    for ev in events:
        teams = ev.get("teams") or {}
        away, home = _abbr(teams.get("away")), _abbr(teams.get("home"))
        gid = ids.get((away, home))
        if not gid:
            unmatched.append(f"{away}@{home}")
            continue
        per_game.setdefault(gid, []).extend(parse_event(ev))
    for gid, rows in per_game.items():
        (OUT / f"{gid}.json").write_text(json.dumps({"game_id": gid, "retrieved_utc": now,
                                                     "source": "SportsGameOdds API", "rows": rows}, indent=1) + "\n")
    summary = {"retrieved_utc": now, "events": len(events), "games_matched": len(per_game), "unmatched": unmatched,
               "quota_headers": quota, "fetch": fetch, "rows": {}}
    for gid, rows in per_game.items():
        for r in rows:
            k = f"{r['book']}|{r['market']}{'|alt' if r['alt'] else ''}"
            summary["rows"][k] = summary["rows"].get(k, 0) + 1
    (OUT / "latest.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    log_first_seen(per_game, now)
    print(f"sgo_props: {len(events)} events, {len(per_game)} games matched, "
          f"{sum(len(r) for r in per_game.values())} rows; quota {quota}")
    for k, v in sorted(summary["rows"].items()):
        print(f"  {k}: {v}")
    return 0 if events or not fetch or "error" not in fetch[-1] else 3


if __name__ == "__main__":
    sys.exit(main())
