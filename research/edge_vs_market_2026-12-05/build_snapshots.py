"""Every FanDuel main-line snapshot (receiving yards, receptions) committed before kickoff, 2026 weeks 10-12.

Reads pregame/direct_lines git history (needs: git fetch --shallow-since=2026-10-20 origin main).
A main line = a line where FanDuel quotes both Over and Under for the player. Weeks 13+ are lockbox: excluded.
Output: snapshots.csv (one row per game x commit x player x market).
"""
import json, subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
MARKETS = ("receiving_yards", "receptions")
MAX_WEEK = 12  # lockbox starts at week 13

def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
games = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
games = games[(games.season == 2026)]
def kickoff(gid):
    r = games[games.game_id == gid]
    if r.empty: return None
    r = r.iloc[0]; et = datetime.fromisoformat(f"{r.gameday}T{r.gametime}")
    return (et + timedelta(hours=5)).replace(tzinfo=timezone.utc)
def norm(s): return " ".join(s.lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())

out = []
paths = sorted({p for p in git("log", "--name-only", "--format=", "origin/main", "--", "pregame/direct_lines").split() if p.endswith(".json")})
for path in paths:
    gid = Path(path).stem
    if not gid.startswith("2026_") or int(gid.split("_")[1]) > MAX_WEEK: continue
    ko = kickoff(gid)
    if ko is None: continue
    for line in git("log", "--format=%H %cI", "origin/main", "--", path).splitlines():
        h, t = line.split()
        try: d = json.loads(git("show", f"{h}:{path}"))
        except ValueError: continue
        ret = datetime.fromisoformat(d["retrieved_utc"].replace("Z", "+00:00"))
        if ret >= ko: continue
        q = {}
        for r in d.get("rows") or []:
            if r.get("book") != "fanduel" or r.get("market") not in MARKETS or not r.get("player"): continue
            q.setdefault((norm(r["player"]), r["market"], float(r["line"])), {})[r["side"]] = float(r["american"])
        for (pl, mk, L), s in q.items():
            if "Over" in s and "Under" in s:
                out.append(dict(game_id=gid, week=int(gid.split("_")[1]), commit=h[:8], retrieved_utc=ret.isoformat(),
                                kickoff_utc=ko.isoformat(), hours_to_ko=(ko - ret).total_seconds() / 3600,
                                player_norm=pl, market=mk, line=L, over=s["Over"], under=s["Under"]))
df = pd.DataFrame(out).drop_duplicates(["game_id", "retrieved_utc", "player_norm", "market", "line"])
# if a player has 2 two-sided lines in one snapshot, keep the one closest to even no-vig
def imp(a): return 100 / (a + 100) if a > 0 else -a / (-a + 100)
df["p_over_nv"] = df.over.map(imp) / (df.over.map(imp) + df.under.map(imp))
df["d"] = (df.p_over_nv - 0.5).abs()
df = df.sort_values("d").drop_duplicates(["game_id", "retrieved_utc", "player_norm", "market"]).drop(columns="d")
df = df.sort_values(["game_id", "player_norm", "market", "retrieved_utc"])
df.to_csv(OUT / "snapshots.csv", index=False)
print(len(df), "rows;", df.game_id.nunique(), "games;", df.groupby(["game_id"]).retrieved_utc.nunique().describe().to_dict())
print(df.groupby("week").game_id.nunique().to_dict())
