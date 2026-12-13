"""Multi-book board from FREE odds already in the repo (pregame/direct_lines/*.json, read only).

Normalizes quotes, pairs two-way markets per book, and computes: no-vig fair odds for EVERY two-way market
(both sides), best price per selection (price shopping), cross-book mismatches (line and no-vig probability),
and pure arbitrage flags. Detection only; nothing here recommends a bet.
"""
from __future__ import annotations

import glob
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

from .odds import implied, no_vig, to_decimal

ROOT = Path(__file__).resolve().parents[2]
DIRECT_LINES = ROOT / "pregame" / "direct_lines"
REFERENCE_BOOKS = {"consensus", "open", "pinnacle"}  # never shopped; pinnacle no-vig shown as a sharp reference
TEAMS = {
    "arizona cardinals": "ARI", "atlanta falcons": "ATL", "baltimore ravens": "BAL", "buffalo bills": "BUF",
    "carolina panthers": "CAR", "chicago bears": "CHI", "cincinnati bengals": "CIN", "cleveland browns": "CLE",
    "dallas cowboys": "DAL", "denver broncos": "DEN", "detroit lions": "DET", "green bay packers": "GB",
    "houston texans": "HOU", "indianapolis colts": "IND", "jacksonville jaguars": "JAX", "kansas city chiefs": "KC",
    "las vegas raiders": "LV", "los angeles chargers": "LAC", "los angeles rams": "LA", "miami dolphins": "MIA",
    "minnesota vikings": "MIN", "new england patriots": "NE", "new orleans saints": "NO", "new york giants": "NYG",
    "new york jets": "NYJ", "philadelphia eagles": "PHI", "pittsburgh steelers": "PIT", "san francisco 49ers": "SF",
    "seattle seahawks": "SEA", "tampa bay buccaneers": "TB", "tennessee titans": "TEN", "washington commanders": "WAS",
}
MARKET_ALIASES = {"rec_yds": "receiving_yards", "rush_yds": "rushing_yards", "pass_yds": "passing_yards",
                  "rec": "receptions", "td_anytime": "anytime_td", "game_total": "total", "rush_rec_yds": "rush_rec_yards"}
# mismatch thresholds (configurable): line gap across books, and no-vig probability gap vs the book median
MISMATCH = {"line": {"spread": 1.0, "total": 1.0, "receptions": 1.0, "default_yards": 5.0},
            "novig_pp": 0.04}
STALE_PP = 0.08  # an arb leg whose own no-vig is 8+ pts off the other books' median is flagged as a likely stale/outlier quote


def norm_market(m: str) -> tuple:
    m = (m or "").lower()
    alt = m.startswith("alt_")
    m = m[4:] if alt else m
    return MARKET_ALIASES.get(m, m), alt


def norm_player(p) -> str | None:
    if not p:
        return None
    s = re.sub(r"[.'\-]", "", str(p).lower())
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def norm_side(side) -> str:
    s = str(side or "").strip()
    low = s.lower()
    if low in ("over", "under", "yes", "no"):
        return low
    return TEAMS.get(low, s.upper())


def is_two_way_spread(market: str) -> bool:
    return market.endswith("spread")


def load_rows(rows, game_id, retrieved=None, source=None) -> list:
    out = []
    for x in rows:
        if x.get("american") in (None, 0):
            continue
        m, alt = norm_market(x.get("market"))
        out.append({"game_id": game_id, "book": x["book"], "market": m, "alt": alt, "player": x.get("player"),
                    "pkey": norm_player(x.get("player")), "side": norm_side(x.get("side")),
                    "line": x.get("line"), "american": int(x["american"]),
                    "reference": bool(x.get("reference_only")) or x["book"] in REFERENCE_BOOKS,
                    "retrieved_utc": retrieved, "source": source})
    return out


def load_direct_lines(week: int | None = None, season: int = 2026, paths=None, base: Path = DIRECT_LINES) -> dict:
    files = [Path(p) for p in paths] if paths else sorted(Path(p) for p in glob.glob(str(base / f"{season}_{week}_*.json")))
    quotes, prov = [], []
    for f in files:
        d = json.loads(f.read_text())
        quotes += load_rows(d.get("rows", []), d.get("game_id", f.stem), d.get("retrieved_utc"), d.get("source"))
        prov.append({"path": str(f.resolve().relative_to(ROOT)) if f.resolve().is_relative_to(ROOT) else str(f),
                     "retrieved_utc": d.get("retrieved_utc"), "rows": len(d.get("rows", []))})
    return {"quotes": quotes, "files": prov}


def _line_key(q):
    if q["market"].endswith("moneyline"):
        return None
    if is_two_way_spread(q["market"]):
        return abs(float(q["line"])) if q["line"] is not None else None
    return q["line"]


