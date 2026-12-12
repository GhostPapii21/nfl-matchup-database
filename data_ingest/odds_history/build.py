"""Build the timestamped odds + results dataset (deliverable 3).

Raw sources are read in place and never modified:
  A. data/historical/odds_canonical/ghost6_inventory/sportsbook_observations.csv.gz  (Odds API bodies, wk 3-9)
  G. every saved Odds API v4 body: odds_canonical/blitz_v2/raw_oddsapi, odds_history/alt_ladders_wk8_9/raw
     (incl. FanDuel props ~15 min before kickoff for 2024 and 2025)
  B. pregame/line_history/*.jsonl                                                  (Odds API, wk 10)
  C. every committed version of pregame/direct_lines/<game>.json in git history    (FanDuel / Pinnacle direct, 11-16 on)
  D. pregame/price_freezes/*/freeze_*.json                                          (Action Network multi-book, wk 12 on)
  E. data/odds_history/raw/oddsapi_historical/*.json.gz                             (Odds API historical backfill, if run)
  F. data/historical/nflverse/games.csv                                             (kickoffs, results, one consensus line)

Outputs (rebuilt from raw each run; delete-and-rewrite is safe because nothing here is raw):
  data/odds_history/clean/quotes_game_lines.csv.gz   one row per outcome per snapshot (moneyline/spread/total, full game)
  data/odds_history/clean/quotes_props.csv.gz        same for receiving yards, receptions, rushing yards (main + alt)
  data/odds_history/clean/results_2024_2026.csv      kickoff and final score per game
  data/odds_history/features/game_lines_open_close.csv  first and last PRE-KICKOFF main line per game x book x market,
                                                     with Pinnacle de-vigged close (betmath) and close lag
  data/odds_history/COVERAGE.md                      what exists by week x book

Leakage guard: every quote carries snapshot_utc and pregame = snapshot_utc < kickoff_utc. Features use only pregame
rows. Rows whose time is a book update time rather than our capture time are flagged ts_kind=book_update.
Needs full git history for source C (`git fetch --unshallow` in CI).

  python -m data_ingest.odds_history.build
"""
from __future__ import annotations

import glob
import gzip
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from betmath import devig  # noqa: E402
from pregame.odds import TEAM  # noqa: E402

OUT = ROOT / "data" / "odds_history"
ET = ZoneInfo("America/New_York")
SEASONS = (2024, 2025, 2026)
RAW_ODDSAPI_DIRS = ("data/historical/odds_canonical/blitz_v2/raw_oddsapi", "data/odds_history/alt_ladders_wk8_9/raw")
ABBR = set(TEAM.values())
PROP_MAP = {"player_reception_yds": "receiving_yards", "player_receptions": "receptions", "player_rush_yds": "rushing_yards",
            "receiving_yards": "receiving_yards", "receptions": "receptions", "rushing_yards": "rushing_yards",
            "alt_receiving_yards": "receiving_yards", "alt_rushing_yards": "rushing_yards", "alt_receptions": "receptions",
            "player_pass_yds": "passing_yards", "passing_yards": "passing_yards", "alt_passing_yards": "passing_yards",
            "player_rush_reception_yds": "rush_rec_yards", "rush_rec_yards": "rush_rec_yards",
            "alt_rush_rec_yards": "rush_rec_yards",
            # touchdowns: one market, line 0.5 = anytime, 1.5 = 2+; selection over = scores
            "player_anytime_td": "anytime_td", "anytime_td": "anytime_td", "td_2plus": "anytime_td"}
GAME_MAP = {"h2h": "moneyline", "moneyline": "moneyline", "spreads": "spread", "spread": "spread",
            "totals": "total", "total": "total"}
COLS = ["game_id", "season", "week", "kickoff_utc", "book", "market", "player", "selection", "line", "american", "alt",
        "snapshot_utc", "ts_kind", "source", "source_ref"]


