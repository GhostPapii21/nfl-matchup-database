"""FanDuel alt-over ladders (receiving + rushing yards) as they stood before kickoff, from pregame/direct_lines git history.

Weeks 10-12 only (13+ is lockbox). For each game: the last snapshot retrieved before kickoff that has FanDuel alt rows.
Also keeps the FanDuel main line (two-sided) from the same snapshot. Needs: git fetch --shallow-since=2026-10-20 origin main
Output: fd_ladders_wk10_12.csv (one row per rung) with main_line/main_over/main_under per player-market.
"""
import json, subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
MAX_WEEK = int(__import__("os").environ.get("MAX_WEEK", 12))   # lockbox: 13+ only for capture, never for fitting
ALT = {"alt_receiving_yards": "rec_yds", "alt_rushing_yards": "rush_yds"}
MAIN = {"receiving_yards": "rec_yds", "rushing_yards": "rush_yds"}

def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
games = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
games = games[games.season == 2026]
def kickoff(gid):
    r = games[games.game_id == gid]
    if r.empty: return None
    r = r.iloc[0]; et = datetime.fromisoformat(f"{r.gameday}T{r.gametime}")
    return (et + timedelta(hours=5)).replace(tzinfo=timezone.utc)

out = []
paths = sorted({p for p in git("log", "--name-only", "--format=", "origin/main", "--", "pregame/direct_lines").split() if p.endswith(".json")})
for path in paths:
    gid = Path(path).stem
    if not gid.startswith("2026_") or int(gid.split("_")[1]) > MAX_WEEK: continue
    ko = kickoff(gid)
    if ko is None: continue
    best = None
    for line in git("log", "--format=%H %cI", "origin/main", "--", path).splitlines():
        h, _ = line.split()
        try: d = json.loads(git("show", f"{h}:{path}"))
        except ValueError: continue
        ret = datetime.fromisoformat(d["retrieved_utc"].replace("Z", "+00:00"))
        if ret >= ko: continue
        rows = [r for r in d.get("rows") or [] if r.get("book") == "fanduel" and r.get("market") in ALT and r.get("player")]
        if rows and (best is None or ret > best[0]):
            best = (ret, h, d)
    if not best: continue
    ret, h, d = best
    main = {}
    for r in d["rows"]:
        if r.get("book") == "fanduel" and r.get("market") in MAIN and r.get("player"):
            main.setdefault((r["player"], MAIN[r["market"]]), {})[r["side"]] = (float(r["line"]), float(r["american"]))
    for r in d["rows"]:
        if r.get("book") != "fanduel" or r.get("market") not in ALT or not r.get("player") or r.get("side") != "Over": continue
        mk = ALT[r["market"]]; m = main.get((r["player"], mk), {})
        out.append(dict(game_id=gid, week=int(gid.split("_")[1]), commit=h[:8], retrieved_utc=ret.isoformat(),
                        hours_to_ko=round((ko - ret).total_seconds() / 3600, 2), player=r["player"], mk=mk,
                        rung=float(r["line"]), price=float(r["american"]),
                        main_line=m.get("Over", (None,))[0], main_over=m.get("Over", (None, None))[1],
                        main_under=m.get("Under", (None, None))[1]))
df = pd.DataFrame(out).drop_duplicates(["game_id", "player", "mk", "rung"])
df.to_csv(OUT / "fd_ladders_wk10_12.csv", index=False)
print(len(df), "rungs;", df.game_id.nunique(), "games;", df.groupby(["game_id", "player", "mk"]).ngroups, "player-markets")
print(df.groupby("week").game_id.nunique().to_dict()); print(df.groupby("game_id").hours_to_ko.first().describe())
