"""Cross-check Week 13-14 game-book values (final scope) against the nflverse weekly player file. Research only.

These are the per-game values the learning cycle settles the newly allowed Week 13-14 book forecasts on.
Writes a small summary; never touches the ledger.
"""
import argparse, collections, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os  # noqa: E402
os.chdir(ROOT)  # engines.gamebook_intelligence.GAMEBOOK_ROOT is repo-relative
import pandas as pd
import engines.gamebook_intelligence as gi
from build_registry import SIGNALS, TEAM, _strip, sha

ap = argparse.ArgumentParser(); ap.add_argument("--nflverse", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
_g, players = gi.load_gamebooks(gi.GAMEBOOK_ROOT)
nv = pd.read_csv(a.nflverse, low_memory=False); nv = nv.assign(T=nv["team"].map(lambda t: TEAM.get(t, t)))
want = {(role, stat): col for role, stat, col in SIGNALS.values()}
book = collections.defaultdict(float)
for r in players:
    if r["week"] in (13, 14) and (r["role"], r["stat_name"]) in want:
        book[(r["role"], r["stat_name"], r["week"], r["game_id"], r["player_id"])] += r["stat"]
res = collections.Counter(); mism = []
for (role, stat, week, gid, pid), value in book.items():
    team_code, _, name = pid.partition(":"); team = TEAM.get(team_code, team_code); col = want[(role, stat)]
    sub = nv[(nv["week"] == week) & (nv["T"] == team)]
    if role == "defense":
        other = float(sub[col].fillna(0).sum()) if len(sub) else None
    else:
        pre, _, last = name.partition(".")
        hit = sub[sub["player_display_name"].fillna("").map(lambda n: n.lower().startswith(pre.lower()) and _strip((n.split(" ", 1) + [""])[1]) == _strip(last))]
        other = float(hit.iloc[0][col] or 0) if len(hit) == 1 else None
    if other is None: res["no_unique_nflverse_match"] += 1
    elif abs(other - value) < 1e-9: res["agree"] += 1
    else:
        res["disagree"] += 1; mism.append({"game_id": gid, "player": pid, "metric": f"{role}:{stat}", "book": value, "nflverse": other})
out = {"research_only": True, "weeks": [13, 14], "nflverse_file_sha256": sha(a.nflverse), "counts": dict(res), "disagreements": mism}
Path(a.out).write_text(json.dumps(out, indent=1) + "\n"); print(json.dumps(out["counts"])); print(mism[:10])
