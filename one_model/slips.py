"""Slips, the last part of the run: price every FanDuel rung off the frozen projections, then build at most two tickets.

    chance of a rung = sigmoid(a + b * logit(price) + c * (logit(projection) - logit(price)))

`price` is the chance FanDuel's odds need, `projection` the chance the frozen quantiles give. a, b and c are fitted on finished
weeks only (`python -m one_model.slip_study`, saved in slip_check.json), so a projection moves the chance only as far as it
has earned. The parts above explain a leg and break near ties. They do not move its chance.

Tickets follow the owner's rules: three players a game, two on one team and one on the other, nobody on both tickets, four
legs at most. The research tickets here are not picks. Only `rico_slips.eligibility` can authorize one.
"""
from __future__ import annotations

import json
from datetime import timedelta
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from one_model import contract as C
from one_model.edges import fits
from rico_slips import coach, eligibility, prices as P
from rico_slips.common import dec, to_american

FIT = Path(__file__).with_name("slip_check.json")
MARKETS = {"receptions": "catches", "rec_yds": "receiving yards", "rush_yds": "rushing yards"}
LONGEST, SHORTEST = 400, -700        # single-leg odds: past these a rung is a lottery ticket or adds nothing
KINDS = {"safer": {"leg": .68, "pays": 1.8}, "longer": {"leg": .45, "pays": 4.0}}
RUNGS = 4                            # best rungs kept per player before tickets are tried
CUT = .06                            # a leg may cost this much per dollar after our chance: FanDuel's cut leaves almost nothing above zero
NEAR = .03                           # returns this close count as a tie, and the evidence above decides
FRESH = timedelta(hours=2)
OUT = ("OUT", "SQUAD", "CHECK", "QUESTIONABLE")
CAUTION = ("Three legs in one game move together. The ticket chance multiplies the legs as if they did not, and the payout multiplies single prices. "
           "FanDuel's own same-game price is not saved and is usually shorter: take the ticket only if the app pays at least the price shown as needed.")


# -- the chance of a rung ---------------------------------------------------------------------------------------------

def logit(p):
    p = np.clip(np.asarray(p, float), .01, .99)
    return np.log(p / (1 - p))


def chance(w, needs, raw):
    b = logit(needs)
    return 1 / (1 + np.exp(-(w[0] + w[1] * b + w[2] * (logit(raw) - b))))


def raw_chance(q, line):
    """Chance of going over `line` from the 19 frozen quantiles. Outside them it stays at 3% or 97%, like the slip coach."""
    return 1 - float(np.interp(coach.over_line(line), q, np.arange(5, 100, 5) / 100, left=.03, right=.97))


# -- tickets ----------------------------------------------------------------------------------------------------------

def best_ticket(legs, kind, used=()):
    """The three legs, two on one team and one on the other, with the best expected return that fit `kind`. None if no set does.

    A leg that costs more than CUT is never used to fill a ticket out. Costing less than that is not the same as being worth
    buying, so `expected_return` is printed with every ticket.
    """
    want = KINDS[kind]
    d = legs.assign(ret=legs.ours * legs.american.map(dec) - 1)
    d = d[(d.ours >= want["leg"]) & (d.ret > -CUT) & legs.american.between(SHORTEST, LONGEST) & ~legs.key.isin(used)]
    if d.empty or d.team.nunique() < 2:
        return None
    d = d.sort_values("ret", ascending=False)
    rows = d.groupby("key", sort=False).head(RUNGS).to_dict("records")
    found = []
    for t in combinations(rows, 3):
        if len({x["key"] for x in t}) < 3 or len({x["team"] for x in t}) != 2:
            continue
        pays = float(np.prod([dec(x["american"]) for x in t]))
        if pays < want["pays"]:
            continue
        p = float(np.prod([x["ours"] for x in t]))
        found.append((p * pays - 1, sum(x.get("score") or 0 for x in t), t, p, pays))
    if not found:
        return None
    top = max(f[0] for f in found)
    return max((f for f in found if f[0] >= top - NEAR), key=lambda f: (f[1], f[0]))[2:]