def _iso(ts) -> str | None:
    if ts is None or (isinstance(ts, float) and pd.isna(ts)) or ts == "":
        return None
    t = pd.Timestamp(ts)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def schedule() -> pd.DataFrame:
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
    g = g[g.season.isin(SEASONS)].copy()
    g["kickoff_utc"] = [datetime.fromisoformat(f"{d}T{t}").replace(tzinfo=ET).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                        if isinstance(t, str) else None for d, t in zip(g.gameday, g.gametime)]
    return g[["game_id", "season", "week", "gameday", "kickoff_utc", "away_team", "home_team", "away_score", "home_score",
              "spread_line", "total_line", "home_moneyline", "away_moneyline", "game_type"]]


def _sel(name, home, away):
    """Map an outcome name to home/away/over/under."""
    if name is None:
        return None
    n = str(name).strip()
    if n.lower() in ("over", "under"):
        return n.lower()
    ab = n if n in ABBR else TEAM.get(n)
    if ab == home:
        return "home"
    if ab == away:
        return "away"
    return None


# ------------------------------------------------------------------------------------------------ source A
def src_ghost6(sched) -> list[dict]:
    p = ROOT / "data/historical/odds_canonical/ghost6_inventory/sportsbook_observations.csv.gz"
    d = pd.read_csv(p, low_memory=False)
    d = d[(d.period == "FT") & (d.platform_type == "sportsbook")]
    teams = sched.set_index("game_id")[["home_team", "away_team"]].to_dict("index")
    rows = []
    for r in d.itertuples():
        mk = str(r.market)
        alt = mk.endswith("_alternate")
        base = mk[:-len("_alternate")] if alt else mk
        if base in GAME_MAP:
            market = GAME_MAP[base]
        elif base in PROP_MAP:
            market = "player_" + PROP_MAP[base]
        else:
            continue
        t = teams.get(r.game_id)
        if not t:
            continue
        sel = _sel(r.selection, t["home_team"], t["away_team"])
        if sel is None:
            continue
        snap, kind = (r.snapshot_timestamp, "capture") if isinstance(r.snapshot_timestamp, str) else (r.book_update_timestamp, "book_update")
        rows.append({"game_id": r.game_id, "book": r.bookmaker, "market": market,
                     "player": r.player if isinstance(r.player, str) else None, "selection": sel,
                     "line": None if pd.isna(r.line) else float(r.line), "american": float(r.price), "alt": alt,
                     "snapshot_utc": _iso(snap), "ts_kind": kind, "source": "oddsapi_ghost6_inventory",
                     "source_ref": r.observation_id})
    return rows


# ------------------------------------------------------------------------------------------------ source B
def src_line_history(sched) -> list[dict]:
    teams = sched.set_index("game_id")[["home_team", "away_team"]].to_dict("index")
    rows = []
    for f in sorted(glob.glob(str(ROOT / "pregame/line_history/*.jsonl"))):
        gid = Path(f).stem
        t = teams.get(gid)
        if not t:
            continue
        for i, line in enumerate(Path(f).read_text().splitlines()):
            if not line.strip():
                continue
            s = json.loads(line)
            for mk, books in s["markets"].items():
                for book, q in books.items():
                    for name, price in (q.get("prices") or {}).items():
                        sel = _sel(name, t["home_team"], t["away_team"])
                        if sel is None or price is None:
                            continue
                        ln = q.get("line")
                        if mk == "spread" and ln is not None and sel == "away":
                            ln = -ln  # stored line is the home team's point
                        rows.append({"game_id": gid, "book": book, "market": GAME_MAP[mk], "player": None, "selection": sel,
                                     "line": ln, "american": float(price), "alt": False, "snapshot_utc": _iso(s["t"]),
                                     "ts_kind": "capture", "source": "oddsapi_line_history",
                                     "source_ref": f"{Path(f).name}:{i + 1}"})
    return rows


# ------------------------------------------------------------------------------------------------ source C
def _git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout


