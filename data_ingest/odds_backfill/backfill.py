"""Backfill timestamped NFL game-line history from The Odds API historical endpoint (paid plans only).

Runs inside GitHub Actions, where the real ODDS_API_KEY secret exists. The key is never printed or saved.
Raw responses are written once to data/odds_history/raw/oddsapi_historical/<snapshot>.json.gz and never
overwritten, so a re-run resumes without spending credits twice.

Snapshots per week (2026 season, kickoffs from data/historical/nflverse/games.csv, refreshed by the caller):
  early   Tuesday 16:00 UTC before the week's first game (closest the API keeps to the opening market)
  mid     Thursday 16:00 UTC and Saturday 16:00 UTC
  pre90   each kickoff slot minus 90 minutes (around official inactives)
  close   each kickoff slot minus 10 minutes
Cost: 10 credits x markets x ceil(bookmakers / 10) per snapshot (3 markets, 10 bookmakers -> 30).

  python -m data_ingest.odds_backfill.backfill --probe                  # free quota check + 1-credit access test
  python -m data_ingest.odds_backfill.backfill --plan --weeks 1-11      # list snapshots and the cost, spends 0
  python -m data_ingest.odds_backfill.backfill --run --weeks 1-11 --reserve 1500
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "odds_history" / "raw" / "oddsapi_historical"
GAMES = ROOT / "data" / "historical" / "nflverse" / "games.csv"
API = "https://api.the-odds-api.com/v4"
SPORT = "americanfootball_nfl"
MARKETS = ("h2h", "spreads", "totals")
BOOKMAKERS = ("pinnacle", "fanduel", "draftkings", "williamhill_us", "betmgm", "betrivers", "bovada",
              "betonlineag", "lowvig", "fanatics")
ET = ZoneInfo("America/New_York")


def _key() -> str:
    k = os.environ.get("ODDS_API_KEY", "")
    if len(k) < 20:
        sys.exit("ODDS_API_KEY missing or a placeholder; run this in GitHub Actions with the repository secret")
    return k


def _get(path: str, **params):
    q = urllib.parse.urlencode({"apiKey": _key(), **params})
    req = urllib.request.Request(f"{API}{path}?{q}", headers={"User-Agent": "nfl-matchup-database-backfill"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            h = {k.lower(): v for k, v in r.headers.items()}
            return r.status, json.loads(body), h
    except urllib.error.HTTPError as e:
        h = {k.lower(): v for k, v in (e.headers or {}).items()}
        try:
            body = json.loads(e.read() or b"{}")
        except Exception:
            body = {}
        return e.code, body, h


def _quota(h) -> dict:
    return {k: h.get(f"x-requests-{k}") for k in ("remaining", "used", "last")}


def cost_per_snapshot() -> int:
    return 10 * len(MARKETS) * math.ceil(len(BOOKMAKERS) / 10)


def kickoffs(weeks: list[int], season: int = 2026) -> dict[int, list[datetime]]:
    import csv
    out: dict[int, set] = {}
    with open(GAMES, newline="") as f:
        for r in csv.DictReader(f):
            if int(r["season"]) != season or r["game_type"] != "REG" or int(r["week"]) not in weeks:
                continue
            if not r["gameday"] or not r["gametime"]:
                continue
            ko = datetime.fromisoformat(f"{r['gameday']}T{r['gametime']}").replace(tzinfo=ET).astimezone(timezone.utc)
            out.setdefault(int(r["week"]), set()).add(ko)
    return {w: sorted(v) for w, v in out.items()}


def plan(weeks: list[int], season: int = 2026) -> list[dict]:
    snaps: dict[datetime, dict] = {}
    for w, kos in sorted(kickoffs(weeks, season).items()):
        first = kos[0]
        # Tuesday 16:00 UTC on or before the first kickoff's week (first game is usually Thursday)
        tue = (first - timedelta(days=(first.weekday() - 1) % 7)).replace(hour=16, minute=0, second=0, microsecond=0)
        if tue >= first:
            tue -= timedelta(days=7)
        thu = tue + timedelta(days=2)
        sat = tue + timedelta(days=4)
        for label, t in (("early", tue), ("mid_thu", thu), ("mid_sat", sat)):
            if t < first - timedelta(minutes=90):
                snaps.setdefault(t, {"week": w, "labels": set()})["labels"].add(label)
        for ko in kos:
            for label, t in (("pre90", ko - timedelta(minutes=90)), ("close", ko - timedelta(minutes=10))):
                snaps.setdefault(t, {"week": w, "labels": set()})["labels"].add(label)
    return [{"t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "week": v["week"], "labels": sorted(v["labels"])}
            for t, v in sorted(snaps.items())]


def raw_path(t: str) -> Path:
    return RAW / f"{t.replace(':', '').replace('-', '')}.json.gz"


def probe() -> dict:
    st, body, h = _get(f"/sports", all="false")
    out = {"sports_status": st, "quota": _quota(h)}
    st2, body2, h2 = _get(f"/historical/sports/{SPORT}/events", date="2026-11-01T16:00:00Z")
    out["historical_events_status"] = st2
    out["historical_message"] = body2.get("message") if isinstance(body2, dict) else None
    out["historical_events"] = len(body2.get("data", [])) if isinstance(body2, dict) else None
    out["quota_after"] = _quota(h2)
    return out


def run(snaps: list[dict], reserve: int, max_credits: int | None) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    c = cost_per_snapshot()
    st, _, h = _get("/sports", all="false")
    remaining = int(float(_quota(h)["remaining"] or 0))
    spent, done, skipped, errors = 0, 0, 0, []
    for s in snaps:
        p = raw_path(s["t"])
        if p.exists():
            skipped += 1
            continue
        if remaining - c < reserve or (max_credits is not None and spent + c > max_credits):
            errors.append({"t": s["t"], "stop": f"budget: remaining {remaining}, reserve {reserve}, spent {spent}"})
            break
        st, body, h = _get(f"/historical/sports/{SPORT}/odds", date=s["t"], markets=",".join(MARKETS),
                           bookmakers=",".join(BOOKMAKERS), oddsFormat="american", dateFormat="iso")
        q = _quota(h)
        if q["remaining"] is not None:
            remaining = int(float(q["remaining"]))
        if st != 200:
            errors.append({"t": s["t"], "status": st, "message": body.get("message") if isinstance(body, dict) else None})
            if st in (401, 403, 429):
                break
            continue
        spent += int(float(q["last"] or c))
        rec = {"requested_utc": s["t"], "week": s["week"], "labels": s["labels"],
               "fetched_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "source": "the-odds-api historical v4", "markets": MARKETS, "bookmakers": BOOKMAKERS, "response": body}
        with gzip.open(p, "wt") as f:
            json.dump(rec, f, separators=(",", ":"))
        done += 1
    summary = {"fetched": done, "already_saved": skipped, "credits_spent": spent, "remaining": remaining,
               "errors": errors, "finished_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    (RAW / "_last_run.json").write_text(json.dumps(summary, indent=2))
    return summary


def _weeks(s: str) -> list[int]:
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--weeks", default="1-11")
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--reserve", type=int, default=1500, help="never go below this many credits")
    ap.add_argument("--max-credits", type=int, default=None)
    a = ap.parse_args(argv)
    snaps = plan(_weeks(a.weeks), a.season)
    if a.plan or not (a.probe or a.run):
        todo = [s for s in snaps if not raw_path(s["t"]).exists()]
        print(json.dumps({"snapshots": len(snaps), "to_fetch": len(todo), "cost_each": cost_per_snapshot(),
                          "cost_total": len(todo) * cost_per_snapshot(), "first": snaps[:3], "last": snaps[-2:]}, indent=2))
    if a.probe:
        print(json.dumps(probe(), indent=2))
    if a.run:
        print(json.dumps(run(snaps, a.reserve, a.max_credits), indent=2))


if __name__ == "__main__":
    main()
