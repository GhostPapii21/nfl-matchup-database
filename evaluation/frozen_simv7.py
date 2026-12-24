"""Grade SIM V7 forecasts that were really frozen before kickoff. Report only; used by evaluation.readiness.

A spot is a SIM V7 pick, not the packet's baseline side. It needs an elected snapshot from evaluation.prekickoff_freeze:
intact, taken 60 to 90 minutes before kickoff after both official inactive lists, committed to git before kickoff and
unchanged since. The first such snapshot of a game is used; that choice never looks at a result. Replays, packet
baselines and unfrozen SIM V7 files cannot enter.

Prices come only from the snapshot (direct_lines capture, else the packet's book table): FanDuel, DraftKings, Pinnacle
and BetMGM, at most 6 hours old at the freeze. A book outside that list is dropped before any line is chosen.

Probability. The stored SIM V7 file keeps percentiles and fixed thresholds, not draws, so P(over) and P(under) are the
largest values those numbers guarantee. Nothing is interpolated. This can miss a pick; it cannot invent one.

Picks, one per game, market and player, so the same prop at three books is one spot:
  main:<market>  the side and approved book with the largest guaranteed probability minus break-even, if above zero
  alt:<market>   Rico's 2026-12-23 workflow (Draft PR #382): median below the main line, the nearest-to-median over
                 rung below it; median above, the nearest rung above it; only if it beats that rung's break-even.
                 Alternate spreads use the side the median margin favours.
Method, fixed in advance: "ensemble" for player markets, "mc" for team markets (SIM V7 stores no team ensemble).
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from evaluation import prekickoff_freeze as F
from evaluation.market_evidence import APPROVED_BOOKS, _final_box, _num
from grading.sources import SUFFIXES, abbrev, norm, short_key
from pregame.sportsbooks import team_of

SOURCE = "FROZEN_SIM_V7"
MAX_QUOTE_AGE = timedelta(hours=6)              # the limit SIM V7's own price comparison uses
SETTLE_BY = timedelta(hours=36)
PROP = {"receiving_yards": "rec_yds", "receptions": "receptions", "rushing_yards": "rush_yds",
        "rush_rec_yards": "rush_rec_yds", "passing_yards": "pass_yds"}
ALT_FEED = {"alt_receiving_yards": "receiving_yards", "alt_rushing_yards": "rushing_yards",
            "alt_passing_yards": "passing_yards", "alt_rush_rec_yards": "rush_rec_yards"}
MARKETS = tuple(f"{kind}:{m}" for kind in ("main", "alt") for m in (*PROP, "total", "spread")) + ("main:moneyline",)
LEVELS = {"p5": .05, "p10": .10, "p15": .15, "p20": .20, "p25": .25, "median": .50, "p75": .75, "p90": .90, "p95": .95}
COVERAGE_FLOOR = {80: 0.75, 90: 0.85}


def break_even(american):
    return 100 / (american + 100) if american > 0 else -american / (-american + 100)


def full_name(name):
    return norm("".join(t for t in str(name).split() if t.lower() not in SUFFIXES))


# ------------------------------------------------------------------------------------------------ probabilities
def guaranteed(record, line, side):
    """Largest P(side of line) the stored percentiles and thresholds prove. A push is not counted as a win."""
    best = 0.0
    for key, level in LEVELS.items():
        q = (record.get("distribution") or {}).get(key)
        if _num(q):
            if side == "Over" and q > line:
                best = max(best, 1 - level)
            if side == "Under" and q < line:
                best = max(best, level)
    for e in record.get("audit_threshold_probabilities") or []:
        t, p = e.get("threshold"), e.get("probability")
        if e.get("event") == "stat_gte_threshold" and _num(t) and _num(p) and 0 <= p <= 1:
            if side == "Over" and t > line:
                best = max(best, p)
            if side == "Under" and t <= line:
                best = max(best, 1 - p)
    return best


def flip(record):
    """The same distribution for the negated quantity (away margin from home margin)."""
    names = {round(v, 2): k for k, v in LEVELS.items()}
    d = record.get("distribution") or {}
    return {"distribution": {names[round(1 - v, 2)]: -d[k] for k, v in LEVELS.items() if _num(d.get(k)) and round(1 - v, 2) in names}}


# ------------------------------------------------------------------------------------------------ frozen quotes
def quotes(docs, frozen):
    """[{market, player, side, line, price, book, alt}] at approved books, from the snapshot only."""
    out, drop = [], Counter()

    def add(market, player, side, line, price, book, when, alt):
        book = str(book or "").strip().lower()
        if book not in APPROVED_BOOKS:
            drop["unapproved_book"] += 1
        elif not when or when > frozen:
            drop["quote_time_unknown_or_after_freeze"] += 1
        elif frozen - when > MAX_QUOTE_AGE:
            drop["quote_older_than_6h_at_freeze"] += 1
        elif not _num(price) or abs(price) < 100 or (market != "moneyline" and not _num(line)):
            drop["no_real_price_or_line"] += 1
        else:
            out.append({"market": market, "player": player, "side": side, "line": line, "price": price, "book": book, "alt": alt})
    known = {*PROP, "total", "spread", "moneyline"}
    feed = docs.get("quotes")
    if feed is not None:
        when = F.utc(feed.get("retrieved_utc"))
        for r in feed.get("rows") or []:
            market = ALT_FEED.get(r.get("market"), r.get("market"))
            if market in known and not r.get("is_live") and r.get("reference_only") is not True:
                side = r.get("side")
                add(market, r.get("player"), side if side in ("Over", "Under") else team_of(str(side)) or side, r.get("line"),
                    r.get("american"), r.get("book"), F.utc(r["last_update"]) if r.get("last_update") else when,
                    r.get("market") in ALT_FEED or "alternate" in str(r.get("mname")).lower())
        return out, drop
    for label, m in ((docs["packet"].get("books") or {}).get("markets") or {}).items():
        market, _, player = label.partition("|")
        if market not in known:
            continue
        home = docs["packet"]["game"]["home"]
        for book, q in (m.get("books") or {}).items():
            for side, price in (q.get("prices") or {}).items():
                line = q.get("line")
                if market == "spread" and _num(line) and side != home:      # the packet stores the home line for both sides
                    line = -line
                if q.get("reference_only") is not True:
                    add(market, player or None, side, line, price, book, F.utc(q.get("last_update")), False)
    return out, drop


def two_sided(rows, spread_home=None):
    """{line: {side: price}} for one book; spreads are keyed by the home line."""
    by = defaultdict(dict)
    for q in rows:
        line = q["line"] if spread_home is None or q["side"] == spread_home else -q["line"]
        by[line][q["side"]] = q["price"]
    return {k: v for k, v in by.items() if len(v) == 2}


def main_line(rows, spread_home=None):
    """One book's main line: the two-sided line whose two prices are closest to each other."""
    pairs = two_sided(rows, spread_home)
    gap = lambda v: abs(break_even(max(v.values())) - break_even(min(v.values())))
    return min(pairs, key=lambda k: (round(gap(pairs[k]), 9), abs(k), k)) if pairs else None


