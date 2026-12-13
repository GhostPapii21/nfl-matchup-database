"""Sportsbook Slip Generator CLI (SHADOW, refs NFL-106).

  # market report only (no projections needed): no-vig for every two-way market, best prices, mismatches, arbs
  python -m research.slip_generator --week 15 --market-report
  # slips: 4, 5, 6 or 8 legs, from a normalized projection slate + the free direct_lines board
  python -m research.slip_generator --slate slate.json --week 15 --legs 6 --bankroll 500 --kelly quarter
  python -m research.slip_generator --slate slate.json --board f1.json f2.json --legs 8 --alt-mode safe

Slate schema: {"slate", "as_of": "YYYY-MM-DD" (game date; walk-forward cut for lessons), "pulled_et",
 "example_data": bool, "candidates": [{"game_id", "kind": "prop|spread|total|moneyline", "player", "team",
 "position", "role": "QB1|R1|R2|RB1", "market", "side", "line", "median", "p10".."p90", "p_hit", "carry_share",
 "gates": {"three_of_four": bool, "current_qb": bool}, "flags": [], "verdict", "weather", "odds",
 "alts": [{"line", "p_hit"}]}]}
"""
from __future__ import annotations

import argparse
import itertools
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from learning.lessons_loader import load_lessons
from research.sgp_correlation.correlation import gaussian_copula_joint
from slip_construction.generator import p_from_quantiles

from . import BANNER, board, clv
from .correlation import pair_info
from .odds import american_from_decimal, implied, to_decimal
from .rules_panel import annotate, md_panel, terminal_box
from .rules import CFG, RISK_WARNINGS, exclusion_reasons, kelly, script_conflicts, select_rung, weather_flags

ROOT = Path(__file__).resolve().parents[2]
PKG = Path(__file__).resolve().parent
REPORTS = PKG / "reports"
LEG_COUNTS = (4, 5, 6, 8)
ET = ZoneInfo("America/New_York")


def now_et():
    return datetime.now(timezone.utc).astimezone(ET).strftime("%Y-%m-%d %I:%M %p ET")


def guard(path: Path) -> Path:
    p = Path(path).resolve()
    low = str(p).lower()
    if p.is_relative_to(ROOT) and not p.is_relative_to(PKG):
        raise RuntimeError(f"SHADOW_GUARD: outputs must stay under research/slip_generator/: {p}")
    if any(x in low for x in ("pregame", "production", "suave", "app_feed", "publish", "slips/out")):
        raise RuntimeError(f"SHADOW_GUARD: production-looking path refused: {p}")
    return p


def _p_at(c, line, given):
    if given is not None:
        return float(given)
    p = p_from_quantiles(c, float(line))
    if p is None:
        return None
    return 1 - p if c.get("side") == "under" else p


def _label(c, line):
    parts = [c.get("player") or c.get("team") or c.get("game_id"), c["market"], c["side"]]
    if line is not None:
        parts.append(line)
    return " ".join(str(x) for x in parts)


