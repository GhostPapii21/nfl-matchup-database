#!/usr/bin/env python3
"""Build the NFL game board from the pregame packets.

    python3 -m dashboard.build                 # every game in pregame/packets/latest.json
    python3 -m dashboard.build --offline       # cached nflverse files only

Writes dashboard/data/<game_id>.json (one file per game, readable by ChatGPT or Grok), dashboard/data/slate.json,
and dashboard/site/index.html: one self-contained page with every game embedded, so a click shows a game at once.
Research only. Nothing here places, prices or recommends a bet.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from dashboard import extras as X  # noqa: E402
from dashboard import opportunity as OP  # noqa: E402
from dashboard import visuals as V  # noqa: E402
from dashboard import watch as WT  # noqa: E402
from engines import input_manifest as IM  # noqa: E402
from engines import market_contract as MC  # noqa: E402

PACKETS = ROOT / "pregame" / "packets"
OUT = ROOT / "dashboard"
UA = {"User-Agent": "nfl-game-board/1.0 (research; public data)"}


def _get(url: str, timeout: int = 120) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={**UA, "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_clean(v) for v in o]
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):
        o = o.item()
    if isinstance(o, float) and o != o:
        return None
    return o


def side(pk: dict, off: str, dfn: str, ex: dict) -> dict:
    """Everything for one direction of the matchup: `off` offense against `dfn` defense."""
    to, td = pk["teams"][off], pk["teams"][dfn]
    m = pk["matchup"].get(f"{off}_offense_vs_{dfn}_defense", {})
    return {
        "offense": off, "defense": dfn,
        "defense_allowed": td["defense"]["allowed"], "defense_rank": td["defense"]["rank"],
        "defense_by_game": td["defense"]["by_game"], "top_lines_allowed": td["defense"].get("top_lines_allowed", []),
        "run_defense_by_direction": td["defense"].get("run_defense_by_direction", []),
        "offense_produced": to["offense"]["produced"], "offense_rank": to["offense"]["rank"],
        "offense_by_game": to["offense"]["by_game"], "run_game_by_direction": to["offense"].get("run_game_by_direction", []),
        "pass_zones": {"offense": to.get("formation_zone_splits", {}).get("offense_pass_zones", []),
                       "defense_allowed": td.get("formation_zone_splits", {}).get("defense_pass_zones_allowed", [])},
        "edges": m.get("edges", []), "baselines": m.get("player_baselines", {}), "rain": m.get("rain_adjusted", {}),
        "quarterbacks": to["offense"]["players"].get("quarterbacks", []),
        **ex,
    }


def implied_points(pk: dict) -> dict | None:
    """Implied team points from market_input(); that record says which book, or which fallback, they came from."""
    m, g = market_input(pk), pk["game"]
    if m["implied"] is None:
        return None
    return {g["home"]: (m["total"] - m["home_spread"]) / 2, g["away"]: (m["total"] + m["home_spread"]) / 2}


def market_input(pk: dict) -> dict:
    """The labelled spread and total behind the implied points (engines/market_contract.py)."""
    stamps = [t for t in (pk.get("generated_utc"), (pk.get("books") or {}).get("retrieved_utc")) if t]
    as_of = max((datetime.fromisoformat(t.replace("Z", "+00:00")) for t in stamps), default=datetime.now(timezone.utc))
    try:
        kickoff = IM.board_kickoff(pk)[0]
    except IM.InputManifestError:
        kickoff = None
    return MC.resolve(pk, as_of=as_of, kickoff=kickoff)


_POOLS: dict = {}
TEAM_COLORS = V.team_colors(ROOT / "pregame" / ".cache" / "teams_colors_logos.csv") if (ROOT / "pregame" / ".cache" / "teams_colors_logos.csv").exists() else {}


def pools_for(data: X.Data, season: int) -> dict | None:
    """League per-catch and per-carry outcomes from the previous season (as in the backtest)."""
    if season not in _POOLS:
        pb, ro = data.get("pbp", season - 1), data.get("rosters", season - 1)
        _POOLS[season] = OP.league_pools(pb[pb.season_type == "REG"], ro) if pb is not None else None
    return _POOLS[season]


def starting_qb(listed: str | None, tp: dict, inactive: list, pbp, team: str, weeks: list) -> str | None:
    """The schedule's listed QB, unless he is ruled out (injury report Out/IR or game-day inactive): then the team's QB
    with the most dropbacks this season who is not out. Week 11: the schedule listed Tyler Huntley for BAL; Jacoby
    Brissett started."""
    if not listed:
        return listed
    out = {str(n).lower() for n in inactive}
    inj = tp.get("injuries") or []
    entries = [x for v in inj.values() if isinstance(v, list) for x in v] if isinstance(inj, dict) else list(inj)   # packet: {"official_report": [...], "espn": [...]}
    for x in entries:
        if not isinstance(x, dict):
            continue
        st = str(x.get("game_status") or x.get("status") or x.get("espn") or "").lower()
        if st.startswith("out") or "reserve" in st or st == "ir":
            out.add(str(x.get("player") or x.get("name") or "").lower())
    same = lambda a, b: a.split()[-1] == b.split()[-1] and a[:1] == b[:1]
    if not any(same(listed.lower(), o) for o in out if o):
        return listed
    if pbp is None:
        return listed
    db = pbp[(pbp.qb_dropback == 1) & (pbp.posteam == team) & pbp.week.isin(weeks)]
    for name, _ in db.passer_player_name.dropna().value_counts().items():      # "J.Brissett"
        nm = str(name).lower().replace(".", ". ")
        if not any(same(nm, o) for o in out if o) and not same(nm, listed.lower()):
            return str(name)
    return listed


def _safe_starting_qb(listed, *a):
    try:
        return starting_qb(listed, *a)
    except Exception:  # noqa: BLE001 - never block the board over this check; fall back to the listed QB
        return listed


def official_inactives(pk: dict) -> dict:
    """Game-day inactives by team from the newest verified club-site pull (phase15/inactives/<game>/), or {}.
    Read-only, no network: the pull itself is `python -m phase15.official_inactives`."""
    try:
        from phase15 import official_inactives as OI
        res = OI.hook(pk)
        return {t: list(v or []) for t, v in (res.get("inactives") or {}).items()} if res.get("status") == "OK" else {}
    except Exception:  # noqa: BLE001 - the board still builds without the inactives pull
        return {}


_VIS: dict = {}


def _vis_context(data: X.Data, season: int, week: int) -> dict:
    key = (season, week)
    if key not in _VIS:
        cur, prev = data.get("pbp", season), data.get("pbp", season - 1)
        r_cur, r_prev = data.get("rosters", season), data.get("rosters", season - 1)
        pos = {}
        for r in (r_prev, r_cur):
            if r is not None:
                pos.update(dict(zip(r.gsis_id, r.position)))
        prev_reg = prev[prev.season_type == "REG"] if prev is not None else None
        seasons = []
        if prev_reg is not None:
            seasons.append((prev_reg, V.position_ranks(prev_reg, pos)))
        if cur is not None:
            seasons.append((cur, V.position_ranks(cur, pos, through_week=week)))
        info = {}
        if r_cur is not None:
            for r in r_cur.sort_values("week").itertuples():
                info[r.gsis_id] = {"headshot_url": getattr(r, "headshot_url", None), "jersey": _num(getattr(r, "jersey_number", None)),
                                   "full_name": r.full_name}
        _VIS[key] = {"cur": cur, "prev": prev_reg, "part": data.get("participation", season - 1), "seasons": seasons,
                     "bodies": V.Bodies(r_cur, data.get("combine")), "snaps": data.get("snaps", season), "info": info,
                     "offline": data.offline}
    return _VIS[key]


def _num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _card(ctx, pid, team):
    inf = ctx["info"].get(pid, {})
    name = inf.get("full_name") or pid
    return {"photo": V.headshot_data_uri(inf.get("headshot_url"), ROOT / "pregame" / ".cache" / "headshots", None if ctx["offline"] else (lambda u: _get(u, timeout=15))),
            "jersey": inf.get("jersey"),
            "log": V.season_log(ctx["cur"], ctx["snaps"], pid, name, team) if ctx["cur"] is not None else []}


def add_visuals(sides: dict, pk: dict, data: X.Data, season: int, games: pd.DataFrame, depth: dict) -> None:
    ctx = _vis_context(data, season, int(pk["game"]["week"]))
    for key, sd in sides.items():
        off, dfn = sd["offense"], sd["defense"]
        weeks = pk["teams"][off]["window"]["weeks"]
        vis = {"receivers": {}, "rushers": {},
               "personnel": V.personnel(ctx["part"], ctx["prev"], off),
               "shell": V.defense_shell(ctx["part"], ctx["prev"], dfn),
               "offense_starters": V.defense_front(depth.get(off) or {}),
               "defense_starters": V.defense_front(depth.get(dfn) or {})}
        cov = (sd.get("defenders") or {}).get("coverage", [])
        for r in (sd.get("roles") or {}).get("receivers", []):
            pid = r.get("player_id")
            if not pid or (r.get("targets") or 0) < 8:
                continue
            vis["receivers"][pid] = {
                "size": V.size_matchup(r, cov, ctx["bodies"], dfn),
                "targets": V.target_map(ctx["cur"], pid, weeks) if ctx["cur"] is not None else None,
                "routes": V.route_tree(ctx["prev"], ctx["part"], pid),
                "tiers": V.tier_splits(ctx["seasons"], pid, (r.get("pos") or "WR").upper(), "rec"),
                "card": _card(ctx, pid, off)}
        for r in (sd.get("roles") or {}).get("rushers", []):
            pid = r.get("player_id")
            if not pid or (r.get("carries") or 0) < 8 or r.get("pos") != "RB":
                continue
            vis["rushers"][pid] = {"runs": V.run_map(ctx["cur"], pid, weeks) if ctx["cur"] is not None else None,
                                   "tiers": V.tier_splits(ctx["seasons"], pid, "RB", "rush"),
                                   "card": _card(ctx, pid, off)}
        sd["visual"] = vis


def build_game(pk: dict, data: X.Data, games: pd.DataFrame, *, offline: bool) -> dict:
    g = pk["game"]
    season, away, home = int(g["season"]), g["away"], g["home"]
    row = games[games.game_id == g["game_id"]]
    grow = row.iloc[0] if len(row) else pd.Series({"season": season, "gameday": g["date"], "away_team": away, "home_team": home,
                                                    "location": g.get("site"), "stadium": g.get("stadium_id")})
    rosters = data.get("rosters", season)
    snaps = data.get("snaps", season)
    pfr_def = data.get("pfr_def", season)
    id_to_name = {}
    if rosters is not None:
        id_to_name = dict(zip(rosters.gsis_id, rosters.full_name))
    ex_team = {}
    try:
        inactive_now = official_inactives(pk)
    except Exception:  # noqa: BLE001
        inactive_now = {}
    for team, opp in ((away, home), (home, away)):
        tp = pk["teams"][team]
        weeks = tp["window"]["weeks"]
        wids = games[(games.season == season) & games.week.isin(weeks) & ((games.home_team == team) | (games.away_team == team))].game_id
        snap_off = tp["offense"].get("offense_snap_share", {})
        snap_def = X.defense_snap_share(snaps, team, wids, rosters)
        ex_team[team] = {
            "qb": X.qb_profile(data, season, team, _safe_starting_qb(g.get("listed_qbs", {}).get(team), tp, inactive_now.get(team, []),
                                                                  data.get("pbp", season), team, weeks), weeks),
            "roles": X.receiver_roles(tp["offense"]["players"], snap_off, id_to_name),
            "returning": X.returning_players(snaps, games, season, team, g["date"]),
            "injuries": X.injury_impact(tp, snap_off, snap_def, X.roster_reserve(rosters, team, int(g["week"]))),
            "roster_moves": tp.get("roster_moves", {}),
            "defenders": X.defenders_with_positions(tp["defense"].get("defenders", {}), rosters, team, pfr_def, weeks),
            "coverage_profile": X.coverage_profile(data, season, team, weeks),
            "window": tp["window"],
            "trends": X.team_trends(games, season, team, g["date"]),
            "quarters": X.quarter_scoring(data.get("pbp", season), team, weeks),
            "depth_chart": tp.get("depth_chart", {}),
        }
        hurt = ex_team[team]["injuries"]
        ex_team[team]["depth_chart"] = X.lineup_without_out(ex_team[team]["depth_chart"], hurt)
        ex_team[team]["defenders"] = X.without_out(ex_team[team]["defenders"], hurt)
    sides = {}
    for off, dfn in ((away, home), (home, away)):
        e_off, e_def = ex_team[off], ex_team[dfn]
        sides[f"{off}_vs_{dfn}"] = side(pk, off, dfn, {
            "qb": e_off["qb"], "roles": e_off["roles"], "offense_injuries": e_off["injuries"], "returning": e_off["returning"],
            "defenders": e_def["defenders"], "coverage_profile": e_def["coverage_profile"],
            "defense_injuries": e_def["injuries"], "defense_returning": e_def["returning"],
            "offense_units_hurt": X.unit_injuries(e_off["injuries"]), "defense_units_hurt": X.unit_injuries(e_def["injuries"]),
        })
    for sd in sides.values():       # this season's blitz rate (FTN) where the packet has none
        bt = ((sd.get("coverage_profile") or {}).get("blitz_this_season")) or {}
        da = sd.get("defense_allowed")
        if bt and isinstance(da, dict) and da.get("blitz_rate") is None:
            da["blitz_rate"] = bt.get("blitz_rate")
    result = None
    if len(row) and pd.notna(grow.get("home_score")):
        result = {"away_score": int(grow["away_score"]), "home_score": int(grow["home_score"])}
    pools = pools_for(data, season)
    imp = implied_points(pk)
    inactives = official_inactives(pk)
    for key, sd in sides.items():
        out_names = {x["player"] for x in sd.get("offense_injuries", []) if x.get("status_level", 0) >= 3}
        out_names |= set(inactives.get(sd.get("offense"), []))
        sd["official_inactives"] = sorted(inactives.get(sd.get("offense"), [])) if inactives else None
        try:   # starts by the projected QB for any team in the last two seasons (veteran vs true backup)
            q = sd.get("qb") or {}
            if q.get("player_id") and q.get("recent_starts") is None:
                q["recent_starts"] = OP.qb_recent_starts(games, q["player_id"], season, int(g.get("week") or grow.get("week") or 0))
        except Exception:  # noqa: BLE001
            pass
        try:
            sd["opportunity"] = OP.board_side(sd, g, imp, pools, out_names, seed=sum(map(ord, g["game_id"] + key))) if pools else None
        except Exception as e:  # noqa: BLE001 - the board still renders without this section
            sd["opportunity"] = {"error": f"{type(e).__name__}: {e}"[:200]}
        try:   # recalibrated pass-catcher chances with snap share (dashboard/opportunity_recal.py)
            from dashboard import opportunity_recal as RC
            RC.attach(sd, snaps, int(g.get("week") or grow.get("week") or 0))
        except Exception:  # noqa: BLE001 - keeps the simulation's own chances
            pass
    try:  # 80-yard watch: stars from the fitted weights (dashboard/watch_model.json); the board renders without it
        model = WT.load_model()
        dctx = WT.defense_context(data.get("pbp", season), rosters, int(g["week"]))
        dl = ROOT / "pregame" / "direct_lines" / f"{g['game_id']}.json"
        lines = json.loads(dl.read_text()).get("rows") if dl.exists() else None
        for sd in sides.values():
            sd["watch"] = WT.watch_side(sd, imp, dctx, model, lines)
    except Exception as e:  # noqa: BLE001
        for sd in sides.values():
            sd["watch"] = {"error": f"{type(e).__name__}: {e}"[:200]}
    game_bets = {"picks": [], "note": "not computed"}
    try:  # best-bet finder: every book's line and price vs our chance at that exact line (dashboard/bestbet.py)
        from dashboard import bestbet as BB
        from pregame import direct_books as DB
        all_rows = DB.load_rows(g["game_id"])
        for sd in sides.values():
            sd["best_bets"] = BB.side_best_bets(sd, all_rows) if all_rows else {"picks": [], "note": "no book lines pulled for this game yet"}
            try:   # every book's main yardage line vs the projection (dashboard/book_lines.py)
                from dashboard import book_lines as BL
                BL.attach(sd, all_rows)
            except Exception as e:  # noqa: BLE001
                sd.setdefault("data_gaps", []).append(f"book lines: {type(e).__name__}: {e}"[:200])
        try:   # game markets: full game, halves, quarters; moneylines, spreads, totals and alternates (dashboard/gamebets.py)
            from dashboard import gamebets as GBT
            game_bets = GBT.game_best_bets(all_rows, g["home"], g["away"]) if all_rows else {"picks": [], "note": "no book lines yet"}
        except Exception as e:  # noqa: BLE001
            game_bets = {"error": f"{type(e).__name__}: {e}"[:200]}
    except Exception as e:  # noqa: BLE001 - the board still renders without this section
        for sd in sides.values():
            sd["best_bets"] = {"error": f"{type(e).__name__}: {e}"[:200]}
    try:
        add_visuals(sides, pk, data, season, games, {t: e["depth_chart"] for t, e in ex_team.items()})
    except Exception as e:  # noqa: BLE001 - the board still renders without the visual views
        for sd in sides.values():
            sd["visual_error"] = f"{type(e).__name__}: {e}"[:200]
    try:  # research engines (sim_v7, spatial, DOOE) from dashboard/engine_feed/, written offline by engines/board_feed.py
        from dashboard import engine_board as EB
        engines = EB.load(g["game_id"])
        EB.attach_book_edges(engines, sides)   # engine range vs every book's main line (needs book_lines above)
    except Exception as e:  # noqa: BLE001 - the board renders without the engine check
        engines = {"error": f"{type(e).__name__}: {e}"[:200]}
    alerts = X.nws_alerts(home, g.get("roof"), offline=offline, fetch_json=_get_json)
    return _clean({
        "schema": "game-board/1",
        "game": g, "result": result, "implied_points": imp, "market_input": market_input(pk), "generated_utc": pk["generated_utc"], "board_built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "market": pk.get("market", {}), "books": pk.get("books", {}), "weather": pk.get("weather", {}),
        "weather_verdict": X.weather_verdict(pk.get("weather", {}), g.get("roof"), alerts), "weather_alerts": alerts,
        "context": X.schedule_context(games, grow, pk),
        "h2h": X.head_to_head(games, data, grow, pk, rosters),
        "game_bets": game_bets,
        "engines": engines,
        "sides": sides,
        "teams": {t: {"name": X.TEAM_NAMES.get(t, t), "roster_moves": ex_team[t]["roster_moves"], "window": ex_team[t]["window"],
                      "depth_chart": ex_team[t]["depth_chart"],
                      "trends": ex_team[t]["trends"], "quarters": ex_team[t]["quarters"],
                      "colors": TEAM_COLORS.get(t),
                      "logo": V.team_logo_data_uri(t, ROOT / "pregame" / ".cache" / "logos", None if offline else (lambda u: _get(u, timeout=20)))} for t in (away, home)},
        "team_projection": pk.get("team_projection", {}),
        "phase_ledger": pk.get("phase_ledger", []),
        "sources": pk.get("sources", {}),
        "data_gaps": data.missing,
        "status": "RESEARCH_ONLY_NOT_BETTING_ADVICE",
    })


def sim_settings() -> dict:
    pools = next((p for p in _POOLS.values() if p), None)
    if not pools:
        return {}
    return {"pools": {**{k: V.pool_quantiles(v) for k, v in pools["catch"].items()}, "carry": V.pool_quantiles(pools["carry"])},
            "volume_cal": OP.VOLUME_CAL, "share_cv": OP.SHARE_CV}


def render_site(boards: list[dict], built: str) -> str:
    tpl = (OUT / "template.html").read_text()
    payload = json.dumps({"built_utc": built, "sim": sim_settings(), "games": boards}, separators=(",", ":"), allow_nan=False)
    payload = payload.replace("</", "<\\/")   # safe inside a <script> element
    img = OUT / "assets" / "field_holo.webp"
    field = ("data:image/webp;base64," + __import__("base64").b64encode(img.read_bytes()).decode()) if img.exists() else ""
    return tpl.replace("/*__BOARD_DATA__*/null", payload).replace("__FIELD_IMG__", field)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=str(ROOT / "pregame" / ".cache"))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--game", action="append", help="only these game ids")
    a = ap.parse_args(argv)
    idx = json.loads((PACKETS / "latest.json").read_text())
    ids = [x["game_id"] for x in idx["games"] if not a.game or x["game_id"] in a.game]
    data = X.Data(Path(a.cache), offline=a.offline, fetch=_get)
    colors = Path(a.cache) / "teams_colors_logos.csv"
    if not colors.exists() and not a.offline:
        try:
            colors.write_bytes(_get("https://github.com/nflverse/nflverse-data/releases/download/teams/teams_colors_logos.csv"))
        except Exception as e:  # noqa: BLE001 - team colors are cosmetic
            print(f"board: team colors not available ({e})")
    TEAM_COLORS.update(V.team_colors(colors) if colors.exists() else {})
    games = data.get("games")
    if games is None:
        print("board: schedule not available; nothing built")
        return 1
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    (OUT / "site").mkdir(parents=True, exist_ok=True)
    boards = []
    for gid in ids:
        p = PACKETS / gid / "packet.json"
        if not p.exists():
            continue
        pk = json.loads(p.read_text())
        b = build_game(pk, data, games, offline=a.offline)
        (OUT / "data" / f"{gid}.json").write_text(json.dumps(b, indent=1, allow_nan=False) + "\n")
        boards.append(b)
        print(f"board: built {gid}")
    built = datetime.now(timezone.utc).isoformat(timespec="seconds")
    slate = [{"game_id": b["game"]["game_id"], "away": b["game"]["away"], "home": b["game"]["home"], "date": b["game"]["date"],
              "kickoff_et": b["game"]["kickoff_et"], "slot": b["game"]["slot"], "data": f"dashboard/data/{b['game']['game_id']}.json"}
             for b in boards]
    (OUT / "data" / "slate.json").write_text(json.dumps({"schema": "game-board-slate/1", "built_utc": built, "games": slate}, indent=1) + "\n")
    html = render_site(boards, built)
    (OUT / "site" / "index.html").write_text("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
                                             "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">"
                                             "</head><body>\n" + html + "\n</body></html>\n")
    (OUT / "site" / "board.html").write_text(html)   # the same page without the document wrapper (for an Artifact)
    if data.missing:
        print("board: data gaps: " + "; ".join(f"{k}: {v}" for k, v in data.missing.items()))
    print(f"board: {len(boards)} games -> dashboard/site/index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
