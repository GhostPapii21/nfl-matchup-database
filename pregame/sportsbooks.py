"""FanDuel, DraftKings, Pinnacle and Caesars NFL lines straight from the books' public web endpoints (no Odds API, no credits).

    python -m pregame.sportsbooks                 # every listed NFL game -> pregame/direct_lines/<game_id>.json
    python -m pregame.sportsbooks --probe         # also keep truncated raw responses in pregame/direct_lines/_probe/

These are the JSON feeds the books' own websites load. They are unofficial: no key, no published schema, and they can
change or block a client without notice. A book that refuses a request (DraftKings answers 403 to GitHub's servers) is
recorded as refused; this module does not try to get around a refusal (FanDuel serves by US state; requests from outside the US are refused). The
parser looks for markets by name, so a renamed market is skipped, never guessed. Every run records what each book
returned, and a book that fails is listed as failed, not filled in. Research only.

Markets kept: spread, total, moneyline (full game, halves, quarters), and player receiving yards, receptions, rushing
yards, passing yards, rushing + receiving yards, their alternate (X+) ladders, anytime touchdown (line 0.5, side Over =
scores) and 2+ touchdowns (line 1.5). Each row: book, market, player (props), side, line, American price, break-even.

    python -m pregame.sportsbooks --books pinnacle --out-subdir near_ko   # fast Pinnacle-only snapshot near kickoff

"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pregame" / "direct_lines"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept": "application/json", "Accept-Language": "en-US,en;q=0.9"}
DK = "https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/88808"
FD_STATES = ("nj", "pa", "ny", "il")
FD_AK = "FhMFpcPWXMeyZxOx"
FD_PAGE = "https://sbapi.{st}.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId=nfl&pbHorizontal=false&_ak={ak}&timezone=America%2FNew_York"
FD_EVENT = "https://sbapi.{st}.sportsbook.fanduel.com/api/event-page?_ak={ak}&eventId={eid}&tab={tab}&timezone=America%2FNew_York"
FD_TABS = ("player-receiving", "player-rushing", "receiving-props", "rushing-props", "player-props", "rushing-receiving-props",
           "passing-props", "player-passing", "td-scorer-props", "touchdown-scorers",
           "player-combos", "combo-props", "popular", "game-lines", "alternates", "half", "1st-half", "2nd-half", "quarters",
           "1st-quarter", "2nd-quarter", "3rd-quarter", "4th-quarter", "spreads-totals", "team-props")
PAUSE = 0.6     # seconds between calls: a handful of requests a run, nothing more

TEAMS = {"ARI": "Cardinals", "ATL": "Falcons", "BAL": "Ravens", "BUF": "Bills", "CAR": "Panthers", "CHI": "Bears", "CIN": "Bengals",
         "CLE": "Browns", "DAL": "Cowboys", "DEN": "Broncos", "DET": "Lions", "GB": "Packers", "HOU": "Texans", "IND": "Colts",
         "JAX": "Jaguars", "KC": "Chiefs", "LA": "Rams", "LAC": "Chargers", "LV": "Raiders", "MIA": "Dolphins", "MIN": "Vikings",
         "NE": "Patriots", "NO": "Saints", "NYG": "Giants", "NYJ": "Jets", "PHI": "Eagles", "PIT": "Steelers", "SEA": "Seahawks",
         "SF": "49ers", "TB": "Buccaneers", "TEN": "Titans", "WAS": "Commanders"}
NICK = {v.lower(): k for k, v in TEAMS.items()}


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def american(x):
    if x is None:
        return None
    s = str(x).replace("−", "-").replace("+", "").strip()
    if s.upper() in ("EVEN", "EV"):
        return 100
    try:
        return int(float(s))
    except ValueError:
        return None


def break_even(a):
    if a is None or a == 0:
        return None
    return round(100 / (a + 100), 4) if a > 0 else round(-a / (-a + 100), 4)


PERIODS = (("1st quarter", "q1"), ("first quarter", "q1"), ("2nd quarter", "q2"), ("second quarter", "q2"), ("3rd quarter", "q3"),
           ("third quarter", "q3"), ("4th quarter", "q4"), ("fourth quarter", "q4"), ("1st half", "h1"), ("first half", "h1"),
           ("2nd half", "h2"), ("second half", "h2"))


def game_kind(name: str) -> str | None:
    """Game markets by period: spread / total / moneyline, prefixed q1..q4 or h1/h2 for quarters and halves; alternates keep
    the base kind (every line is kept; the finder decides which is the main line). Team totals and 3-way markets are skipped."""
    n = (name or "").lower()
    if any(w in n for w in ("player", "team total", "3-way", "3 way", "race to", "odd/even", "winning margin", "exact", "both teams", "first to",
                            "touchdown", "(yes/no)")):
        return None
    if team_of(n):                                   # "1st Half BUF Bills Total Points", "DET Lions Alternate Total": team totals
        return None
    pre = next((p for k, p in PERIODS if k in n), "")
    base = ("spread" if ("spread" in n or "handicap" in n or "run line" in n) else
            "total" if ("total" in n and "team" not in n) or n.endswith(" o/u") else
            "moneyline" if ("money line" in n or "moneyline" in n or n.endswith(" winner") or n in ("winner", "match winner")) else None)
    if not base:
        return None
    return f"{pre}_{base}" if pre else base


def kind_of(name: str) -> str | None:
    """Market kind from a book's market name; None when it is not one we keep."""
    n = (name or "").lower()
    if any(k in n for k, _ in PERIODS) or "alternate spread" in n or "alternate total" in n or "alt spread" in n or "alt total" in n:
        return game_kind(n)
    if "special" in n or re.search(r"\bmost\b|\bdrive \d|regular season|sunday only|\bfirst\b|\blast\b", n):
        return None                                   # "Most Receiving Yards", "Drive 1 ...", season-long, first/last TD
    if re.search(r"\b2\+ (touchdowns|tds)\b|to score 2\+|2 or more (touchdowns|tds)", n):
        return "td_2plus"
    if re.search(r"any ?time (touchdown|td)", n):
        return "anytime_td"
    if ("passing yds" in n or "passing yards" in n or "pass yds" in n) and "td" not in n and "touchdown" not in n:
        return "alt_passing_yards" if re.search(r"\balt(ernate)?\b|\d+\+", n) else "passing_yards"
    if "rush" in n and "rec" in n and "yd" in n.replace("yard", "yd"):   # combined rushing + receiving yards
        return "alt_rush_rec_yards" if re.search(r"\balt(ernate)?\b|\d+\+", n) else "rush_rec_yards"
    if re.search(r"\balt(ernate)?\b|\d+\+", n) and "receiving" in n and "yd" in n.replace("yard", "yd"):
        return "alt_receiving_yards"
    if re.search(r"\balt(ernate)?\b|\d+\+", n) and "rush" in n and "yd" in n.replace("yard", "yd"):
        return "alt_rushing_yards"
    if "receiving yards" in n or "receiving yds" in n or n.endswith("rec yds"):
        return "receiving_yards"
    if "receptions" in n:
        return "receptions"
    if ("rushing yards" in n or "rushing yds" in n or "rush yds" in n) and "passing" not in n:
        return "rushing_yards"
    if n in ("spread", "point spread") or n.startswith("spread") or "handicap" in n:
        return "spread"
    if n in ("total", "total points") or n.startswith("total points") or n == "game total":
        return "total"
    if n in ("moneyline", "money line") or "moneyline" in n:
        return "moneyline"
    return None


