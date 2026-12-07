"""Re-runnable puller for official NFL game books (Game Summary PDFs). Fetches only completed regular-season games that are
not already stored, then rewrites the consolidated manifest data/gamebooks/{season}/MANIFEST_ALL.csv.

It reuses data/gamebooks/fetch_gamebooks.py (NFL.com game page -> public static.www.nfl.com PDF link) and
data/gamebooks/parse_nfl_game_summary.py (pdftotext -layout -> tidy CSVs). Nothing here logs in, bypasses a block, or guesses a URL:
a game whose page or PDF link is unreachable is listed as NOT_FOUND with the reason, and is retried on the next run.

Usage:
  python tools/pull_gamebooks.py                     # every completed 2026 REG game not yet stored
  python tools/pull_gamebooks.py --weeks 13          # one week (or 12-14)
  python tools/pull_gamebooks.py --manifest-only     # rebuild MANIFEST_ALL.csv from files on disk, no network
  python tools/pull_gamebooks.py --dry-run           # list what would be fetched
Schedule: nflverse schedules/games.csv (downloaded each run), or --schedule PATH to a local copy.
Requires: pandas, poppler-utils (pdftotext, pdfinfo)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GB = ROOT / "data" / "gamebooks"
SCHEDULE_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"
ET = ZoneInfo("America/New_York")
PAUSE_SECONDS = 3.0  # polite pacing between games (each game = one page request + one PDF request)
COLS = ["gid", "week", "away", "home", "source_url", "pulled_at_et", "pulled_at_precision", "sha256", "bytes", "status", "reason"]


def _load_fetcher():
    spec = importlib.util.spec_from_file_location("fetch_gamebooks", GB / "fetch_gamebooks.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fetch_gamebooks"] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def completed_games(season: int, weeks: str, schedule: str | None) -> pd.DataFrame:
    g = pd.read_csv(schedule or SCHEDULE_URL)
    g = g[(g.season == season) & (g.game_type == "REG") & g.home_score.notna() & g.away_score.notna()]
    if weeks:
        lo, _, hi = weeks.partition("-")
        g = g[g.week.between(int(lo), int(hi or lo))]
    return g.sort_values(["week", "gameday", "game_id"])


def build_manifest(season: int, games: pd.DataFrame, fresh: dict[str, str]) -> list[dict]:
    """One row per completed game. Everything is read from files on disk; nothing is filled in by guesswork."""
    rows = []
    for r in games.itertuples():
        gid, wk = r.game_id, int(r.week)
        d = GB / str(season) / f"wk{wk:02d}" / gid
        pdf = d / f"{gid}_gamebook.pdf"
        row = {"gid": gid, "week": wk, "away": r.away_team, "home": r.home_team, "source_url": "", "pulled_at_et": "",
               "pulled_at_precision": "", "sha256": "", "bytes": "", "status": "MISSING", "reason": "no PDF stored yet"}
        wm = GB / str(season) / f"wk{wk:02d}" / "MANIFEST.csv"
        mrow = next((x for x in csv.DictReader(wm.open()) if x["game_id"] == gid), None) if wm.exists() else None
        if mrow:
            row["source_url"] = mrow["source_url"]
            row["reason"] = mrow["reason"]
            if mrow["status"] != "FOUND":
                row.update(status=mrow["status"], http_status=mrow.get("http_status", ""))
        if pdf.exists():
            row["sha256"], row["bytes"] = _sha(pdf), pdf.stat().st_size
            prov = json.loads((d / "provenance.json").read_text()) if (d / "provenance.json").exists() else {}
            row["source_url"] = prov.get("source_url") or row["source_url"]
            if gid in fresh:
                row.update(pulled_at_et=fresh[gid], pulled_at_precision="datetime")
            elif prov.get("ingested_date"):
                row.update(pulled_at_et=prov["ingested_date"], pulled_at_precision="date")
            else:
                row["pulled_at_precision"] = "unknown"
            ok = (d / "parsed" / "play_by_play.csv").exists()
            msha = (mrow or {}).get("sha256")
            if msha and msha != row["sha256"]:
                row.update(status="SHA_MISMATCH", reason=f"PDF sha256 differs from week MANIFEST.csv ({msha})")
            else:
                row.update(status="FOUND" if ok else "PDF_ONLY_UNPARSED", reason="official NFL Game Summary PDF stored" + ("" if ok else "; parsed/ missing"))
        rows.append(row)
    return rows


def combine_and_audit(season: int, games: pd.DataFrame) -> tuple[int, int]:
    """Season-level tidy tables (data/gamebooks/{season}/combined/*.csv, every row keeps nflverse_game_id) plus
    PARSE_COVERAGE.csv: per game, the row count of each parsed table, the parse_gaps counts by severity, and whether the
    printed final score equals the nflverse schedule score. Nothing is recomputed; printed values are copied as text."""
    base = GB / str(season)
    frames: dict[str, list[pd.DataFrame]] = {}
    cov = []
    for r in games.itertuples():
        d = base / f"wk{int(r.week):02d}" / r.game_id / "parsed"
        row = {"gid": r.game_id, "week": int(r.week), "parsed_dir": d.exists()}
        if d.exists():
            for f in sorted(d.glob("*.csv")):
                df = pd.read_csv(f, dtype=str, keep_default_na=False)
                frames.setdefault(f.stem, []).append(df)
                row[f"rows_{f.stem}"] = len(df)
            gaps = frames.get("parse_gaps", [pd.DataFrame()])[-1]
            for sev in ("note", "gap"):
                row[f"gaps_{sev}"] = int((gaps.get("severity", pd.Series(dtype=str)) == sev).sum()) if len(gaps) else 0
            gm = pd.read_csv(d / "game_meta.csv", dtype=str, keep_default_na=False)
            if len(gm):
                v, h = gm.iloc[0].get("visitor_final", ""), gm.iloc[0].get("home_final", "")
                row["printed_score"] = f"{v}-{h}"
                row["score_matches_nflverse"] = bool(v.isdigit() and h.isdigit() and int(v) == int(r.away_score) and int(h) == int(r.home_score))
        cov.append(row)
    out = base / "combined"
    out.mkdir(exist_ok=True)
    for name, dfs in frames.items():
        pd.concat(dfs, ignore_index=True).to_csv(out / f"{name}.csv", index=False)
    pd.DataFrame(cov).to_csv(base / "PARSE_COVERAGE.csv", index=False)
    return len(frames), len(cov)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--weeks", default="", help="e.g. 13 or 12-14 (blank = every completed week)")
    ap.add_argument("--schedule", default=None, help="local nflverse games.csv instead of downloading")
    ap.add_argument("--max-games", type=int, default=40)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--manifest-only", action="store_true")
    a = ap.parse_args(argv)

    games = completed_games(a.season, a.weeks, a.schedule)
    todo = [r for r in games.itertuples()
            if not (GB / str(a.season) / f"wk{int(r.week):02d}" / r.game_id / f"{r.game_id}_gamebook.pdf").exists()]
    print(f"{len(games)} completed REG games in scope; {len(todo)} not stored yet")
    fresh: dict[str, str] = {}
    if todo and not (a.dry_run or a.manifest_only):
        fg = _load_fetcher()
        weekmans: dict[int, dict] = {}
        for i, row in enumerate(todo[: a.max_games]):
            out_week = GB / str(a.season) / f"wk{int(row.week):02d}"
            t0 = datetime.now(ET)
            rec = fg.one(a.season, row, out_week)
            if rec is None:
                continue
            if rec["status"] == "FOUND":
                fresh[row.game_id] = t0.strftime("%Y-%m-%dT%H:%M:%S%z")
            print(f"{row.game_id}: {rec['status']} {rec['http_status']} {rec['reason'][:140]}")
            man = out_week / "MANIFEST.csv"
            old = weekmans.get(int(row.week)) or ({x["game_id"]: x for x in csv.DictReader(man.open())} if man.exists() else {})
            old[row.game_id] = rec
            weekmans[int(row.week)] = old
            out_week.mkdir(parents=True, exist_ok=True)
            with man.open("w", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=fg.FIELDS)
                wr.writeheader()
                for k in sorted(old):
                    wr.writerow({c: old[k].get(c, "") for c in fg.FIELDS})
            if i < len(todo) - 1:
                time.sleep(PAUSE_SECONDS)
    elif todo:
        for r in todo:
            print("would fetch", r.game_id)
    if a.dry_run:
        return 0
    allg = completed_games(a.season, "", a.schedule)
    rows = build_manifest(a.season, allg, fresh)
    out = GB / str(a.season) / "MANIFEST_ALL.csv"
    if out.exists():  # keep the first-recorded pull time of games fetched on an earlier run
        prev = {x["gid"]: x for x in csv.DictReader(out.open())}
        for r in rows:
            p = prev.get(r["gid"])
            if p and r["gid"] not in fresh and p.get("pulled_at_precision") == "datetime":
                r["pulled_at_et"], r["pulled_at_precision"] = p["pulled_at_et"], "datetime"
    with out.open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)
    nt, ng = combine_and_audit(a.season, allg)
    print(f"combined {nt} tables over {ng} games; PARSE_COVERAGE.csv written")
    bad = [r for r in rows if r["status"] != "FOUND"]
    print(f"wrote {out.relative_to(ROOT)}: {len(rows)} games, {len(rows) - len(bad)} FOUND, {len(bad)} other")
    for r in bad:
        print("  ", r["gid"], r["status"], r["reason"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
