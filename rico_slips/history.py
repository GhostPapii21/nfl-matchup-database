"""Rico's slip history, Aug 7 to Dec 6 2026: hit rates by sport, market, rung and leg count.

Sources (all legs Rico placed, one row per distinct leg per day):
  data/history_board_legs.csv  exported from the Mr. Pay to Play board snapshot (Aug 7 - Oct 6)
  data/history_handlog.csv     hand-transcribed: board ticket text (ATL@NO 10-05), repo postmortems
                               (DAL-PHI 10-26, CAR-GB 10-29), wk8 playlog slip legs (11-01), CAR-TB 11-30 screenshots
  out/legs_graded.csv          the 12-06 slips (graded by analyze.py)
Tickets: data/history_tickets.csv + board bets + 12-06 slips.

    python -m rico_slips.history [--board-snapshot snap.json]   # --board-snapshot re-exports the board legs
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "out"

PERIODS = [("1 Sep 25-Oct 6 (board)", "2026-08-01", "2026-10-06"),
           ("2 Oct 26-Nov 1", "2026-10-07", "2026-11-02"),
           ("3 Nov 30 CAR-TB", "2026-11-03", "2026-12-05"),
           ("4 Dec 6", "2026-12-06", "2026-12-31")]
# board tickets whose legs live only in the ticket text; futures are left out of ticket stats
BOARD_TICKET_LEGS = {"1005-fd-atlno-sgp-4": 10, "1005-fd-atlno-sgp-big": 9, "1005-fd-atlno-sgp-win": 8,
                     "1005-fd-atlno-sgp-win2": 8}
FUTURES = {"0807-12leg-season", "0824-reese-dpoy"}

# markets grouped the way the slip builder thinks about them
FAMILY = {
    "rec_yds": "yardage", "rush_yds": "yardage", "rush_rec_yds": "yardage", "pass_yds": "yardage",
    "receptions": "receptions",
    "td_anytime": "anytime TD", "td_anytime_either": "anytime TD",
    "td_2plus": "2+ TD", "td_1h": "half/quarter", "td_half": "half/quarter", "quarter": "half/quarter",
    "rec_yds_halves": "half/quarter",
    "fantasy": "fantasy/other", "targets": "fantasy/other", "completions": "fantasy/other",
    "kicking": "fantasy/other", "pass_rush_yds": "yardage", "sgp_combo": "fantasy/other",
    "game_under": "game total/side", "game_over": "game total/side", "moneyline": "game total/side",
    "team": "game total/side",
    "nhl_sog": "NHL shots", "nhl_goal": "NHL goal", "nhl_point": "NHL points/assists",
    "nhl_assist": "NHL points/assists", "nhl_moneyline": "NHL moneyline",
}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def be(american) -> float | None:
    try:
        a = float(american)
    except (TypeError, ValueError):
        return None
    if math.isnan(a):
        return None
    return -a / (-a + 100) if a < 0 else 100 / (a + 100)


# ---------- board export ----------

def _threshold(name: str) -> float | None:
    m = re.search(r"over (\d+(?:\.\d+)?)", name)
    if m:
        x = float(m.group(1))
        return math.floor(x) + 1 if x != int(x) else x  # over 19.5 -> 20+; PrizePicks whole numbers push
    m = re.search(r"(\d+)\+", name)
    return float(m.group(1)) if m else None


def _board_market(leg_id: str, v: dict) -> str:
    t, n = v["type"], v["name"].lower()
    if leg_id.startswith("nhl-"):
        return {"Shots on goal": "nhl_sog", "Anytime goal": "nhl_goal", "Points": "nhl_point",
                "Assists": "nhl_assist", "Moneyline": "nhl_moneyline"}[t]
    if t.startswith("WNBA"):
        return "wnba_" + t[5:].lower().replace("+", "_").replace(" ", "")
    if t == "Anytime TD":
        if "1st-half" in n:
            return "td_1h"
        return "td_2plus" if "over 1.5 combined" in n else "td_anytime"
    if t == "Receiving yds" and "each half" in n:
        return "rec_yds_halves"
    return {"2+ TDs": "td_2plus", "Receiving yds": "rec_yds", "Receptions": "receptions",
            "Rushing yds": "rush_yds", "Rush+rec yds": "rush_rec_yds", "Passing yds": "pass_yds",
            "Fantasy pts": "fantasy", "Kicking pts": "kicking", "Pass+rush yds": "pass_rush_yds",
            "Quarter/half legs": "quarter", "Same game parlay": "sgp_combo"}.get(t, t)


def export_board(snapshot: Path) -> pd.DataFrame:
    s = json.loads(snapshot.read_text())
    owner: dict[str, list[dict]] = {}
    for b in s["bets"]:
        for lid in b.get("legs", []):
            owner.setdefault(lid, []).append(b)
    rows = []
    for lid, v in s["legs"].items():
        bets = owner.get(lid, [])
        date = v.get("date") or min((b["date"] for b in bets), default=None)
        sport = "NHL" if lid.startswith("nhl-") else "WNBA" if v["type"].startswith("WNBA") or "aboston" in lid else "NFL"
        pp = v.get("tier") is not None or (bets and all("-pp-" in b["id"] for b in bets))
        market = _board_market(lid, v)
        thr = 2.0 if market == "td_2plus" else 1.0 if market in ("td_anytime", "td_1h", "nhl_goal") else _threshold(v["name"])
        rows.append(dict(date=date, sport=sport, source="board", platform="PP" if pp else "FD",
                         ticket=";".join(b["id"] for b in bets), timing="unknown", game="",
                         player=v["name"], market=market, threshold=thr, odds=v.get("odds"),
                         actual=v.get("actual"), result=v["result"], note=v.get("tier") or ""))
    d = pd.DataFrame(rows).sort_values(["date", "sport", "market", "player"])
    d.to_csv(DATA / "history_board_legs.csv", index=False)
    missed = {b["id"] for b in s["bets"] if any(s["legs"].get(l, {}).get("result") == "miss" for l in b.get("legs", []))}
    tk = [dict(date=b["date"], sport=b.get("sport") or ("NHL" if b["id"].startswith("nhl") else "WNBA" if "indlva" in b["id"] else "NFL"),
               source="board", platform="PP" if "-pp-" in b["id"] else "FD", ticket=b["id"],
               legs=len(b.get("legs", [])) or BOARD_TICKET_LEGS.get(b["id"]) or _legs_from_title(b.get("title", "")),
               odds=b.get("odds"),
               stake=b.get("stake"), returned=b.get("returned"),
               status="lost" if b.get("status") == "open" and b["id"] in missed else b.get("status"),
               timing="unknown", note=b.get("kind") or "")
          for b in s["bets"] if b.get("kind") != "paper" and b.get("status") != "paper" and b["id"] not in FUTURES]
    pd.DataFrame(tk).to_csv(DATA / "history_board_tickets.csv", index=False)
    return d


def _legs_from_title(title: str) -> int | None:
    m = re.match(r"(\d+)-leg", title)
    return int(m.group(1)) if m else None


# ---------- load ----------

def load_legs() -> pd.DataFrame:
    parts = [pd.read_csv(DATA / "history_board_legs.csv"), pd.read_csv(DATA / "history_handlog.csv")]
    g = OUT / "legs_graded.csv"
    if g.exists():
        d = pd.read_csv(g)
        d = d[d.result.isin(["hit", "miss", "push"])]
        d = d.drop_duplicates(["player", "market", "line"])
        parts.append(pd.DataFrame(dict(
            date="2026-12-06", sport="NFL", source="slips_12-06", platform="FD", ticket=d.slip_id,
            timing=d.timing.fillna("unknown"), game=d.game, player=d.player, market=d.market,
            threshold=d.line, odds=d.leg_odds, actual=d.actual, result=d.result,
            note=d.fd_break_even.map(lambda x: f"fd_be={x:.3f}" if pd.notna(x) else ""))))
    legs = pd.concat(parts, ignore_index=True)
    legs["market"] = legs.market.replace({"td_anytime_either": "td_anytime"})
    legs["family"] = legs.market.map(FAMILY).fillna(legs.sport + " " + legs.market.astype(str))
    legs.loc[legs.sport == "WNBA", "family"] = "WNBA props"
    legs["period"] = None
    for name, a, b in PERIODS:
        legs.loc[(legs.date >= a) & (legs.date <= b), "period"] = name
    legs["rung"] = legs.apply(rung_bucket, axis=1)
    legs["be"] = legs.odds.map(be)
    fd_be = legs.note.astype(str).str.extract(r"fd_be=([\d.]+)")[0].astype(float)
    legs["be"] = legs.be.fillna(fd_be)
    legs.loc[legs.timing.astype(str).str.startswith("live"), "be"] = None  # live legs: the saved price is pregame, not what he got
    return legs


def rung_bucket(r) -> str:
    t = r.threshold
    if pd.isna(t):
        return ""
    if r.market in ("rec_yds", "rush_yds"):
        return "under 30" if t < 30 else "30-59" if t < 60 else "60-89" if t < 90 else "90+"
    if r.market == "rush_rec_yds":
        return "under 60" if t < 60 else "60-89" if t < 90 else "90+"
    if r.market == "receptions":
        return "1-3" if t <= 3 else "4-5" if t <= 5 else "6+"
    return ""


def tickets() -> pd.DataFrame:
    parts = [pd.read_csv(DATA / "history_board_tickets.csv"), pd.read_csv(DATA / "history_tickets.csv")]
    s = DATA / "slips_2026-12-06.csv"
    g = OUT / "legs_graded.csv"
    if s.exists() and g.exists():
        d = pd.read_csv(g)
        rows = []
        for sid, x in d.groupby("slip_id"):
            res = set(x.result)
            status = "lost" if "miss" in res else "won" if res <= {"hit", "push", "void"} else "open"
            rows.append(dict(date="2026-12-06", sport="NFL", source="slips_12-06", platform="FD", ticket=sid,
                             legs=int(x.slip_legs.iloc[0]), odds=x.slip_odds.iloc[0], stake=None, returned=None,
                             status=status, timing=x.timing.iloc[0], note=""))
        parts.append(pd.DataFrame(rows))
    t = pd.concat(parts, ignore_index=True)
    t["odds"] = t.odds.astype(str)
    return t


# ---------- summaries ----------

def table(legs: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    x = legs[legs.result.isin(["hit", "miss"])]
    rows = []
    for k, g in x.groupby(by, dropna=False):
        k = k if isinstance(k, tuple) else (k,)
        n, h = len(g), int((g.result == "hit").sum())
        lo, hi = wilson(h, n)
        priced = g[g.be.notna()]
        rows.append(dict(zip(by, k), n=n, hits=h, hit_rate=round(h / n, 3), ci_low=round(lo, 3), ci_high=round(hi, 3),
                         n_priced=len(priced),
                         priced_hit=round((priced.result == "hit").mean(), 3) if len(priced) else None,
                         priced_be=round(priced.be.mean(), 3) if len(priced) else None))
    return pd.DataFrame(rows)


def ticket_table(t: pd.DataFrame) -> pd.DataFrame:
    t = t[t.status.isin(["won", "lost", "cashed", "cashed_out"])].copy()
    t["leg_bin"] = pd.cut(pd.to_numeric(t.legs, errors="coerce"), [0, 4, 7, 10, 99], labels=["2-4", "5-7", "8-10", "11+"])
    t["won"] = t.status.eq("won")
    rows = []
    for (sport, b), g in t.groupby(["sport", "leg_bin"], observed=True):
        lo, hi = wilson(int(g.won.sum()), len(g))
        rows.append(dict(sport=sport, legs=str(b), tickets=len(g), won=int(g.won.sum()),
                         win_rate=round(g.won.mean(), 3), ci_low=round(lo, 3), ci_high=round(hi, 3)))
    return pd.DataFrame(rows)


# ---------- used by generate.py ----------

def _read_out(name: str) -> pd.DataFrame | None:
    f = OUT / name
    return pd.read_csv(f) if f.exists() else None


def rico_record(stat: str, threshold: float) -> str:
    """Rico's own hit record on this market and rung bucket, e.g. '13/17 (76%)'. Context only, not a model input."""
    t = _read_out("history_nfl_rungs.csv")
    if t is None:
        return ""
    b = rung_bucket(pd.Series(dict(market=stat, threshold=threshold)))
    r = t[(t.market == stat) & (t.rung == b)]
    if r.empty:
        return "no history"
    r = r.iloc[0]
    return f"{int(r.hits)}/{int(r.n)} ({r.hit_rate:.0%}) at {b}"


