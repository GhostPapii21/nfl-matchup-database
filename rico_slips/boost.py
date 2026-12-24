"""What a profit boost does to a bet: the hit rate it needs and the return it gives.

    python -m rico_slips.boost --price 1250 --boost 50 --chance 6.5
    python -m rico_slips.boost --legs -110 -110 -110 --boost 30

A boost raises the winnings, not the stake. For a same-game parlay always pass the price the book shows (`--price`): the
book prices legs that move together itself, so multiplying the single prices gives a payout you will not get.
Research only. It places no bets.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from math import prod

from betmath.odds import american_to_decimal


def boosted(decimal, boost):
    """Payout per 1 staked after the boost. boost 0.3 means 30% more winnings."""
    if decimal <= 1 or not 0 <= boost <= 2:
        raise ValueError("price or boost out of range")
    return 1 + (decimal - 1) * (1 + boost)


def value(chance, decimal, boost=0.0):
    """{needs: hit rate to break even, ret: expected return per 1 staked, floor: lowest boost that breaks even}."""
    d = boosted(decimal, boost)
    return {"needs": 1 / d, "ret": chance * d - 1, "floor": max(0.0, (1 / chance - 1) / (decimal - 1) - 1) if chance > 0 else None}


def together(chances):
    """Chance that every leg hits when the legs do not affect each other. Use only for legs from different games."""
    return prod(chances)


def cheap_legs(doc, kickoff_utc, book="fanduel", sharp="pinnacle", low=.35, high=.7):
    """Every spread, total and moneyline (game, half, quarter) the book sells, against the sharp book's no-vig chance for the same number, best first.

    `ret` is the expected return of the leg alone. The best of about 50 legs always looks a little
    better than it is, so read +2% as "costs nothing", not as profit. A gap above 6% is almost always a stale or live price
    and is left out.
    """
    t = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00"))
    if t(doc["retrieved_utc"]) >= t(kickoff_utc):
        raise ValueError("these prices were saved after kickoff")
    rows = {}
    for r in doc["rows"]:
        if r.get("american") is None or not r["market"].endswith(("spread", "total", "moneyline")):
            continue
        rows.setdefault((r["book"], r["market"]), {})[(r["side"], r.get("line"))] = american_to_decimal(r["american"])
    away, home = doc["game_id"].split("_")[2:]
    out = []
    for (b, market), mine in rows.items():
        other = rows.get((sharp, market))
        if b != book or not other:
            continue
        for (side, line), d in mine.items():
            s = {"Over": "Over", "Under": "Under"}.get(side) or _team(side, (away, home))
            if market.endswith("total"):
                pair = (s, line), ("Under" if s == "Over" else "Over", line)
            else:
                pair = (s, line), (home if s == away else away, None if line is None else -line)
            if s and all(p in other for p in pair):
                fair = (1 / other[pair[0]]) / (1 / other[pair[0]] + 1 / other[pair[1]])
                if low <= fair <= high and fair * d - 1 <= .06:
                    out.append({"market": market, "side": s, "line": line, "decimal": round(d, 3), "fair": round(fair, 4), "ret": round(fair * d - 1, 4)})
    return sorted(out, key=lambda r: -r["ret"])


def _team(side, teams):
    from pregame.odds import TEAM as TEAM_NAMES
    s = TEAM_NAMES.get(side, side)
    return s if s in teams else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--price", type=int, help="American price of the whole ticket as the book shows it")
    ap.add_argument("--legs", type=int, nargs="+", help="American prices of legs from different games")
    ap.add_argument("--boost", type=float, default=0, help="percent")
    ap.add_argument("--chance", type=float, help="our chance for the whole ticket, percent")
    a = ap.parse_args(argv)
    if not a.price and not a.legs:
        ap.error("give --price or --legs")
    d = american_to_decimal(a.price) if a.price else prod(american_to_decimal(x) for x in a.legs)
    v = value((a.chance or 0) / 100, d, a.boost / 100)
    print(f"pays {d - 1:.2f} to 1, boosted {boosted(d, a.boost / 100) - 1:.2f} to 1; needs to hit {v['needs']:.1%} (without the boost {1 / d:.1%})")
    if a.chance:
        print(f"at {a.chance:g}% the expected return is {v['ret']:+.1%}")


if __name__ == "__main__":
    main()