def team_of(text: str) -> str | None:
    t = (text or "").lower()
    for nick, ab in NICK.items():
        if nick in t:
            return ab
    return None


def _row(book, ev, kind, player, side, line, price):
    a = american(price)
    return {"book": book, "event": ev, "market": kind, "player": player, "side": side,
            "line": None if line is None else float(line), "american": a, "break_even": break_even(a)}


# ----------------------------------------------------------------------------------------------- DraftKings
def draftkings(probe: dict | None = None) -> dict:
    out = {"status": None, "rows": [], "events": {}}
    try:
        lg = _get(DK)
    except Exception as e:  # noqa: BLE001 - recorded, never filled in
        out["status"] = f"FAILED: {type(e).__name__}: {e}"[:200]
        return out
    if probe is not None:
        probe["draftkings_league"] = lg
    pages = [lg]
    subs = lg.get("subcategories") or []
    want = [s for s in subs if re.search(r"receiv|recept|rush|pass|touchdown|td scorer", str(s.get("name", "")), re.I)]
    for s in want[:8]:
        time.sleep(PAUSE)
        try:
            pages.append(_get(f"{DK}/categories/{s.get('categoryId')}/subcategories/{s.get('id')}"))
        except Exception as e:  # noqa: BLE001
            out.setdefault("errors", []).append(f"subcategory {s.get('name')}: {type(e).__name__}"[:120])
    if probe is not None and len(pages) > 1:
        probe["draftkings_subcategory"] = pages[1]
    for pg in pages:
        evs = {str(e["id"]): e for e in pg.get("events", []) if "id" in e}
        for e in evs.values():
            parts = e.get("participants") or []
            home = next((p.get("name") for p in parts if str(p.get("venueRole", "")).lower() == "home"), None)
            away = next((p.get("name") for p in parts if str(p.get("venueRole", "")).lower() == "away"), None)
            out["events"][str(e["id"])] = {"name": e.get("name"), "home": team_of(home or ""), "away": team_of(away or ""),
                                           "start": e.get("startEventDate")}
        mk = {str(m["id"]): m for m in pg.get("markets", []) if "id" in m}
        for s in pg.get("selections", []):
            m = mk.get(str(s.get("marketId")))
            if not m:
                continue
            mname = (m.get("marketType") or {}).get("name") or m.get("name") or ""
            kind = kind_of(mname) or kind_of(m.get("name", ""))
            if not kind:
                continue
            ev = str(m.get("eventId"))
            players = [p.get("name") for p in (s.get("participants") or []) if str(p.get("type", "")).lower() == "player"]
            player = players[0] if players else (m.get("name", "").split(" Receiving")[0].split(" Rushing")[0].split(" Receptions")[0]
                                                 if kind not in ("spread", "total", "moneyline") else None)
            side = s.get("outcomeType") or s.get("label")
            line = s.get("points")
            if line is None and kind.startswith("alt_"):
                mm = re.search(r"(\d+)\+", str(s.get("label", "")))
                line = float(mm.group(1)) - 0.5 if mm else None
                side = "Over"
            out["rows"].append(_row("draftkings", ev, kind, player, side, line, (s.get("displayOdds") or {}).get("american")))
    out["status"] = "OK" if out["rows"] else "NO_ROWS: endpoint answered but no kept markets were found (format may have changed)"
    return out


