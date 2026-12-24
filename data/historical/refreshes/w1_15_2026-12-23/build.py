"""Weeks 1-15 catch-up for the 2026 feeds that were behind (not NGS, PFF, Sharp or PFR). Research only.

    python data/historical/refreshes/w1_15_2026-12-23/build.py --pulls <dir> --stage nflverse|weather|espn|winrates|odds|all

<dir>/nflverse/  the nflverse release assets (injuries, depth_charts, stats_player_week for 2026)
<dir>/espn/      ESPN summary bodies <event>.json and scoreboard bodies sb_<week>.json (public JSON, kept out of git)
<dir>/espn_win_rates.html   the ESPN Analytics win-rate article

Nothing is filled in: a value the source does not print stays blank. Every existing file that another file pins by hash
or that a test pins to an older week is left alone, and the catch-up is written beside it. No paid odds call is made: the
odds stage only re-reads quotes already committed in this repository. Needs the full git history for that stage.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
NV = ROOT / "data/historical/nflverse"
ET = ZoneInfo("America/New_York")
REL = "https://github.com/nflverse/nflverse-data/releases/download"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/nfl"
WIN_RATES = "https://www.espn.com/nfl/story/_/id/49742016/2026-win-rates-team-player-rankings-pass-rush-run-stop-blocking"
APPROVED = ("fanduel", "draftkings", "pinnacle", "betmgm")
LAST = 15
ALIAS = {"WSH": "WAS", "LAR": "LA"}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pulled(p) -> datetime:
    return datetime.fromtimestamp(Path(p).stat().st_mtime, timezone.utc)


def rel(p) -> str:
    return str(Path(p).relative_to(ROOT))


def per_week(s) -> dict:
    return {str(int(k)): int(v) for k, v in s.value_counts().sort_index().items()}


def note(out: Path, at: datetime, **kw) -> None:
    """Provenance beside the file, in the format the other nflverse pulls use plus the ET pull time."""
    doc = {"file": rel(out), "pulled_utc": at.isoformat(timespec="seconds"), "pulled_et": at.astimezone(ET).isoformat(timespec="seconds"),
           "sha256": sha(out), "bytes": out.stat().st_size, "season": 2026, **kw,
           "written_by": "python " + rel(__file__), "research_only": True}
    side = out.with_name(re.sub(r"\.(parquet|csv\.gz|csv)$", "", out.name) + ".provenance.json")
    side.write_text(json.dumps(doc, indent=1) + "\n")
    print(rel(out), doc["bytes"], "bytes")


def write_csv(d: pd.DataFrame, out: Path, eol: str = "\n") -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    kw = {"compression": {"method": "gzip", "mtime": 0, "compresslevel": 9}} if out.suffix == ".gz" else {}
    d.to_csv(out, index=False, lineterminator=eol, **kw)


def schedule() -> pd.DataFrame:
    f = sorted(NV.glob("games_2026_pulled_*.csv"))[-1]
    g = pd.read_csv(f)
    g = g[(g.season == 2026) & (g.game_type == "REG") & (g.week <= LAST)].copy()
    assert len(g) == 224 and g.home_score.notna().all()
    return g


def nflverse(src: Path) -> None:
    for name, asset in (("injuries", "injuries/injuries_2026.parquet"), ("depth_charts", "depth_charts/depth_charts_2026.parquet"),
                        ("stats_player_week", "stats_player/stats_player_week_2026.parquet")):
        f = src / Path(asset).name
        at, d = pulled(f), pd.read_parquet(f)
        out = NV / f"{name}_2026_pulled_{at:%Y%m%dT%H%MZ}.parquet"
        shutil.copyfile(f, out)
        kw = {"weeks_present": sorted(int(w) for w in d.week.unique()), "rows_by_week": per_week(d.week)} if "week" in d else \
             {"first_snapshot_utc": d.dt.min(), "last_snapshot_utc": d.dt.max(), "snapshots": int(d.dt.nunique())}
        if name == "injuries":
            kw["note"] = "Week 16 is partial: teams were still filing reports at pull time."
        note(out, at, source_url=f"{REL}/{asset}", publisher="nflverse (nflverse-data releases, CC-BY 4.0)", rows=len(d), **kw)
        if name != "depth_charts":
            continue
        # same rule as derived_pit/README.md: rank-1 QB of every snapshot, first row per season, team and time
        old = pd.read_csv(NV / "derived_pit/depth_qb1_snapshots_2025_2026.csv")
        q = d[(d.pos_abb == "QB") & (pd.to_numeric(d.pos_rank) == 1)].assign(season=2026).drop_duplicates(["season", "team", "dt"])
        q = q[old.columns].sort_values(["team", "dt"])
        prior = old[old.season == 2026].merge(q, on=list(old.columns), how="left", indicator=True)
        assert (prior._merge == "both").all(), "an archived QB1 snapshot changed upstream"
        q = pd.concat([old[old.season == 2025], q], ignore_index=True)
        out2 = NV / f"derived_pit/depth_qb1_snapshots_2025_2026_pulled_{at:%Y%m%dT%H%MZ}.csv"
        write_csv(q, out2)
        note(out2, at, source_file=rel(out), source_sha256=sha(out), rows=len(q), last_snapshot_utc=q.dt.max(),
             note="Same columns and rule as depth_qb1_snapshots_2025_2026.csv, which stops 2026-11-13 and is pinned by hash in "
                  "calibration/opportunity_fit.py, so it is left alone. All of its rows are in this file unchanged.")


def weather() -> None:
    """Observed game-day weather as printed in the official NFL game books, checked against nflverse play-by-play."""
    src = ROOT / "data/gamebooks/2026/combined/game_meta.csv"
    m = pd.read_csv(src).set_index("nflverse_game_id")
    pbp = sorted(NV.glob(f"pbp_2026_w1_{LAST}_pulled_*.parquet"))[-1]
    p = pd.read_parquet(pbp, columns=["game_id", "weather", "roof"]).drop_duplicates("game_id").set_index("game_id")
    num = lambda s, pat: float(x.group(1)) if isinstance(s, str) and (x := re.search(pat, s)) else None
    rows = []
    for g in schedule().itertuples():
        r, w = m.loc[g.game_id], p.weather.get(g.game_id)
        t, h = num(r.temp_printed, r"(-?\d+)\s*°?\s*F"), num(r.humidity_printed, r"(\d+)\s*%")
        wind = num(r.wind_printed, r"(\d+)\s*mph")
        if wind is None and isinstance(r.wind_printed, str) and re.search(r"calm", r.wind_printed, re.I):
            wind = 0.0
        pt, pw = num(w, r"Temp:\s*(-?\d+)"), num(w, r"Wind:[^,]*?(\d+)\s*mph")
        indoor = p.roof.get(g.game_id) in ("dome", "closed")
        rows.append({"game_id": g.game_id, "season": 2026, "week": g.week, "roof": p.roof.get(g.game_id), "temp_f": t, "humidity_pct": h,
                     "wind_mph": wind, "conditions_printed": r.game_weather, "temp_printed": r.temp_printed, "humidity_printed": r.humidity_printed,
                     "wind_printed": r.wind_printed, "nflverse_temp_f": pt, "nflverse_wind_mph": pw, "nflverse_weather_text": w,
                     "status": "PRINTED" if t is not None else "NOT_PRINTED_INDOOR" if indoor else "NOT_PRINTED"})
    d = pd.DataFrame(rows).sort_values(["week", "game_id"])
    out = ROOT / "data/historical/weather/game_weather_observed_2026_w1_15.csv"
    write_csv(d, out)
    both = d.temp_f.notna() & d.nflverse_temp_f.notna()
    wb = d.wind_mph.notna() & d.nflverse_wind_mph.notna()
    note(out, datetime.now(timezone.utc), source_files={rel(src): sha(src), rel(pbp): sha(pbp)},
         publisher="National Football League game books, as parsed in data/gamebooks; nflverse play-by-play (CC-BY 4.0) as the check",
         rows=len(d), games_by_week=per_week(d.week), status_counts=d.status.value_counts().to_dict(), wind_values=int(d.wind_mph.notna().sum()),
         temp_agrees=f"{int((d.temp_f == d.nflverse_temp_f)[both].sum())} of {int(both.sum())}",
         wind_agrees=f"{int((d.wind_mph == d.nflverse_wind_mph)[wb].sum())} of {int(wb.sum())}",
         note="Observed on game day, so it is known only after kickoff. Use it for grading and research, never as a pregame input. "
              "pulled_* is the build time; the game book pull times are in data/gamebooks.")


def espn(src: Path) -> None:
    sched = schedule().set_index("espn")
    raw, team, player = [], [], []
    for eid, g in sched.sort_values(["week", "game_id"]).iterrows():
        f = src / f"{int(eid)}.json"
        j = json.loads(f.read_bytes())
        comp = j["header"]["competitions"][0]
        assert comp["status"]["type"]["name"] == "STATUS_FINAL", g.game_id
        score = {ALIAS.get(c["team"]["abbreviation"], c["team"]["abbreviation"]): int(c["score"]) for c in comp["competitors"]}
        assert score == {g.home_team: int(g.home_score), g.away_team: int(g.away_score)}, (g.game_id, score)
        raw.append({"game_id": g.game_id, "event": int(eid), "url": f"{ESPN}/summary?event={int(eid)}", "sha256": sha(f), "bytes": f.stat().st_size,
                    "pulled_utc": pulled(f).isoformat(timespec="seconds")})
        base = {"game_id": g.game_id, "season": 2026, "week": int(g.week), "espn_event_id": int(eid)}
        for t in j["boxscore"]["teams"]:
            ab = ALIAS.get(t["team"]["abbreviation"], t["team"]["abbreviation"])
            r = {**base, "team": ab, "opp": g.away_team if ab == g.home_team else g.home_team, "home_away": t["homeAway"], "points": score[ab]}
            for s in t["statistics"]:
                r.setdefault(s["name"], s["displayValue"])        # ESPN lists interceptions twice with the same value
            team.append(r)
        for t in j["boxscore"]["players"]:
            ab = ALIAS.get(t["team"]["abbreviation"], t["team"]["abbreviation"])
            for s in t["statistics"]:
                for a in s["athletes"]:
                    for k, v in zip(s["keys"], a["stats"], strict=True):
                        player.append({**base, "team": ab, "espn_player_id": a["athlete"].get("id"), "player": a["athlete"]["displayName"],
                                       "category": s["name"], "stat": k, "value": v})
    out = ROOT / "data/historical/espn"
    man = out / "espn_summary_hashes_2026_w1_15.json"
    man.write_text(json.dumps({"publisher": "ESPN public site API (unauthenticated JSON)", "note": "Raw bodies are hash-only here (SOURCES.md).", "files": raw}, indent=1) + "\n")
    at = max(pulled(src / f"{r['event']}.json") for r in raw)
    for d, name in ((pd.DataFrame(team), "espn_team_box_2026_w1_15.csv"), (pd.DataFrame(player), "espn_player_box_2026_w1_15.csv.gz")):
        write_csv(d, out / name)
        note(out / name, at, source_url=f"{ESPN}/summary?event=<event>", publisher="ESPN public site API (unauthenticated JSON)", raw_hashes=rel(man),
             rows=len(d), games=int(d.game_id.nunique()), games_by_week=per_week(d.drop_duplicates("game_id").week),
             note="Postgame results only. Every final score matches the nflverse schedule.")
    penalties(src, at, man)


def penalties(src: Path, at: datetime, man: Path) -> None:
    """Run the repository's own two penalty builders, unchanged except for the week range, on Weeks 1-15."""
    hist, team = ROOT / "data/historical/penalties", ROOT / "data/redistributable/teams"
    s = schedule().sort_values(["week", "espn"])
    with tempfile.TemporaryDirectory() as td:
        a, b = Path(td) / "a", Path(td) / "b"
        (a / "raw").mkdir(parents=True)
        (b / "espn_raw").mkdir(parents=True)
        for e in s.espn.astype(int):
            (a / "raw" / f"{e}.json").symlink_to((src / f"{e}.json").resolve())
            (b / "espn_raw" / f"sum_{e}.json").symlink_to((src / f"{e}.json").resolve())
        for w in range(1, LAST + 1):
            (b / "espn_raw" / f"sb_{w}.json").symlink_to((src / f"sb_{w}.json").resolve())
        order = [[w, e["id"]] for w in range(1, LAST + 1) for e in json.loads((src / f"sb_{w}.json").read_bytes())["events"]]
        (a / "raw/games.json").write_text(json.dumps(order))
        code = (team / "build.py").read_text()
        assert code.count("range(1, 9)") == 1
        (b / "build.py").write_text(code.replace("range(1, 9)", f"range(1, {LAST + 1})"))
        shutil.copy(team / "penparse.py", b)
        subprocess.run([sys.executable, str(hist / "build_all.py")], cwd=a, check=True, stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, "-W", "ignore", "build.py"], cwd=b, check=True, stdout=subprocess.DEVNULL)
        new, plays, games = (pd.read_csv(x) for x in (a / "penalties_2026.csv", b / "penalty_plays_2026.csv", b / "penalties_2026.csv"))
    # drive_killer, same rule as xcheck_corr.py
    o = plays.drive_outcome.fillna("")
    nonscore = ~o.str.contains("TD|Touchdown|FG|Field Goal", case=False) | o.str.contains("Missed|Blocked", case=False)
    plays["drive_killer"] = (plays.status == "accepted") & (plays.side == "offense") & nonscore & (plays.drive_team == plays.team_penalized)

    def same(old, d):
        m = old.astype(str).merge(d[d.game_id.isin(old.game_id)].astype(str), how="outer", indicator=True)
        return list(old.columns) == list(d.columns) and (m._merge == "both").all()
    kill = new[new.drive_killer].assign(ten_plus=lambda d: d.yards >= 10)
    base = subprocess.run(["git", "-C", str(ROOT), "merge-base", "HEAD", "origin/main"], capture_output=True, text=True, check=True).stdout.strip()
    prior = lambda p: pd.read_csv(StringIO(subprocess.run(["git", "-C", str(ROOT), "show", f"{base}:{rel(p)}"], capture_output=True, text=True, check=True).stdout))
    assert same(prior(hist / "penalties_2026.csv"), new) and same(prior(hist / "drive_killers_2026.csv"), kill), "archived penalty rows changed"
    assert same(prior(team / "penalty_plays_2026.csv"), plays), "archived penalty plays changed"
    src_note = dict(source_url=f"{ESPN}/summary?event=<event>", publisher="ESPN public site API (unauthenticated JSON)", raw_hashes=rel(man))
    for d, out, extra in ((new, hist / "penalties_2026.csv", "Weeks 1-8 rows are unchanged."),
                          (kill, hist / "drive_killers_2026.csv", "The Week 1-8 rows already here are unchanged; the two Week 8 games the old file lacked are added."),
                          (plays, team / "penalty_plays_2026_w1_15.csv", "penalty_plays_2026.csv is left at Week 8: the possession engine reads it and its tests pin that cutoff."),
                          (games, team / "penalties_2026_w1_15.csv", "penalties_2026.csv is left at Week 8: the possession engine reads it and its tests pin that cutoff.")):
        write_csv(d, out, "\r\n" if out.parent == hist else "\n")       # the two archived files use CRLF
        note(out, at, **src_note, rows=len(d), rows_by_week=per_week(d.week), games=int(d.game_id.nunique()), note=extra)