def tickets(legs):
    """The safer ticket first, then a longer one with three other players."""
    out, used = [], set()
    for kind in KINDS:
        b = best_ticket(legs, kind, used)
        if b:
            t, p, pays = b
            used |= {x["key"] for x in t}
            out.append({"kind": kind, "legs": list(t), "chance": p, "pays": pays})
    return out


# -- the coming game --------------------------------------------------------------------------------------------------

def quotes(ctx):
    """(rows, when, path) of the newest FanDuel ladder saved before `as_of`: the file on disk, or an older copy from git."""
    path = f"pregame/direct_lines/{ctx.game_id}.json"
    f, d = Path(ctx.root) / path, None
    if f.is_file():
        d = json.loads(f.read_text())
        if C.utc(d["retrieved_utc"]) > ctx.as_of or not any(r.get("book") == "fanduel" and r.get("market") in P.ALT for r in d.get("rows") or []):
            d = None
    if d is None and Path(ctx.root) == P.ROOT:
        d = P.snapshot(ctx.game_id, before=ctx.as_of)
    return (P.player_rows(d), C.utc(d["retrieved_utc"]), path) if d else (pd.DataFrame(), None, path)


def statuses(ctx):
    """{player key: status} from the availability file, or {} when it is missing or newer than `as_of`."""
    f = Path(ctx.root) / "research/learning_state/availability/latest.json"
    d = json.loads(f.read_text()) if f.is_file() else {}
    if not d or C.utc(d["at"]) > ctx.as_of:
        return {}
    return {C.who(t, p["player"]): p.get("status") for t in (ctx.away, ctx.home) for p in (d["teams"].get(t) or {}).get("players", {}).values()}


def price(ctx, rows, book, w, status, edges):
    """Every FanDuel over rung for a player with a frozen projection, with our chance and what the price needs."""
    ranked = {(r["key"], r.get("market", "rec_yds")): r for r in (edges.get("data") or {}).get("ranking", [])}
    says, out, names = edges.get("players") or {}, [], {}
    for p in (book[book.book == "fanduel"].player.unique() if len(book) else ()):
        names.setdefault(C.who("", p), p)
    for r in rows:
        key = C.who(r["team"], r["player"])
        name = names.get(C.who("", r["player"]))
        if r["market"] not in MARKETS or not r.get("q") or name is None:
            continue
        main = P.fd_main(book, name, r["market"])
        e = ranked.get((key, "rec_yds" if r["market"] == "receptions" else r["market"])) or {}       # a catch reason must not dress up a rushing leg
        why = [str(x) for x in e.get("for") or []] or [x["text"] for x in says.get(key, []) if x["says"] == "up" and fits(x, r["market"])]
        no = [str(x) for x in e.get("against") or []] or [x["text"] for x in says.get(key, []) if x["says"] == "down" and fits(x, r["market"])]
        for g in P.fd_ladder(book, name, r["market"]).itertuples():
            raw = raw_chance(r["q"], g.line)
            ours = float(chance(w, g.be, raw))
            out.append({"game_id": ctx.game_id, "key": key, "player": r["player"], "team": r["team"], "market": r["market"], "side": "over", "line": float(g.line),
                        "label": f"{g.line + .5:g}+ {MARKETS[r['market']]}", "book": "fanduel", "american": float(g.american), "needs": round(float(g.be), 3),
                        "projection_says": round(raw, 3), "ours": round(ours, 3), "edge": round(ours - float(g.be), 3), "main": main[0] if main else None,
                        "projection": r["projection"], "status": status.get(key), "score": float(e.get("score") or 0),
                        "why": [f"projection {r['projection']:g} {MARKETS[r['market']]}", *why[:3]], "against": no[:2]})
    return out


