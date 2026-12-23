#!/usr/bin/env python3
"""Build pregame research packets for upcoming NFL games.

    python3 -m pregame.build_packets                      # next slate: every game not yet played this week
    python3 -m pregame.build_packets --week 10            # every unplayed game of week 10
    python3 -m pregame.build_packets --game 2026_10_LAC_BAL
    python3 -m pregame.build_packets --weekdays all       # include every scheduled weekday, including rescheduled games

Writes pregame/packets/<game_id>/packet.json and brief.md, plus pregame/packets/INDEX.md and latest.json.
Research only: nothing here places, prices or recommends a bet, and projection_ready stays false.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from pregame import connectors as C, metrics as M, odds as O, packet as PK, render as R, sources as S, weather as W  # noqa: E402

OUT = ROOT / "pregame" / "packets"
# NFL games can be rescheduled to any day and postseason dates are not limited to
# the regular-season windows. Keep Tuesday in the default set as well.
DEFAULT_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
SUPPORTED_GAME_TYPES = frozenset({"REG", "WC", "DIV", "CON", "SB"})


def season_for(day: date) -> int:
    return day.year if day.month >= 3 else day.year - 1


def listed(slate):
    """The schedule leaves a retractable roof blank until the week of the game. Blank must read as None: NaN counts as true in Python."""
    blank = [c for c in ("roof", "surface") if c in slate]
    return slate.assign(**{c: slate[c].astype(object).where(slate[c].notna(), None) for c in blank})


def pick_games(games, *, season, today, week=None, game=None, weekdays=DEFAULT_DAYS, horizon_days=8):
    # Include recognized regular-season and postseason games. The old REG-only
    # filter silently made the existing packet builder unavailable in the
    # playoffs. Unknown game types stay excluded rather than being guessed.
    g = games[(games.season == season) & games.game_type.isin(SUPPORTED_GAME_TYPES)].copy()
    if game:
        return g[g.game_id == game]
    g = g[g.home_score.isna() & (g.gameday >= str(today))]
    if week is not None:
        g = g[g.week == week]
    else:
        g = g[g.gameday <= str(today + timedelta(days=horizon_days))]
        if len(g):
            g = g[g.week == g.week.min()]
    if weekdays != "all":
        g = g[g.weekday.isin(weekdays)]
    return g.sort_values(["gameday", "gametime", "game_id"])


def _clean(o):
    """JSON-safe: NaN -> None, numpy scalars -> python."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_clean(v) for v in o]
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):
        o = o.item()
    if isinstance(o, float) and o != o:
        return None
    return o


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", type=int)
    ap.add_argument("--week", type=int)
    ap.add_argument("--game", help="one nflverse game_id, e.g. 2026_10_LAC_BAL")
    ap.add_argument("--weekdays", default=",".join(DEFAULT_DAYS), help="comma list of weekdays, or 'all'")
    ap.add_argument("--window", type=int, default=8, help="games per team in the trend window (default 8)")
    ap.add_argument("--today", help="YYYY-MM-DD (default: today, US Eastern)")
    ap.add_argument("--cache", default=str(ROOT / "pregame" / ".cache"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--offline", action="store_true", help="use cached downloads only")
    ap.add_argument("--props-within-hours", type=float, default=36.0,
                    help="fetch player-prop lines only for games kicking off within this many hours (each game costs API credits); 0 = never")
    ap.add_argument("--no-index", action="store_true",
                    help="do not rewrite latest.json / INDEX.md (use with --game: one game's refresh must not drop the rest of the slate)")
    ap.add_argument("--no-coverage-map", action="store_true", help="skip the coverage map section (it adds about a minute)")
    a = ap.parse_args(argv)

    today = date.fromisoformat(a.today) if a.today else (datetime.now(timezone.utc) - timedelta(hours=5)).date()
    season = a.season or (int(a.game.split("_")[0]) if a.game else season_for(today))
    src = S.fetch_all(season, Path(a.cache), offline=a.offline)
    read = lambda k: pd.read_parquet(src[k]["path"]) if src[k].get("path") else None
    games, pbp, rosters = read("games"), read("pbp"), read("rosters")
    weekdays = "all" if a.weekdays == "all" else tuple(x.strip().capitalize() for x in a.weekdays.split(","))
    slate = listed(pick_games(games, season=season, today=today, week=a.week, game=a.game, weekdays=weekdays))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if not len(slate):
        print(f"pregame: no unplayed {a.weekdays} games found from {today} (season {season}); nothing written")
        return 0
    data = {"games": games, "rosters": rosters, "plays": M.prepare(pbp, rosters, read("ftn")), "kneels": M.kneel_credit(pbp),
            "injuries": read("injuries"), "depth_charts": read("depth_charts"), "snap_counts": read("snap_counts"), "pfr_def": read("pfr_def")}
    espn = S.espn_injuries(offline=a.offline)
    src_pub = {k: {kk: vv for kk, vv in v.items() if kk != "path"} for k, v in src.items()}
    src_pub["espn_injuries"] = {"status": espn["status"], "url": S.ESPN_INJURIES, "retrieved_utc": espn.get("retrieved_utc")}
    src_pub["nfl_savant"] = {"status": "SAME_DATA_AS_NFLVERSE_PBP: its season download is the nflverse play-by-play (checked 2026-11-11), so no second download is made",
                             "url": "https://nflsavant.com/"}
    conn = C.check(season, int(slate.week.iloc[0]), [(g.away_team, g.home_team) for g in slate.itertuples()], offline=a.offline)
    print("pregame: connectors " + ", ".join(f"{k}={v['status']}" for k, v in conn["sources"].items()))
    lines = {"status": "SKIPPED_OFFLINE", "events": {}} if a.offline else O.fetch_game_lines()
    src_pub["book_odds"] = {"status": lines["status"], "url": "https://the-odds-api.com (FanDuel, DraftKings, Hard Rock Bet, Caesars; Pinnacle reference)",
                            "retrieved_utc": lines.get("retrieved_utc")}
    now = datetime.now(timezone.utc)
    index = []
    for g in slate.itertuples():
        books = {"status": lines["status"]}
        ev = lines["events"].get((g.away_team, g.home_team))
        if ev:
            hours = (W.kickoff_utc(str(g.gameday), str(g.gametime)) - now).total_seconds() / 3600
            if a.props_within_hours and 0 < hours <= a.props_within_hours:
                pr = O.fetch_props(ev["id"])
                books["props_status"] = pr["status"]
                if pr["event"]:
                    ev = dict(ev, bookmakers=ev.get("bookmakers", []) + pr["event"].get("bookmakers", []))
            else:
                books["props_status"] = f"NOT_FETCHED: kickoff is {hours:.0f} hours away (props are pulled inside {a.props_within_hours:g} hours)"
            mk = O.summarize_event(ev, g.home_team, g.away_team)
            books.update(retrieved_utc=lines.get("retrieved_utc"), markets=mk, api_credits=O.quota(),
                         movement=O.record_and_movement(g.game_id, mk, ROOT / "pregame" / "line_history"))
        elif lines["status"] == "OK":
            books["status"] = "OK_BUT_GAME_NOT_LISTED"
        if not books.get("markets"):     # no Odds API data (no credits, below the floor, or not listed): use the free direct pulls
            from pipeline import hooks as _H
            from pregame import direct_books as DB
            blk = DB.books_block(g.game_id, g.home_team, g.away_team, _H.REQUIRED_BOOKS)
            if blk:
                blk["odds_api_status"] = books.get("status")
                books = blk
        wx = W.forecast(g.home_team, g.roof, g.location, g.gameday, g.gametime, offline=a.offline)
        pk = PK.build(g, data=data, window=a.window, espn=espn, pbp_path=src["pbp"]["path"], sources=src_pub, books=books, weather=wx)
        if books.get("status") == "OK_DIRECT":   # free direct pulls: freeze in the format the gate's four-book check reads
            from pregame import direct_books as DB
            fzf = DB.write_freeze(g.game_id, str(g.gameday), g.away_team, g.home_team, books, ROOT / "pregame" / "price_freezes")
            books["freeze"] = {"pulled_utc": books["retrieved_utc"], "files": [str(fzf.relative_to(ROOT))]}
        elif books.get("markets"):   # same pull feeds the packet and the freeze: no second credit spend
            books["consensus"] = O.consensus(books["markets"], O.roster_from_packet(pk))
            if ev and books.get("props_status") == "OK":
                fz = O.write_freeze(g.game_id, g.away_team, g.home_team, books["markets"], books["consensus"], ev, ROOT / "pregame" / "price_freezes",
                                    meta={"event_id": ev.get("id"), "commence_utc": ev.get("commence_time"), "lines_retrieved_utc": lines.get("retrieved_utc"),
                                          "props_retrieved_utc": books.get("retrieved_utc"), "written_by": "pregame.build_packets"})
                books["freeze"] = {"pulled_utc": fz["pulled_utc"], "files": [str(Path(x).relative_to(ROOT)) if str(x).startswith(str(ROOT)) else x for x in fz["files"]]}
        pk["connectors"] = conn
        pk = _clean(pk)
        d = out / g.game_id; d.mkdir(exist_ok=True)
        (d / "packet.json").write_text(json.dumps(pk, indent=1, allow_nan=False) + "\n")
        (d / "brief.md").write_text(R.brief(pk))
        index.append({"game_id": g.game_id, "week": int(g.week), "slot": pk["game"]["slot"], "date": pk["game"]["date"], "kickoff_et": pk["game"]["kickoff_et"],
                      "away": g.away_team, "home": g.home_team, "brief": f"pregame/packets/{g.game_id}/brief.md",
                      "packet": f"pregame/packets/{g.game_id}/packet.json", "generated_utc": pk["generated_utc"],
                      "stale": any(v["status"] != "OK" for v in pk["data_freshness"].values()),
                      "books": (pk["books"].get("status") if not pk["books"].get("markets") else "OK"), "weather": str(pk["weather"].get("status"))[:40],
                      "phases": {str(p["phase"]): p["status"] for p in pk["phase_ledger"]}})
        print(f"pregame: wrote {g.game_id} ({pk['game']['slot']})")
    if not a.offline and not a.no_coverage_map:   # the coverage map is part of every breakdown; when a feed is down the packet says so
        from engines.coverage_map.attach import attach
        attach([i["game_id"] for i in index], out)
    q = O.quota()
    print("pregame: " + O.credit_line() + (f" (account total used={q.get('credits_used')})" if q.get("credits_used") is not None else ""))
    for c in O.CREDIT_LOG:
        print(f"pregame: credit check {c['call']}: estimate {c['estimate_credits']}, {c['decision']}")
    stale = sorted({g["game_id"] for g in index if g.get("stale")})
    if stale:
        print("pregame: WARNING play-by-play not yet posted for a team's last game in: " + ", ".join(stale))
    if a.no_index:
        print("pregame: --no-index: latest.json and INDEX.md left as they were")
        return 0
    (out / "latest.json").write_text(json.dumps({"schema": "pregame-index/1", "season": season, "games": index}, indent=1) + "\n")
    lines = ["# Pregame packets: current slate", "",
             "Research only. `projection_ready` is false. Start with `pregame/ANALYST_PROMPT.md`, then open a brief.", "",
             R.table(["Game", "Slot", "Kickoff (ET)", "Brief", "Data", "Updated (UTC)", "Book prices", "Weather", "Play-by-play"],
                     [[f"{i['away']} at {i['home']} (week {i['week']})", i["slot"], f"{i['date']} {i['kickoff_et']}",
                       f"[brief]({i['game_id']}/brief.md)", f"[json]({i['game_id']}/packet.json), [map]({i['game_id']}/coverage_map.md)", i["generated_utc"],
                       str(i["books"])[:30], i["weather"], "STALE" if i["stale"] else "current"] for i in index]), ""]
    if q:
        lines += [f"Odds API credits remaining: {q.get('credits_remaining')} (used {q.get('credits_used')})." + (f" **{q['warning']}**" if q.get("warning") else ""), ""]
    (out / "INDEX.md").write_text("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