def winrates(f: Path) -> None:
    s = f.read_text(errors="replace")
    through = re.search(r"Last updated: (Through Week (\d+) games[^<]*)", s)
    week, tables = int(through.group(2)), pd.read_html(StringIO(s))
    names = ["edge pass rush", "DT pass rush", "OT pass block", "IOL pass block", "edge run stop", "DT run stop", "OT run block", "IOL run block"]
    heads = re.findall(r"<h2[^>]*>([^<]*rankings)</h2>", s)
    assert len(tables) == 9 and [h.lower() for h in heads] == [f"{n} win rate rankings".lower() for n in names] + ["nfl team win rate rankings"], heads
    metric = {"PRWR": "pass_rush_win_rate_pct", "PBWR": "pass_block_win_rate_pct", "RSWR": "run_stop_win_rate_pct", "RBWR": "run_block_win_rate_pct"}
    rows = []
    for n, t in zip(names, tables):
        col = next(c for c in t.columns if c in metric)
        dt = next(c for c in t.columns if c.endswith("DT%"))
        for r in t.to_dict("records"):
            rows.append({"entity_type": "player", "leaderboard": n, "rank": r["Rank"], "name": r["Name"], "team": ALIAS.get(r["Team"], r["Team"]),
                         "metric": metric[col], "value_pct": float(r[col].rstrip("%")), "wins": r["Wins"], "plays": r["Plays"], "double_team_pct": r[dt]})
    for r in tables[8].to_dict("records"):
        for c in metric:
            v = re.fullmatch(r"(\d+)% \((\d+)\)", r[c])
            rows.append({"entity_type": "team", "leaderboard": "team", "rank": int(v.group(2)), "name": r["team"], "team": None, "metric": metric[c],
                         "value_pct": float(v.group(1))})
    d = pd.DataFrame(rows)
    d.insert(0, "through_week", week)
    d.insert(0, "season", 2026)
    for c in ("wins", "plays"):
        d[c] = pd.to_numeric(d[c]).astype("Int64")
    out = ROOT / f"data/historical/espn/espn_win_rates_2026_through_w{week}.csv"
    write_csv(d, out)
    note(out, pulled(f), source_url=WIN_RATES, publisher="ESPN Analytics (player tracking from NFL Next Gen Stats)", source_label=through.group(1), raw_sha256=sha(f),
         rows=len(d), entities=d.groupby("entity_type").name.nunique().to_dict(),
         note="Season to date, not one week. Player tables are ESPN's published leaderboards, not every qualifying player. No history by week is published.")