# ------------------------------------------------------------------------------------------------ picks
def _pick(kind, market, q, p, **extra):
    return {"market": f"{kind}:{market}", "side": q["side"], "line": q["line"], "price": q["price"], "book": q["book"],
            "p_model": round(p, 6), "break_even": break_even(q["price"]), **extra}


def pick_main(market, rows, prob, spread_home=None):
    """Best approved book and side at each book's own main line, or None when nothing beats break-even."""
    best = None
    for book in sorted({q["book"] for q in rows}):
        mine = [q for q in rows if q["book"] == book and not q["alt"]]
        at = None if market == "moneyline" else main_line(mine, spread_home)
        if len({q["side"] for q in mine}) != 2 or (market != "moneyline" and at is None):
            continue
        for q in mine:
            line = q["line"] if spread_home is None or q["side"] == spread_home else -q["line"]
            if market != "moneyline" and line != at:
                continue
            p = prob(q)
            edge = p - break_even(q["price"])
            if edge > 0 and (best is None or edge > best[0]):
                best = edge, _pick("main", market, q, p)
    return best and best[1]


def pick_alt_over(market, rows, record):
    """#382's over ladder. "rows" is every approved quote for one player or for the game total."""
    per_book = [main_line([q for q in rows if q["book"] == b and not q["alt"]]) for b in APPROVED_BOOKS]
    mains = [m for m in per_book if m is not None]
    p50 = (record.get("distribution") or {}).get("median")
    if not mains or not _num(p50):
        return None
    main = mains[0]                                             # APPROVED_BOOKS order: FanDuel first
    rungs = [q for q in rows if q["side"] == "Over" and q["line"] not in mains and
             (q["line"] < main if p50 < main else q["line"] > main if p50 > main else False)]
    ok = [q for q in rungs if guaranteed(record, q["line"], "Over") > break_even(q["price"])]
    if not ok:
        return None
    q = min(ok, key=lambda q: (abs(q["line"] - p50), q["line"], break_even(q["price"]), q["book"]))
    return _pick("alt", market, q, guaranteed(record, q["line"], "Over"),
                 direction="safer_below" if p50 < main else "upside_above", main_line=main)


