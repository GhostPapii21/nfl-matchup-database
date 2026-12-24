"""Refresh the public Next Gen Stats files: nflverse weekly stats, and an index of the public NGS charts.

    python -m tools.refresh_ngs stats  --through-week 15 --pbp <2026 play-by-play parquet>
    python -m tools.refresh_ngs charts --through-week 15 --pbp <...> --roster <2026 weekly roster parquet>
    python -m tools.refresh_ngs coverage
    python -m tools.refresh_ngs verify

stats   downloads ngs_{passing,receiving,rushing} from the nflverse release. It writes data/ngs/nflverse_ngs_raw/*.csv.gz and
        a dated parquet beside the older pulls, each byte-identical to the release, and refuses to write if a check fails.
charts  opens the public chart lists on nextgenstats.nfl.com in a normal browser, one week at a time, and records what each
        page lists. Images belong to the NFL: only their public address is recorded, never the image. A refusal (401, 403,
        429) stops the run. The run also stops if a page's own total is not reached.
coverage  rebuilds data/ngs/COVERAGE_2026.csv from the committed files.
verify  re-checks the committed files against their provenance, offline.

A player missing from a file was not published. It is never a zero.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://github.com/nflverse/nflverse-data/releases/download/nextgen_stats/"
RAW = "data/ngs/nflverse_ngs_raw"
CHARTING = "data/historical/nflverse/charting"
RAW_PROV = f"{RAW}/PROVENANCE.json"
INDEX = "data/ngs/charts/ngs_chart_index_2026.csv"
INDEX_PROV = "data/ngs/charts/ngs_chart_index_2026.provenance.json"
COVERAGE = "data/ngs/COVERAGE_2026.csv"
SEASON = 2026
KEY = ["season", "season_type", "week", "player_gsis_id"]
KINDS = ("passing", "receiving", "rushing")
# The volume column in each file, and the fewest a player needs in a game to be published.
VOLUME = {"passing": ("attempts", 15), "receiving": ("targets", 5), "rushing": ("rush_attempts", 10)}
YARDS = {"passing": "pass_yards", "receiving": "yards", "rushing": "rush_yards"}
REFUSED = (401, 403, 429)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def now() -> datetime:
    return datetime.now(timezone.utc)


def write_json(path: Path, doc) -> None:
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def pbp_counts(pbp: pd.DataFrame, kind: str) -> pd.DataFrame:
    """Per player-week volume and yards from play-by-play, keyed like the NGS weekly rows."""
    p = pbp[pbp.two_point_attempt != 1]
    if kind == "passing":
        p, who, yds = p[(p.pass_attempt == 1) & (p.sack != 1)], "passer_player_id", "passing_yards"
    elif kind == "receiving":
        p, who, yds = p[p.pass_attempt == 1], "receiver_player_id", "receiving_yards"
    else:
        p, who, yds = p[p.rush_attempt == 1], "rusher_player_id", "rushing_yards"
    g = p[p[who].notna()].groupby(["week", who]).agg(volume=("play_id", "size"), pbp_yards=(yds, "sum"), team=("posteam", "first"))
    return g.reset_index().rename(columns={who: "player_gsis_id"})


def check_stats(kind: str, new: pd.DataFrame, old: pd.DataFrame, pbp: pd.DataFrame, through: int) -> dict:
    """Raise on a structural fault; return the measured agreement with play-by-play."""
    if list(new.columns) != list(old.columns):
        raise SystemExit(f"{kind}: columns changed, consumers would break")
    if new.duplicated(KEY).any():
        raise SystemExit(f"{kind}: duplicate player-weeks")
    x = new[(new.season == SEASON) & (new.week > 0)]
    if sorted(x.week.unique()) != list(range(1, through + 1)):
        raise SystemExit(f"{kind}: weeks {sorted(x.week.unique())}, wanted 1-{through}")
    if x.team_abbr.nunique() != 32:
        raise SystemExit(f"{kind}: {x.team_abbr.nunique()} teams")
    vol, _ = VOLUME[kind]
    m = x.merge(pbp_counts(pbp, kind), on=["week", "player_gsis_id"], how="left")
    if m.volume.isna().any():
        raise SystemExit(f"{kind}: rows with no matching play-by-play player-week")
    nulls = x.isna().sum()
    return {"player_weeks": len(x), f"{vol}_differ_from_pbp": int((m[vol] != m.volume).sum()),
            f"{YARDS[kind]}_differ_from_pbp": int((m[YARDS[kind]] != m.pbp_yards).sum()),
            "smallest_published_" + vol: int(x[vol].min()),
            "null_cells_as_published": {c: int(n) for c, n in nulls.items() if n}}


def coverage_of(df: pd.DataFrame) -> dict:
    x = df[(df.season == SEASON) & (df.week > 0)]
    return {"rows_by_week": {int(w): int(n) for w, n in x.groupby("week").size().items()},
            "rows_by_position": {p: int(n) for p, n in x.player_position.value_counts().items()},
            "teams": int(x.team_abbr.nunique()), "season_total_rows_week_0": int(((df.season == SEASON) & (df.week == 0)).sum())}


def stats(through: int, pbp_path: str) -> None:
    pbp = pd.read_parquet(ROOT / pbp_path)
    assets = {}
    for kind in KINDS:
        for ext in ("csv.gz", "parquet"):
            with urllib.request.urlopen(BASE + f"ngs_{kind}.{ext}", timeout=120) as r:  # noqa: S310 - fixed https host
                assets[kind, ext] = (r.read(), r.headers.get("Last-Modified"), now())
    out, raw_files = [], {}
    for kind in KINDS:
        new = pd.read_parquet(io.BytesIO(assets[kind, "parquet"][0]))
        raw = pd.read_csv(io.BytesIO(assets[kind, "csv.gz"][0]), compression="gzip", low_memory=False)
        pd.testing.assert_frame_equal(raw, new, check_dtype=False, rtol=1e-6)
        old = pd.read_csv(ROOT / RAW / f"ngs_{kind}.csv.gz", low_memory=False)
        checks = check_stats(kind, new, old, pbp, through)
        for ext in ("csv.gz", "parquet"):
            body, modified, at = assets[kind, ext]
            rel = (f"{RAW}/ngs_{kind}.csv.gz" if ext == "csv.gz" else f"{CHARTING}/ngs_{kind}_pulled_{at:%Y%m%dT%H%MZ}.parquet")
            rec = {"file": rel, "source_url": BASE + f"ngs_{kind}.{ext}", "publisher": "nflverse (CC-BY 4.0), NFL Next Gen Stats",
                   "source_last_modified_http": modified, "pulled_utc": at.isoformat(), "sha256": sha(body), "rows": len(new),
                   "seasons": sorted(int(s) for s in new.season.unique()),
                   "2026_regular_weeks": list(range(1, through + 1)), "2026_coverage": coverage_of(new), "checks": checks,
                   "fields": list(new.columns), "data_through": f"{SEASON} regular season Week {through}",
                   "scope": "weekly Next Gen Stats player aggregates; week 0 is season-to-date and not an independent game",
                   "note": "Only players who reach the publisher's volume threshold appear; an absent player is not a zero. "
                           "No routes run, route types, alignment, or defender assignments."}
            out.append((ROOT / rel, body))
            if ext == "csv.gz":
                raw_files[kind] = rec
            else:
                out.append((ROOT / (rel + ".provenance.json"), (json.dumps(rec, indent=2) + "\n").encode()))
    for path, body in out:
        path.write_bytes(body)
    write_json(ROOT / RAW_PROV, {"cross_checked_against": pbp_path, "files": raw_files})


def index_rows(charts: list[dict], roster: pd.DataFrame, pbp: pd.DataFrame) -> pd.DataFrame:
    """Chart cards -> one row per chart, with the gsis id from the roster and the team from play-by-play."""
    ids = roster.dropna(subset=["esb_id", "gsis_id"]).drop_duplicates("esb_id", keep="last").set_index("esb_id").gsis_id
    counts = {"route": pbp_counts(pbp, "receiving"), "carry": pbp_counts(pbp, "rushing")}
    lut = {(k, int(r.week), r.player_gsis_id): r for k, d in counts.items() for r in d.itertuples()}
    rows = []
    for c in charts:
        gsis = ids.get(c["esbId"])
        hit = lut.get((c["type"], c["week"], gsis))
        yards = c.get("receivingYards") if c["type"] == "route" else c.get("rushingYards")
        rows.append({"season": c["season"], "season_type": c["seasonType"], "week": c["week"], "chart_type": c["type"],
                     "team_abbr": hit.team if hit else None, "ngs_team_id": c["teamId"], "player_display_name": c["playerName"],
                     "position": c["position"], "player_gsis_id": gsis, "esb_id": c["esbId"], "ngs_game_id": c["gameId"],
                     "receptions": c.get("receptions"), "carries": c.get("carries"), "yards": yards,
                     "touchdowns": c.get("touchdowns"), "pbp_yards": hit.pbp_yards if hit else None,
                     "image_name": c["imageName"], "image_url": "https:" + c["largeImg"]})
    df = pd.DataFrame(rows).astype({"receptions": "Int64", "carries": "Int64", "yards": "Int64", "pbp_yards": "Int64"})
    return df.sort_values(["week", "chart_type", "ngs_team_id", "player_display_name"]).reset_index(drop=True)


def read_page(page, kind: str, week: int) -> tuple[dict, dict]:
    """Open one public list and scroll until the page has shown every chart it says it has."""
    got, meta = {}, {"statuses": set(), "total": None}

    def on_response(r):
        if "/microsite/chart?" in r.url:
            meta["statuses"].add(r.status)
            if r.status == 200:
                body = r.json()
                meta["total"] = body["total"]
                got.update({c["imageName"]: c for c in body["charts"]})
    page.on("response", on_response)
    url = f"https://nextgenstats.nfl.com/charts/list/{kind}/all/{SEASON}/{week}"
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_selector('img[src*="static-charts"]', timeout=45000)
    page.mouse.move(700, 400)
    still = 0
    while still < 5 and len(got) < (meta["total"] or 1):
        n = len(got)
        page.mouse.wheel(0, 20000)
        page.wait_for_timeout(1500)
        still = still + 1 if len(got) == n else 0
    page.remove_listener("response", on_response)
    if meta["statuses"] & set(REFUSED):
        raise SystemExit(f"{url}: refused with {sorted(meta['statuses'])}; stopping")
    if len(got) != meta["total"]:
        raise SystemExit(f"{url}: listed {meta['total']}, saw {len(got)}")
    return got, {"chart_type": kind, "week": week, "page": url, "fetched_utc": now().isoformat(timespec="seconds"),
                 "http": sorted(meta["statuses"]), "listed_total": meta["total"], "captured": len(got)}


def charts(through: int, pbp_path: str, roster_path: str, chrome: str | None) -> None:
    from playwright.sync_api import sync_playwright
    cards, log = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome)
        # Shorter than the page on purpose: the list only loads more when there is something to scroll.
        page = browser.new_page(viewport={"width": 1400, "height": 700})
        for kind in ("route", "carry"):
            for week in range(1, through + 1):
                got, entry = read_page(page, kind, week)
                cards += got.values()
                log.append(entry)
                time.sleep(1)
        browser.close()
    df = index_rows(cards, pd.read_parquet(ROOT / roster_path), pd.read_parquet(ROOT / pbp_path))
    path = ROOT / INDEX
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n")
    write_json(ROOT / INDEX_PROV, {
        "file": INDEX, "source": "public chart lists on nextgenstats.nfl.com, opened in a normal browser; robots.txt disallows nothing",
        "publisher": "NFL Next Gen Stats. The images are the NFL's and are not stored here.",
        "sha256": sha(path.read_bytes()), "rows": len(df), "cross_checked_against": [pbp_path, roster_path],
        "added_by_us": ["team_abbr", "player_gsis_id", "pbp_yards"], "pages": log,
        "yards_differ_from_pbp": int((df.yards != df.pbp_yards).sum()),
        "limits": ["NGS draws charts only for selected players, about one receiver and one runner per team-game",
                   "a route chart shows targeted routes only; it has no route names, routes run, alignment or defenders",
                   "the chart data address answers 401 when called directly, so only what the public page shows is recorded"]})


def coverage() -> pd.DataFrame:
    """One row per team-week in the committed files. status 'bye' means the team did not play."""
    prov = json.loads((ROOT / RAW_PROV).read_text())
    pbp = pd.read_parquet(ROOT / prov["cross_checked_against"], columns=["week", "posteam"]).dropna().drop_duplicates()
    played = set(zip(pbp.week.astype(int), pbp.posteam))
    parts = []
    for kind in KINDS:
        d = pd.read_csv(ROOT / RAW / f"ngs_{kind}.csv.gz", low_memory=False)
        d = d[(d.season == SEASON) & (d.week > 0)]
        parts.append(pd.DataFrame({"week": d.week, "team": d.team_abbr, "col": f"{kind}_" + d.player_position}))
    c = pd.read_csv(ROOT / INDEX)
    parts.append(pd.DataFrame({"week": c.week, "team": c.team_abbr, "col": c.chart_type + "_chart_" + c.position}))
    t = pd.concat(parts).groupby(["week", "team", "col"]).size().unstack(fill_value=0)
    grid = pd.MultiIndex.from_product([sorted({w for w, _ in played}), sorted({t for _, t in played})], names=["week", "team"])
    t = t.reindex(grid, fill_value=0).astype(int)
    t.insert(0, "status", ["played" if k in played else "bye" for k in grid])
    return t.reset_index()


def verify() -> list[str]:
    bad = []
    raw = json.loads((ROOT / RAW_PROV).read_text())["files"].values()
    dated = [json.loads(p.read_text()) for k in KINDS for p in sorted((ROOT / CHARTING).glob(f"ngs_{k}_pulled_*.provenance.json"))]
    for rec in [*raw, *dated, json.loads((ROOT / INDEX_PROV).read_text())]:
        path = ROOT / rec["file"]
        if not path.is_file() or sha(path.read_bytes()) != rec["sha256"]:
            bad.append(f"{rec['file']}: missing or does not match its provenance")
    if (ROOT / COVERAGE).read_text() != coverage().to_csv(index=False, lineterminator="\n"):
        bad.append(f"{COVERAGE}: out of date")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("stats", "charts", "coverage", "verify"))
    ap.add_argument("--through-week", type=int)
    ap.add_argument("--pbp")
    ap.add_argument("--roster")
    ap.add_argument("--chrome", help="browser to use instead of Playwright's own")
    a = ap.parse_args(argv)
    if a.what == "stats":
        stats(a.through_week, a.pbp)
    elif a.what == "charts":
        charts(a.through_week, a.pbp, a.roster, a.chrome)
    elif a.what == "coverage":
        coverage().to_csv(ROOT / COVERAGE, index=False, lineterminator="\n")
    else:
        bad = verify()
        print("\n".join(bad) or "NGS_VERIFY=PASS")
        return int(bool(bad))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