def build_legs(slate, quotes, mode="auto"):
    pairs = board.pair_markets(quotes)
    idx = board.fair_lookup(pairs)
    mm = board.mismatches(quotes, pairs)
    legs, excluded = [], []
    for c in slate["candidates"]:
        c = dict(c)
        c["market"], _ = board.norm_market(c.get("market"))
        if c.get("kind", "prop") != "prop":
            c["market"] = c["kind"]
        c["side"] = board.norm_side(c.get("side"))
        why = exclusion_reasons(c)
        if why:
            excluded.append({"label": _label(c, c.get("line")), "reasons": why})
            continue
        rungs = []
        for kind, line, given in [("main", c.get("line"), c.get("p_hit"))] + [("alt", x["line"], x.get("p_hit")) for x in c.get("alts", [])]:
            if line is None and c["market"] != "moneyline":
                continue
            p = _p_at(c, line, given) if line is not None else (float(given) if given is not None else None)
            mk = board.leg_market(quotes, idx, c, line)
            if mk.get("best_american") is None and kind == "main" and c.get("odds") is not None:
                mk.update(best_american=c["odds"], best_book="slate input (not shopped)")
            rungs.append({"kind": kind, "line": line, "p": p, "fair_p": mk["fair_p"], "best_american": mk.get("best_american"), "mk": mk})
        rung, expl = select_rung(c, rungs, mode)
        if rung is None:
            excluded.append({"label": _label(c, c.get("line")), "reasons": [expl]})
            continue
        if rung.get("best_american") is None:
            excluded.append({"label": _label(c, rung["line"]), "reasons": ["no price at any book for this line (and none in slate)"]})
            continue
        fair = rung["fair_p"]
        edge = rung["p"] - (fair if fair != "unknown" else implied(rung["best_american"]))
        mk = rung["mk"]
        flags = weather_flags(c) + [f"mismatch: {m['type']} {m.get('gap', m.get('gap_pp'))}" for m in mm
                                    if m.get("game_id") == c.get("game_id") and m["market"] == c["market"]
                                    and m.get("player") == board.norm_player(c.get("player")) and m["side"] == c["side"]]
        leg = {"label": _label(c, rung["line"]), "game_id": c.get("game_id"), "kind": c.get("kind", "prop"),
               "player": c.get("player"), "team": c.get("team"), "position": c.get("position"), "role": c.get("role"),
               "market": c["market"], "side": c["side"], "line": rung["line"], "rung": rung["kind"], "rung_why": expl,
               "p": round(rung["p"], 4), "fair_p": fair, "edge": round(edge, 4),
               "edge_basis": "vs no-vig fair" if fair != "unknown" else "vs vigged break-even (fair unknown)",
               "best_book": mk.get("best_book"), "best_american": rung["best_american"], "books": mk["books"],
               "n_books": mk["n_books"], "pinnacle_fair_p": mk["pinnacle_fair_p"],
               "ev_best_price": round(rung["p"] * to_decimal(rung["best_american"]) - 1, 4), "flags": flags}
        if leg["p"] < CFG["min_leg_p"] or leg["edge"] < CFG["min_leg_edge"]:
            excluded.append({"label": leg["label"], "reasons": [f"below leg bars (p {leg['p']}, edge {leg['edge']:+.3f}; need p >= {CFG['min_leg_p']}, edge >= {CFG['min_leg_edge']})"]})
            continue
        legs.append(leg)
    return legs, excluded, pairs, mm


def lesson_context(n_legs, as_of, store_path=None):
    b = str(n_legs) if n_legs < 5 else "5+"
    xs = [x for x in load_lessons(as_of, "slip_construction", store_path=store_path)
          if x.get("source_kind") == "slip_auditor" and (x.get("condition") or {}).get("key") == f"leg_count_win_rate:{b}"]
    if not xs:
        return {"bucket": b, "historical": "unknown (no walk-forward slip_construction lesson before as_of)"}
    x = max(xs, key=lambda x: x["evidence"]["as_of_date"])
    return {"bucket": b, "hit": x["evidence"].get("hit"), "n": x["evidence"].get("n"), "rate": x["effect"].get("magnitude"),
            "wilson95": x["evidence"].get("ci"), "evidence_as_of": x["evidence"]["as_of_date"], "lesson": x["id"],
            "status": x["status"], "use": "context only (quarantined): not blended into the hit-rate estimate"}


