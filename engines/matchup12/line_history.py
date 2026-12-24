"""Every FanDuel main receiving / rushing yards line we ever saved for a season, latest one before kickoff per player.

Sources, merged (research only):
  1. data/odds_history/clean/quotes_props.csv.gz (Odds API history; 2026 is patchy: wk10 1 game, wk14 2 games)
  2. every git version of pregame/direct_lines/<game>.json, on any ref (each refresh overwrote the file, git kept them)
  3. branch data/prop-captures: post-inactives captures by tools/capture_postinactive_props.py (Render cron)
Only quotes retrieved strictly before kickoff count. Needs full git history (`git fetch --unshallow`).

    python -m engines.matchup12.line_history --season 2026      # writes runs/matchup12/lines_last_prekick_<s>.csv
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess

import numpy as np
import pandas as pd

from . import data
from .edge_layer import kickoffs

MK = {"receiving_yards": "rec_line", "rushing_yards": "rush_line",
      "player_receiving_yards": "rec_line", "player_rushing_yards": "rush_line"}


def _git(*a):
    return subprocess.run(["git", "-C", data.REPO, *a], capture_output=True, text=True).stdout


def _rows_from_doc(d, rows):
    for r in d.get("rows", []):
        if r.get("book") == "fanduel" and r.get("side") == "Over" and r.get("market") in ("receiving_yards", "rushing_yards"):
            rows.append((d["game_id"], r["player"], MK[r["market"]], r["line"], d["retrieved_utc"]))


def git_direct_lines(season: int) -> pd.DataFrame:
    _git("fetch", "-q", "origin", "data/prop-captures:refs/remotes/origin/data/prop-captures")
    seen, rows = set(), []
    for path in ("pregame/direct_lines", "captures"):
        for c in _git("log", "--all", "--format=%H", "--", path).split():
            for line in _git("ls-tree", "-r", c, path).splitlines():
                meta, p = line.split("\t")
                blob = meta.split()[2]
                if not p.endswith(".json") or not os.path.basename(p).startswith("20"):
                    continue
                if blob in seen:
                    continue
                seen.add(blob)
                try:
                    d = json.loads(_git("cat-file", "-p", blob))
                except ValueError:
                    continue
                if str(d.get("game_id", "")).startswith(str(season)):
                    _rows_from_doc(d, rows)
    return pd.DataFrame(rows, columns=["game_id", "player", "market", "line", "ts"]).assign(src="direct_lines")


def quotes_props(season: int) -> pd.DataFrame:
    q = pd.read_csv(os.path.join(data.REPO, "data/odds_history/clean/quotes_props.csv.gz"),
                    usecols=["game_id", "season", "book", "market", "player", "selection", "line", "alt", "snapshot_utc"])
    q = q[(q.season == season) & (q.book == "fanduel") & (q.alt == False) & (q.selection == "over")
          & q.market.isin(["player_receiving_yards", "player_rushing_yards"])]
    return pd.DataFrame({"game_id": q.game_id, "player": q.player, "market": q.market.map(MK), "line": q.line,
                         "ts": q.snapshot_utc, "src": "quotes_props"})


def last_prekick(season: int, as_of: str | None = None) -> pd.DataFrame:
    x = pd.concat([quotes_props(season), git_direct_lines(season)])
    x["ts"] = pd.to_datetime(x.ts, utc=True, format="mixed")
    x["ko"] = x.game_id.map(kickoffs(season))
    x = x[x.ts < x.ko]
    if as_of:
        x = x[x.ts < pd.Timestamp(as_of)]
    x["hrs_before_ko"] = (x.ko - x.ts).dt.total_seconds() / 3600
    return x.sort_values("ts").groupby(["game_id", "player", "market"]).tail(1).reset_index(drop=True)


def wide(last: pd.DataFrame) -> pd.DataFrame:
    w = last.pivot_table(index=["game_id", "player"], columns="market", values="line").reset_index()
    w.columns.name = None
    for c in ("rec_line", "rush_line"):
        if c not in w:
            w[c] = np.nan
    return w


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    a = ap.parse_args(argv)
    last = last_prekick(a.season)
    out = os.path.join(data.REPO, f"runs/matchup12/lines_last_prekick_{a.season}.csv")
    last.to_csv(out, index=False)
    last["week"] = last.game_id.str[5:7].astype(int)
    print(last.groupby("week").agg(games=("game_id", "nunique"), median_hrs=("hrs_before_ko", "median")).round(2))
    print("wrote", out)


if __name__ == "__main__":
    main()