# ----------------------------------------------------------------------------------------------- FanDuel
def _fd_markets(doc):
    att = doc.get("attachments") or {}
    return att.get("events") or {}, att.get("markets") or {}


def fanduel(probe: dict | None = None) -> dict:
    out = {"status": None, "rows": [], "events": {}}
    page, st_used, err = None, None, None
    for st in FD_STATES:
        try:
            page = _get(FD_PAGE.format(st=st, ak=FD_AK))
            st_used = st
            break
        except Exception as e:  # noqa: BLE001
            err = f"{st}: {type(e).__name__}: {e}"[:160]
            time.sleep(PAUSE)
    if page is None:
        out["status"] = f"FAILED: {err}"
        return out
    if probe is not None:
        probe["fanduel_page"] = page
    docs = [page]
    evs, _ = _fd_markets(page)
    for eid in list(evs)[:20]:
        for tab in FD_TABS:
            time.sleep(PAUSE)
            try:
                d = _get(FD_EVENT.format(st=st_used, ak=FD_AK, eid=eid, tab=tab))
            except Exception:  # noqa: BLE001 - a missing tab is normal
                continue
            if _fd_markets(d)[1]:
                docs.append(d)
                if probe is not None and "fanduel_event" not in probe:
                    probe["fanduel_event"] = d
    for d in docs:
        e2, mk = _fd_markets(d)
        for eid, e in e2.items():
            nm = e.get("name") or ""
            a, _, h = nm.partition(" @ ")
            out["events"][str(e.get("eventId", eid))] = {"name": nm, "away": team_of(a), "home": team_of(h), "start": e.get("openDate")}
        for m in mk.values():
          try:
            mname = m.get("marketName", "")
            kind = kind_of(mname) or (None if team_of(mname) else kind_of(m.get("marketType", "").replace("_", " ")))
            seen = out.setdefault("market_names", {})
            key = re.sub(r"^.*? - ", "", m.get("marketName", ""))[:60]
            seen[key] = kind
            if not kind:
                continue
            ev = str(m.get("eventId"))
            for rn in m.get("runners", []):
                odds = (((rn.get("winRunnerOdds") or {}).get("americanDisplayOdds") or {}).get("americanOdds"))
                name = rn.get("runnerName") or ""
                line = rn.get("handicap")
                side, player = name, None
                lad = re.search(r"(\d+)\+\s*(receptions|yds|yards)", name, re.I)
                if lad:                                  # ladder runner, e.g. "David Njoku 3+ Receptions"
                    player = name[:lad.start()].strip()
                    line, side = float(lad.group(1)) - 0.5, "Over"
                elif kind in ("anytime_td", "td_2plus"):           # runner = the player; price to score
                    if re.search(r"no (touchdown|td)", name, re.I) or (team_of(name) and len(name.split()) <= 3 and not
                                                                          re.search(r"\b[A-Z][a-z]+ [A-Z]", name)):
                        continue                         # "No Touchdown Scorer" / team D-ST runners
                    player, side, line = name.strip(), "Over", (0.5 if kind == "anytime_td" else 1.5)
                elif kind in ("receiving_yards", "receptions", "rushing_yards", "passing_yards", "rush_rec_yards"):
                    player = re.sub(r"\s*-\s*.*$", "", m.get("marketName", ""))
                    side = "Over" if "over" in name.lower() else "Under" if "under" in name.lower() else name
                    mm = re.search(r"(\d+(?:\.\d+)?)", name)
                    line = float(mm.group(1)) if (not line and mm) else line
                elif kind.split("_")[-1] in ("spread", "total", "moneyline") and not kind.startswith("alt_"):
                    mm = re.search(r"\(?([+-]?\d+(?:\.\d+)?)\)?\s*$", name)      # "Over (44.5)", "Detroit Lions (-6.5)", "Lions -6.5"
                    if kind.endswith("total"):
                        if team_of(name):                    # "Las Vegas Raiders Over 9.5": a team total inside a game market
                            continue
                        side = "Over" if "over" in name.lower() else "Under" if "under" in name.lower() else name
                    else:
                        side = re.sub(r"\s*\(?[+-]?\d+(?:\.\d+)?\)?\s*$", "", name).strip()
                    if mm and not kind.endswith("moneyline") and (not line or "(" in name):
                        line = float(mm.group(1))
                elif kind.startswith("alt_"):
                    mm = re.search(r"(\d+)\+", name) or re.search(r"(\d+)\+", m.get("marketName", ""))
                    player = re.sub(r"\s*\d+\+.*$", "", name).strip() or None
                    line, side = (float(mm.group(1)) - 0.5 if mm else None), "Over"
                out["rows"].append(_row("fanduel", ev, kind, player, side, line, odds))
                if kind.split("_")[-1] in ("spread", "total", "moneyline"):
                    out["rows"][-1]["mname"] = m.get("marketName")         # FanDuel's own market name, for game markets
          except Exception as e:  # noqa: BLE001 - one odd market never sinks the run
            out.setdefault("errors", []).append(f"{m.get('marketName')}: {type(e).__name__}"[:120])
    out["status"] = "OK" if out["rows"] else "NO_ROWS: endpoint answered but no kept markets were found (format may have changed)"
    out["state"] = st_used
    return out