def pick_alt_spread(rows, margin, home, away):
    per_book = [main_line([q for q in rows if q["book"] == b and not q["alt"]], home) for b in APPROVED_BOOKS]
    mains = [m for m in per_book if m is not None]
    p50 = (margin.get("distribution") or {}).get("median")
    if not mains or not _num(p50) or -p50 == mains[0]:
        return None
    side, record, target = (home, margin, -p50) if -p50 < mains[0] else (away, flip(margin), p50)
    ok = [q for q in rows if q["side"] == side and (q["line"] if side == home else -q["line"]) not in mains
          and guaranteed(record, -q["line"], "Over") > break_even(q["price"])]
    if not ok:
        return None
    q = min(ok, key=lambda q: (abs(q["line"] - target), -q["line"], break_even(q["price"]), q["book"]))
    return _pick("alt", "spread", q, guaranteed(record, -q["line"], "Over"), main_line=mains[0])


def picks(manifest, docs):
    """Every SIM V7 pick in one snapshot. Uses nothing but the snapshot."""
    gid = manifest["game_id"]
    away, home = gid.split("_")[2:]
    qs, drop = quotes(docs, F.utc(manifest["timing"]["frozen_at_utc"]))
    sim = docs["sim_v7"]
    ok = lambda r: r.get("execution_status") == "OK"
    team = {r["market"]: r for r in sim.get("unconditional_records") or [] if ok(r) and r.get("method") == "mc" and r.get("player_id") is None}
    players = defaultdict(list)
    for r in sim.get("ensemble_records") or []:
        if ok(r) and r.get("method") == "ensemble" and r.get("player_id"):
            players[full_name(r.get("player_name")), r["market"]].append(r)
    grouped, out = defaultdict(list), []
    for q in qs:
        grouped[q["market"], full_name(q["player"]) if q["player"] else None].append(q)
    for (market, who), rows in sorted(grouped.items(), key=str):
        found = []
        if market in PROP:
            hit = players.get((who, PROP[market]), [])
            if len(hit) != 1:
                drop["no_single_sim_v7_player_record"] += 1
                continue
            r = hit[0]
            rows = [q for q in rows if q["side"] in ("Over", "Under")]
            found = [pick_main(market, rows, lambda q: guaranteed(r, q["line"], q["side"])), pick_alt_over(market, rows, r)]
            extra = {"player": r["player_name"], "player_id": r["player_id"], "team": r["team"]}
        elif who is not None:
            continue
        elif market == "total" and "total_points" in team:
            r = team["total_points"]
            found = [pick_main(market, rows, lambda q: guaranteed(r, q["line"], q["side"])), pick_alt_over(market, rows, r)]
            extra = {"player": None}
        elif "home_margin" in team:
            m = team["home_margin"]
            side = {home: m, away: flip(m)}
            rows = [q for q in rows if q["side"] in side]
            found = [pick_main(market, rows, lambda q: guaranteed(side[q["side"]], -(q["line"] if market == "spread" else 0), "Over"),
                               home if market == "spread" else None)]
            if market == "spread":
                found.append(pick_alt_spread(rows, m, home, away))
            extra = {"player": None}
        else:
            drop["no_sim_v7_team_record"] += 1
            continue
        drop["no_pick_beats_break_even"] += found[0] is None
        out += [{"game_id": gid, "week": manifest["week"], **p, **extra} for p in found if p]
    return out, drop


