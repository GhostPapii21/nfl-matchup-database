"""Who can play, read fresh from several places each run: rosters, injury reports, depth charts, game-day inactives.

    python -m engines.intelligence.availability PHI HOU          # print what the sources say now

Order of trust. A player is OUT as soon as one of the first four says so:
  1. ESPN game-day roster, once inactives are posted      no player it left out took a snap (126 of 126, 2026 week 15),
     read after those games. Before kickoff the same page can be half filled in: on 2026-12-25, 65 minutes before
     Texans at Eagles, it left out six Eagles who were not on the team's own inactive list. Every finished list of
     weeks 14 and 15 had 45 to 48 players left (62 of 62), so a list with fewer than 45 is not used
  2. ESPN team roster: injured reserve, suspended, or no longer on the team. Practice squad (SQUAD) means not playing
     unless he is called up, and a betting line is the usual sign of that
  3. NFL.com official report: Out or Doubtful             none of 730 regulars played, 2024 to 2026
  4. ESPN injury list: injured reserve, Out or Doubtful
  5. CBS, Sleeper and dated beat reports (`reports.json`): two must agree. One alone is a CHECK, not an answer
A depth chart only orders the players who can play. Team depth charts go stale: on 2026-12-24 the Eagles' own page still
listed two players who had gone to injured reserve the day before.
"""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd

from engines.intelligence import history as H, line_results as L
from pregame import sources as S

STORE = "research/learning_state/availability"
SITE = "https://site.api.espn.com/apis/site/v2/sports/football/nfl"
CORE = "https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/events"
NFL, CBS, SLEEPER = "https://www.nfl.com/injuries/", "https://www.cbssports.com/nfl/injuries/", "https://api.sleeper.app/v1/players/nfl"
SKILL = ("QB", "RB", "FB", "WR", "TE")
TEAM_ID = dict(ARI=22, ATL=1, BAL=33, BUF=2, CAR=29, CHI=3, CIN=4, CLE=5, DAL=6, DEN=7, DET=8, GB=9, HOU=34, IND=11, JAX=30, KC=12, LV=13, LAC=24, LA=14, MIA=15, MIN=16, NE=17, NO=18, NYG=19, NYJ=20, PHI=21, PIT=23, SF=25, SEA=26, TB=27, TEN=10, WAS=28)
SECTIONS = {"injuredReserveOrOut": "injured reserve", "suspended": "suspended", "practiceSquad": "practice squad"}       # a practice squad player can be called up for a day
# Share of questionable regulars (35% of snaps or more) who played, 2024 to 2026
PLAYED = {"Did": .50, "Limited": .68, "Full": .87, "": .69}


class _Tables(HTMLParser):
    """Rows of every table, as lists of cell text. A cell with a short and a long name keeps the last link."""

    def __init__(self):
        super().__init__()
        self.rows, self.cell, self.row, self.link = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag == "td":
            self.cell, self.link = [], None
        elif tag == "a" and self.cell is not None:
            self.link = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)
            if self.link is not None:
                self.link.append(data)

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.link if self.link else self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row:
            self.rows.append(self.row)
            self.row = None


def rows(page):
    t = _Tables()
    t.feed(page.decode("utf8", "ignore"))
    return t.rows


def level(text):
    """OUT, QUESTIONABLE, or None for no concern."""
    t = (text or "").lower()
    if re.search(r"injured reserve|\bir\b|\bpup\b|physically unable|non-football|\bnfi\b|suspen|\bsus\b|doubtful|\bout\b|inactive", t):
        return "OUT"
    return "QUESTIONABLE" if "questionable" in t or "game-time" in t else None


# -- one reader per source. Each returns plain rows and raises if the page is not what we expect ------------------------

def nfl_report(page, week):
    text = page.decode("utf8", "ignore")
    if not re.search(rf"<title>[^<]*Week {week}\b", text):
        raise ValueError(f"the page is not for week {week}")
    r = [{"player": c[0], "pos": c[1], "practice": c[3].split()[0] if c[3] else "", "status": c[4], "detail": c[2]} for c in rows(page) if len(c) == 5 and c[1] in SKILL]
    if not r:
        raise ValueError("no players found on the page")
    return r


def cbs_report(page):
    r = [{"player": c[0], "pos": c[1], "date": c[2], "detail": c[3], "status": c[4]} for c in rows(page) if len(c) == 5 and c[1] in SKILL]
    if not r:
        raise ValueError("no players found on the page")
    return r


