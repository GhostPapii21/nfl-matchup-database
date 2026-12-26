"""Slip coach: stop a bad ticket before it is placed, and after it settles say what was bad luck and what was a bad pick.

    python -m rico_slips.coach before my_slips.json     check tickets before they are placed
    python -m rico_slips.coach after                    regrade every saved slip file, write out/LESSONS.md

Blame uses only what was known before kickoff: our walk-forward chance, and FanDuel's price saved before kickoff. A leg is
never called a mistake because it lost. Winning legs get the same test, so the rules can be seen failing too.

my_slips.json: {"tickets": [{"name": "A", "odds": 656, "boost": 0.3, "legs": [
    {"game_id": "2026_16_HOU_PHI", "player": "Nico Collins", "market": "rec_yds", "line": 50, "side": "over", "american": -120}]}]}
"50+" is line 50. A main line is 50.5. `american` is optional; the saved FanDuel ladder is used without it.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from rico_slips import boost as Boost, prices as P
from rico_slips.boxscore import norm_name

ROOT, HERE = P.ROOT, Path(__file__).resolve().parent
STATS = ("receptions", "rec_yds", "rush_yds", "rush_rec_yds", "pass_yds")
UNDER_PRICE = .08       # our chance this far under the price: such rungs lost 10.7% in 70 games he did not bet (HYPOTHESES.md H31)
LONG_SHOT = .35         # below this a miss is the expected result
MAX_LEGS = 4            # H32
MAX_TICKETS = 2         # open tickets that may need the same player
SMALL_ROLE, BIG_CATCH = 20, 4.5
WEEK = {"LAC_BAL": 10, "GB_LA": 12, "CAR_TB": 12, "KC_LA": 13}


def over_line(line):
    """50+ is the same bet as over 49.5."""
    return line - .5 if float(line).is_integer() else line


def flags(leg):
    """What is wrong with one leg, known before kickoff. `ours` and `needs` are chances for his side; either may be None."""
    ours, needs, main, out = leg.get("ours"), leg.get("needs"), leg.get("main"), []
    if leg.get("status") in ("OUT", "SQUAD", "CHECK", "QUESTIONABLE"):
        out.append(("STATUS", f"player status is {leg['status']}"))
    if ours is not None and needs is not None and ours <= needs - UNDER_PRICE:
        out.append(("BAD PRICE", f"we say {ours:.0%}, the price needs {needs:.0%}"))
    low = min((v for v in (ours, needs) if v is not None), default=None)
    if low is not None and low < LONG_SHOT:
        out.append(("LONG SHOT", f"about {low:.0%} to hit"))
    if main is not None and leg.get("side", "over") == "over":
        if leg["market"] in ("rec_yds", "rush_yds", "rush_rec_yds") and main <= SMALL_ROLE:
            out.append(("SMALL ROLE", f"his main line is only {main:g} yards"))
        if leg["market"] == "receptions" and main >= BIG_CATCH:
            out.append(("BIG CATCH LINE", f"catches overs were poor for players lined at {BIG_CATCH} or more"))
    return out


CALL = {"BAD PRICE", "LONG SHOT", "STATUS"}       # these make a leg a mistake; the other flags are cautions


def blame(leg):
    """For one losing leg: YOUR CALL, VARIANCE or CANNOT JUDGE."""
    if leg.get("live"):
        return "CANNOT JUDGE"                     # no live price or live forecast is saved
    if CALL & {k for k, _ in flags(leg)}:
        return "YOUR CALL"
    return "VARIANCE" if leg.get("ours") is not None and leg.get("needs") is not None else "CANNOT JUDGE"


def people(leg):
    return [norm_name(p) for p in str(leg["player"]).split(" or ")]


def review(tickets):
    """Every ticket with its leg flags and its own problems. Status is STOP, FIX or OK. OK means no known mistake, not a good bet."""
    used = defaultdict(set)
    for t in tickets:
        for leg in t["legs"]:
            for p in people(leg):
                used[p].add(t["name"])
    out = []
    for t in tickets:
        legs, bad = [dict(x, flags=flags(x)) for x in t["legs"]], []
        if len(legs) > MAX_LEGS:
            bad.append(f"{len(legs)} legs. Four is the most: each extra leg adds FanDuel's cut again")
            if t.get("boost"):
                bad.append("a profit boost is being spent on a long ticket. Use it on 2 to 4 legs")
        for p, n in pd.Series([p for x in legs for p in people(x)]).value_counts().items():
            if n > 1:
                bad.append(f"{_name(legs, p)} is on this ticket {n} times")
        for p in sorted({p for x in legs for p in people(x)}):
            if len(used[p]) > MAX_TICKETS:
                bad.append(f"{_name(legs, p)} is on {len(used[p])} of your tickets. One quiet game sinks them all")
        stop = [x for x in legs if CALL & {k for k, _ in x["flags"]}]
        r = {"name": t["name"], "status": "STOP" if stop else "FIX" if bad else "OK", "legs": legs, "problems": bad}
        chances = [x.get("ours") for x in legs]
        if t.get("odds") and all(c is not None for c in chances):
            r["value"] = Boost.value(Boost.together(chances), Boost.american_to_decimal(t["odds"]), t.get("boost") or 0)
            r["chance"] = Boost.together(chances)
        out.append(r)
    return out


def _name(legs, p):
    return next(n for x in legs for n in str(x["player"]).split(" or ") if norm_name(n) == p)


# -- before: fill in our chance, the price and the player's status ----------------------------------------------------

def fill(leg, root=ROOT):
    """Add ours, needs, main and status to a leg of a coming game from the saved files. Missing stays missing."""
    leg, g, n = dict(leg), leg["game_id"], norm_name(leg["player"])
    side, line = leg.setdefault("side", "over"), leg.get("line")
    f = Path(root) / "research/learning_state/brain/frozen" / f"{g}.json"
    row = next((r for r in json.loads(f.read_text())["players"] if r["player"] and norm_name(r["player"]) == n and r["market"] == leg["market"]), None) if f.is_file() else None
    if row and row.get("q") and line is not None:
        c = float(np.interp(over_line(line), row["q"], np.arange(5, 100, 5) / 100, left=.03, right=.97))
        leg["ours"] = round(1 - c if side == "over" else c, 3)
    if leg.get("american") is not None:
        leg["needs"] = round(P.be(leg["american"]), 3)
    f = Path(root) / "pregame/direct_lines" / f"{g}.json"
    if f.is_file() and leg["market"] in STATS:
        leg |= {k: v for k, v in quote(P.player_rows(json.loads(f.read_text())), leg).items() if leg.get(k) is None}
    f = Path(root) / "research/learning_state/availability/latest.json"
    if f.is_file():
        for t in json.loads(f.read_text())["teams"].values():
            for v in t["players"].values():
                if norm_name(v["player"]) == n and row and v.get("status") not in (None, "ACTIVE"):
                    leg["status"] = v["status"]
    return leg


def quote(rows, leg):
    """FanDuel's main line and the chance the price needs at his number."""
    who = [p for p in rows.player.unique() if norm_name(p) == norm_name(leg["player"])] if len(rows) else []
    if not who:
        return {}
    m, out = P.fd_main(rows, who[0], leg["market"]), {}
    if m:
        out["main"] = m[0]
    if leg.get("side", "over") == "over":
        lad = P.fd_ladder(rows, who[0], leg["market"])
        at = lad[lad.line == over_line(leg["line"])]
        if len(at):
            out["needs"] = round(float(at.be.iloc[0]), 3)
    elif m and m[0] == leg["line"]:
        out["needs"] = round(P.be(m[2]), 3)
    return out