# ------------------------------------------------------------------------------------------------ settlement
def final_box(root, game_id, kickoff, cache):
    """The saved official ESPN final for this game, checked the same way as every other graded result."""
    base = Path(root) / "grading/results/sources"
    for p in sorted([*base.glob(f"market_evidence_final/espn_summary_{game_id}_*.json"), *base.glob(f"espn_summary_{game_id}_*.json")]):
        try:
            comp = json.loads(p.read_bytes())["header"]["competitions"][0]["competitors"]
            score = {c["homeAway"]: int(c["score"]) for c in comp}
            box = _final_box(Path(root), game_id, p.stem.rsplit("_", 1)[1], (score["home"], score["away"]), kickoff, cache)
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            continue
        if box is not None:
            return box
    return None


def actual(box, pick):
    """Observed value on the side's own scale, or None when the official box does not prove it."""
    market = pick["market"].split(":")[1]
    if pick["player"] is None:
        h, a = box.score(box.home), box.score(box.away)
        return h + a if market == "total" else (h - a) * (1 if pick["side"] == box.home else -1)
    who = box.resolve_full(pick["player"], pick["team"])
    stats = ("rushing_yards", "receiving_yards") if market == "rush_rec_yards" else (market,)
    got = [box.stat(who.get("gsis_id"), pick["player"], pick["team"], s) for s in stats]
    return sum(got) if all(_num(x) for x in got) else None


def settle(pick, value):
    if pick["side"] in ("Over", "Under"):
        d = (value - pick["line"]) * (1 if pick["side"] == "Over" else -1)
    else:
        d = value + (pick["line"] if "spread" in pick["market"] else 0)
    return "win" if d > 0 else "loss" if d < 0 else "push"


# ------------------------------------------------------------------------------------------------ projection accuracy
def accuracy(manifest, docs, box):
    """SIM V7 median and interval against the result, next to the packet baseline frozen in the same snapshot."""
    base = {}
    for block in (docs["packet"].get("matchup") or {}).values():
        off = next((t for t in manifest["game_id"].split("_")[2:] if block is docs["packet"]["matchup"].get(
            f"{t}_offense_vs_{[x for x in manifest['game_id'].split('_')[2:] if x != t][0]}_defense")), None)
        for p in ((block or {}).get("player_baselines") or {}).get("players") or []:
            for market in PROP:
                v = (p.get(market) or {}).get("weighted_mean") if isinstance(p.get(market), dict) else None
                if _num(v):
                    base.setdefault((short_key(p.get("player")), off, market), []).append(v)
    out = []
    for r in docs["sim_v7"].get("ensemble_records") or []:
        market = next((m for m, s in PROP.items() if s == r.get("market")), None)
        d = r.get("distribution") or {}
        if market is None or r.get("execution_status") != "OK" or not all(_num(d.get(k)) for k in ("median", "p5", "p10", "p90", "p95")):
            continue
        y = actual(box, {"market": f"main:{market}", "player": r["player_name"], "team": r["team"], "side": "Over"})
        if y is None:
            continue
        b = base.get((abbrev(r["player_name"]), r["team"], market), [])
        out.append({"game_id": manifest["game_id"], "market": market, "error": abs(d["median"] - y), "in80": d["p10"] <= y <= d["p90"],
                    "in90": d["p5"] <= y <= d["p95"], "packet_error": abs(b[0] - y) if len(b) == 1 else None})
    return out