def generate(slate, quotes, n_legs, *, top=3, pool=14, mode="auto", bankroll=None, kelly_mode="quarter",
             kelly_fraction=None, cap_pct=0.01, cap_abs=None, sims=200_000, store_path=None, max_overlap=0.5):
    if n_legs not in LEG_COUNTS:
        raise ValueError(f"legs must be one of {LEG_COUNTS}")
    as_of = slate["as_of"]
    legs, excluded, pairs, mm = build_legs(slate, quotes, mode)
    legs.sort(key=lambda l: -l["ev_best_price"])
    P = legs[:pool]
    info = {}
    for i, j in itertools.combinations(range(len(P)), 2):
        info[i, j] = pair_info(P[i], P[j], as_of, store_path)
    cands = []
    for combo in itertools.combinations(range(len(P)), n_legs):
        ls = [P[i] for i in combo]
        named = [l["player"] for l in ls if l["player"]]
        if len(set(named)) < len(named):
            continue
        games = [l["game_id"] for l in ls]
        if max(games.count(g) for g in games) > CFG["max_legs_per_game"]:
            continue
        if any(info[i, j].get("exclude") for i, j in itertools.combinations(combo, 2)):
            continue
        if script_conflicts(ls):
            continue
        pi = float(np.prod([l["p"] for l in ls]))
        dec = float(np.prod([to_decimal(l["best_american"]) for l in ls]))
        cands.append((pi * dec - 1, combo, pi, dec))
    cands.sort(key=lambda t: -t[0])
    scored = []
    for _, combo, pi, dec in cands[:150]:
        R = np.eye(n_legs)
        for a, b in itertools.combinations(range(n_legs), 2):
            R[a, b] = R[b, a] = info[combo[a], combo[b]]["rho"]
        p = [P[i]["p"] for i in combo]
        if np.any(R - np.eye(n_legs)):
            pc = min(gaussian_copula_joint(p, R, n=20_000, seed=7)["p_joint"], 2 * pi)
        else:
            pc = pi
        scored.append((pc * dec - 1, combo, pi, dec, R))
    scored.sort(key=lambda t: -t[0])
    slips, chosen = [], []
    for _, combo, pi, dec, R in scored:
        if any(len(set(combo) & set(c)) / n_legs > max_overlap for c in chosen):
            continue
        ls = [P[i] for i in combo]
        p = [l["p"] for l in ls]
        if np.any(R - np.eye(n_legs)):
            res = gaussian_copula_joint(p, R, n=sims, seed=20261212)
            pc, se = min(res["p_joint"], 2 * pi), res["se"]
        else:
            pc, se = pi, 0.0
        notes = [info[a, b]["note"] for a, b in itertools.combinations(combo, 2) if info[a, b]["rho"] or info[a, b].get("unknown")]
        am = american_from_decimal(dec)
        weakest = min(ls, key=lambda l: l["p"])
        pairs_idx = list(itertools.combinations(range(n_legs), 2))
        top_pair = max(pairs_idx, key=lambda t: abs(R[t])) if pairs_idx else None
        thin = [l["label"] for l in ls if l["n_books"] <= 1]
        pre = [f"Weakest leg: {weakest['label']} (p {weakest['p']})."]
        if top_pair and R[top_pair]:
            pre.append(f"Most correlation-dependent pair: {ls[top_pair[0]]['label']} + {ls[top_pair[1]]['label']} (rho {R[top_pair]:+.2f}); if that script fails both legs likely miss.")
        if thin:
            pre.append("Price only at one book: " + ", ".join(thin) + ".")
        slip = {"slip_id": f"{slate.get('slate', 'slate')}-{n_legs}L-{len(slips) + 1}", "legs_n": n_legs, "legs": ls,
                "hit_rate_independent": round(pi, 5), "hit_rate_correlated": round(pc, 5), "copula_se": round(se, 5),
                "correlation_lift": round(pc / pi, 4) if pi else None, "correlation_notes": notes,
                "payout_decimal_best_prices": round(dec, 3), "payout_american_best_prices": am,
                "ev_independent": round(pi * dec - 1, 4), "ev_correlated": round(pc * dec - 1, 4),
                "ev_correlated_conservative": round(max(0.0, pc - se) * dec - 1, 4),
                "script_check": "pass: one compatible script per game", "lessons_context": lesson_context(n_legs, as_of, store_path),
                "pre_mortem": " ".join(pre), "label": "SHADOW",
                "rules_annotations": annotate(ls, sgp_price=None, straight_prices=None)}
        if bankroll:
            slip["stake"] = kelly(pc, am, bankroll, kelly_mode, kelly_fraction, cap_pct, cap_abs)
        slips.append(slip)
        chosen.append(combo)
        if len(slips) >= top:
            break
    return {"banner": BANNER, "projection_ready": False, "generator_rules_adopted": False, "nfl_cash": False,
            "generated_et": now_et(), "slate": slate.get("slate"), "as_of": as_of, "example_data": bool(slate.get("example_data")),
            "inputs_pulled_et": slate.get("pulled_et", "unknown"), "legs_requested": n_legs, "alt_mode": mode,
            "eligible_legs": len(legs), "pool_used": len(P), "combos_passing_rules": len(cands), "slips": slips,
            "legs": legs, "excluded": excluded, "risk_warnings": RISK_WARNINGS,
            "no_slip_reason": None if slips else f"fewer than {n_legs} compatible legs passed every bar ({len(legs)} eligible, {len(cands)} combos passed rules)"}


