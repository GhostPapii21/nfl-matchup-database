"""Pull the last pregame version of every completed board from git history (origin/main) and flatten player rows.
Needs history back to the first board (git fetch --shallow-since=2026-11-10 origin main)."""
import json, subprocess, sys, re
from datetime import datetime, timedelta, timezone
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1])
def git(*a): return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, check=True).stdout
files = sorted(x for x in git("ls-tree", "--name-only", "origin/main", "dashboard/data/").split() if re.search(r"2026_(1[0-9]|0[1-9])_", x))
rows, games = [], []
now = datetime.now(timezone.utc)
for f in files:
    cur = json.loads(git("show", f"origin/main:{f}"))
    g = cur["game"]
    h, m = map(int, g["kickoff_et"].split(":"))
    ko = datetime.fromisoformat(g["date"]).replace(hour=h, minute=m, tzinfo=timezone.utc) + timedelta(hours=5)
    if ko > now:
        continue
    hist = git("log", "--format=%H %cI", "origin/main", "--", f).split("\n")
    pick = None
    for line in hist:
        if not line: continue
        sha, t = line.split()
        if datetime.fromisoformat(t) < ko - timedelta(minutes=5):
            pick = (sha, t); break
    if not pick:
        print("no pregame version", f); continue
    d = json.loads(git("show", f"{pick[0]}:{f}"))
    games.append({"game_id": g["game_id"], "week": g["week"], "kickoff_utc": ko.isoformat(), "board_commit": pick[0][:8], "board_time": pick[1]})
    for sk, s in d["sides"].items():
        opp = s.get("opportunity") or {}
        w = s.get("watch") or {}
        wmaps = {"rec": {e.get("player_id"): e for e in (w.get("receivers") or [])}, "rush": {e.get("player_id"): e for e in (w.get("rushers") or [])}}
        for kind, stat in (("receivers", "rec"), ("rushers", "rush")):
            for r in opp.get(kind) or []:
                e = wmaps[stat].get(r.get("player_id")) or {}
                bl = (r.get("book_lines") or {}).get("receiving_yards" if stat == "rec" else "rushing_yards") or {}
                rows.append({"game_id": g["game_id"], "week": g["week"], "team": s["offense"], "opp": s["defense"],
                             "player": r["player"], "player_id": r.get("player_id"), "pos": r.get("pos"), "stat": stat,
                             "status": r.get("status"), "proj_median": r.get("yards_median"), "proj_mean": r.get("yards_mean"),
                             "p": r.get("yards") or {}, "w_p80": e.get("p80"), "w_p100": e.get("p100"), "stars": e.get("stars"),
                             "stars_model": e.get("stars_model"), "book80_be": (e.get("book80") or {}).get("break_even"),
                             "blend80": (e.get("book80") or {}).get("blend"),
                             "book_line": bl.get("median"), "book_fair_over": bl.get("fair_over"),
                             "tshare": (r.get("inputs") or {}).get("target_share_used"), "cshare": (r.get("inputs") or {}).get("carry_share_used"),
                             "def_allows_pos": (r.get("inputs") or {}).get("def_allows_position_yards_pg"),
                             "hist": r.get("history"),
                             "vol_raw": (r.get("sim") or {}).get("targets_raw" if stat == "rec" else "carries_raw")})
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "pregame_rows.json").write_text(json.dumps(rows))
(OUT / "games.json").write_text(json.dumps(games, indent=1))
print(len(games), "games", len(rows), "rows")
