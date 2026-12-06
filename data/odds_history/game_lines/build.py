"""Build the 2026 timestamped game-line history (spread, total, moneyline) joined to results.

Deliverable 3 of the market-aware upgrade (CLAUDE.md). Reads raw sources and never writes to them:

  A. data/historical/odds_canonical/ghost6_inventory/sportsbook_observations.csv.gz  (weeks 6-9, Odds API exports)
  B. pregame/line_history/*.jsonl                                                  (week 10, Odds API snapshots)
  C. every committed version of pregame/direct_lines/<game>.json in git history       (weeks 11+, Pinnacle,
     FanDuel and Action Network's multi-book feed, one version per scheduled run)
  D. data/historical/nflverse/games.csv                                             (schedule, kickoff, results)

Writes (all derived, safe to delete and rebuild):

  snapshots.csv.gz   one row per quote side: game, captured time, book, market, side, line, price
  open_close.csv     per game x book x market: first and last pre-kickoff pair, de-vigged, with minutes to kickoff
  games.csv          2026 schedule + results + Pinnacle open/close summary

Run from the repo root:  python3 data/odds_history/game_lines/build.py
Needs the full git history (git fetch --unshallow) for source C.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from betmath import devig, implied_prob  # noqa: E402
from betmath.odds import decimal_to_american  # noqa: E402
from pregame.sportsbooks import team_of  # noqa: E402
from source_adapters.team_codes import ALIASES, CANONICAL, canon  # noqa: E402

SEASON = 2026
GHOST6 = ROOT / "data/historical/odds_canonical/ghost6_inventory/sportsbook_observations.csv.gz"
LINE_HISTORY = ROOT / "pregame/line_history"
DIRECT = "pregame/direct_lines"
GAMES = ROOT / "data/historical/nflverse/games.csv"
ET = ZoneInfo("America/New_York")
MARKETS = ("spread", "total", "moneyline")
COLS = ["game_id", "captured_utc", "time_basis", "source", "book", "market", "side", "line", "american"]


# ------------------------------------------------------------------------------------------------ helpers
def team_code(text) -> str | None:
    """Full name ('New Orleans Saints'), nickname or code ('NO', 'LAR') -> canonical code."""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return None
    t = str(text).strip()
    if t.upper() in CANONICAL or t.upper() in ALIASES:
        return canon(t.upper())
    c = team_of(t)
    return canon(c) if c else None


def side_of(text, home: str, away: str) -> str | None:
    t = str(text).strip().lower()
    if t in ("over", "under"):
        return t
    c = team_code(text)
    return "home" if c == home else "away" if c == away else None


def iso(ts) -> str | None:
    if ts is None or (isinstance(ts, float) and pd.isna(ts)) or ts == "":
        return None
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ") if pd.Timestamp(ts).tzinfo \
        else pd.Timestamp(ts).tz_localize("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def schedule() -> pd.DataFrame:
    g = pd.read_csv(GAMES)
    g = g[(g.season == SEASON)].copy()
    g["kickoff_utc"] = [
        datetime.fromisoformat(f"{d}T{t}").replace(tzinfo=ET).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for d, t in zip(g.gameday, g.gametime)]
    return g.set_index("game_id")


# ------------------------------------------------------------------------------------------------ source A
def from_ghost6(sched: pd.DataFrame) -> tuple[list[dict], dict]:
    o = pd.read_csv(GHOST6, low_memory=False)
    o = o[o.market.isin(["h2h", "spreads", "totals"]) & (o.period == "FT") & o.game_id.isin(sched.index)]
    rows, dropped = [], {"no_timestamp": 0, "unknown_side": 0}
    mk = {"h2h": "moneyline", "spreads": "spread", "totals": "total"}
    for r in o.itertuples(index=False):
        g = sched.loc[r.game_id]
        if pd.notna(r.snapshot_timestamp):
            ts, basis = iso(r.snapshot_timestamp), "capture"
        elif pd.notna(r.market_update_timestamp):
            ts, basis = iso(r.market_update_timestamp), "book_update"   # price was posted then; capture unknown
        else:
            dropped["no_timestamp"] += 1
            continue
        side = side_of(r.selection, g.home_team, g.away_team)
        if side is None:
            dropped["unknown_side"] += 1
            continue
        price = float(r.price)
        am = decimal_to_american(price) if r.odds_format == "decimal" else price
        rows.append(dict(game_id=r.game_id, captured_utc=ts, time_basis=basis, source="oddsapi_ghost6",
                         book=r.bookmaker, market=mk[r.market], side=side,
                         line=None if pd.isna(r.line) else float(r.line), american=round(am)))
    return rows, dropped


# ------------------------------------------------------------------------------------------------ source B
def from_line_history(sched: pd.DataFrame) -> list[dict]:
    rows = []
    for f in sorted(LINE_HISTORY.glob("*.jsonl")):
        gid = f.stem
        if gid not in sched.index:
            continue
        g = sched.loc[gid]
        for ln in f.read_text().splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            for market, books in d["markets"].items():
                if market not in MARKETS:
                    continue
                for book, q in books.items():
                    for name, price in (q.get("prices") or {}).items():
                        side = side_of(name, g.home_team, g.away_team)
                        if side is None or price is None:
                            continue
                        line = q.get("line")
                        if market == "spread" and line is not None:   # stored as the home handicap
                            line = float(line) if side == "home" else -float(line)
                        rows.append(dict(game_id=gid, captured_utc=iso(d["t"]), time_basis="capture",
                                         source="oddsapi_line_history", book=book, market=market, side=side,
                                         line=None if line is None or market == "moneyline" else float(line),
                                         american=round(float(price))))
    return rows


# ------------------------------------------------------------------------------------------------ source C
def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def direct_line_versions() -> dict[str, str]:
    """blob sha -> path, over every commit on any local or remote branch that touched pregame/direct_lines."""
    if _git("rev-parse", "--is-shallow-repository").strip() == "true":
        raise SystemExit("shallow clone: run `git fetch --unshallow origin main` first so every snapshot is visible")
    blobs: dict[str, str] = {}
    for c in _git("rev-list", "--all", "--", DIRECT).split():
        for ln in _git("ls-tree", "-r", c, DIRECT).splitlines():
            meta, path = ln.split("\t")
            name = path.rsplit("/", 1)[-1]
            if name.startswith(f"{SEASON}_") and name.endswith(".json"):
                blobs.setdefault(meta.split()[2], path)
    return blobs


def _cat_blobs(shas: list[str]) -> dict[str, bytes]:
    p = subprocess.run(["git", "-C", str(ROOT), "cat-file", "--batch"], input="\n".join(shas).encode() + b"\n",
                       capture_output=True, check=True)
    out, buf, i = {}, p.stdout, 0
    for sha in shas:
        nl = buf.index(b"\n", i)
        size = int(buf[i:nl].split()[2])
        out[sha] = buf[nl + 1: nl + 1 + size]
        i = nl + 1 + size + 1
    return out


def from_direct_lines(sched: pd.DataFrame) -> tuple[list[dict], dict]:
    blobs = direct_line_versions()
    bodies = _cat_blobs(list(blobs))
    rows, stats = [], {"file_versions": len(blobs), "unscheduled_game": 0}
    for sha, body in bodies.items():
        d = json.loads(body)
        gid = d.get("game_id")
        if gid not in sched.index:
            stats["unscheduled_game"] += 1
            continue
        g = sched.loc[gid]
        ts = iso(d["retrieved_utc"])
        for r in d.get("rows", []):
            if r.get("player") is not None or r.get("market") not in MARKETS or r.get("american") is None:
                continue
            if r.get("mname") and r["mname"] not in ("Spread", "Total Points", "Moneyline"):
                continue   # FanDuel alternates
            side = side_of(r.get("side"), g.home_team, g.away_team)
            if side is None:
                continue
            book = r["book"]
            src, basis = "direct", "capture"
            if r.get("reference_only"):
                src = "actionnetwork"
                if book == "open":
                    book, basis = "an_open", "reported_open"   # Action Network's opening line, read at this time
                elif book == "consensus":
                    book = "an_consensus"
            line = r.get("line")
            rows.append(dict(game_id=gid, captured_utc=ts, time_basis=basis, source=src, book=book,
                             market=r["market"], side=side,
                             line=None if line is None or r["market"] == "moneyline" else float(line),
                             american=round(float(r["american"]))))
    return rows, stats


# ------------------------------------------------------------------------------------------------ pairing
def _pairs(snap: pd.DataFrame) -> pd.DataFrame:
    """Two-way pairs per (game, captured, source, book, market): home/away or over/under at matching lines.
    Where a book shows several lines (Pinnacle alternates, which its scraper does not flag), keep the pair
    with the lowest overround: that is the main line. main_rule records whether a choice was made."""
    out = []
    keys = ["game_id", "captured_utc", "time_basis", "source", "book", "market"]
    for k, grp in snap.groupby(keys, sort=False, dropna=False):
        market = k[-1]
        a_side, b_side = ("over", "under") if market == "total" else ("home", "away")
        A, B = grp[grp.side == a_side], grp[grp.side == b_side]
        cands = []
        for ra in A.itertuples(index=False):
            for rb in B.itertuples(index=False):
                if market == "total" and ra.line != rb.line:
                    continue
                if market == "spread" and (pd.isna(ra.line) or pd.isna(rb.line) or abs(ra.line + rb.line) > 1e-9):
                    continue
                cands.append((implied_prob(ra.american) + implied_prob(rb.american), ra, rb))
        if not cands:
            continue
        cands.sort(key=lambda c: c[0])
        ovr, ra, rb = cands[0]
        line = ra.line if market != "moneyline" else None
        out.append(dict(zip(keys, k)) | dict(line=line, price_a=ra.american, price_b=rb.american,
                                             overround=round(ovr - 1, 5),
                                             main_rule="min_overround" if len(cands) > 1 else "single"))
    return pd.DataFrame(out)


def _fair(p: pd.DataFrame) -> pd.DataFrame:
    p = p.copy()
    p["fair_a_mult"] = [round(devig([a, b])[0], 5) for a, b in zip(p.price_a, p.price_b)]
    p["fair_a_power"] = [round(devig([a, b], "power")[0], 5) for a, b in zip(p.price_a, p.price_b)]
    return p


def open_close(pairs: pd.DataFrame) -> pd.DataFrame:
    """First and last pre-kickoff pair per game x book x market. 'close' is the LAST SAVED quote, not the market
    close: close_mins_to_kick says how far before kickoff it was taken. Reported opens are kept apart."""
    pre = pairs[pairs.pregame & (pairs.time_basis != "reported_open")].sort_values("captured_utc")
    keys = ["game_id", "book", "market"]
    first, last = pre.groupby(keys).head(1), pre.groupby(keys).tail(1)
    n = pre.groupby(keys).size().rename("n_snapshots")
    keep = ["captured_utc", "mins_to_kick", "line", "price_a", "price_b", "overround", "fair_a_mult", "fair_a_power",
            "source", "time_basis", "main_rule"]
    oc = first.set_index(keys)[keep].add_prefix("open_").join(last.set_index(keys)[keep].add_prefix("close_")).join(n)
    return oc.reset_index()


# ------------------------------------------------------------------------------------------------ main
def build() -> dict:
    sched = schedule()
    a, a_drop = from_ghost6(sched)
    b = from_line_history(sched)
    c, c_stats = from_direct_lines(sched)
    snap = pd.DataFrame(a + b + c, columns=COLS)
    n_raw = len(snap)
    snap = snap.drop_duplicates().reset_index(drop=True)
    kick = pd.to_datetime(sched.kickoff_utc)
    snap["kickoff_utc"] = snap.game_id.map(sched.kickoff_utc)
    snap["week"] = snap.game_id.map(sched.week).astype(int)
    mins = (snap.game_id.map(kick) - pd.to_datetime(snap.captured_utc)).dt.total_seconds() / 60
    snap["mins_to_kick"] = mins.round(1)
    snap["pregame"] = snap.mins_to_kick > 0
    snap = snap.sort_values(["game_id", "market", "book", "captured_utc", "side"]).reset_index(drop=True)
    snap.to_csv(OUT / "snapshots.csv.gz", index=False)

    pairs = _fair(_pairs(snap.drop(columns=["kickoff_utc", "week", "mins_to_kick", "pregame"])))
    pairs["mins_to_kick"] = ((pairs.game_id.map(kick) - pd.to_datetime(pairs.captured_utc)).dt.total_seconds() / 60).round(1)
    pairs["pregame"] = pairs.mins_to_kick > 0
    oc = open_close(pairs)
    oc.insert(1, "week", oc.game_id.map(sched.week).astype(int))
    oc.to_csv(OUT / "open_close.csv", index=False)

    # games: schedule + results + Pinnacle open/close (side a = home for spread/ML, over for total)
    g = sched[["week", "gameday", "kickoff_utc", "away_team", "home_team", "away_score", "home_score",
               "result", "total", "spread_line", "total_line"]].rename(
        columns={"result": "home_margin", "total": "total_points",
                 "spread_line": "nflverse_spread_line", "total_line": "nflverse_total_line"})
    pin = oc[oc.book == "pinnacle"].set_index(["game_id", "market"])
    for m in MARKETS:
        sub = pin.xs(m, level="market") if m in pin.index.get_level_values("market") else pd.DataFrame()
        for col in ["open_line", "close_line", "close_fair_a_mult", "close_mins_to_kick"]:
            if m == "moneyline" and "line" in col:
                continue
            g[f"pin_{m}_{col}"] = sub[col] if col in sub else None
    g.reset_index().to_csv(OUT / "games.csv", index=False)

    summary = dict(
        built_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        snapshot_rows=len(snap), duplicate_rows_dropped=n_raw - len(snap),
        pregame_rows=int(snap.pregame.sum()), post_kick_rows=int((~snap.pregame).sum()),
        ghost6_dropped=a_drop, direct_lines=c_stats, pairs=len(pairs),
        pairs_main_chosen_by_min_overround=int((pairs.main_rule == "min_overround").sum()),
        games_with_any_quote=int(snap.game_id.nunique()),
        games_with_pinnacle_close=int(oc[(oc.book == "pinnacle")].game_id.nunique()),
        by_week_book=snap[snap.pregame].groupby(["week", "book"]).size().unstack(fill_value=0).to_dict(orient="index"),
    )
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=int) + "\n")
    return summary


if __name__ == "__main__":
    s = build()
    print(json.dumps({k: v for k, v in s.items() if k != "by_week_book"}, indent=1))
