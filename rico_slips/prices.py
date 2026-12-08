"""Pregame FanDuel (and Pinnacle) player-prop prices for a game, from pregame/direct_lines git history.

For each game we take the last snapshot retrieved before kickoff. Markets kept:
  FanDuel alt ladders: alt_receiving_yards, alt_rushing_yards (Over rungs), receptions (alt Over rungs + main O/U),
  main O/U: receiving_yards, rushing_yards, rush_rec_yards. Pinnacle main O/U for the same stats (sharp anchor).
FanDuel's public JSON in this feed has NO touchdown or passing-yards prices, so TD and pass-yds legs cannot be priced here.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STAT = {"alt_receiving_yards": "rec_yds", "receiving_yards": "rec_yds", "alt_rushing_yards": "rush_yds",
        "rushing_yards": "rush_yds", "receptions": "receptions", "rush_rec_yards": "rush_rec_yds"}
ALT = {"alt_receiving_yards", "alt_rushing_yards"}


def _git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


@lru_cache(None)
def kickoff_utc(game_id: str) -> datetime | None:
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv", usecols=["game_id", "gameday", "gametime"])
    r = g[g.game_id == game_id]
    if r.empty:
        return None
    r = r.iloc[0]
    et = datetime.fromisoformat(f"{r.gameday}T{r.gametime}")
    return (et + timedelta(hours=5)).replace(tzinfo=timezone.utc)   # EST in Dec


def snapshot(game_id: str, before: datetime | None = None, ref: str = "HEAD") -> dict | None:
    """Last direct_lines snapshot for game_id retrieved before `before` (default kickoff) with FanDuel player rows."""
    path = f"pregame/direct_lines/{game_id}.json"
    before = before or kickoff_utc(game_id)
    for line in _git("log", "--format=%H", ref, "--", path).splitlines():
        try:
            d = json.loads(_git("show", f"{line}:{path}"))
        except ValueError:
            continue
        ret = datetime.fromisoformat(d["retrieved_utc"].replace("Z", "+00:00"))
        if before and ret >= before:
            continue
        if any(r.get("book") == "fanduel" and r.get("market") in ALT for r in d.get("rows") or []):
            d["_commit"] = line[:8]
            return d
    return None


def player_rows(d: dict) -> pd.DataFrame:
    """Tidy rows: book, stat, player, side (Over/Under), line, american, alt(bool)."""
    out = []
    for r in d.get("rows") or []:
        mk = r.get("market")
        if mk not in STAT or r.get("book") not in ("fanduel", "pinnacle"):
            continue
        player, side = r.get("player"), r.get("side") or ""
        if not player:   # rush_rec_yards rows: side = "Name Over"
            parts = side.rsplit(" ", 1)
            if len(parts) != 2:
                continue
            player, side = parts
        out.append(dict(book=r["book"], stat=STAT[mk], market=mk, player=player, side=side,
                        line=float(r["line"]), american=float(r["american"]), alt=mk in ALT))
    return pd.DataFrame(out)


def be(american: float) -> float:
    return abs(american) / (abs(american) + 100) if american < 0 else 100 / (american + 100)


def fd_main(df: pd.DataFrame, player: str, stat: str) -> tuple[float, float, float] | None:
    """FanDuel main line (line, over, under) for a player-stat: the two-sided line closest to even."""
    m = df[(df.book == "fanduel") & (df.player == player) & (df.stat == stat) & (~df.alt)]
    best = None
    for line, g in m.groupby("line"):
        o, u = g[g.side == "Over"], g[g.side == "Under"]
        if o.empty or u.empty:
            continue
        ov, un = o.american.iloc[0], u.american.iloc[0]
        score = abs(be(ov) - be(un))
        if best is None or score < best[0]:
            best = (score, line, ov, un)
    return None if best is None else best[1:]


def fd_ladder(df: pd.DataFrame, player: str, stat: str) -> pd.DataFrame:
    """FanDuel Over rungs (alt + main) for a player-stat: columns line, american, be. One row per line."""
    m = df[(df.book == "fanduel") & (df.player == player) & (df.stat == stat) & (df.side == "Over")]
    m = m.assign(be=m.american.map(be)).sort_values(["line", "alt"]).drop_duplicates("line", keep="last")
    return m[["line", "american", "be"]].reset_index(drop=True)


def pinnacle_fair(df: pd.DataFrame, player: str, stat: str) -> tuple[float, float] | None:
    """Pinnacle main line and its no-vig over chance (multiplicative)."""
    m = df[(df.book == "pinnacle") & (df.player == player) & (df.stat == stat)]
    for line, g in m.groupby("line"):
        o, u = g[g.side == "Over"], g[g.side == "Under"]
        if len(o) and len(u):
            po, pu = be(o.american.iloc[0]), be(u.american.iloc[0])
            return line, po / (po + pu)
    return None