# -- after: grade the saved slips --------------------------------------------------------------------------------------

def grade(d):
    """Actual result, our walk-forward chance and the pregame price for every saved NFL player leg."""
    from engines.intelligence import history as H, learner as M, line_results as L
    d = d[d.sport == "NFL"].copy()
    d["game_id"] = [f"2026_{WEEK[g]:02d}_{g}" for g in d.game]
    hist, results = H.load(ROOT), pd.read_csv(ROOT / L.STORE / "results.csv.gz")
    x = M.frame(hist, M.snaps(ROOT), results[[*M.KEY, "line", "fair_over"]])
    cfg = json.loads((ROOT / "research/learning_state/brain/state.json").read_text())["champion"]["settings"]
    x = x[x.market.isin(STATS)]
    ks = {202600 + w for w in WEEK.values()}
    q = M.walk(x, cfg, [b for b in M.blocks(x) if ks & set(b)]).set_index(M.KEY)
    pl, rows, out = hist.players[hist.players.season == 2026], {}, []
    for r in d.to_dict("records"):
        r["live"] = r["timing"].startswith("live")
        if r["market"] in STATS:
            first, last = r["player"].split()[:2]
            a = pl[(pl.game_id == r["game_id"]) & (pl.team == r["team"]) & (pl.name == f"{first[0]}.{last}")]
            r["actual"] = float(a[r["market"]].iloc[0]) if len(a) else 0.0
            k = (r["game_id"], a.player_id.iloc[0], r["market"]) if len(a) else None
            if k in q.index:
                p = M.p_over(q.loc[k, M.QC].to_numpy(float), over_line(r["line"]) if r["side"] == "over" else r["line"])
                r["ours"] = round(p if r["side"] == "over" else 1 - p, 3)
            if r["game_id"] not in rows:
                s = P.snapshot(r["game_id"])
                rows[r["game_id"]] = P.player_rows(s) if s else pd.DataFrame()
            r |= quote(rows[r["game_id"]], r)
        r["warnings"] = "; ".join(k for k, _ in flags(r))
        r["verdict"] = blame(r) if r["screen_status"] == "miss" else ""
        out.append(r)
    return pd.DataFrame(out)


