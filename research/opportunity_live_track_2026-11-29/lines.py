"""Last pregame direct_lines per completed game: FanDuel alt-over rungs (69.5..99.5) and every book's main yards line."""
import json, subprocess, re, statistics
from datetime import datetime, timedelta
from pathlib import Path
REPO = str(__import__("pathlib").Path(__file__).resolve().parents[2])
def git(*a): return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True).stdout
def norm(n): return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", (n or "").lower()))
games = json.load(open("games.json"))
out = {}
for g in games:
    f = f"pregame/direct_lines/{g['game_id']}.json"
    ko = datetime.fromisoformat(g["kickoff_utc"])
    pick = None
    for line in git("log", "--format=%H %cI", "origin/main", "--", f).split("\n"):
        if not line: continue
        sha, t = line.split()
        if datetime.fromisoformat(t) < ko - timedelta(minutes=5):
            pick = sha; break
    if not pick: continue
    d = json.loads(git("show", f"{pick}:{f}"))
    g["lines_retrieved"] = d.get("retrieved_utc")
    per = {}
    two = {}
    for r in d["rows"]:
        if not r.get("player"): continue
        k = norm(r["player"]); m = r["market"]
        if m in ("alt_receiving_yards", "alt_rushing_yards") and str(r["side"]).lower() == "over":
            per.setdefault(k, {}).setdefault(m, {})[r["line"]] = r["break_even"]
        if m in ("receiving_yards", "rushing_yards"):
            two.setdefault((k, m, r["book"], r["line"]), {})[r["side"].lower()] = r["break_even"]
    mains = {}
    for (k, m, bk, ln), s in two.items():
        if "over" in s and "under" in s:
            fair = s["over"] / (s["over"] + s["under"])
            cur = mains.setdefault((k, m), {}).get(bk)
            if cur is None or abs(fair - .5) < abs(cur[1] - .5):
                mains[(k, m)][bk] = (ln, fair)
    for (k, m), bks in mains.items():
        per.setdefault(k, {})[m] = {"median": statistics.median(v[0] for v in bks.values()), "books": {b: v[0] for b, v in bks.items()}}
    out[g["game_id"]] = per
json.dump(out, open("pregame_lines.json", "w"))
json.dump(games, open("games.json", "w"), indent=1)
print(len(out), "games with lines")
