"""Timestamped game lines for scenario anchoring (data/odds_history/clean/quotes_game_lines.csv.gz).

line_as_of(game_id, as_of) returns the newest main (non-alt) pregame spread and total quoted strictly before
``as_of`` (and before kickoff), preferring the sharp book. Every value carries the book and snapshot time it came
from; nothing is filled when a market is missing.
"""
from __future__ import annotations

import os

import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PATH = os.path.join(REPO, "data", "odds_history", "clean", "quotes_game_lines.csv.gz")
BOOKS = ("pinnacle", "fanduel", "draftkings", "betmgm", "williamhill_us", "betrivers", "bet365")
_C: dict = {}


def quotes() -> pd.DataFrame:
    if "q" not in _C:
        q = pd.read_csv(PATH)
        q = q[q.pregame.astype(bool) & ~q.alt.astype(bool) & q.market.isin(["spread", "total"]) &
              q.book.isin(BOOKS)].copy()
        q["snap"] = pd.to_datetime(q.snapshot_utc, utc=True)
        q["ko"] = pd.to_datetime(q.kickoff_utc, utc=True)
        q = q[q.snap < q.ko]
        _C["q"] = q
    return _C["q"]


def line_as_of(game_id: str, as_of) -> dict | None:
    as_of = pd.Timestamp(as_of)
    as_of = as_of.tz_localize("UTC") if as_of.tzinfo is None else as_of.tz_convert("UTC")
    q = quotes()
    g = q[(q.game_id == game_id) & (q.snap < as_of)]
    if g.empty:
        return None
    out = {"game_id": game_id, "as_of": as_of.isoformat()}
    for book in BOOKS:
        b = g[g.book == book]
        sp = b[(b.market == "spread") & (b.selection == "home")].sort_values("snap")
        to = b[(b.market == "total") & (b.selection == "over")].sort_values("snap")
        if len(sp) and len(to):
            s, t = sp.iloc[-1], to.iloc[-1]
            out.update(book=book, home_margin=-float(s.line), total=float(t.line),
                       spread_snapshot_utc=s.snap.isoformat(), total_snapshot_utc=t.snap.isoformat(),
                       kickoff_utc=s.ko.isoformat())
            assert s.snap < as_of and t.snap < as_of and s.snap < s.ko
            return out
    return None