def load():
    return pd.concat([pd.read_csv(f) for f in sorted((HERE / "data").glob("slips_*.csv")) if "sport" in pd.read_csv(f, nrows=0)], ignore_index=True)


def clean(v):
    return {k: None if isinstance(x, float) and x != x else x for k, x in v.items()}


def lessons(g):
    miss, o = g[g.screen_status == "miss"], []
    o += ["# What the saved slips teach", "", "Made by `python -m rico_slips.coach after`. Research only. Blame uses pregame information only.", ""]
    n = miss.verdict.value_counts()
    o += [f"{len(miss)} losing NFL legs: **{n.get('YOUR CALL', 0)} bad picks, {n.get('VARIANCE', 0)} bad luck, {n.get('CANNOT JUDGE', 0)} cannot be judged** (live, touchdown or no saved price).", "",
          "| Slip | Legs | Bad picks that lost | Bad luck | Cannot judge |", "|---|---|---|---|---|"]
    say = lambda v: ", ".join(f"{r.player} {r.line:g} {r.market} (got {r.actual:g})" if r.actual == r.actual else f"{r.player} {r.market}" for r in v.itertuples()) or "none"
    for s, v in miss.groupby("slip_id", sort=False):
        o.append(f"| {s} | {v.slip_legs.iloc[0]} | " + " | ".join(say(v[v.verdict == k]) for k in ("YOUR CALL", "VARIANCE", "CANNOT JUDGE")) + " |")
    t = miss.assign(p=miss.player.str.split(" or ")).explode("p").groupby(["game", "p"]).slip_id.nunique().sort_values(ascending=False)
    o += ["", "## One player, many tickets", "", "| Player | Losing tickets he missed on |", "|---|---|", *[f"| {p} ({gm}) | {k} |" for (gm, p), k in t[t >= 3].items()]]
    u = g[~g.live & g.screen_status.isin(["hit", "miss"]) & g.needs.notna()].drop_duplicates(["game", "player", "market", "line", "side"])
    bad = u.warnings.str.contains("BAD PRICE|LONG SHOT")
    o += ["", "## Do the rules work on these legs?", "", "| Different pregame legs | Hit | Price needed |", "|---|---|---|"]
    o += [f"| {k}: {len(v)} | {(v.screen_status == 'hit').mean():.0%} | {v.needs.mean():.0%} |" for k, v in (("Rules say no", u[bad]), ("Rules say fine", u[~bad]))]
    o += ["", "These legs come from three games, too few to prove anything either way. The rules rest on the 70 other games in HYPOTHESES.md H31 to H33.", ""]
    return "\n".join(o)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["before", "after"])
    ap.add_argument("file", nargs="?")
    a = ap.parse_args(argv)
    if a.mode == "after":
        g = grade(load())
        g.drop(columns=["source_image"]).to_csv(HERE / "out/coach_legs.csv", index=False)
        (HERE / "out/LESSONS.md").write_text(lessons(g))
        print(lessons(g))
        return 0
    if not a.file:
        ap.error("before needs a file of tickets")
    tickets = json.loads(Path(a.file).read_text())["tickets"]
    for r in review([dict(t, legs=[fill(x) for x in t["legs"]]) for t in tickets]):
        print(f"\n{r['name']}: {r['status']}" + (f"  chance {r['chance']:.1%}, return {r['value']['ret']:+.1%} (legs treated as independent)" if "value" in r else "  (not every leg has a forecast, so no ticket chance)"))
        for x in r["legs"]:
            print(f"  {x['player']} {x['side']} {x.get('line')} {x['market']}: " + ("; ".join(f"{k}, {w}" for k, w in x["flags"]) or ("fine" if x.get("ours") is not None and x.get("needs") is not None else "no forecast or price, not checked")))
        for p in r["problems"]:
            print("  !", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
