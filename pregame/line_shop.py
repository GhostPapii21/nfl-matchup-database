"""Line shop one game: the locked price-free projection against FanDuel, DraftKings, BetMGM and Pinnacle.

    python -m pregame.line_shop --game 2026_16_HOU_PHI

Covers passing, rushing, receiving and combined yards, receptions, spread and total. Order matters: it refuses to run when
the projection was not locked before the prices were pulled. Research only: the chances are not calibrated, and nothing
here makes a pick eligible."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from statistics import NormalDist

import numpy as np

from pregame.sportsbooks import team_of

ROOT = Path(__file__).resolve().parents[1]
BOOKS = ("fanduel", "draftkings", "betmgm", "pinnacle")
MARKETS = {"pass_yds": "passing_yards", "rush_yds": "rushing_yards", "rec_yds": "receiving_yards", "rush_rec_yds": "rush_rec_yards", "receptions": "receptions"}


def need(a: float) -> float:
    return 100 / (a + 100) if a > 0 else -a / (100 - a)


def _key(s) -> str:
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", str(s).lower()))


def chance_over(player: dict, line: float, rain: dict) -> float:
    """Share of the locked range above the line. Rain's catch factor thins whole catches; it never scales a count into a fraction."""
    q, f = np.array(player["quantiles"]), rain.get("receptions", 1)
    if player["market"] != "receptions":
        return float((q > line).mean())
    n = np.maximum(np.round(q / f), 0).astype(int)
    return float((np.random.default_rng(1).binomial(np.repeat(n, 2000), f) > line).mean())


def main_line(rows: list[dict], book: str, market: str, player: str | None) -> tuple | None:
    """(line, over, under) nearest to even. A book's own feed is stored first, so its spelling wins over a relayed copy."""
    pairs: dict = {}
    for r in rows:
        if r["book"] == book and r["market"] == market and r.get("side") in ("Over", "Under") and r.get("american") and _key(r.get("player")) == _key(player):
            pairs.setdefault(r["player"], {}).setdefault(r["line"], {}).setdefault(r["side"], r["american"])
    for lines in pairs.values():
        both = [(abs(need(v["Over"]) - need(v["Under"])), ln, v["Over"], v["Under"]) for ln, v in lines.items() if len(v) == 2]
        if both:
            return min(both)[1:]
    return None


def shop(lock: dict, prices: dict) -> list[dict]:
    if lock["made_at"] >= prices["retrieved_utc"]:
        raise SystemExit(f"Projection locked {lock['made_at']} is not older than the prices {prices['retrieved_utc']}. Lock first, then pull prices.")
    rows, out = prices["rows"], []
    for p in lock["players"]:
        if p["market"] not in MARKETS:
            continue
        quotes = {b: main_line(rows, b, MARKETS[p["market"]], p["player"]) for b in BOOKS}
        sides = []
        for b, q in quotes.items():
            if q:
                over = chance_over(p, q[0], lock.get("rain", {}))
                sides += [dict(side=s, line=q[0], book=b, price=a, chance=c, need=need(a)) for s, a, c in (("Over", q[1], over), ("Under", q[2], 1 - over))]
        out.append(dict(team=p["team"], player=p["player"], market=p["market"], ours=p["projection"], quotes=quotes, best=max(sides, key=lambda x: x["chance"] - x["need"], default=None)))
    away, home = lock["game"].split("_")[2:]
    sc = lock["score"]
    for name, mean, sd in (("spread", sc[home] - sc[away], sc["margin_sd"]), ("total", sc[home] + sc[away], sc["total_sd"])):
        quotes, sides = {}, []
        for b in BOOKS:
            v: dict = {}
            for r in rows:
                if r["book"] != b or r["market"] != name or not r.get("american"):
                    continue
                side = r["side"] if r["side"] in (home, away, "Over", "Under") else team_of(r["side"] or "")
                if side in (home, away, "Over", "Under"):
                    v.setdefault(-r["line"] if side == away else r["line"], {}).setdefault(side, r["american"])
            both = [(abs(need(x[a]) - need(x[z])), ln, x[a], x[z]) for ln, x in v.items() for a, z in [(home, away) if name == "spread" else ("Over", "Under")] if a in x and z in x]
            quotes[b] = min(both)[1:] if both else None
            if both:
                ln, a, z = quotes[b]
                c = 1 - NormalDist(mean, sd).cdf(-ln if name == "spread" else ln)
                n1, n2 = (f"{home} {ln:+g}", f"{away} {-ln:+g}") if name == "spread" else ("Over", "Under")
                sides += [dict(side=n1, line=ln, book=b, price=a, chance=c, need=need(a)), dict(side=n2, line=ln, book=b, price=z, chance=1 - c, need=need(z))]
        out.append(dict(team="", player="Game", market=name, ours=round(mean, 1), quotes=quotes, best=max(sides, key=lambda x: x["chance"] - x["need"], default=None)))
    return out


def report(lock: dict, prices: dict) -> str:
    f = lambda q: f"{q[0]:g} ({q[1]:+d}/{q[2]:+d})" if q else "not posted"
    s = [f"# {lock['game']}: line shop", "", f"Projection locked {lock['made_at']}. Prices pulled {prices['retrieved_utc']}. Research only: chances are not calibrated.", "",
         "| Player | Market | Ours | FanDuel | DraftKings | BetMGM | Pinnacle | Best for our number | Our chance | Needed |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in shop(lock, prices):
        b = r["best"]
        side = "" if not b else b["side"] if r["market"] == "spread" else f"{b['side']} {b['line']:g}"
        s.append(f"| {r['player']} | {r['market']} | {r['ours']} | " + " | ".join(f(r["quotes"][k]) for k in BOOKS) + (f" | {side}, {b['book']} {b['price']:+d} | {b['chance']:.0%} | {b['need']:.0%} |" if b else " | no price | | |"))
    return "\n".join(s + ["", "Prices are (over/under), or (home/away) for the spread.", ""])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--game", required=True)
    g = ap.parse_args(argv).game
    text = report(json.loads((ROOT / f"research/learning_state/brain/price_free/{g}.json").read_text()), json.loads((ROOT / f"pregame/direct_lines/{g}.json").read_text()))
    (ROOT / f"pregame/packets/{g}/LINE_SHOP.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
