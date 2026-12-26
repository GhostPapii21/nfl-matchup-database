"""The projections: one frozen set of numbers from the learned forecast. Every later part, slips included, uses these and no others."""
from __future__ import annotations

from datetime import timedelta

from one_model import contract as C
from one_model.lineup import frozen

FRESH = timedelta(hours=3)
LINE_MOVED = 1.5                     # points: past this the projections were made for a different game than the one priced now
UNIT = {"pass_yds": "passing yards", "rush_yds": "rushing yards", "rec_yds": "receiving yards", "receptions": "catches", "targets": "targets",
        "carries": "carries", "pass_att": "passes", "rush_rec_yds": "rushing plus receiving yards"}
SHOW = ("pass_yds", "rush_yds", "rec_yds")


def stale(ctx, rows, made):
    """Reasons these numbers no longer fit what the earlier parts found."""
    out, data = [], lambda s: (ctx.prior.get(s) or {}).get("data") or {}
    if ctx.kickoff_utc - ctx.as_of < FRESH and ctx.as_of - made > FRESH:
        out.append(f"projections from the last three hours (these are from {made:%Y-%m-%d %H:%MZ})")
    now = (data("conditions").get("line") or {}).get("home_favored_by")
    used = next(((r.get("facts") or {}).get("spread") for r in rows if r["team"] == ctx.home and (r.get("facts") or {}).get("spread") is not None), None)
    if now is not None and used is not None and abs(now - used) >= LINE_MOVED:
        out.append(f"projections on the current line (they used {ctx.home} {-used:+g}, it is now {-now:+g})")
    gone = {p["id"] for p in data("lineup").get("out", [])}
    for n in sorted({r["player"] for r in rows if r["player_id"] in gone}):
        out.append(f"projections without {n}, who is out")
    for t, q in (data("lineup").get("qb") or {}).items():
        us = [r for r in rows if r["team"] == t and r["market"] == "pass_att"]
        if us and max(us, key=lambda r: r["projection"])["player_id"] != q.get("id"):
            out.append(f"projections with {q['name']} at quarterback for {t}")
    return out


def build(ctx):
    d, src = frozen(ctx)
    if d is None:
        return C.result("projection", "MISSING", [], missing=[src])
    rows, made = d["players"], C.utc(d["made_at"])
    if made >= ctx.kickoff_utc:
        return C.result("projection", "MISSING", [], missing=["a projection made before kickoff"])
    missing, players, say = stale(ctx, rows, made), {}, []
    for r in rows:
        v = players.setdefault(C.who(r["team"], r["player"]), [])
        if r["market"] in SHOW and r.get("usual"):
            up = r["projection"] / r["usual"]
            if up >= 1.1 or up <= .9:
                v.append({"says": "up" if up > 1 else "down", "kind": "projection", "strength": round(min(abs(up - 1), .5) * 2, 2), "markets": [r["market"]],
                          "text": f"We project {r['projection']:g} {UNIT[r['market']]}, his usual is {r['usual']:g}"})
    for t in (ctx.away, ctx.home):
        for m, n in zip(SHOW, (1, 2, 3)):
            top = sorted((r for r in rows if r["team"] == t and r["market"] == m), key=lambda r: -r["projection"])[:n]
            if top:
                say.append(f"{t} {UNIT[m]}: " + ", ".join(f"{r['player']} {r['projection']:g} (8 in 10 results fall from {r['low']:g} to {r['high']:g})" for r in top) + ".")
    return C.result("projection", "PARTIAL" if missing else "OK", say, {k: v for k, v in players.items() if v},
                    data={"rows": rows, "made_at": d["made_at"], "model": d.get("champion"), "notes": d.get("notes", [])}, sources=[src], missing=missing)