def market_report(quotes, files):
    pairs = board.pair_markets(quotes)
    return {"banner": BANNER, "generated_et": now_et(), "files": files, "fair_odds_all_markets": pairs,
            "two_way_markets": sum(p["two_way"] for p in pairs), "one_sided_markets": sum(not p["two_way"] for p in pairs),
            "best_prices": board.shop(quotes), "mismatches": board.mismatches(quotes, pairs), "arbitrage": board.arbitrage(quotes),
            "mismatch_thresholds": board.MISMATCH}


def market_md(r):
    L = [md_panel(), "# Market report (free direct_lines board)", "", f"**{r['banner']}**", f"Generated {r['generated_et']}", "",
         "Files: " + ", ".join(f"{f['path']} (pulled {f['retrieved_utc']} UTC)" for f in r["files"]), "",
         f"No-vig fair odds computed for {r['two_way_markets']} two-way book markets (both sides; multiplicative + power), full table in the JSON. "
         f"{r['one_sided_markets']} one-sided quotes: fair unknown.", "", f"## Arbitrage flags ({len(r['arbitrage'])}), detection only", "",
         "| game | market | line | side A (book, price, stake/100) | side B | implied sum | profit/100 |", "|---|---|---|---|---|---|---|"]
    for a in r["arbitrage"][:40]:
        x, y = a["legs"]
        L.append(f"| {a['game_id']} | {a['market']} {a['player'] or ''} | {a['line_key']} | {x['side']} {x['line']} {x['book']} {x['american']} USD {x['stake_per_100']} | "
                 f"{y['side']} {y['line']} {y['book']} {y['american']} USD {y['stake_per_100']} | {a['implied_sum']} | USD {a['profit_per_100']} |" + (" LIKELY STALE/OUTLIER QUOTE |" if a.get("suspect_stale_or_outlier") else ""))
    L += ["", f"## Cross-book mismatches ({len(r['mismatches'])}; first 60)", "", "| type | game | market | player | side | detail |", "|---|---|---|---|---|---|"]
    for m in r["mismatches"][:60]:
        if m["type"] == "line":
            det = f"gap {m['gap']} (thr {m['threshold']}): " + ", ".join(f"{b} {v['line']} ({v['american']})" for b, v in m["books"].items())
        else:
            det = f"{m['book']} fair {m['book_fair_p']} vs others {m['others_median_fair_p']} at {m['line']} ({m['gap_pp']:+.3f})"
        L.append(f"| {m['type']} | {m['game_id']} | {m['market']} | {m.get('player') or ''} | {m['side']} | {det} |")
    return "\n".join(L) + "\n"