def pair_markets(quotes) -> list:
    """Every complete two-way market per book. Each entry carries no-vig fair odds for BOTH sides
    (multiplicative and power). One-sided markets (e.g. alt ladders posted as overs only) get fair=unknown."""
    groups = defaultdict(dict)
    for q in quotes:
        k = (q["game_id"], q["book"], q["market"], q["alt"], q["pkey"], _line_key(q))
        groups[k].setdefault(q["side"], q)
    out = []
    for k, sides in groups.items():
        qs = list(sides.values())
        base = {"game_id": k[0], "book": k[1], "market": k[2], "alt": k[3], "player": qs[0]["player"],
                "line_key": k[5], "reference": qs[0]["reference"]}
        if len(qs) != 2 or (is_two_way_spread(k[2]) and qs[0]["line"] is not None and qs[1]["line"] is not None
                            and float(qs[0]["line"]) != -float(qs[1]["line"])):
            for q in qs:
                out.append({**base, "two_way": False, "sides": [{"side": q["side"], "line": q["line"], "american": q["american"],
                                                                 "implied": round(implied(q["american"]), 5),
                                                                 "fair_p": "unknown", "fair_american": "unknown"}],
                            "note": "one-sided or incomplete market: no-vig unknown"})
            continue
        mult = no_vig([q["american"] for q in qs], "multiplicative")
        powr = no_vig([q["american"] for q in qs], "power")
        out.append({**base, "two_way": True, "overround": mult["overround"], "sides": [
            {"side": q["side"], "line": q["line"], "american": q["american"], "implied": mult["implied"][i],
             "fair_p": mult["fair_p"][i], "fair_american": mult["fair_american"][i],
             "fair_p_power": powr["fair_p"][i], "fair_american_power": powr["fair_american"][i]}
            for i, q in enumerate(qs)]})
    return out


def fair_lookup(pairs) -> dict:
    """(game, market, alt, pkey, side, line) -> {book: fair_p} from two-way markets."""
    idx = defaultdict(dict)
    for m in pairs:
        if not m["two_way"]:
            continue
        for s in m["sides"]:
            idx[(m["game_id"], m["market"], m["alt"], norm_player(m["player"]), s["side"], s["line"])][m["book"]] = s["fair_p"]
    return idx


def selection_key(q):
    return (q["game_id"], q["market"], q["pkey"], q["side"], q["line"])


def shop(quotes, books=None) -> list:
    """Best price per selection (same game, market, player, side, line) across bettable books."""
    by = defaultdict(list)
    for q in quotes:
        if q["reference"] or (books and q["book"] not in books):
            continue
        by[selection_key(q)].append(q)
    out = []
    for k, qs in by.items():
        best = max(qs, key=lambda q: to_decimal(q["american"]))
        out.append({"game_id": k[0], "market": k[1], "player": qs[0]["player"], "side": k[3], "line": k[4],
                    "best_book": best["book"], "best_american": best["american"],
                    "books": {q["book"]: q["american"] for q in sorted(qs, key=lambda q: q["book"])},
                    "n_books": len({q["book"] for q in qs})})
    return out


def _line_threshold(market):
    t = MISMATCH["line"]
    if is_two_way_spread(market):
        return t["spread"]
    if market.endswith("total"):
        return t["total"]
    return t.get(market, t["default_yards"])


def mismatches(quotes, pairs=None, line_gap=None, novig_pp=None) -> list:
    """Cross-book disagreements: (a) main-line gap >= threshold for the same selection; (b) one book's no-vig
    probability >= novig_pp away from the median of the other books at the same line."""
    pairs = pairs if pairs is not None else pair_markets(quotes)
    novig_pp = MISMATCH["novig_pp"] if novig_pp is None else novig_pp
    out = []
    lines = defaultdict(dict)
    for q in quotes:
        if q["reference"] or q["alt"] or q["line"] is None or q["market"].endswith("moneyline"):
            continue
        lines[(q["game_id"], q["market"], q["pkey"], q["side"])].setdefault(q["book"], (float(q["line"]), q["american"]))
    for k, bl in lines.items():
        if len(bl) < 2:
            continue
        vals = {b: v[0] for b, v in bl.items()}
        gap = max(vals.values()) - min(vals.values())
        thr = line_gap if line_gap is not None else _line_threshold(k[1])
        if gap >= thr:
            out.append({"type": "line", "game_id": k[0], "market": k[1], "player": k[2], "side": k[3], "gap": round(gap, 2),
                        "threshold": thr, "books": {b: {"line": v[0], "american": v[1]} for b, v in sorted(bl.items())}})
    for k, books in fair_lookup([p for p in pairs if not p["reference"]]).items():
        if len(books) < 3 or k[4] in ("under", "no"):
            continue
        for b, p in books.items():
            others = [v for bb, v in books.items() if bb != b]
            med = statistics.median(others)
            if abs(p - med) >= novig_pp:
                out.append({"type": "novig", "game_id": k[0], "market": k[1], "alt": k[2], "player": k[3], "side": k[4],
                            "line": k[5], "book": b, "book_fair_p": p, "others_median_fair_p": round(med, 5),
                            "gap_pp": round(p - med, 5), "threshold_pp": novig_pp})
    return out