def sleeper_report(j):
    out = [{"player": v.get("full_name"), "pos": v["position"], "team": S.ESPN_TO_NFLVERSE.get(v["team"], v["team"]), "espn_id": str(v["espn_id"]) if v.get("espn_id") else None, "status": v.get("injury_status") or "",
            "order": v.get("depth_chart_order"), "slot": v.get("depth_chart_position")} for v in j.values() if v.get("team") and v.get("position") in SKILL]
    if len(out) < 300:
        raise ValueError("too few players")
    return out


def espn_roster(j):
    out = [{"player": a["displayName"], "espn_id": str(a["id"]), "pos": a["position"]["abbreviation"], "section": g["position"]} for g in j["athletes"] for a in g["items"] if a["position"]["abbreviation"] in SKILL]
    if sum(r["section"] not in SECTIONS for r in out) < 8:
        raise ValueError("too few active players")
    return out


def espn_depth(j):
    """{slot: [espn ids in order]} for the offense."""
    best = {}
    for f in j["depthchart"]:
        for k, v in f["positions"].items():
            if re.fullmatch(r"(qb|rb|te|wr\d?)", k):
                best.setdefault(k, [str(a["id"]) for a in v["athletes"]])
    if "qb" not in best:
        raise ValueError("no quarterback on the depth chart")
    return best


def dressed(j):
    """ESPN ids ruled out on game day, or None while the list is not posted or not complete."""
    off = {str(e["playerId"]) for e in j["entries"] if e.get("valid") is False}
    return off if len(off) >= 3 and len(j["entries"]) - len(off) >= 45 else None


# -- fetch ------------------------------------------------------------------------------------------------------------

def fetch(teams, week, kicks=None, get=S._get, now=None):
    """Read every source once. A source that fails is named in `problems`; the others still count."""
    now, kicks = now or datetime.now(timezone.utc), kicks or {}
    js = lambda u: json.loads(get(u, timeout=40))
    jobs = {"espn_injuries": lambda: S.espn_injuries(fetch=get), "nfl_com": lambda: nfl_report(get(NFL, timeout=40), week), "cbs": lambda: cbs_report(get(CBS, timeout=40)), "sleeper": lambda: sleeper_report(js(SLEEPER))}
    for t in sorted(teams):
        jobs[f"roster:{t}"] = lambda t=t: espn_roster(js(f"{SITE}/teams/{TEAM_ID[t]}/roster"))
        jobs[f"depth:{t}"] = lambda t=t: espn_depth(js(f"{SITE}/teams/{TEAM_ID[t]}/depthcharts"))
    soon = {g for g, k in kicks.items() if timedelta(0) < datetime.fromisoformat(k.replace("Z", "+00:00")) - now <= timedelta(minutes=95)}
    if soon:
        def today():
            ids = {frozenset(S.ESPN_TO_NFLVERSE.get(c["team"]["abbreviation"], c["team"]["abbreviation"]) for c in e["competitions"][0]["competitors"]): e["id"] for e in js(f"{SITE}/scoreboard")["events"]}
            return {t: dressed(js(f"{CORE}/{e}/competitions/{e}/competitors/{TEAM_ID[t]}/roster")) for g in soon for e in [ids.get(frozenset(g.split("_")[2:]))] if e for t in g.split("_")[2:]}
        jobs["inactives"] = today
    raw, problems = {}, {}

    def one(k):
        try:
            v = jobs[k]()
            if k == "espn_injuries":
                if v["status"] != "OK":
                    raise ValueError(v["status"])
                v = v["teams"]
            return k, v, None
        except Exception as exc:                                                          # noqa: BLE001  one bad page must not stop the rest
            return k, None, f"{type(exc).__name__}: {str(exc)[:100]}"
    with ThreadPoolExecutor(8) as ex:
        for k, v, e in ex.map(one, jobs):
            if e:
                problems[k] = e
            else:
                raw[k] = v
    return {"at": now.isoformat(timespec="seconds"), "week": week, "raw": raw, "problems": problems}


# -- decide -----------------------------------------------------------------------------------------------------------

def decide(says):
    """says = [(source, level, text)] in any order. Returns (status, reason)."""
    out = [x for x in says if x[1] == "OUT"]
    strong = [x for x in out if x[0] in ("inactives", "espn_roster", "nfl_com", "espn_injuries")]
    if strong or len({x[0] for x in out}) >= 2:
        return "OUT", "; ".join(f"{s}: {t}" for s, _, t in out)
    if any(x[1] == "SQUAD" for x in says):
        if any(x[0] == "beat_report" for x in out):
            return "OUT", "; ".join(f"{s}: {t}" for s, _, t in out)
        return "SQUAD", "on the practice squad, plays only if called up"
    if out:
        return "CHECK", f"only {out[0][0]} says {out[0][2]}"
    q = [x for x in says if x[1] == "QUESTIONABLE"]
    return ("QUESTIONABLE", "; ".join(f"{s}: {t}" for s, _, t in q)) if q else ("ACTIVE", "")