def ticket_note(n_legs: int) -> str:
    t = _read_out("history_tickets_by_legs.csv")
    if t is None:
        return ""
    t = t[t.sport == "NFL"]
    parts = [f"{r.legs} legs: {int(r.won)} of {int(r.tickets)} cashed" for r in t.itertuples()]
    return ("Rico's NFL tickets so far, by leg count: " + "; ".join(parts) +
            f". Even at 75% per leg, a {n_legs}-leg slip hits about {0.75 ** n_legs:.0%} of the time.")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--board-snapshot", type=Path)
    a = ap.parse_args(argv)
    if a.board_snapshot:
        export_board(a.board_snapshot)
    legs = load_legs()
    OUT.mkdir(exist_ok=True)
    legs.to_csv(OUT / "history_legs_all.csv", index=False)
    res = {
        "by_sport": table(legs, ["sport"]),
        "by_sport_family": table(legs, ["sport", "family"]),
        "nfl_family_by_period": table(legs[legs.sport == "NFL"], ["family", "period"]),
        "nfl_rungs": table(legs[(legs.sport == "NFL") & (legs.rung != "")], ["market", "rung"]),
        "nfl_platform": table(legs[legs.sport == "NFL"], ["platform", "family"]),
        "tickets_by_legs": ticket_table(tickets()),
    }
    for k, v in res.items():
        v.to_csv(OUT / f"history_{k}.csv", index=False)
        print(f"\n== {k}\n{v.to_string(index=False)}")
    return res


if __name__ == "__main__":
    main()
