"""Collect the free pregame inputs the evidence producer needs. Anonymous, free sources only.

Pulls nflverse injuries and depth charts and the NFL.com injury page, plus any official
club article that names a starting quarterback. Each file gets a .provenance.json with
the source, time read and hash. A failed pull leaves no file, so the game blocks.

    python -m tools.dual_board_evidence_inputs --season 2026 --week 16 --out DIR \\
        --announcement 2026_16_HOU_PHI,PHI,https://www.philadelphiaeagles.com/news/...
"""
from __future__ import annotations

import argparse
import html
import io
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from phase15.official_inactives import CLUB_SITES
from tools import dual_board_evidence as E
from tools import weekly_snapshot_archive as A

NICK = {v[2].lower(): k for k, v in CLUB_SITES.items()}


SAID = re.compile(r"\b(?:said|announced|confirmed)\b", re.I)


def text_of(page):
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


def parse_nfl_injuries(page, season, week):
    """Teams with no published rows are left out: that means 'not published yet', not 'healthy'."""
    if not re.search(rf"/injuries/league/{season}/reg{week}\b", page, re.I):
        raise ValueError("WRONG_INJURY_PAGE")
    teams, seen = {}, set()
    for block in re.split(r'class="d3-o-section-sub-title"', page)[1:]:
        name = re.search(r"<span>([^<]+)</span>", block)
        team = NICK.get(name.group(1).strip().lower()) if name else None
        if team is None or team in seen:
            raise ValueError("UNKNOWN_OR_REPEATED_TEAM:" + str(name and name.group(1)))
        seen.add(team)
        rows = []
        for tr in re.findall(r"<tr>(.*?)</tr>", block.split("</table>")[0], re.S):
            td = [text_of(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(td) == 5 and td[0]:
                rows.append(dict(zip(("player", "position", "injury", "practice_status", "game_status"), td)))
        if rows:
            teams[team] = rows
    if not seen:
        raise ValueError("NO_TEAMS_ON_PAGE")
    return teams


def club_page(url):
    if not any(url.startswith(v[1] + "/news/") for v in CLUB_SITES.values()) and not url.startswith("https://www.nfl.com/news/"):
        raise ValueError("NOT_AN_OFFICIAL_CLUB_ARTICLE")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research archive)"}), timeout=60) as r:
        if r.url.split("/")[2] != url.split("/")[2]:
            raise ValueError("REDIRECTED_OFF_SITE")
        return r.read(A.LIMIT)


def announcement(game_id, team, url, roster, now, reader=club_page):
    """The passage of an official article saying which of this team's quarterbacks will start."""
    raw = reader(url)
    page = raw.decode("utf-8", "replace")
    published = re.search(r'"datePublished"\s*:\s*"([^"]+)"', page)
    if not published:
        raise ValueError("NO_PUBLISHED_TIME")
    # Related-story teasers at the foot of the page are about other weeks.
    body = re.split(r"\bRelated (?:Content|Links)\b", text_of(page))[0]
    parts = re.split(r"(?<=[a-z\d)”\"][.?!]) (?=[\"“A-Z])", body)
    qbs = roster[roster.team.eq(team) & roster.position.eq("QB") & roster.status.eq("ACT")]
    best = None
    for i, s in enumerate(parts):
        if len(s) > 600 or "Skip to main content" in s or not E.START.search(s) or E.NEGATED.search(s):
            continue
        hits = []
        for q in qbs.itertuples():
            m = re.search(rf"\b{re.escape(q.last_name)}\b[^.]{{0,60}}?" + E.START.pattern, s, re.I)
            if m:
                hits.append((m.end() - m.start(), q))
        if hits:
            q = min(hits, key=lambda h: h[0])[1]
            near = " ".join(parts[i:i + 3])[:700]
            found = {"game_id": game_id, "team": team, "player_id": q.gsis_id, "player": q.full_name, "url": url,
                    "publisher": url.split("/")[2], "published_utc": E.utc(published.group(1)).isoformat(),
                    "observed_utc": now.isoformat(), "html_sha256": E.digest(raw), "quote": near}
            if best and best["player_id"] != found["player_id"]:
                raise ValueError("ARTICLE_NAMES_TWO_STARTERS")
            if best is None or (SAID.search(s) and not SAID.search(best["quote"])):
                best = found  # prefer the sentence that attributes it to the club
    if best is None:
        raise ValueError("NO_STARTER_STATEMENT")
    return best


def collect(season, week, out, announcements=(), repo=A.REPO, fetcher=A.fetch):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log = []

    def put(name, raw, url, publisher, seen, upstream, transform):
        (out / name).write_bytes(raw)
        (out / (name + ".provenance.json")).write_text(json.dumps(
            {"file": name, "source_url": url, "publisher": publisher, "observed_utc": seen.isoformat(), "sha256": E.digest(raw),
             "upstream_sha256": upstream, "transform": transform}, indent=1) + "\n")

    def pull(name, feed, build, publisher, transform):
        for old in (out / name, out / (name + ".provenance.json")):
            old.unlink(missing_ok=True)  # never let last run's file stand in for this one
        url = A.FEEDS[feed][0].format(season=season, week=week)
        try:
            body = fetcher(url)[1]
            seen = datetime.now(timezone.utc).replace(microsecond=0)
            put(name, build(body, seen, url), url, publisher, seen, E.digest(body), transform)
            log.append([name, "OK"])
        except Exception as e:
            log.append([name, f"FAILED {type(e).__name__}: {e}"])

    def frame(d):
        b = io.BytesIO()
        d.reset_index(drop=True).to_parquet(b, index=False)
        return b.getvalue()

    def latest_depth(body, *_):
        d = pd.read_parquet(io.BytesIO(body))
        return frame(d[d.dt.eq(d.dt.max())])

    def this_week(body, *_):
        d = pd.read_parquet(io.BytesIO(body))
        return frame(d[d.season.eq(season) & d.week.eq(week)])

    def nfl_page(body, seen, url):
        return json.dumps({"schema": "nfl-com-injuries/1", "season": season, "week": week, "observed_utc": seen.isoformat(), "source_url": url,
                           "html_sha256": E.digest(body), "teams": parse_nfl_injuries(body.decode("utf-8", "replace"), season, week)}, indent=1).encode()

    pull("injuries_nflverse.parquet", "nflverse_injuries", this_week, "nflverse (CC-BY 4.0)", "rows for the target week only")
    pull("depth_charts_latest.parquet", "nflverse_depth_charts", latest_depth, "nflverse (CC-BY 4.0)", "rows of the newest dt only")
    pull("injuries_nfl_com.json", "nfl_injuries", nfl_page, "NFL.com", "facts parsed from the page; raw page not republished")

    roster, _ = E.pick_snapshot(repo, f"roster_weekly_{season}_pulled_*", 1, datetime.now(timezone.utc))
    roster = roster[roster.week.eq(week)]
    said = []
    for spec in announcements:
        gid, team, url = spec.split(",", 2)
        try:
            said.append(announcement(gid, team, url, roster, datetime.now(timezone.utc).replace(microsecond=0)))
            log.append([url, "OK " + said[-1]["player"]])
        except Exception as e:
            log.append([url, f"FAILED {type(e).__name__}: {e}"])
    seen = datetime.now(timezone.utc).replace(microsecond=0)
    raw = json.dumps({"schema": "official-qb-announcements/1", "announcements": said}, indent=1).encode()
    put("qb_announcements.json", raw, "https://www.nfl.com/teams/", "official club sites; address of each article is in the file", seen, None, "one quoted passage per article")
    return log


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--announcement", action="append", default=[], metavar="GAME,TEAM,URL")
    a = ap.parse_args(argv)
    log = collect(a.season, a.week, a.out, a.announcement)
    for x in log:
        print(*x)
    return 0 if all(x[1].startswith("OK") for x in log) else 4


if __name__ == "__main__":
    raise SystemExit(main())