# ----------------------------------------------------------------------------------------------- Pinnacle
PIN = "https://guest.api.arcadia.pinnacle.com/0.1/leagues/889"
CZR = "https://api.americanwagering.com/regions/us/locations/nj/brands/czr/sb/v3/sports/americanfootball/events/schedule"


def _dec_to_american(p):
    """Pinnacle's guest feed gives American prices already; keep the helper for decimal fallbacks."""
    try:
        p = float(p)
    except (TypeError, ValueError):
        return None
    if abs(p) >= 100:
        return int(p)
    return int(round((p - 1) * 100)) if p >= 2 else int(round(-100 / (p - 1))) if p > 1 else None


def pinnacle(probe: dict | None = None) -> dict:
    """Pinnacle's public guest feed (the one its website reads): game lines and the player specials it posts."""
    out = {"status": None, "rows": [], "events": {}}
    try:
        u1, u2 = f"{PIN}/matchups", f"{PIN}/markets/straight"
        b1 = _get_bytes(u1)
        t1 = datetime.now(timezone.utc).isoformat(timespec="seconds")
        time.sleep(PAUSE)
        b2 = _get_bytes(u2)
        t2 = datetime.now(timezone.utc).isoformat(timespec="seconds")
        mu, mk = json.loads(b1), json.loads(b2)
        matchups = save_raw("pinnacle_matchups", b1, u1, t1, prune=False)
        markets = save_raw("pinnacle_straight", b2, u2, t2, prune=False)
        out["fetch"] = [matchups, markets]
    except Exception as e:  # noqa: BLE001 - recorded, never filled in or worked around
        out["status"] = f"FAILED: {type(e).__name__}: {e}"[:200]
        return out
    if probe is not None:
        probe["pinnacle_matchups"], probe["pinnacle_markets"] = mu[:30], mk[:30]
    games, specials = {}, {}
    for m in mu:
        parts = m.get("participants") or []
        if m.get("type") == "matchup" or (parts and all(p.get("alignment") in ("home", "away") for p in parts)):
            home = next((p.get("name") for p in parts if p.get("alignment") == "home"), None)
            away = next((p.get("name") for p in parts if p.get("alignment") == "away"), None)
            if home and away:
                games[m["id"]] = m["id"]
                out["events"][str(m["id"])] = {"name": f"{away} @ {home}", "away": team_of(away), "home": team_of(home), "start": m.get("startTime")}
        elif m.get("special"):
            desc = (m.get("special") or {}).get("description") or ""
            par = (m.get("parent") or {}).get("id")
            mm = re.match(r"(.+?)\s*\((.+)\)", desc) or re.match(r"(.+?)\s+Total\s+(.+)", desc)   # "Chris Olave Total Receiving Yards"
            kind = kind_of(mm.group(2)) if mm else None
            if kind and par:
                specials[m["id"]] = {"event": str(par), "player": mm.group(1).strip(), "kind": kind,
                                     "names": {p.get("id"): p.get("name") for p in parts}}
    pin_period = {0: "", 1: "h1_", 2: "h2_", 3: "q1_", 4: "q2_", 5: "q3_", 6: "q4_"}
    def append(x, event, kind, player, side, pr):
        row = _row("pinnacle", event, kind, player, side, pr.get("points"), _dec_to_american(pr.get("price")))
        row.update(source_book="pinnacle", source_event_id=event, source_sha256=markets["sha256"],
                   source_matchups_sha256=matchups["sha256"], source_matchup_id=str(x["matchupId"]),
                   source_market_key=x.get("key"), observed_utc=t2)
        # cutoffAt is not a quote clock, and the version is opaque.
        if type(x.get("isAlternate")) is bool:
            row["is_main"] = not x["isAlternate"]
            if x["isAlternate"]:
                row["mname"] = f"Alternate {kind.replace('_', ' ')}"
        out["rows"].append(row)

    for x in mk:
        mid = x.get("matchupId")
        if mid in games:
            kind = {"spread": "spread", "total": "total", "moneyline": "moneyline"}.get(x.get("type"))
            per = pin_period.get(x.get("period") or 0)
            if not kind or per is None or x.get("side"):             # 'side' = team totals: skipped
                continue
            kind = per + kind
            ev = out["events"].get(str(mid), {})
            for pr in x.get("prices", []):
                d = pr.get("designation")
                side = {"home": ev.get("home"), "away": ev.get("away"), "over": "Over", "under": "Under"}.get(d, d)
                append(x, str(mid), kind, None, side, pr)
        elif mid in specials:
            sp = specials[mid]
            for pr in x.get("prices", []):
                side = sp["names"].get(pr.get("participantId")) or pr.get("designation")
                append(x, sp["event"], sp["kind"], sp["player"], side, pr)
    out["status"] = "OK" if out["rows"] else "NO_ROWS: endpoint answered but no kept markets were found (format may have changed)"
    return out