def _ids(root):
    pin = json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]["roster_2026"]["path"]
    r = pd.read_parquet(Path(root) / pin, columns=["espn_id", "gsis_id", "full_name", "position", "week"]).dropna(subset=["gsis_id"]).sort_values("week").drop_duplicates("gsis_id", keep="last")
    n = r[r.position.isin(SKILL)].assign(n=lambda d: d.full_name.map(L._norm)).drop_duplicates(["n", "gsis_id"])
    n = n[~n.duplicated("n", keep=False)]
    return r.dropna(subset=["espn_id"]).set_index("espn_id").gsis_id.to_dict(), n.set_index("n").gsis_id.to_dict()


def beat_reports(root=H.ROOT, now=None, hours=48):
    """Dated reports a session found by reading the news: {(team, plain name): (level, text)}. Each needs a link and a time; old ones are ignored.

    reports.json is a list of {"team", "player", "status", "source_url", "reported_at", "says"}. Status "Starter" names the
    starting quarterback and settles it unless he is injured or inactive. It stays good for a week, until the next game.
    "Called up" and "Not called up" settle a practice-squad player.
    """
    f, now, out = Path(root) / STORE / "reports.json", now or datetime.now(timezone.utc), {}
    for r in sorted(json.loads(f.read_text()) if f.is_file() else [], key=lambda r: r["reported_at"]):
        age = now - datetime.fromisoformat(r["reported_at"].replace("Z", "+00:00"))
        start = r["status"] == "Starter"
        if r.get("source_url", "").startswith("https://") and timedelta(0) <= age <= (timedelta(days=6) if start else timedelta(hours=hours)):
            if start:
                out[r["team"], "starter"] = L._norm(r["player"])
                continue
            lv = {"Called up": "UP", "Not called up": "OUT"}.get(r["status"]) or level(r["status"])
            out[r["team"], L._norm(r["player"])] = (lv, f"{r['status']} ({r['source_url']})")
    return out