def odds() -> None:
    """Weeks 14-15 quotes from the four approved books, using the repository's builder on files already in git."""
    from data_ingest.odds_history import build as B
    s = schedule()
    s = s[s.week >= 14]
    s["kickoff_utc"] = [datetime.fromisoformat(f"{d}T{t}").replace(tzinfo=ET).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                        for d, t in zip(s.gameday, s.gametime)]
    git = B._git
    B._git = lambda *a: "skip" if a[0] == "show" and not re.search(r"2026_1[45]_", a[1]) else git(*a)
    try:
        q = B.assemble(B.src_direct_lines_git(s) + B.src_price_freezes(s), s)
    finally:
        B._git = git
    q = q[q.book.isin(APPROVED) & q.pregame & (q.ts_kind == "capture")]
    head = git("rev-parse", "HEAD").strip()
    player = q.market.str.startswith("player_")
    for d, name in ((q[~player], "quotes_game_lines"), (q[player], "quotes_props")):
        out = ROOT / f"data/odds_history/clean/{name}_approved_2026_w14_15.csv.gz"
        write_csv(d, out)
        cov = d.groupby(["week", "market", "book"]).game_id.nunique()
        note(out, datetime.now(timezone.utc), source="git history of pregame/direct_lines and pregame/price_freezes; no Odds API rows and no new book pull",
             source_commit=head, books=list(APPROVED), rows=len(d), rows_by_week=per_week(d.week), last_quote_utc=d.snapshot_utc.max(),
             games_by_week_market_book={f"w{int(w)} {m} {b}": int(n) for (w, m, b), n in cov.items()},
             note="Same columns as the main table, pre-kickoff quotes only. The main table was built 2026-12-08 and stops partway into Week 14, "
                  "so use this file in place of its Week 14 rows, not added to them.")


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--pulls", type=Path, required=True)
    a.add_argument("--stage", default="all", choices=["all", "nflverse", "weather", "espn", "winrates", "odds"])
    a = a.parse_args()
    run = {"nflverse": lambda: nflverse(a.pulls / "nflverse"), "weather": weather, "espn": lambda: espn(a.pulls / "espn"),
           "winrates": lambda: winrates(a.pulls / "espn_win_rates.html"), "odds": odds}
    for k, f in run.items():
        if a.stage in ("all", k):
            f()


if __name__ == "__main__":
    main()