# ----------------------------------------------------------------------------------------------- Caesars
def caesars(probe: dict | None = None) -> dict:
    """Caesars' public schedule feed (game lines). Plain request only: a refusal is recorded, not worked around."""
    out = {"status": None, "rows": [], "events": {}}
    try:
        doc = _get(CZR)
    except Exception as e:  # noqa: BLE001
        out["status"] = f"FAILED: {type(e).__name__}: {e}"[:200]
        return out
    if probe is not None:
        probe["caesars_schedule"] = doc
    for comp in doc.get("competitions", []) or []:
        if "nfl" not in str(comp.get("name", "")).lower():
            continue
        for e in comp.get("events", []) or []:
            nm = e.get("name") or ""
            a, _, h = nm.replace("|", "").partition(" at ")
            out["events"][str(e.get("id"))] = {"name": nm, "away": team_of(a), "home": team_of(h), "start": e.get("startTime")}
            for m in e.get("markets", []) or []:
                kind = kind_of(str(m.get("name", "")).replace("|", ""))
                if not kind:
                    continue
                for sel in m.get("selections", []) or []:
                    price = (sel.get("price") or {}).get("a")
                    line = m.get("line") if m.get("line") is not None else sel.get("line")
                    out["rows"].append(_row("caesars", str(e.get("id")), kind, None, str(sel.get("name", "")).replace("|", ""), line, price))
    out["status"] = "OK" if out["rows"] else "NO_ROWS: endpoint answered but no kept markets were found (format may have changed)"
    return out


# ----------------------------------------------------------------------------------------------- StartWho (aggregator)
SW = "https://startwho.com/api/projections?sport=NFL&format=PPR&position={pos}"
SW_KIND = {"receptions": "receptions", "receiving_yds": "receiving_yards", "rushing_yds": "rushing_yards",
           "rush_rec_yds": "rush_rec_yards", "rushing_receiving_yds": "rush_rec_yards", "rush_receiving_yds": "rush_rec_yards",
           "rushing_and_receiving_yds": "rush_rec_yards", "rush_and_rec_yds": "rush_rec_yards"}
ABBR = {f"{c} {n}".lower(): a for a, (c, n) in {
    "ARI": ("Arizona", "Cardinals"), "ATL": ("Atlanta", "Falcons"), "BAL": ("Baltimore", "Ravens"), "BUF": ("Buffalo", "Bills"),
    "CAR": ("Carolina", "Panthers"), "CHI": ("Chicago", "Bears"), "CIN": ("Cincinnati", "Bengals"), "CLE": ("Cleveland", "Browns"),
    "DAL": ("Dallas", "Cowboys"), "DEN": ("Denver", "Broncos"), "DET": ("Detroit", "Lions"), "GB": ("Green Bay", "Packers"),
    "HOU": ("Houston", "Texans"), "IND": ("Indianapolis", "Colts"), "JAX": ("Jacksonville", "Jaguars"), "KC": ("Kansas City", "Chiefs"),
    "LA": ("Los Angeles", "Rams"), "LAC": ("Los Angeles", "Chargers"), "LV": ("Las Vegas", "Raiders"), "MIA": ("Miami", "Dolphins"),
    "MIN": ("Minnesota", "Vikings"), "NE": ("New England", "Patriots"), "NO": ("New Orleans", "Saints"), "NYG": ("New York", "Giants"),
    "NYJ": ("New York", "Jets"), "PHI": ("Philadelphia", "Eagles"), "PIT": ("Pittsburgh", "Steelers"), "SEA": ("Seattle", "Seahawks"),
    "SF": ("San Francisco", "49ers"), "TB": ("Tampa Bay", "Buccaneers"), "TEN": ("Tennessee", "Titans"), "WAS": ("Washington", "Commanders")}.items()}
