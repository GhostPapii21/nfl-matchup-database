"""Edges and breakout candidates: where the parts above line up on one player.

The order comes from the projection model's breakout chance, the one signal here that was measured on past seasons. The other
parts (leaks, target share, pressure, game script, lessons) say why, and settle near ties. They do not raise the chance,
because none of them has beaten it on games it had not seen (leak_check.json).
"""
from __future__ import annotations

from one_model import contract as C

PARTS = ("memory", "conditions", "air_leak", "ground_leak", "opportunity", "pressure", "randomness", "projection")
YARDS = {"rec_yds": "receiving yards", "rush_yds": "rushing yards"}
TIE = 2                              # chances this many points apart or closer count as a tie
CATCH, RUN = {"targets", "receptions", "rec_yds"}, {"carries", "rush_yds"}


def fits(e, market):
    """Does this evidence speak about this market? Evidence that names no market speaks about both."""
    m = set(e.get("markets") or ())
    return not m or bool(m & (CATCH if market == "rec_yds" else RUN))


def gather(ctx):
    out = {}
    for p in PARTS:
        for k, v in ((ctx.prior.get(p) or {}).get("players") or {}).items():
            out.setdefault(k, []).extend(dict(e, part=p) for e in v)
    return out


def lined_up(es):
    """(parts pointing up, parts pointing down, balance). One vote a part, so a wordy part cannot outvote the rest."""
    net = {}
    for e in es:
        if e["says"] != "note":
            net[e["part"]] = net.get(e["part"], 0) + (1 if e["says"] == "up" else -1) * e["strength"]
    up, down = [p for p, v in net.items() if v > 0], [p for p, v in net.items() if v < 0]
    return up, down, round(sum(max(-1, min(1, v)) for v in net.values()), 2)


def build(ctx):
    rows = ((ctx.prior.get("projection") or {}).get("data") or {}).get("rows") or []
    if not rows:
        return C.result("edges", "MISSING", missing=["projections"])
    said, ranking, players = gather(ctx), [], {}
    for r in rows:
        if r["market"] not in YARDS or r.get("breakout_chance") is None:
            continue
        k = C.who(r["team"], r["player"])
        es = [e for e in said.get(k, []) if fits(e, r["market"])]
        up, down, balance = lined_up(es)
        text = lambda s: [e["text"] for e in sorted((e for e in es if e["says"] == s), key=lambda e: -e["strength"])]
        ranking.append({"key": k, "player": r["player"], "team": r["team"], "pos": r["pos"], "market": r["market"], "projection": r["projection"], "usual": r["usual"],
                        "line": r.get("line"), "bar": r["breakout_is"], "breakout_chance": r["breakout_chance"], "shown": r.get("breakout_shown", r["breakout_chance"]),
                        "line_jump": bool(r.get("line_jump")), "up": up, "down": down, "score": balance, "for": text("up")[:4], "against": text("down")[:3], "read": r.get("read")})
    ranking.sort(key=lambda r: (-(round(r["shown"] * 100) // TIE), -r["score"], -r["breakout_chance"]))
    names = [ctx.prior[p] for p in PARTS if p in ctx.prior]
    ran = [x["stage"] for x in names if x["status"] != "MISSING"]
    calls = ranking[:3]
    for n, r in enumerate(ranking):
        r["rank"] = n + 1
        players.setdefault(r["key"], []).append({"says": "up" if n < 3 else "note", "kind": "breakout", "strength": round(min(r["shown"], 1), 2), "markets": [r["market"]],
                                                 "text": f"{r['shown']:.0%} chance of {r['bar']}+ {YARDS[r['market']]}, number {n + 1} in this game"})
    say = []
    for r in calls:
        say.append(f"{r['player']} ({r['team']}): {r['shown']:.0%} chance of {r['bar']}+ {YARDS[r['market']]}. Points up: {', '.join(C.TITLE[p].lower() for p in r['up']) or 'nothing'}. Points down: {', '.join(C.TITLE[p].lower() for p in r['down']) or 'nothing'}."
                   + (f" The model said {r['breakout_chance']:.0%}, lowered because this type has fallen short before." if r["shown"] < r["breakout_chance"] else ""))
    jump = [r["player"] for r in ranking[3:] if r["line_jump"]]
    if jump:
        say.append(f"The book sees a bigger role than usual for {', '.join(jump)}: a sign of a breakout, not a reason to take the over.")
    picks = [r for r in rows if r.get("read") in ("VALUE", "EARLY")]
    say += [f"Price check: {r['player']} {r['side'].lower()} {r['line']:g} {r['market'].replace('_', ' ')} at {r['price']:+g} ({r['book']}): we say {r['chance']:.0%}, the price needs {r['price_needs']:.0%}. {r['read']}." for r in picks]
    if not picks:
        say.append("Price check: no main line beats its price by enough. That is a pass on the main lines, not on the players.")
    lost = [p for p in PARTS if p not in ran]
    return C.result("edges", "PARTIAL" if lost else "OK", say, players, data={"ranking": ranking, "calls": [r["key"] for r in calls], "parts_used": ran, "prices": [{k: r.get(k) for k in ("player", "market", "side", "line", "price", "book", "chance", "price_needs", "read")} for r in picks]},
                    missing=[f"{C.TITLE[p].lower()} gave nothing" for p in lost])