def src_direct_lines_git(sched, ref: str = "HEAD") -> list[dict]:
    teams = sched.set_index("game_id")[["home_team", "away_team"]].to_dict("index")
    log = _git("log", "--format=@%H", "--name-only", ref, "--", "pregame/direct_lines/")
    pairs, commit = [], None
    for ln in log.splitlines():
        if ln.startswith("@"):
            commit = ln[1:]
        elif re.match(r"^pregame/direct_lines/(near_ko/)?20\d\d_\d\d_[A-Z]+_[A-Z]+\.json$", ln):
            pairs.append((commit, ln))
    rows, seen = [], set()
    for commit, path in pairs:
        try:
            doc = json.loads(_git("show", f"{commit}:{path}"))
        except Exception:
            continue
        gid, ts = doc.get("game_id") or Path(path).stem, _iso(doc.get("retrieved_utc"))
        if (gid, ts) in seen:
            continue
        seen.add((gid, ts))
        t = teams.get(gid)
        if not t:
            continue
        for r in doc.get("rows", []):
            m = r.get("market")
            if m in GAME_MAP:
                market, alt = GAME_MAP[m], False
            elif m in PROP_MAP:
                market, alt = "player_" + PROP_MAP[m], m.startswith("alt_") or m == "td_2plus"
            else:
                continue
            sel = _sel(r.get("side"), t["home_team"], t["away_team"])
            if sel is None or r.get("american") is None:
                continue
            ln = r.get("line")
            if market == "moneyline":
                ln = None
            rows.append({"game_id": gid, "book": r.get("book"), "market": market, "player": r.get("player"),
                         "selection": sel, "line": None if ln is None else float(ln), "american": float(r["american"]),
                         "alt": alt, "snapshot_utc": ts, "ts_kind": "capture", "source": "direct_lines_git",
                         "source_ref": f"{commit[:10]}:{path}"})
    return rows


