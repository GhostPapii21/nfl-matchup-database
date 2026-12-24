"""Keep a dated copy of free weekly feeds that overwrite themselves (research only).

Files are never replaced. A failed fetch is logged as FAILED and an older copy is never
passed off as new. Feeds whose terms do not allow republishing keep their raw bytes in
_private/ (git-ignored); only the hash and clock go in the public manifest. No API keys,
no paid hosts.

    python -m tools.weekly_snapshot_archive --season 2026 --week 16 [--feeds nfl_injuries,weather] [--dry-run]
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[1]
ET = ZoneInfo("America/New_York")
LIMIT = 40_000_000
BOOKS = ("fanduel", "draftkings", "pinnacle", "betmgm")
HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com", "www.nfl.com",
         "www.sharpfootballanalysis.com", "sumersports.com", "site.api.espn.com", "www.espn.com"}
NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download/"
CC = "CC-BY 4.0 (nflverse)"
PRIVATE = "Site terms restrict republishing; raw copy stays private"
# feed: (url or None for a local extract, extension, license, may the raw bytes be committed?)
FEEDS = {
    "nflverse_injuries": (NFLVERSE + "injuries/injuries_{season}.parquet", "parquet", CC, True),
    "nflverse_depth_charts": (NFLVERSE + "depth_charts/depth_charts_{season}.parquet", "parquet", CC, True),
    "nflverse_rosters": (NFLVERSE + "weekly_rosters/roster_weekly_{season}.parquet", "parquet", CC, True),
    "nflverse_ftn_charting": (NFLVERSE + "ftn_charting/ftn_charting_{season}.parquet", "parquet", "CC-BY-SA 4.0 (FTN via nflverse)", True),
    "nfl_injuries": ("https://www.nfl.com/injuries/league/{season}/reg{week}", "html", PRIVATE, False),
    "sharp_coverage": ("https://www.sharpfootballanalysis.com/stats-nfl/nfl-coverage-schemes/", "html", PRIVATE, False),
    "sumer_offense_personnel": ("https://sumersports.com/teams/offensive/personnel-tendency/", "html", PRIVATE, False),
    "sumer_defense_personnel": ("https://sumersports.com/teams/defensive/personnel-tendency/", "html", PRIVATE, False),
    "espn_injuries": ("https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries", "json", PRIVATE, False),
    "espn_win_rates": ("", "html", PRIVATE, False),  # the article address changes; pass --url espn_win_rates=https://...
    "weather": (None, "json", "US National Weather Service, public domain", True),
    "book_lines": (None, "json", "Prices already stored in pregame/packets", False),
}


def allowed(url):
    link = urlsplit(url)
    if link.scheme != "https" or link.hostname not in HOSTS or link.username or link.port not in (None, 443):
        raise ValueError("HOST_NOT_ALLOWED:" + str(link.hostname))
    return url


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    """(status, body, Last-Modified). Anonymous GET only."""
    req = urllib.request.Request(allowed(url), headers={"User-Agent": "Mozilla/5.0 (research archive)"})
    with urllib.request.build_opener(_Redirects).open(req, timeout=60) as r:
        body = r.read(LIMIT + 1)
        if len(body) > LIMIT:
            raise ValueError("TOO_LARGE")
        return r.status, body, r.headers.get("Last-Modified")


def local_extract(feed, season, week, repo):
    """Weather or approved-book lines from packets already on disk, with their own clocks."""
    games = {}
    for p in sorted(Path(repo, "pregame/packets").glob(f"{season}_{week:02d}_*/packet.json")):
        d = json.loads(p.read_bytes())
        if feed == "weather":
            games[d["game"]["game_id"]] = d.get("weather")
            continue
        markets = {}
        for name, m in ((d.get("books") or {}).get("markets") or {}).items():
            if isinstance(m, dict) and isinstance(m.get("books"), dict):
                kept = {b: v for b, v in m["books"].items() if b in BOOKS}
                if kept:
                    markets[name] = {"sides": m.get("sides"), "books": kept}
        games[d["game"]["game_id"]] = {"retrieved_utc": (d.get("books") or {}).get("retrieved_utc"), "markets": markets}
    if not games:
        raise ValueError("NO_LOCAL_PACKETS")
    return json.dumps(games, sort_keys=True).encode()


def archive(season, week, *, feeds=None, root=None, repo=REPO, urls=None, fetcher=fetch, now=None, dry_run=False):
    root = Path(root or REPO / "data/weekly_snapshots")
    log = root / "manifest.jsonl"
    past = [json.loads(x) for x in log.read_text().splitlines()] if log.is_file() else []
    rows = []
    for feed in feeds or FEEDS:
        url, ext, terms, public = FEEDS[feed]
        url = (urls or {}).get(feed, url)
        url = url.format(season=season, week=week) if url else url
        at = now or datetime.now(timezone.utc)
        row = {"feed": feed, "season": season, "week": week, "url": url, "fetched_utc": at.isoformat(timespec="seconds"),
               "fetched_et": at.astimezone(ET).isoformat(timespec="seconds"), "license": terms, "redistributable": public,
               "stored": False, "sha256": None, "bytes": None, "last_modified": None}
        rows.append(row)
        if url == "":
            row["status"] = "URL_NOT_CONFIGURED"
        elif dry_run:
            row["status"] = "DRY_RUN"
        else:
            try:
                if url is None:
                    body = local_extract(feed, season, week, repo)
                else:
                    code, body, row["last_modified"] = fetcher(allowed(url))
                    if code != 200 or not body:
                        raise ValueError(f"HTTP_{code}")
                sha = hashlib.sha256(body).hexdigest()
                row.update(sha256=sha, bytes=len(body), status="OK")
                old = next((p for p in reversed(past) if p["feed"] == feed and p.get("path")), None)
                if old and old["sha256"] == sha:
                    row["unchanged_since"] = old["fetched_utc"]
                else:
                    path = Path(*(() if public else ("_private",)), str(season), f"wk{week:02d}", feed, f"{at:%Y%m%dT%H%M%SZ}_{sha[:12]}.{ext}.gz")
                    (root / path).parent.mkdir(parents=True, exist_ok=True)
                    with (root / path).open("xb") as f:  # never overwrite
                        f.write(gzip.compress(body, mtime=0))
                    row.update(stored=True, path=path.as_posix())
            except Exception as e:  # recorded, never hidden
                row.update(status="FAILED", error=f"{type(e).__name__}: {e}"[:200])
        if not dry_run:
            root.mkdir(parents=True, exist_ok=True)
            with log.open("a") as f:
                f.write(json.dumps(row, sort_keys=True) + "\n")
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--feeds", type=lambda s: s.split(","))
    ap.add_argument("--root")
    ap.add_argument("--url", action="append", default=[], metavar="FEED=URL")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    rows = archive(a.season, a.week, feeds=a.feeds, root=a.root, urls=dict(x.split("=", 1) for x in a.url), dry_run=a.dry_run)
    for r in rows:
        print(r["feed"], r["status"], r["bytes"], "stored" if r["stored"] else r.get("unchanged_since", r.get("error", "")))
    return 0 if all(r["status"] in ("OK", "DRY_RUN", "URL_NOT_CONFIGURED") for r in rows) else 4


if __name__ == "__main__":
    raise SystemExit(main())
