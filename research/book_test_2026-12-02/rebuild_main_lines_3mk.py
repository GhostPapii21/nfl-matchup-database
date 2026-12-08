"""Copy of research/book_edge_backtest_2026-12-01/rebuild_main_lines.py with receptions added (2026-12-02, refs NFL-75).
Rebuild every game's player-prop main lines as they stood before kickoff, from git history.

For each game file ever committed under pregame/direct_lines or pregame/grok_lines, take the last commit made before
kickoff, keep only rows retrieved before kickoff, and reduce them with dashboard.book_lines.player_lines (each book's
two-sided line nearest an even no-vig price; median across books). Also keeps the Over/Under prices at the fair line
so a lean can be graded at a real price. Needs history: git fetch --shallow-since=2026-11-01 origin main
"""
import json, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dashboard.book_lines import player_lines          # noqa: E402
from dashboard.bestbet import _norm, _utc               # noqa: E402
from pregame import direct_books as DB                  # noqa: E402

def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
games = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
games = games[(games.season == 2026) & games.home_score.notna()]
def kickoff(gid):
    r = games[games.game_id == gid]
    if r.empty: return None
    r = r.iloc[0]; et = datetime.fromisoformat(f"{r.gameday}T{r.gametime}")
    return (et + timedelta(hours=5)).replace(tzinfo=timezone.utc)      # Nov/Dec: ET = UTC-5
gids = sorted({Path(p).stem for p in git("log", "--name-only", "--format=", "origin/main", "--", "pregame/direct_lines", "pregame/grok_lines").split()
               if p.endswith(".json") and Path(p).stem[:4] == "2026"})
out = []
for gid in gids:
    ko = kickoff(gid)
    if ko is None: continue
    with tempfile.TemporaryDirectory() as td:
        dd, gd = Path(td, "d"), Path(td, "g"); dd.mkdir(); gd.mkdir()
        used = {}
        for sub, dest in (("direct_lines", dd), ("grok_lines", gd)):
            path = f"pregame/{sub}/{gid}.json"
            for line in git("log", "--format=%H %cI", "origin/main", "--", path).splitlines():
                h, t = line.split()
                if datetime.fromisoformat(t) < ko:
                    (dest / f"{gid}.json").write_text(git("show", f"{h}:{path}")); used[sub] = t; break
        rows = [r for r in DB.load_rows(gid, dd, gd) if (_utc(r.get("retrieved_utc")) or ko) < ko]
    if not rows: continue
    pl = player_lines(rows)
    for nm, mk in pl.items():
        for m, x in mk.items():
            if m not in ("receiving_yards", "rushing_yards", "receptions") or x.get("fair_line") is None: continue
            L = x["fair_line"]; pr = {}
            for r in rows:
                if _norm(r.get("player") or "") == nm and r.get("market") == m and float(r["line"]) == L and r.get("side") in ("Over", "Under"):
                    pr.setdefault(r["side"], []).append(float(r["american"]))
            out.append(dict(game_id=gid, week=int(gid.split("_")[1]), player_norm=nm, market=m, line=L, fair_over=x["fair_over"],
                            n_books=x["n"], best_over=max(pr.get("Over", [None]), key=lambda a: -1e9 if a is None else (a if a > 0 else 10000 / -a)),
                            best_under=max(pr.get("Under", [None]), key=lambda a: -1e9 if a is None else (a if a > 0 else 10000 / -a)),
                            snapshot_commit_utc=min(used.values()) if used else None, kickoff_utc=ko.isoformat()))
df = pd.DataFrame(out)
df.to_csv(ROOT / "research/book_test_2026-12-02/main_lines_pregame_3mk.csv", index=False)
print(len(df), df.game_id.nunique(), df.groupby("week").game_id.nunique().to_dict())