SW_OPP = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}


# ----------------------------------------------------------------------------------------------- Action Network (game lines)
AN = "https://api.actionnetwork.com/web/v2/scoreboard/nfl?bookIds={ids}&periods=event"
AN_BOOKS = {68: "draftkings", 69: "fanduel", 75: "betmgm", 123: "williamhill_us", 71: "betrivers", 79: "bet365",
            15: "consensus", 30: "open"}                    # 15/30 are Action Network's consensus and opening line: reference only
AN_REFERENCE = {"consensus", "open"}
RAW_DIR = Path(__file__).resolve().parent / "direct_lines" / "raw"
RAW_KEEP = 72


def _get_bytes(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def save_raw(source: str, body: bytes, url: str, fetched_utc: str, *, prune: bool = True) -> dict:
    """Keep the exact response body (gzipped) so every quote traces to bytes: returns {url, sha256, bytes, file}."""
    import gzip
    import hashlib
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256(body).hexdigest()
    f = RAW_DIR / f"{source}_{fetched_utc.replace(':', '').replace('-', '')[:15]}Z_{sha[:12]}.json.gz"
    try:
        with f.open("xb") as fh:
            fh.write(gzip.compress(body, mtime=0))
    except FileExistsError:
        if gzip.decompress(f.read_bytes()) != body:
            raise
    if prune:
        old = sorted(RAW_DIR.glob(f"{source}_*.json.gz"))
        for x in old[:-RAW_KEEP]:
            x.unlink()
    return {"source": source, "url": url, "sha256": sha, "bytes": len(body), "fetched_utc": fetched_utc,
            "file": str(f.relative_to(ROOT)) if f.is_relative_to(ROOT) else str(f)}


def actionnetwork(probe: dict | None = None) -> dict:
    """Full-game spread, total and moneyline from Action Network's public scoreboard JSON (the feed its odds pages read):
    DraftKings, FanDuel, BetMGM, Caesars, BetRivers, bet365, plus its consensus and opening line as references. No key.
    The exact response is saved (pregame/direct_lines/raw/) and hashed. The feed has no per-price update time, so a book's
    as-of time is the pull time. Public ticket/money percentages are kept for research."""
    out = {"status": None, "rows": [], "events": {}, "fetch": []}
    url = AN.format(ids=",".join(str(i) for i in AN_BOOKS))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        body = _get_bytes(url)
        doc = json.loads(body.decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001 - recorded, never filled in
        out["status"] = f"FAILED: {type(e).__name__}: {e}"[:200]
        return out
    out["fetch"].append(save_raw("actionnetwork", body, url, now))
    if probe is not None:
        probe["actionnetwork"] = {k: doc.get(k) for k in ("league",)} | {"games": (doc.get("games") or [])[:1]}
    games = list(doc.get("games") or [])
    # The default scoreboard is only the current week. Next week's lines (DraftKings, BetMGM, FanDuel and Action
    # Network's opening line) are posted days earlier, so pull the next week too: that is how we see when they open.
    weeks = [int(g["week"]) for g in games if str(g.get("week", "")).isdigit()]
    seasons = [int(g["season"]) for g in games if str(g.get("season", "")).isdigit()]
    if weeks and seasons and max(weeks) < 18:
        url2 = f"{url}&week={max(weeks) + 1}&season={max(seasons)}"
        try:
            time.sleep(PAUSE)
            body2 = _get_bytes(url2)
            games += list(json.loads(body2.decode("utf-8", "replace")).get("games") or [])
            out["fetch"].append(save_raw("actionnetwork_next", body2, url2, now))
        except Exception as e:  # noqa: BLE001 - next week is optional; recorded
            out.setdefault("errors", []).append(f"next week: {type(e).__name__}: {e}"[:160])
    for g in games:
        if g.get("status") not in ("scheduled", "pre_game", None):       # pregame lines only
            continue
        teams = {t["id"]: t.get("abbr") for t in g.get("teams") or []}
        teams = {k: {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}.get(v, v) for k, v in teams.items()}
        home, away = teams.get(g.get("home_team_id")), teams.get(g.get("away_team_id"))
        if not home or not away:
            continue
        ev = str(g.get("id"))
        out["events"][ev] = {"name": f"{away}@{home}", "away": away, "home": home, "start": g.get("start_time")}
        for bid, mk in (g.get("markets") or {}).items():
            book = AN_BOOKS.get(int(bid))
            if not book:
                continue
            for kind in ("spread", "total", "moneyline"):
                for o in ((mk.get("event") or {}).get(kind) or []):
                    if o.get("is_live") or o.get("is_alt_market") or o.get("odds") is None:
                        continue
                    side = {"home": home, "away": away, "over": "Over", "under": "Under"}.get(o.get("side"))
                    if not side:
                        continue
                    r = _row(book, ev, kind, None, side, None if kind == "moneyline" else o.get("value"), o.get("odds"))
                    r["reference_only"] = book in AN_REFERENCE
                    bi = o.get("bet_info") or {}
                    if bi:
                        r["public"] = {"tickets_pct": (bi.get("tickets") or {}).get("percent"), "money_pct": (bi.get("money") or {}).get("percent")}
                    out["rows"].append(r)
    out["status"] = "OK" if out["rows"] else "NO_ROWS: feed answered but held no pregame game lines"
    return out


def startwho(probe: dict | None = None) -> dict:
    """StartWho's public projections API: every sportsbook's player prop line it lists (DraftKings, FanDuel, Caesars, BetMGM,
    BetRivers, Fanatics, Bovada, BetOnline). Rows carry each book's own name; 'event' is AWAY@HOME."""
    out = {"status": None, "rows": [], "events": {}, "books_seen": set()}
    for pos in ("WR", "TE", "RB"):
        try:
            doc = _get(SW.format(pos=pos))
        except Exception as e:  # noqa: BLE001
            out.setdefault("errors", []).append(f"{pos}: {type(e).__name__}: {e}"[:160])
            continue
        if probe is not None and "startwho" not in probe:
            probe["startwho"] = doc
        for pl in doc.get("players") or doc.get("projections") or []:
            if pl.get("locked"):
                continue
            team = ABBR.get(str(pl.get("team", "")).lower())
            opp = str(pl.get("opponent", ""))
            o = SW_OPP.get(opp.split()[-1], opp.split()[-1]) if opp else None
            if not team or not o:
                continue
            away, home = (team, o) if opp.startswith("@") else (o, team)
            ev = f"{away}@{home}"
            out["events"][ev] = {"name": ev, "away": away, "home": home, "start": pl.get("game_kickoff_at") or pl.get("gameDate")}
            for pr in pl.get("props", []) or []:
                pt = pr.get("prop_type") or pr.get("propType")
                out.setdefault("prop_types", set()).add(f"{pos}:{pt}")
                kind = SW_KIND.get(pt)
                if not kind:
                    continue
                for b in pr.get("bookmakers", []) or []:
                    book = re.sub(r"[^a-z0-9]", "", str(b.get("sportsbook", "")).lower())
                    out["books_seen"].add(book)
                    if not isinstance(b, dict):
                        continue
                    for side, k, k2 in (("Over", "over_odds", "overOdds"), ("Under", "under_odds", "underOdds")):
                        odds = b.get(k) if b.get(k) is not None else b.get(k2)
                        if odds is not None:
                            out["rows"].append(_row(book, ev, kind, pl.get("name") or pl.get("playerName"), side, b.get("line"), odds))
        time.sleep(PAUSE)
    out["books_seen"] = sorted(out["books_seen"])
    out["prop_types"] = sorted(out.get("prop_types", ()))
    out["status"] = "OK" if out["rows"] else ("FAILED: " + "; ".join(out.get("errors", []))[:200] if out.get("errors") else "NO_ROWS")
    return out

# ----------------------------------------------------------------------------------------------- run
def _truncate(o, depth=0):
    if depth > 6:
        return "..."
    if isinstance(o, dict):
        return {k: _truncate(v, depth + 1) for k, v in list(o.items())[:25]}
    if isinstance(o, list):
        return [_truncate(v, depth + 1) for v in o[:4]]
    return o


SCHEDULE = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"


def game_ids(index: Path) -> dict:
    """(away, home) -> nflverse game_id for every unplayed game this season (schedule), else the current slate index."""
    ids = {}
    try:
        import csv
        import io
        txt = urllib.request.urlopen(urllib.request.Request(SCHEDULE, headers={"User-Agent": "nfl-matchup-database"}), timeout=30).read().decode()
        rows = list(csv.DictReader(io.StringIO(txt)))
        season = max(int(r["season"]) for r in rows)
        for r in rows:
            if int(r["season"]) == season and not r.get("home_score"):
                ids.setdefault((r["away_team"], r["home_team"]), r["game_id"])
    except Exception:  # noqa: BLE001 - fall back to the slate index
        pass
    try:
        for g in json.loads(index.read_text())["games"]:
            ids.setdefault((g["away"], g["home"]), g["game_id"])
    except (OSError, ValueError, KeyError):
        pass
    return ids


BOOK_FUNCS = {"draftkings": draftkings, "fanduel": fanduel, "pinnacle": pinnacle, "caesars": caesars, "startwho": startwho,
              "actionnetwork": actionnetwork}


def run(probe=False, out_dir: Path = OUT, index: Path = ROOT / "pregame" / "packets" / "latest.json",
        only: list[str] | None = None) -> dict:
    """only: pull just these books (a partial run must use its own out_dir so it never replaces a full game file)."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pr = {} if probe else None
    books = {k: f(pr) for k, f in BOOK_FUNCS.items() if not only or k in only}
    if "fanduel" in books and "actionnetwork" in books and books["fanduel"]["status"] == "OK":       # FanDuel's own feed is primary; Action Network's FanDuel copy is only a fallback
        books["actionnetwork"]["rows"] = [r for r in books["actionnetwork"]["rows"] if r["book"] != "fanduel"]
    ids = game_ids(index)
    per_game = {}
    for name, b in books.items():
        for r in b["rows"]:
            ev = b["events"].get(r["event"], {})
            gid = ids.get((ev.get("away"), ev.get("home")))
            if gid:
                rr = {k: v for k, v in r.items() if k != "event"}
                rr["source_provider"] = name
                rr["source_channel"] = "aggregator" if name in {"startwho", "actionnetwork"} else "first_party"
                key = tuple(rr.get(k) for k in ("book", "market", "player", "side", "line", "mname"))
                per_game.setdefault(gid, {}).setdefault(key, rr)      # the same market appears on several pages
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")  # observation, not quote time
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {"retrieved_utc": now, "books": {k: {"status": v["status"], "rows": len(v["rows"]), "events": len(v["events"]),
                                                   **({"errors": v["errors"]} if v.get("errors") else {}), **({"state": v["state"]} if v.get("state") else {}),
                                                   **({"prop_types": v["prop_types"]} if v.get("prop_types") else {}),
                                                   **({"market_names": dict(sorted(v["market_names"].items()))} if v.get("market_names") else {}),
                                                   **({"fetch": v["fetch"]} if v.get("fetch") else {})}
                                               for k, v in books.items()}, "games": {}}
    for gid, rows in per_game.items():
        rows = list(rows.values())
        rec = {"game_id": gid, "retrieved_utc": now, "source": "mixed public feeds; see row source_provider and source_channel", "rows": rows}
        (out_dir / f"{gid}.json").write_text(json.dumps(rec, indent=1) + "\n")
        summary["games"][gid] = {b: sum(1 for r in rows if r["book"] == b) for b in books}
    (out_dir / "latest.json").write_text(json.dumps(summary, indent=1) + "\n")
    if out_dir == OUT:
        log_first_seen(out_dir / "first_seen.csv", per_game, now)
    if probe:
        (out_dir / "_probe").mkdir(exist_ok=True)
        (out_dir / "_probe" / "samples.json").write_text(json.dumps(_truncate(pr), indent=1, default=str)[:400_000] + "\n")
    return summary


def log_first_seen(path: Path, per_game: dict, now: str) -> int:
    """Append-only record of the first pull that saw each (game, book, market). Rows are never rewritten, so this file
    answers "when did FanDuel post Thursday's alt ladders?" to within one pull, without walking the git history."""
    import csv
    have = set()
    if path.exists():
        with path.open() as f:
            have = {(r["game_id"], r["book"], r["market"]) for r in csv.DictReader(f)}
    new = sorted({(gid, r.get("book"), r.get("market")) for gid, rows in per_game.items() for r in rows.values()} - have)
    if not new:
        return 0
    first = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if first:
            w.writerow(["game_id", "book", "market", "first_seen_utc"])
        for gid, book, market in new:
            w.writerow([gid, book, market, now])
    return len(new)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--probe", action="store_true", help="also keep truncated raw responses for checking the parser")
    ap.add_argument("--books", default="", help="comma list of books to pull (default all); needs --out-subdir")
    ap.add_argument("--out-subdir", default="", help="write under pregame/direct_lines/<subdir>/ instead")
    a = ap.parse_args(argv)
    only = [b.strip() for b in a.books.split(",") if b.strip()] or None
    if only and not a.out_subdir:
        ap.error("--books needs --out-subdir so a partial pull never overwrites the full game files")
    s = run(probe=a.probe, out_dir=OUT / a.out_subdir if a.out_subdir else OUT, only=only)
    for k, v in s["books"].items():
        print(f"sportsbooks: {k}: {v['status']} ({v['rows']} rows, {v['events']} events)")
    print(f"sportsbooks: {len(s['games'])} slate games matched")
    return 0 if any(v["rows"] for v in s["books"].values()) else 3


if __name__ == "__main__":
    sys.exit(main())