def accuracy_table(rows, boot):
    out = []
    for market in PROP:
        rs = [r for r in rows if r["market"] == market]
        pair = defaultdict(list)
        for r in rs:
            if r["packet_error"] is not None:
                pair[r["game_id"]].append(r["error"] - r["packet_error"])
        lo, hi = boot(pair)
        mean = lambda k: round(math.fsum(r[k] for r in rs) / len(rs), 4) if rs else None
        c80, c90 = mean("in80"), mean("in90")
        out.append({"market": market, "n": len(rs), "games": len({r["game_id"] for r in rs}), "mae": mean("error"),
                    "cover80": c80, "cover90": c90, "coverage_ok": bool(rs) and c80 >= COVERAGE_FLOOR[80] and c90 >= COVERAGE_FLOOR[90],
                    "paired_with_packet": sum(map(len, pair.values())),
                    "mae_minus_packet_ci95": None if lo is None else [round(lo, 3), round(hi, 3)],
                    "beats_packet_baseline": hi is not None and hi < 0,
                    "crps_and_l5_l10_season": "unknown: a snapshot stores percentiles and one packet baseline"})
    return out


# ------------------------------------------------------------------------------------------------ collection
def collect(root, holdout_first_week, now=None):
    """(spots, accuracy rows, report). Any integrity failure anywhere is returned and blocks every tier upstream."""
    root, now = Path(root), now or datetime.now(timezone.utc)
    added, altered = F.git_history(root)
    integrity, not_elected, elected = [], defaultdict(list), {}
    if altered:
        integrity.append({"snapshot": "git history", "problems": [f"CHANGED_OR_DELETED: {p}" for p in sorted(altered)]})
    for d in F.snapshots(root):
        rel, bad = d.relative_to(root).as_posix(), F.verify(d, root)
        if bad:
            integrity.append({"snapshot": rel, "problems": bad})
            continue
        manifest, docs = F.load(d)
        why = F.credit_problems(manifest, docs)
        if not F.anchored(d, root, added):
            why.append("NOT_COMMITTED_BEFORE_KICKOFF")
        if manifest["week"] < holdout_first_week and manifest["season"] == 2026:
            why.append("SEEN_WEEK")
        if manifest["game_id"] in elected:
            why.append("A_FIRST_SNAPSHOT_IS_ALREADY_ELECTED")
        if why:
            not_elected[rel] = why
        else:
            elected[manifest["game_id"]] = rel, manifest, docs
    first = min((F.utc(m["timing"]["kickoff_utc"]) for _, m, _ in elected.values()), default=None)
    uncounted = sorted(g for g, k in F.scheduled(root, now).items() if first and first <= k <= now and g not in elected)
    spots, acc, drop, unsettled, unknown, cache = [], [], Counter(), [], [], {}
    for gid, (rel, manifest, docs) in sorted(elected.items()):
        frozen, kickoff = (F.utc(manifest["timing"][k]) for k in ("frozen_at_utc", "kickoff_utc"))
        mine, why = picks(manifest, docs)
        drop.update(why)
        box = final_box(root, gid, kickoff, cache)
        if box is None:
            unsettled.append({"game_id": gid, "picks": len(mine), "overdue": now - kickoff > SETTLE_BY})
            continue
        real = box.kickoff
        if real is None or F.window_class(frozen, real) != "IN_WINDOW":
            not_elected[rel] = ["ACTUAL_KICKOFF_UNKNOWN_OR_OUTSIDE_THE_WINDOW"]
            continue
        acc += accuracy(manifest, docs, box)
        for p in mine:
            value = actual(box, p)
            result = None if value is None else settle(p, value)
            row = {**p, "evidence_source": SOURCE, "snapshot": rel, "manifest_sha256": manifest["manifest_sha256"], "actual": value}
            if result is None:
                unknown.append(row)
            elif result == "push":
                drop["push"] += 1
            else:
                spots.append({**row, "win": result == "win"})
    report = {"snapshots": len(F.snapshots(root)), "elected_games": sorted(elected), "integrity_failures": integrity,
              "not_elected": dict(not_elected), "played_games_without_a_counted_snapshot": uncounted, "unsettled_games": unsettled, "exclusions": dict(+drop),
              "picks_with_unproven_result": len(unknown), "unproven_results": unknown}
    return spots, acc, report
