"""Post-inactives FanDuel prop capture (research only).

Runs every 15 minutes on a Render cron. It does work only when an NFL game kicks off in 15-95 minutes, which is after
the official inactives (posted ~90 min before kickoff). It pulls FanDuel lines with pregame.sportsbooks into a temp
folder, then appends every file, never overwriting, to the branch data/prop-captures as
captures/<season>_<week>/<game_id>/<retrieved_utc>.json. A file whose retrieved_utc is not before kickoff is dropped.

    python -m tools.capture_postinactive_props            # gate on the schedule, pull, push
    python -m tools.capture_postinactive_props --force    # skip the schedule gate (manual test)
    python -m tools.capture_postinactive_props --no-push  # pull only, print what would be saved

Needs PROP_CAPTURE_TOKEN (or LEARNING_STATE_TOKEN): a fine-grained GitHub token for this repo with Contents read and
write. The token is never printed. Exit codes: 0 ok / nothing due, 2 pull failed, 3 push failed, 4 no token.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "data/prop-captures"
REPO_SLUG = os.environ.get("PROP_CAPTURE_REPO", "GhostPapii21/nfl-matchup-database")
WINDOW = (15, 95)          # minutes before kickoff


def kickoffs() -> dict:
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv", usecols=["game_id", "gameday", "gametime"])
    ko = pd.to_datetime(g.gameday + " " + g.gametime.fillna("13:00"), errors="coerce").dt.tz_localize(
        "America/New_York", ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    return {gid: k for gid, k in zip(g.game_id, ko) if pd.notna(k)}


def due_games(now: datetime, ko: dict) -> list[str]:
    lo, hi = now + timedelta(minutes=WINDOW[0]), now + timedelta(minutes=WINDOW[1])
    return sorted(g for g, k in ko.items() if lo <= k <= hi)


def pull(tmp: Path) -> list[Path]:
    """pregame.sportsbooks writes under pregame/direct_lines/<subdir>/; point it at a throwaway subdir, then move out."""
    sub = "_postinactive_tmp"
    out = ROOT / "pregame/direct_lines" / sub
    shutil.rmtree(out, ignore_errors=True)
    r = subprocess.run([sys.executable, "-m", "pregame.sportsbooks", "--books", "fanduel", "--out-subdir", sub],
                       cwd=ROOT, capture_output=True, text=True, timeout=1500)
    print(r.stdout[-3000:])
    if r.returncode != 0:
        print(r.stderr[-2000:])
    files = []
    for f in sorted(out.glob("20*.json")):
        dst = tmp / f.name
        shutil.move(str(f), dst)
        files.append(dst)
    shutil.rmtree(out, ignore_errors=True)
    return files


def keep(files: list[Path], ko: dict) -> list[tuple[Path, str]]:
    """(file, relative destination) for files retrieved before their kickoff."""
    out = []
    for f in files:
        d = json.loads(f.read_text())
        gid, ts = d.get("game_id"), d.get("retrieved_utc")
        if not gid or not ts or gid not in ko or pd.Timestamp(ts) >= ko[gid]:
            continue
        n_fd = sum(1 for r in d.get("rows", []) if r.get("book") == "fanduel" and r.get("player"))
        if n_fd == 0:
            continue
        stamp = pd.Timestamp(ts).strftime("%Y%m%dT%H%M%SZ")
        out.append((f, f"captures/{gid[:7]}/{gid}/{stamp}.json"))
    return out


def push(items: list[tuple[Path, str]], token: str) -> int:
    url = f"https://x-access-token:{token}@github.com/{REPO_SLUG}.git"
    red = lambda s: s.replace(token, "***")
    work = Path(tempfile.mkdtemp())
    git = lambda *a, **k: subprocess.run(["git", "-C", str(work), *a], capture_output=True, text=True, **k)
    r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", BRANCH, url, str(work)],
                       capture_output=True, text=True)
    if r.returncode != 0:                                   # first run: start the branch
        shutil.rmtree(work, ignore_errors=True); work.mkdir()
        git("init", "-q"); git("checkout", "-q", "-b", BRANCH); git("remote", "add", "origin", url)
        (work / "README.md").write_text("Post-inactives FanDuel prop captures (tools/capture_postinactive_props.py). "
                                        "Append-only. Research only.\n")
    for f, rel in items:
        dst = work / rel
        if dst.exists():
            continue                                        # never overwrite a capture
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, dst)
    git("add", "-A")
    if git("diff", "--cached", "--quiet").returncode == 0:
        print("PROP_CAPTURE=UNCHANGED"); return 0
    git("-c", "user.name=nfl-prop-capture", "-c", "user.email=nfl-prop-capture@users.noreply.github.com",
        "commit", "-q", "-m", f"prop captures {datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ} ({len(items)} files)")
    for attempt in range(4):
        p = git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}")
        if p.returncode == 0:
            print(f"PROP_CAPTURE=PUSHED branch={BRANCH} files={len(items)}"); return 0
        print("push rejected:", red(p.stderr)[-500:])
        f = git("pull", "-q", "--rebase", "origin", BRANCH)   # only new files are added, so a rebase cannot conflict
        if f.returncode != 0:
            print("pull failed:", red(f.stderr)[-500:])
    print("PROP_CAPTURE=PUSH_FAILED"); return 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args(argv)
    ko = kickoffs()
    now = datetime.now(timezone.utc)
    due = due_games(now, ko)
    if not due and not a.force:
        print(f"PROP_CAPTURE=NOT_DUE now={now:%Y-%m-%dT%H:%MZ}"); return 0
    print("due:", ", ".join(due) or "(forced)")
    token = os.environ.get("PROP_CAPTURE_TOKEN") or os.environ.get("LEARNING_STATE_TOKEN")
    if not token and not a.no_push:
        print("PROP_CAPTURE=MISSING_TOKEN (set PROP_CAPTURE_TOKEN on the cron)"); return 4
    tmp = Path(tempfile.mkdtemp())
    items = keep(pull(tmp), ko)
    print(f"files kept (FanDuel player rows, retrieved before kickoff): {len(items)}")
    if not items:
        print("PROP_CAPTURE=PULL_EMPTY"); return 2
    if a.no_push:
        for _, rel in items:
            print("would save", rel)
        return 0
    return push(items, token)


if __name__ == "__main__":
    sys.exit(main())