def slips_md(o):
    L = [md_panel(), f"# Slip generator - {o['slate']} - {o['legs_requested']} legs", "", f"**{o['banner']}**", "",
         f"Generated {o['generated_et']} | as_of {o['as_of']} | inputs pulled {o['inputs_pulled_et']}" + (" | **EXAMPLE DATA (fixture), not real**" if o["example_data"] else ""), ""]
    if not o["slips"]:
        L.append(f"**No slip:** {o['no_slip_reason']}")
    for s in o["slips"]:
        lc = s["lessons_context"]
        hist = (f"{lc['hit']}/{lc['n']} (Wilson {lc['wilson95']}, through {lc['evidence_as_of']}; context only)" if "n" in lc else lc["historical"])
        L += [f"## {s['slip_id']} (SHADOW)", "",
              f"Hit rate: independent {s['hit_rate_independent']:.4f} | correlation-adjusted {s['hit_rate_correlated']:.4f} (se {s['copula_se']}) | "
              f"payout {s['payout_american_best_prices']:+d} at best prices | EV indep {s['ev_independent']:+.3f}, corr {s['ev_correlated']:+.3f}",
              f"Historical {lc['bucket']}-leg slips: {hist}", "",
              "| leg | rung | model p | no-vig fair | edge | best book/price | books | flags |", "|---|---|---|---|---|---|---|---|"]
        for l in s["legs"]:
            L.append(f"| {l['label']} | {l['rung']}: {l['rung_why']} | {l['p']} | {l['fair_p']} | {l['edge']:+.3f} ({l['edge_basis']}) | {l['best_book']} {l['best_american']} | "
                     + ", ".join(f"{b} {am}" for b, am in l["books"].items()) + f" | {'; '.join(l['flags'])} |")
        if s.get("stake"):
            st = s["stake"]
            L.append(f"\nStake ({st['mode']} Kelly, bankroll {st['bankroll']}): raw {st['raw_stake']}, cap {st['hard_cap']}, stake {st['stake']}{' (CAPPED)' if st['capped'] else ''}. {st['label']}")
        if s.get("rules_annotations"):
            ra = s["rules_annotations"]
            L.append(f"Correlated Leg Rules check (reference only): correlation tax ratio {ra['correlation_tax_ratio']}"
                     + ("".join(f"; {f}" for f in ra["flags"])))
        L += ["", f"Pre-mortem: {s['pre_mortem']}", ""]
    L += ["## Risk warnings", ""] + [f"- {w}" for w in o["risk_warnings"]]
    L += ["", f"## Excluded ({len(o['excluded'])})", "", "| leg | reasons |", "|---|---|"] + [f"| {e['label']} | {'; '.join(e['reasons'])} |" for e in o["excluded"]]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", action="store_true", help="print the Correlated Leg Rules panel and exit")
    ap.add_argument("--slate")
    ap.add_argument("--week", type=int)
    ap.add_argument("--board", nargs="+", help="direct_lines-format files instead of --week")
    ap.add_argument("--legs", type=int, choices=LEG_COUNTS, default=6)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--alt-mode", choices=("auto", "safe", "above", "main"), default="auto")
    ap.add_argument("--bankroll", type=float)
    ap.add_argument("--kelly", choices=("full", "half", "quarter", "eighth"), default="quarter")
    ap.add_argument("--kelly-fraction", type=float)
    ap.add_argument("--max-stake-pct", type=float, default=0.01)
    ap.add_argument("--max-stake", type=float)
    ap.add_argument("--market-report", action="store_true")
    ap.add_argument("--log-clv", help="append generated slips to this CLV log (JSONL)")
    ap.add_argument("--out", default=str(REPORTS))
    ap.add_argument("--stem")
    a = ap.parse_args(argv)
    print(terminal_box())
    if a.rules:
        return 0
    b = board.load_direct_lines(a.week, paths=a.board)
    out = guard(Path(a.out))
    out.mkdir(parents=True, exist_ok=True)
    if a.market_report:
        r = market_report(b["quotes"], b["files"])
        stem = a.stem or f"market_report_w{a.week}"
        (out / f"{stem}.json").write_text(json.dumps(r, indent=1, default=str))
        (out / f"{stem}.md").write_text(market_md(r))
        print(json.dumps({"two_way": r["two_way_markets"], "mismatches": len(r["mismatches"]), "arbs": len(r["arbitrage"]), "out": str(out / stem)}))
    if a.slate:
        slate = json.loads(Path(a.slate).read_text())
        o = generate(slate, b["quotes"], a.legs, top=a.top, mode=a.alt_mode, bankroll=a.bankroll, kelly_mode=a.kelly,
                     kelly_fraction=a.kelly_fraction, cap_pct=a.max_stake_pct, cap_abs=a.max_stake)
        o["board_files"] = b["files"]
        stem = a.stem or f"slips_{a.legs}leg"
        (out / f"{stem}.json").write_text(json.dumps(o, indent=1, default=str))
        (out / f"{stem}.md").write_text(slips_md(o))
        if a.log_clv:
            for s in o["slips"]:
                clv.log_slip(s, guard(Path(a.log_clv)), o["generated_et"])
        print(json.dumps({"slips": len(o["slips"]), "eligible": o["eligible_legs"], "excluded": len(o["excluded"]), "out": str(out / stem)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