def dress(t):
    """A ticket as the coach reads it, with its price, its chance and the lowest price worth taking."""
    return {"name": t["kind"], "odds": to_american(t["pays"]), "legs": [dict(x) for x in t["legs"]]}


def build(ctx):
    proj, edges = ctx.prior.get("projection") or {}, ctx.prior.get("edges") or {}
    rows, gate = (proj.get("data") or {}).get("rows") or [], gate_answer(ctx)
    book, when, path = quotes(ctx)
    missing, src = [], [{"path": path, "made_at": when.isoformat()}] if when else []
    if not rows:
        missing.append("no frozen projection for this game")
    if not len(book):
        missing.append("no FanDuel prices saved before this run")
    if missing:
        return C.result("slips", "MISSING", [f"No slip: {' and '.join(missing)}."], data={"legs": [], "slips": [], "gate": gate}, sources=src, missing=missing)
    fit = json.loads(FIT.read_text())
    if ctx.season * 100 + ctx.week <= fit["fitted_through"]:
        w = next((x["weights"] for x in reversed(fit["by_week"]) if x["used_for"] <= ctx.season * 100 + ctx.week), [0., 1., 0.])
    else:
        w = fit["weights"]
    status = statuses(ctx)
    if not status:
        missing.append("player status file")
    if ctx.as_of - when > FRESH:
        missing.append(f"prices from the last two hours (these are from {when:%Y-%m-%d %H:%MZ})")
    if not (edges.get("data") or {}).get("ranking"):
        missing.append("edge ranking")
    legs = price(ctx, rows, book, w, status, edges)
    d = pd.DataFrame(legs)
    ok = d[~d.status.isin(OUT) & ~d.apply(stopped, axis=1)] if len(d) else d
    made = tickets(ok) if len(ok) else []
    slips = []
    for t, r in zip(made, coach.review([dress(t) for t in made])):
        if r["status"] == "STOP":
            continue
        slips.append({"name": t["kind"], "coach": r["status"], "problems": r["problems"], "legs": [dict(x, flags=[f"{k}: {v}" for k, v in x["flags"]]) for x in r["legs"]],
                      "chance": round(t["chance"], 3), "price_if_multiplied": to_american(t["pays"]), "take_only_at_or_above": to_american(1 / t["chance"]),
                      "expected_return": round(t["chance"] * t["pays"] - 1, 3), "label": "RESEARCH ONLY", "caution": CAUTION})
    say = [f"{len(legs)} FanDuel rungs priced for {d['key'].nunique() if len(d) else 0} players. {int((d.edge > 0).sum()) if len(d) else 0} beat their own price."]
    for s in slips:
        say.append(f"{s['name'].capitalize()}: " + ", ".join(f"{x['player']} {x['label']} ({x['american']:+.0f})" for x in s["legs"])
                   + f". About {s['chance']:.0%} to hit; needs {s['take_only_at_or_above']:+d} or better in the app.")
    for k in [k for k in KINDS if k not in {s["name"] for s in slips}]:
        say.append(f"No {k} slip: no three free players, two on one team and one on the other, had a rung priced closely enough.")
    say.append(fit["verdict"])
    return C.result("slips", "PARTIAL" if missing else "OK", say, data={"legs": legs, "slips": slips, "gate": gate, "weights": w, "priced_at": when.isoformat()}, sources=src, missing=missing)


def stopped(leg):
    """The coach's hard stops and the two groups its own record says to avoid."""
    k = {f for f, _ in coach.flags(dict(leg))}
    return bool(k & (coach.CALL | {"SMALL ROLE", "BIG CATCH LINE"}))


def gate_answer(ctx):
    """What the eligibility gate says. It alone can authorize a pick; everything built here is research."""
    good, why = eligibility.latest_authorized(ctx.game_id)
    return {"authorized": [g["pick_id"] for g in good], "why": why}
