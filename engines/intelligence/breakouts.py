"""Breakout calls made before kickoff, graded the same way every time.

A breakout is the bar frozen with the projection: half again the player's usual yards, and 60 or more.
Calls live in research/learning_state/breakouts/calls.csv. A row is added before kickoff and never removed, misses included.
`box_score` holds the yards from the public box score until the play data has the game; the play data wins once it does."""
from pathlib import Path

import numpy as np
import pandas as pd

CALLS = "research/learning_state/breakouts/calls.csv"
JUMP = 1.25                                             # line against his usual, set before the results were looked at (research/miss_review)
JUMP_RECORD = "Such players broke out 28% of the time in 2025 (196) and 34% in 2026 through week 15 (180), 6 and 10 points more often than we said. It is a breakout sign, not an over: they beat the line itself about half the time."


CALLED, SHORT = .2, .02                                 # a call; and how far below its claim a type must fall, in both seasons, to be weak


def kind(market, pos):
    return ("quarterback runs" if pos == "QB" else "running back rushing") if market == "rush_yds" else {"WR": "wide receiver", "TE": "tight end", "RB": "running back catching"}.get(pos, "other")


def strength(past):
    """How each type of player did when we gave him a 20% chance or better. A type that fell short in both seasons is weak, and `most` is its real hit rate."""
    z = past[past.breakout_chance.notna() & past.market.isin(["rec_yds", "rush_yds"])]
    z = z.assign(hit=(z.actual >= np.maximum(1.5 * z.usual, 60)).astype(float), kind=[kind(m, p) for m, p in zip(z.market, z.pos)])
    out, base = {}, float(z.hit.mean())
    for k, g in z[z.breakout_chance >= CALLED].groupby("kind"):
        s = {str(y): [len(q), round(float(q.hit.mean()), 3), round(float(q.breakout_chance.mean()), 3)] for y, q in g.groupby("season")}
        top = g[g.breakout_chance >= .39]
        out[k] = {"seasons": s, "calls": len(g), "hit": int(g.hit.sum()), "calls_39": len(top), "hit_39": int(top.hit.sum()),
                  "weak": len(s) > 1 and all(n >= 5 and h < c - SHORT for n, h, c in s.values()), "most": round((float(g.hit.sum()) + 10 * base) / (len(g) + 10), 3)}
    return out


def lower(rows, record):
    """Adds `breakout_shown`: a weak type never shows more than its record. The frozen chance stays as it was, so it can still be graded."""
    for r in rows:
        if r.get("breakout_chance") is not None and r.get("pos"):
            k = record.get(kind(r["market"], r["pos"]), {})
            r["breakout_type"], r["breakout_shown"] = kind(r["market"], r["pos"]), round(min(r["breakout_chance"], k["most"]), 2) if k.get("weak") else r["breakout_chance"]


def track(hist, root=Path(".")):
    """{'calls': rows, 'graded', 'hit', 'expected'}; expected is the sum of the chances we froze for the same players."""
    f = Path(root) / CALLS
    if not f.is_file():
        return {"calls": [], "graded": 0, "hit": 0, "expected": 0.0}
    d = pd.read_csv(f, dtype={"player_id": str})
    late = d[pd.to_datetime(d.called_utc, utc=True, format="ISO8601") >= pd.to_datetime(d.kickoff_utc, utc=True, format="ISO8601")]
    if len(late):
        raise ValueError(f"breakout calls made after kickoff: {late.player.tolist()}")
    truth, done, rows = hist.players.set_index(["game_id", "player_id"]), set(hist.teams.game_id), []
    for r in d.to_dict("records"):
        k = (r["game_id"], r["player_id"])
        y = None if pd.isna(r["box_score"]) else float(r["box_score"])
        if r["game_id"] in done:
            y = float(truth.loc[k, r["market"]]) if k in truth.index else 0.0
        rows.append({**{c: r[c] for c in ("game_id", "player", "market", "bar", "chance", "called_utc", "why")}, "yards": y, "hit": None if y is None else bool(y >= r["bar"])})
        rows[-1]["who"] = r.get("who", "hand")
    g = [r for r in rows if r["hit"] is not None]
    return {"calls": rows, "graded": len(g), "hit": sum(r["hit"] for r in g), "expected": round(sum(r["chance"] for r in g), 1),
            "by": {w: [sum(r["hit"] for r in g if r["who"] == w), sum(r["who"] == w for r in g)] for w in sorted({r["who"] for r in rows})}}
