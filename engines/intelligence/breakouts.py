"""Breakout calls made before kickoff, graded the same way every time.

A breakout is the bar frozen with the projection: half again the player's usual yards, and 60 or more.
Calls live in research/learning_state/breakouts/calls.csv. A row is added before kickoff and never removed, misses included.
`box_score` holds the yards from the public box score until the play data has the game; the play data wins once it does."""
from pathlib import Path

import pandas as pd

CALLS = "research/learning_state/breakouts/calls.csv"
FROZEN = "research/learning_state/brain/frozen"


def track(hist, root=Path(".")):
    """{'calls': rows, 'graded', 'hit', 'expected'}; expected is the sum of the chances we froze for the same players."""
    f = Path(root) / CALLS
    if not f.is_file():
        return {"calls": [], "graded": 0, "hit": 0, "expected": 0.0}
    d = pd.read_csv(f, dtype={"player_id": str})
    late = d[pd.to_datetime(d.called_utc, utc=True) >= pd.to_datetime(d.kickoff_utc, utc=True)]
    if len(late):
        raise ValueError(f"breakout calls made after kickoff: {late.player.tolist()}")
    truth, done, rows = hist.players.set_index(["game_id", "player_id"]), set(hist.teams.game_id), []
    for r in d.to_dict("records"):
        k = (r["game_id"], r["player_id"])
        y = None if pd.isna(r["box_score"]) else float(r["box_score"])
        if r["game_id"] in done:
            y = float(truth.loc[k, r["market"]]) if k in truth.index else 0.0
        rows.append({**{c: r[c] for c in ("game_id", "player", "market", "bar", "chance", "called_utc", "why")}, "yards": y, "hit": None if y is None else bool(y >= r["bar"])})
    g = [r for r in rows if r["hit"] is not None]
    return {"calls": rows, "graded": len(g), "hit": sum(r["hit"] for r in g), "expected": round(sum(r["chance"] for r in g), 1)}