def resolve(snap, root=H.ROOT):
    """{team: {"players": {gsis id: row}, "order": {slot: [ids who can play]}, "qb": id, "agree": bool}} for teams whose roster was read."""
    by_espn, by_name = _ids(root)
    raw, out = snap["raw"], {}
    beat, count = beat_reports(root, datetime.fromisoformat(snap["at"])), {}
    for k, v in raw.items():
        if k.startswith("roster:"):
            for r in v:
                n = (L._norm(r["player"]), r["pos"])
                count[n] = count.get(n, 0) + 1
    index = lambda rs: {(L._norm(r["player"]), r["pos"]): r for r in rs or []}
    nfl, cbs = index(raw.get("nfl_com")), index(raw.get("cbs"))
    sl_id = {r["espn_id"]: r for r in raw.get("sleeper", []) if r["espn_id"]}
    sl_name = {(r["team"], L._norm(r["player"])): r for r in raw.get("sleeper", []) if r["player"]}
    for k, roster in raw.items():
        if not k.startswith("roster:"):
            continue
        team, players, gs = k[7:], {}, {}
        inj = {L._norm(i["player"]): i for i in (raw.get("espn_injuries") or {}).get(team, [])}
        off = (raw.get("inactives") or {}).get(team)
        for r in roster:
            n = L._norm(r["player"])
            pid = by_espn.get(r["espn_id"]) or by_name.get(n)
            if not pid:
                continue
            gs[r["espn_id"]] = pid
            key, says, practice, comment = (n, r["pos"]), [], "", ""
            if off is not None and r["espn_id"] in off:
                says.append(("inactives", "OUT", "inactive today"))
            if r["section"] in SECTIONS:
                says.append(("espn_roster", "SQUAD" if r["section"] == "practiceSquad" else "OUT", SECTIONS[r["section"]]))
            i = inj.get(n)
            if i:
                comment = f"{(i.get('date') or '')[:10]} {i.get('comment') or ''}".strip()
                if level(i["status"]):
                    says.append(("espn_injuries", level(i["status"]), i["status"]))
            for name, src in (("nfl_com", nfl), ("cbs", cbs)):
                x = src.get(key) if count.get(key) == 1 else None                         # these two pages are matched by name, so two namesakes are skipped
                if x:
                    practice = practice or x.get("practice", "")
                    if level(x["status"]):
                        says.append((name, level(x["status"]), x["status"].split(".")[0]))
            s = sl_id.get(r["espn_id"]) or sl_name.get((team, n))
            if s and level(s["status"]):
                says.append(("sleeper", level(s["status"]), s["status"]))
            b = beat.get((team, n))
            up = bool(b) and b[0] == "UP"
            if b and b[0] and not up:
                says.append(("beat_report", *b))
            named = r["pos"] == "QB" and beat.get((team, "starter")) == n
            if named or up:
                says = [x for x in says if x[1] != "SQUAD"]                                # the team has named him or called him up
            st, why = decide(says)
            players[pid] = {"player": r["player"], "pos": r["pos"], "status": st, "why": why, "news": comment, "since": (i or {}).get("date")} | ({"practice": practice, "plays": PLAYED.get(practice, PLAYED[""])} if st == "QUESTIONABLE" else {})
        can = lambda p: p in players and players[p]["status"] not in ("OUT", "SQUAD")
        order = {slot: [p for p in (gs.get(e) for e in v) if can(p)] for slot, v in (raw.get(f"depth:{team}") or {}).items()}
        sq = sorted((x["order"], gs[e]) for e, x in sl_id.items() if e in gs and x["pos"] == "QB" and x["order"])
        sq += sorted((x["order"], p) for (t, n), x in sl_name.items() if t == team and x["pos"] == "QB" and x["order"] and not x["espn_id"] for p in [by_name.get(n)] if p)
        second = next((p for _, p in sorted(sq) if can(p)), None)
        first = next(iter(order.get("qb") or []), None)
        lead = next((p for p, v in players.items() if v["pos"] == "QB" and L._norm(v["player"]) == beat.get((team, "starter")) and can(p)), None)
        if lead:
            first = second = lead
        out[team] = {"players": players, "order": order, "qb": first or second, "agree": first is not None and first == second, "named": lead is not None}
    return out


def blind(snap):
    """Why the injury news cannot be trusted this run, or None. It takes one official list and one more; silence is not health."""
    got = [k for k in ("espn_injuries", "nfl_com", "cbs", "sleeper") if snap["raw"].get(k)]
    if len(got) >= 2 and {"espn_injuries", "nfl_com"} & set(got):
        return None
    return f"only {', '.join(got) or 'no source'} could be read"


def record(snap, teams, root=H.ROOT):
    """Keep the latest picture, and add a line to the log each time a player's status changes."""
    f = Path(root) / STORE
    f.mkdir(parents=True, exist_ok=True)
    (f / "latest.json").write_text(json.dumps({"schema": "ghost6-availability/1", "at": snap["at"], "week": snap["week"], "problems": snap["problems"], "teams": teams}, indent=1, sort_keys=True) + "\n")
    log = f / "changes.csv"
    old = pd.read_csv(log, dtype=str, keep_default_na=False) if log.is_file() else pd.DataFrame(columns=["at", "team", "player_id", "player", "status", "why"])
    last = old.drop_duplicates(["team", "player_id"], keep="last").set_index(["team", "player_id"]).status.to_dict()
    new = [dict(at=snap["at"], team=t, player_id=i, player=p["player"], status=p["status"], why=p["why"]) for t, v in sorted(teams.items()) for i, p in sorted(v["players"].items()) if last.get((t, i), "ACTIVE") != p["status"]]
    if new:
        pd.concat([old, pd.DataFrame(new)]).to_csv(log, index=False)
    return new


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    kicks = L.kickoffs()
    now = datetime.now(timezone.utc).isoformat()
    nxt = min((k, g) for g, k in kicks.items() if k > now)[1]
    s = fetch(a or nxt.split("_")[2:], int(nxt[5:7]), kicks)
    for t, v in resolve(s).items():
        print(f"\n{t}: quarterback {v['players'].get(v['qb'], {}).get('player')}{'' if v['agree'] else ' (sources disagree)'}")
        for slot, ids in v["order"].items():
            print(f"  {slot}: {', '.join(v['players'][i]['player'] for i in ids)}")
        for p in v["players"].values():
            if p["status"] != "ACTIVE":
                print(f"  {p['status']}: {p['player']} ({p['pos']}) {p['why']}")
    print("\nproblems:", s["problems"] or "none")


if __name__ == "__main__":
    main()