# ------------------------------------------------------------------------------------------------ source D
def src_price_freezes(sched) -> list[dict]:
    teams = sched.set_index("game_id")[["home_team", "away_team"]].to_dict("index")
    rows = []
    for f in sorted(glob.glob(str(ROOT / "pregame/price_freezes/*/freeze_*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        meta = d.get("meta", {})
        gid = meta.get("game_id")
        t = teams.get(gid)
        if not t:
            continue
        for r in d.get("rows", []):
            if r.get("book") in ("open", "consensus"):
                continue  # not a book quote with a known time
            m = r.get("market")
            player = r.get("player")
            if m in GAME_MAP:
                market = GAME_MAP[m]
            elif m in PROP_MAP:
                market = "player_" + PROP_MAP[m]
            else:
                continue
            for side, price in ((r.get("side_a"), r.get("price_a")), (r.get("side_b"), r.get("price_b"))):
                sel = _sel(side, t["home_team"], t["away_team"])
                if sel is None or price is None:
                    continue
                ln = r.get("line")
                if market == "spread" and ln is not None and side == r.get("side_b"):
                    ln = -ln  # stored line is side_a's point
                if market == "moneyline":
                    ln = None
                rows.append({"game_id": gid, "book": r.get("book"), "market": market, "player": player, "selection": sel,
                             "line": ln, "american": float(price), "alt": False,
                             "snapshot_utc": _iso(r.get("book_last_update") or meta.get("pulled_utc")),
                             "ts_kind": "capture", "source": "price_freeze_actionnetwork",
                             "source_ref": str(Path(f).relative_to(ROOT))})
    return rows


# ------------------------------------------------------------------------------------------------ source E
def src_oddsapi_backfill(sched) -> list[dict]:
    teams = {(r.away_team, r.home_team, r.gameday): r.game_id for r in sched.itertuples()}
    rows = []
    for f in sorted(glob.glob(str(OUT / "raw/oddsapi_historical/2*.json.gz"))):
        rec = json.load(gzip.open(f, "rt"))
        resp = rec.get("response") or {}
        snap = _iso(resp.get("timestamp") or rec.get("requested_utc"))
        for ev in resp.get("data", []):
            home, away = TEAM.get(ev.get("home_team")), TEAM.get(ev.get("away_team"))
            day = pd.Timestamp(ev.get("commence_time")).tz_convert(ET).strftime("%Y-%m-%d")
            gid = teams.get((away, home, day))
            if not gid:
                continue
            for bk in ev.get("bookmakers", []):
                for mk in bk.get("markets", []):
                    if mk.get("key") not in GAME_MAP:
                        continue
                    for o in mk.get("outcomes", []):
                        sel = _sel(o.get("name"), home, away)
                        if sel is None:
                            continue
                        rows.append({"game_id": gid, "book": bk.get("key"), "market": GAME_MAP[mk["key"]], "player": None,
                                     "selection": sel, "line": o.get("point"), "american": float(o["price"]), "alt": False,
                                     "snapshot_utc": snap, "ts_kind": "capture", "source": "oddsapi_historical_backfill",
                                     "source_ref": Path(f).name})
    return rows


# ------------------------------------------------------------------------------------------------ source G
def _events(doc):
    """Yield (snapshot_utc or None, event) from any Odds API v4 body shape saved in the repo."""
    if isinstance(doc, dict) and "response" in doc:
        doc = doc["response"]
    if isinstance(doc, dict) and "data" in doc:
        ts = doc.get("timestamp")
        data = doc["data"]
        for e in data if isinstance(data, list) else [data]:
            if isinstance(e, dict):
                yield ts, e
    elif isinstance(doc, list):
        for e in doc:
            if isinstance(e, dict) and "bookmakers" in e:
                yield None, e
    elif isinstance(doc, dict) and "bookmakers" in doc:
        yield None, doc


def src_raw_oddsapi(sched) -> list[dict]:
    """Every saved Odds API body in the repo (2024-2026): historical bodies carry their snapshot time; live bodies
    only the book's last update (flagged ts_kind=book_update)."""
    idx = {(r.away_team, r.home_team, r.gameday): r.game_id for r in sched.itertuples()}
    rows = []
    for d in RAW_ODDSAPI_DIRS:
        for f in sorted(glob.glob(str(ROOT / d / "*.json")) + glob.glob(str(ROOT / d / "*.json.gz"))):
            try:
                doc = json.load(gzip.open(f, "rt") if f.endswith(".gz") else open(f))
            except Exception:
                continue
            for ts, ev in _events(doc):
                home, away = TEAM.get(ev.get("home_team")), TEAM.get(ev.get("away_team"))
                if not ev.get("commence_time") or not home:
                    continue
                day = pd.Timestamp(ev["commence_time"]).tz_convert(ET).strftime("%Y-%m-%d")
                gid = idx.get((away, home, day))
                if not gid:
                    continue
                for bk in ev.get("bookmakers", []):
                    for mk in bk.get("markets", []):
                        key = mk.get("key", "")
                        alt = key.endswith("_alternate")
                        base = key[:-len("_alternate")] if alt else key
                        if base in GAME_MAP:
                            market = GAME_MAP[base]
                        elif base in PROP_MAP:
                            market = "player_" + PROP_MAP[base]
                        else:
                            continue
                        snap, kind = (ts, "capture") if ts else (mk.get("last_update") or bk.get("last_update"), "book_update")
                        for o in mk.get("outcomes", []):
                            sel = _sel(o.get("name"), home, away)
                            if sel is None or o.get("price") is None:
                                continue
                            ln = None if market == "moneyline" else o.get("point")
                            rows.append({"game_id": gid, "book": bk.get("key"), "market": market,
                                         "player": o.get("description") if market.startswith("player_") else None,
                                         "selection": sel, "line": ln, "american": float(o["price"]), "alt": alt,
                                         "snapshot_utc": _iso(snap), "ts_kind": kind, "source": "oddsapi_raw_bodies",
                                         "source_ref": str(Path(f).relative_to(ROOT))})
    return rows


# ------------------------------------------------------------------------------------------------ assembly
def assemble(rows: list[dict], sched: pd.DataFrame) -> pd.DataFrame:
    q = pd.DataFrame(rows)
    k = sched.set_index("game_id")
    q["season"] = q.game_id.map(k.season)
    q["week"] = q.game_id.map(k.week)
    q["kickoff_utc"] = q.game_id.map(k.kickoff_utc)
    q = q.dropna(subset=["snapshot_utc", "kickoff_utc"])
    q["pregame"] = q.snapshot_utc < q.kickoff_utc
    # Action Network's "open" and "consensus" are not book quotes taken at snapshot time: keep, but label them
    q.loc[q.book == "open", "ts_kind"] = "reported_open_line"
    q.loc[q.book == "consensus", "ts_kind"] = "consensus"
    q = q.drop_duplicates(subset=["game_id", "book", "market", "player", "selection", "line", "american", "alt", "snapshot_utc"])
    return q[COLS + ["pregame"]].sort_values(["game_id", "market", "book", "snapshot_utc", "selection"]).reset_index(drop=True)


def main_lines(q: pd.DataFrame) -> pd.DataFrame:
    """Pair two-way main-market quotes per snapshot: one row per game x book x market x snapshot with both prices.
    Where a book shows several lines in one snapshot, the main line is the one whose two prices are closest."""
    g = q[(q.market.isin(["moneyline", "spread", "total"])) & (~q.alt) & q.pregame
          & q.ts_kind.isin(["capture", "book_update"])].copy()
    a_sel = {"moneyline": "home", "spread": "home", "total": "over"}
    out = []
    for (gid, book, mk, ts), x in g.groupby(["game_id", "book", "market", "snapshot_utc"], sort=False):
        sa = a_sel[mk]
        sb = "away" if sa == "home" else "under"
        A = x[x.selection == sa]
        B = x[x.selection == sb]
        best = None
        for ra in A.itertuples():
            want = None if mk == "moneyline" else (-ra.line if mk == "spread" else ra.line)
            for rb in B.itertuples():
                if mk != "moneyline" and (rb.line is None or pd.isna(rb.line) or abs(rb.line - want) > 1e-9):
                    continue
                try:
                    pa, pb = devig([ra.american, rb.american])
                except ValueError:
                    continue
                score = abs(pa - 0.5) if mk != "moneyline" else 0
                if best is None or score < best[0]:
                    best = (score, ra, rb, pa)
        if best:
            _, ra, rb, pa = best
            out.append({"game_id": gid, "season": ra.season, "week": ra.week, "kickoff_utc": ra.kickoff_utc, "book": book, "market": mk,
                        "line_a": ra.line, "price_a": ra.american, "price_b": rb.american, "novig_a": round(pa, 5),
                        "snapshot_utc": ts, "ts_kind": ra.ts_kind, "source": ra.source})
    return pd.DataFrame(out)


def open_close(ml: pd.DataFrame, now: str | None = None) -> pd.DataFrame:
    """First and last pre-kickoff main line per game x book x market (a = home side, or over).
    close_final is False while the game has not kicked off yet (the "close" is just the latest quote)."""
    now = now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for (gid, book, mk), x in ml.sort_values("snapshot_utc").groupby(["game_id", "book", "market"]):
        o, c = x.iloc[0], x.iloc[-1]
        lag = (pd.Timestamp(c.kickoff_utc) - pd.Timestamp(c.snapshot_utc)).total_seconds() / 60
        rows.append({"game_id": gid, "season": c.season, "week": c.week, "kickoff_utc": c.kickoff_utc, "book": book, "market": mk,
                     "n_snapshots": len(x), "open_utc": o.snapshot_utc, "open_line_a": o.line_a, "open_price_a": o.price_a,
                     "open_price_b": o.price_b, "open_novig_a": o.novig_a, "close_utc": c.snapshot_utc,
                     "close_lag_min": round(lag, 1), "close_line_a": c.line_a, "close_price_a": c.price_a,
                     "close_price_b": c.price_b, "close_novig_a": c.novig_a, "close_ts_kind": c.ts_kind,
                     "close_source": c.source, "close_final": c.kickoff_utc <= now})
    return pd.DataFrame(rows)


def coverage_md(q: pd.DataFrame, oc: pd.DataFrame) -> str:
    gl = q[q.market.isin(["moneyline", "spread", "total"]) & q.pregame]
    pr = q[q.market.str.startswith("player_") & q.pregame]
    books = ["pinnacle", "fanduel", "draftkings", "williamhill_us", "betmgm", "circasports", "bet365", "betrivers", "bovada"]
    lines = ["# Odds history coverage", "",
             f"Built {datetime.now(timezone.utc):%Y-%m-%d %H:%MZ} by `python -m data_ingest.odds_history.build`. "
             "Pre-kickoff quotes only. Cells = games with at least one main-line quote.", "",
             "## Game lines (moneyline / spread / total), games covered", "",
             "| Week | " + " | ".join(books) + " |", "|---|" + "---:|" * len(books)]
    for (sn, w), x in gl.groupby(["season", "week"]):
        lines.append(f"| {int(sn)} wk {int(w)} | " + " | ".join(str(x[x.book == b].game_id.nunique() or "") for b in books) + " |")
    lines += ["", "## Pinnacle spread: snapshots per game and how close to kickoff the last one is", "",
              "| Week | games (kicked off) | median snapshots | median close lag (min) |", "|---|---:|---:|---:|"]
    p = oc[(oc.book == "pinnacle") & (oc.market == "spread") & oc.close_final]
    for (sn, w), x in p.groupby(["season", "week"]):
        lines.append(f"| {int(sn)} wk {int(w)} | {len(x)} | {x.n_snapshots.median():.0f} | {x.close_lag_min.median():.0f} |")
    lines += ["", "## Player props (receiving yards, receptions, rushing yards), games covered", "",
              "| Week | " + " | ".join(books[:3]) + " | alt rungs (all books) |", "|---|---:|---:|---:|---:|"]
    for (sn, w), x in pr.groupby(["season", "week"]):
        lines.append(f"| {int(sn)} wk {int(w)} | " + " | ".join(str(x[x.book == b].game_id.nunique() or "") for b in books[:3])
                     + f" | {int(x.alt.sum())} |")
    lines += ["", "Weeks with no row have no saved named-book quotes (2026 weeks 1-2: none; 2026 game lines weeks 1-5: none). The Odds API historical "
              "backfill (`data_ingest/odds_backfill`) fills weeks 1-11 once the API key is active."]
    return "\n".join(lines) + "\n"


def build(include_git: bool = True) -> dict:
    sched = schedule()
    rows = (src_ghost6(sched) + src_raw_oddsapi(sched) + src_line_history(sched) + src_price_freezes(sched)
            + src_oddsapi_backfill(sched))
    if include_git:
        rows += src_direct_lines_git(sched)
    q = assemble(rows, sched)
    (OUT / "clean").mkdir(parents=True, exist_ok=True)
    (OUT / "features").mkdir(parents=True, exist_ok=True)
    gl = q[q.market.isin(["moneyline", "spread", "total"])]
    gl.to_csv(OUT / "clean/quotes_game_lines.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    q[q.market.str.startswith("player_")].to_csv(OUT / "clean/quotes_props.csv.gz", index=False,
                                                compression={"method": "gzip", "mtime": 0})
    res = sched.copy()
    res["final"] = res.home_score.notna()
    res.to_csv(OUT / "clean/results_2024_2026.csv", index=False)
    ml = main_lines(q)
    oc = open_close(ml)
    oc.to_csv(OUT / "features/game_lines_open_close.csv", index=False)
    (OUT / "COVERAGE.md").write_text(coverage_md(q, oc))
    return {"quotes": len(q), "game_line_quotes": len(gl), "prop_quotes": int((q.market.str.startswith("player_")).sum()),
            "pregame_share": round(float(q.pregame.mean()), 4), "games_with_lines": int(gl.game_id.nunique()),
            "open_close_rows": len(oc), "by_source": q.source.value_counts().to_dict()}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2, default=str))