def arbitrage(quotes, total_stake: float = 100.0, books=None) -> list:
    """Pure two-way arbs: best price per side across bettable books, combined implied < 100%.
    Stake split equalizes payout. DETECTION ONLY: books limit/void arbs; this is not a bet recommendation."""
    best = defaultdict(dict)
    for q in quotes:
        if q["reference"] or (books and q["book"] not in books):
            continue
        k = (q["game_id"], q["market"], q["alt"], q["pkey"], _line_key(q))
        cur = best[k].get(q["side"])
        if (cur is None or to_decimal(q["american"]) > to_decimal(cur["american"])) and \
                not (is_two_way_spread(q["market"]) and cur and cur["line"] != q["line"]):
            best[k][q["side"]] = q
    out = []
    for k, sides in best.items():
        if len(sides) != 2:
            continue
        a, b = sides.values()
        if is_two_way_spread(k[1]) and a["line"] is not None and b["line"] is not None and float(a["line"]) != -float(b["line"]):
            continue
        s = implied(a["american"]) + implied(b["american"])
        if s < 1:
            stakes = [round(total_stake * implied(q["american"]) / s, 2) for q in (a, b)]
            payout = round(total_stake / s, 2)
            out.append({"game_id": k[0], "market": k[1], "alt": k[2], "player": a["player"], "line_key": k[4],
                        "legs": [{"side": q["side"], "line": q["line"], "book": q["book"], "american": q["american"],
                                  "stake_per_100": st} for q, st in zip((a, b), stakes)],
                        "implied_sum": round(s, 5), "payout_per_100": payout, "profit_per_100": round(payout - total_stake, 2),
                        "warning": "detection only: arbs are often stale quotes, limited or voided; not a recommendation"})
    idx = fair_lookup([m for m in pair_markets(quotes) if not m["reference"]])
    for a in out:
        for leg in a["legs"]:
            books_fair = idx.get((a["game_id"], a["market"], a["alt"], norm_player(a["player"]), leg["side"], leg["line"]), {})
            mine = books_fair.get(leg["book"])
            others = [v for b, v in books_fair.items() if b != leg["book"]]
            leg["book_fair_p"] = mine if mine is not None else "unknown"
            leg["others_median_fair_p"] = round(statistics.median(others), 5) if others else "unknown"
            leg["suspect_stale_or_outlier"] = (mine is not None and bool(others)
                                               and abs(mine - statistics.median(others)) >= STALE_PP)
        a["suspect_stale_or_outlier"] = any(l["suspect_stale_or_outlier"] for l in a["legs"])
    return sorted(out, key=lambda x: x["implied_sum"])


def leg_market(quotes, pairs_idx, leg: dict, line=None, books=None) -> dict:
    """Prices for one leg at one line across books, best price, and consensus no-vig fair probability."""
    m, _ = norm_market(leg.get("market"))
    pk, side = norm_player(leg.get("player")), norm_side(leg.get("side"))
    line = leg.get("line") if line is None else line
    qs = [q for q in quotes if q["market"] == m and q["pkey"] == pk and q["side"] == side
          and (leg.get("game_id") in (None, q["game_id"]))
          and (m.endswith("moneyline") or (q["line"] is not None and line is not None and float(q["line"]) == float(line)))]
    bet = [q for q in qs if not q["reference"] and (not books or q["book"] in books)]
    fair = {}
    for q in qs:
        f = pairs_idx.get((q["game_id"], m, q["alt"], pk, side, q["line"]), {}).get(q["book"])
        if f is not None:
            fair[q["book"]] = f
    bf = [v for b, v in fair.items() if b not in REFERENCE_BOOKS]
    out = {"line": line, "books": {q["book"]: q["american"] for q in bet}, "n_books": len({q["book"] for q in bet}),
           "fair_by_book": fair, "fair_p": round(statistics.median(bf), 5) if bf else "unknown",
           "fair_method": "median of books' multiplicative no-vig at this line" if bf else "unknown (no two-way market at this line)",
           "pinnacle_fair_p": fair.get("pinnacle", "unknown")}
    if bet:
        b = max(bet, key=lambda q: to_decimal(q["american"]))
        out.update(best_book=b["book"], best_american=b["american"])
    return out
