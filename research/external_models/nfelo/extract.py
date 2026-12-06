"""Rebuild nfelo's point-in-time projections from the git history of its public repo.

For every committed version of output_data/historic_projected_spreads.csv (nfelo's append-only ledger), record
each game's row and the commit time. A projection counts as a real forecast only if it was committed BEFORE
kickoff; the last such version is the one a bettor could have used. Rows that first appeared after kickoff
(e.g. the 2021 season, backfilled on 2021-12-27) are kept apart as "backfilled".

Usage: python3 extract.py /path/to/nfelo/clone   (needs full history: git fetch --depth=3000 origin main)
Writes pit.csv (point-in-time) next to this file.
"""
import io
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = "output_data/historic_projected_spreads.csv"
KEEP = ["game_id", "home_line_open", "home_line_close", "home_closing_line_rounded_nfelo", "home_probability_nfelo",
        "home_cover_prob", "home_push_prob", "home_loss_prob", "home_ev", "away_ev"]


def git(repo, *a, binary=False):
    return subprocess.run(["git", "-C", repo, *a], check=True, capture_output=True, text=not binary).stdout


def kickoffs():
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
    g = g[g.season >= 2021].copy()
    et = ZoneInfo("America/New_York")
    g["kickoff_utc"] = [datetime.fromisoformat(f"{d}T{t}").replace(tzinfo=et).astimezone(timezone.utc)
                        for d, t in zip(g.gameday, g.gametime)]
    return g.set_index("game_id").kickoff_utc


def main(repo):
    kick = kickoffs()
    versions = [ln.split() for ln in git(repo, "log", "--format=%H %cI", "--", LEDGER).splitlines()][::-1]
    first_seen, last_pre = {}, {}
    for sha, ts in versions:
        t = datetime.fromisoformat(ts).astimezone(timezone.utc)
        df = pd.read_csv(io.StringIO(git(repo, "show", f"{sha}:{LEDGER}")))
        df = df[[c for c in KEEP if c in df.columns]]
        for r in df.to_dict("records"):
            gid = r["game_id"]
            if gid not in kick.index:
                continue
            first_seen.setdefault(gid, t)
            if t < kick[gid]:
                last_pre[gid] = r | {"commit_utc": t, "commit": sha[:7]}
    rows = []
    for gid, t0 in first_seen.items():
        r = last_pre.get(gid, {"game_id": gid})
        rows.append(r | {"first_seen_utc": t0, "kickoff_utc": kick[gid], "pregame": gid in last_pre})
    out = pd.DataFrame(rows)
    out["hours_before_kick"] = (out.kickoff_utc - out.commit_utc).dt.total_seconds() / 3600
    out.to_csv(HERE / "pit.csv", index=False)
    print(len(versions), "ledger versions;", len(out), "games;", int(out.pregame.sum()), "with a pre-kickoff projection")
    print(out.assign(season=out.game_id.str[:4]).groupby("season").pregame.agg(["size", "sum"]))


if __name__ == "__main__":
    main(sys.argv[1])
