"""Tailored slip generator (projection-to-slip pipeline). SHADOW ONLY.

Writes to slip_construction/reports/ only (guarded); never to a production slip or app path.
Stakes are shadow units for comparing structures, not sizing advice.

  python -m slip_construction.generator --input slate.json
  python -m slip_construction.generator --breakout-board /path/board_data_vetted.json
  # correlation study hooks (see correlation.py):
  python -m slip_construction.generator --input slate.json --joint-fn mod:fn --conflicts-fn mod:fn

Normalized input schema (README): {"slate", "pulled_et", "source", "games": [{"game","total","spread","favorite"}],
 "candidates": [{"player","team","position","game","market","side","line","odds","median","p10","p25","p75","p90",
                 "p_hit","carry_share","alts":[{"line","odds","p_hit"}],"flags":[],"verdict"}]}
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
from pathlib import Path

from .common import (BANNED_MARKETS, REPORTS, RB_RUSH_MARKETS, UNKNOWN, dump, fnum, guard_output, implied,
                     now_et, provenance)
from .correlation import default_conflicts, default_joint_probability, load_hook

GEN = {
    "single_min_p": 0.62, "single_min_edge": 0.04,      # high-conviction singles
    "pair_min_p": 0.60, "pair_min_edge": 0.03,           # 2-leg pairs (each leg)
    "sgp_min_p": 0.58, "sgp_min_edge": 0.02,             # correlated 3-leg SGP (each leg, no filler)
    "ceiling_min_p": 0.25,                               # ceiling rung leg floor probability
    "rb_min_carry_share": 0.50,                          # Rico's rule
    "stake_units": {"single": 1.0, "pair": 0.5, "sgp3": 0.5, "ceiling": 0.25},
    "ceiling_stake_cap_units": 0.25,
    "max_singles": 5, "max_pairs": 3,
    "big_spread": 7.0, "high_total": 47.0, "low_total": 41.0,
    "exclude_flags_regex": r"(?i)questionable|doubtful|model-suspect|out\b",
    "exclude_verdict_regex": r"(?i)^cut",
}


# ---------------------------------------------------------------- probability
def p_from_quantiles(c: dict, line: float):
    """P(stat > line) by piecewise-linear CDF through the known quantiles. None if under 2 points."""
    pts = [(q, c.get(k)) for q, k in ((0.10, "p10"), (0.25, "p25"), (0.50, "median"), (0.75, "p75"), (0.90, "p90"))
           if c.get(k) is not None]
    if len(pts) < 2:
        return None
    pts.sort(key=lambda t: t[1])
    if line <= pts[0][1]:
        cdf = pts[0][0] * (line / pts[0][1]) if pts[0][1] > 0 else pts[0][0]
    elif line >= pts[-1][1]:
        return None  # beyond the known tail: unknown, not extrapolated
    else:
        for (q1, v1), (q2, v2) in zip(pts, pts[1:]):
            if v1 <= line <= v2:
                cdf = q1 + (q2 - q1) * ((line - v1) / (v2 - v1) if v2 > v1 else 0)
                break
    return max(0.0, min(1.0, 1 - cdf))


def rung_p(c: dict, line: float, given):
    if given is not None:
        return given, "given"
    p = p_from_quantiles(c, line)
    if p is None:
        return None, UNKNOWN
    return (p if c.get("side", "over") != "under" else 1 - p), "interpolated_from_quantiles"


# ---------------------------------------------------------------- script
def script_alignment(c: dict, g: dict) -> tuple:
    score, why = 0, []
    total, spread, fav = g.get("total"), g.get("spread"), g.get("favorite")
    pos, mkt, side = c.get("position"), c.get("market"), c.get("side", "over")
    if spread is not None and fav:
        is_fav = c.get("team") == fav
        if abs(spread) >= 3 and pos == "RB" and mkt in RB_RUSH_MARKETS and side == "over":
            if is_fav:
                score += 1; why.append(f"favorite by {abs(spread)}: lead script feeds RB carries")
            elif abs(spread) >= GEN["big_spread"]:
                score -= 1; why.append(f"underdog by {abs(spread)}: trailing script cuts RB carries")
        if abs(spread) >= 3 and pos in ("WR", "TE") and mkt in ("rec_yds", "receptions") and side == "over" and not is_fav:
            score += 1; why.append(f"underdog by {abs(spread)}: trailing script adds pass volume")
    else:
        why.append("favorite side unknown: spread script not applied")
    if total is not None:
        if total >= GEN["high_total"] and side == "over":
            score += 1; why.append(f"total {total} >= {GEN['high_total']}: scoring script supports overs")
        elif total <= GEN["low_total"] and side == "over" and mkt in ("rec_yds", "rush_yds", "rush_rec_yds"):
            score -= 1; why.append(f"total {total} <= {GEN['low_total']}: low-scoring script works against yardage overs")
    else:
        why.append("total unknown")
    return max(-1, min(1, score)), why


# ---------------------------------------------------------------- filter
def evaluate(c: dict, g: dict) -> dict:
    """Returns {'ok': bool, 'reason', 'rungs': [...], 'align', 'why'}."""
    mkt = (c.get("market") or "").lower()
    if mkt in BANNED_MARKETS:
        return {"ok": False, "reason": f"banned market ({mkt}): passing yards / Pts+Reb never go on slips"}
    if c.get("position") == "RB" and mkt in RB_RUSH_MARKETS:
        cs = c.get("carry_share")
        if cs is None:
            return {"ok": False, "reason": "RB carry share unknown (rule needs >= 50%)"}
        if cs < GEN["rb_min_carry_share"]:
            return {"ok": False, "reason": f"RB carry share {cs:.0%} < 50%"}
    if c.get("verdict") and re.search(GEN["exclude_verdict_regex"], c["verdict"]):
        return {"ok": False, "reason": f"vet verdict: {c['verdict']}"}
    bad = [f for f in c.get("flags", []) if re.search(GEN["exclude_flags_regex"], f)]
    if bad:
        return {"ok": False, "reason": "flag: " + "; ".join(bad)}
    align, why = script_alignment(c, g)
    if align < 0:
        return {"ok": False, "reason": "game-script conflict: " + "; ".join(w for w in why if "against" in w or "cuts" in w),
                "align": align, "why": why}
    rungs = []
    for r in [{"line": c.get("line"), "odds": c.get("odds"), "p_hit": c.get("p_hit"), "kind": "main"}] + \
             [{**a, "kind": "alt"} for a in c.get("alts", [])]:
        line = fnum(r.get("line"))
        if line is None:
            continue
        p, basis = rung_p(c, line, fnum(r.get("p_hit")))
        be = implied(r.get("odds"))
        rungs.append({"line": line, "odds": r.get("odds"), "kind": r["kind"], "p": p, "p_basis": basis,
                      "break_even": be, "edge": (p - be) if (p is not None and be is not None) else None})
    rungs = [r for r in rungs if r["p"] is not None]
    if not rungs:
        return {"ok": False, "reason": "no rung with a model probability", "align": align, "why": why}
    return {"ok": True, "rungs": rungs, "align": align, "why": why}


def best_rung(ev: dict, min_p: float, min_edge: float, prefer="floor"):
    ok = [r for r in ev["rungs"] if r["p"] >= min_p and r["edge"] is not None and r["edge"] >= min_edge]
    if not ok:
        return None
    return max(ok, key=lambda r: (r["edge"], r["p"])) if prefer == "edge" else max(ok, key=lambda r: (r["p"], r["edge"]))


def leg_view(c: dict, r: dict, ev: dict) -> dict:
    return {"player": c["player"], "team": c.get("team"), "position": c.get("position"), "game": c.get("game"),
            "market": c["market"], "side": c.get("side", "over"), "line": r["line"], "odds": r["odds"],
            "rung_kind": r["kind"], "median": c.get("median"), "p_hit": round(r["p"], 3), "p_basis": r["p_basis"],
            "break_even": None if r["break_even"] is None else round(r["break_even"], 3),
            "edge": None if r["edge"] is None else round(r["edge"], 3), "script": ev["why"], "align": ev["align"]}


# ---------------------------------------------------------------- build
def build(slate: dict, joint_fn=default_joint_probability, conflicts_fn=default_conflicts) -> dict:
    games = {g["game"]: g for g in slate.get("games", [])}
    excluded, evals = [], []
    for c in slate["candidates"]:
        g = games.get(c.get("game"), {})
        ev = evaluate(c, g)
        if not ev["ok"]:
            excluded.append({"player": c.get("player"), "market": c.get("market"), "line": c.get("line"), "reason": ev["reason"]})
            continue
        evals.append((c, ev))
    used, slips = set(), []

    def mk(kind, legs, label=None):
        ctx = {"slate": slate.get("slate")}
        bad = conflicts_fn(legs, ctx)
        if bad:
            return None, bad
        p, note = joint_fn(legs, ctx)
        stake = GEN["stake_units"][kind]
        if kind == "ceiling":
            stake = min(stake, GEN["ceiling_stake_cap_units"])
        return {"type": kind, "label": label, "legs": legs, "combined_p": round(p, 4), "correlation_note": note,
                "stake_units_shadow": stake}, []

    # 1. singles at conservative floor rungs, aligned or neutral script
    singles = []
    for c, ev in evals:
        r = best_rung(ev, GEN["single_min_p"], GEN["single_min_edge"])
        if r:
            singles.append(leg_view(c, r, ev))
    singles.sort(key=lambda l: (-l["align"], -l["p_hit"]))
    for l in singles[:GEN["max_singles"]]:
        s, _ = mk("single", [l], "HIGH-CONVICTION SINGLE")
        slips.append(s); used.add((l["player"], l["market"]))
    for l in singles[GEN["max_singles"]:]:
        excluded.append({"player": l["player"], "market": l["market"], "line": l["line"], "reason": "qualified single but below the top-N cut"})
    # 2-leg pairs
    pair_legs = []
    for c, ev in evals:
        r = best_rung(ev, GEN["pair_min_p"], GEN["pair_min_edge"])
        if r:
            pair_legs.append(leg_view(c, r, ev))
    pairs = []
    for a, b in itertools.combinations(pair_legs, 2):
        s, bad = mk("pair", [a, b], "2-LEG PAIR")
        if s:
            pairs.append(s)
    pairs.sort(key=lambda s: -s["combined_p"])
    slips += pairs[:GEN["max_pairs"]]
    # 3. correlated 3-leg SGP: same game, every leg aligned (+1) or neutral, each leg clears sgp bars
    best3 = None
    by_game = {}
    for c, ev in evals:
        r = best_rung(ev, GEN["sgp_min_p"], GEN["sgp_min_edge"])
        if r:
            by_game.setdefault(c.get("game"), []).append(leg_view(c, r, ev))
    for g, legs in by_game.items():
        for trio in itertools.combinations(legs, 3):
            s, bad = mk("sgp3", list(trio), "CORRELATED 3-LEG SGP")
            if s and (best3 is None or s["combined_p"] > best3["combined_p"]):
                best3 = s
    if best3:
        slips.append(best3)
    # 4. optional ceiling SGP: highest alt rung per leg with p >= ceiling_min_p, same game, capped stake
    bestc = None
    for g, legs in by_game.items():
        ceil = []
        for c, ev in evals:
            if c.get("game") != g:
                continue
            alts = [r for r in ev["rungs"] if r["kind"] == "alt" and r["p"] >= GEN["ceiling_min_p"]]
            if alts:
                ceil.append(leg_view(c, max(alts, key=lambda r: r["line"]), ev))
        for trio in itertools.combinations(ceil, min(3, len(ceil))) if len(ceil) >= 2 else []:
            s, bad = mk("ceiling", list(trio), "HIGH VARIANCE - CEILING SGP (capped stake)")
            if s and (bestc is None or s["combined_p"] > bestc["combined_p"]):
                bestc = s
    if bestc:
        slips.append(bestc)
    inslip = {(l["player"], l["market"]) for s in slips for l in s["legs"]}
    for c, ev in evals:
        if (c["player"], c["market"]) not in inslip:
            top = max(ev["rungs"], key=lambda r: r["p"])
            why = f"no rung cleared the leg bars (best p {top['p']:.3f}, edge " + \
                  (f"{top['edge']:+.3f}" if top["edge"] is not None else "unknown: no price") + ")"
            excluded.append({"player": c["player"], "market": c["market"], "line": c.get("line"), "reason": why})
    return {"mode": "SHADOW ONLY - not a bet, not for any app or production slip", "projection_ready": False,
            "generated_et": now_et(), "slate": slate.get("slate"), "inputs_pulled_et": slate.get("pulled_et", UNKNOWN),
            "source": slate.get("source", UNKNOWN), "thresholds": GEN, "slips": slips, "excluded": excluded}


# ---------------------------------------------------------------- adapters
MKT = {"rush yds": "rush_yds", "rec yds": "rec_yds", "receptions": "receptions", "pass yds": "pass_yds",
       "rush+rec yds": "rush_rec_yds"}


def from_breakout_board(path: Path) -> dict:
    """Blitz's breakout-board JSON -> normalized slate. p_hit = mean(MC, GR) (Bias does not count, per board).
    Spread sign in the board is ambiguous, so favorite = unknown (spread script not applied)."""
    data = json.loads(Path(path).read_text())
    games, cands = [], []
    for g in data:
        env = g.get("env", {})
        games.append({"game": g["g"], "total": fnum(env.get("tot")), "spread": fnum(env.get("sp")), "favorite": None,
                      "kickoff": g.get("ko")})
        for c in g["cards"]:
            pl, pb = c.get("pl") or {}, c.get("pb") or {}
            p = (pl["mc"] + pl["gr"]) / 2 if "mc" in pl and "gr" in pl else None
            pbo = (pb["mc"] + pb["gr"]) / 2 if "mc" in pb and "gr" in pb else None
            cs = None
            for t in (c.get("why") or []) + [c.get("g6") or ""]:
                m = re.search(r"(\d+(?:\.\d+)?)% of RB carries|carry share (\d+(?:\.\d+)?)%", t)
                if m:
                    cs = float(m.group(1) or m.group(2)) / 100
                    break
            fd = c.get("fd") or [None, None]
            cands.append({"player": c["p"], "team": c.get("t"), "position": c.get("pos"), "game": c["g"],
                          "market": MKT.get((c.get("m") or "").lower(), (c.get("m") or UNKNOWN).lower()), "side": "over",
                          "line": fd[0] if fd[0] is not None else c.get("line"), "odds": fd[1], "median": c.get("proj"),
                          "p_hit": p, "carry_share": cs, "flags": c.get("flags", []), "verdict": c.get("verdict"),
                          "alts": ([{"line": c["bo"], "odds": None, "p_hit": pbo}] if c.get("bo") and pbo is not None else [])})
    return {"slate": f"breakout board {Path(path).name}", "pulled_et": "FD/DK/Pinnacle lines 6:42 AM ET Dec 11 (per Blitz)",
            "source": provenance(Path(path), len(cands)), "games": games, "candidates": cands}


def to_markdown(out: dict) -> str:
    L = [f"# Tailored slips — {out['slate']}", "", f"**{out['mode']}** · projection_ready=false · generated {out['generated_et']}",
         f"Inputs pulled: {out['inputs_pulled_et']}", ""]
    src = out["source"]
    if isinstance(src, dict):
        L.append(f"Source: {src.get('path')} (sha256 {src.get('sha256', '')[:12]}, rows {src.get('rows')})")
    if not out["slips"]:
        L += ["", "**No slip passes every bar on this slate.**"]
    for i, s in enumerate(out["slips"], 1):
        L += ["", f"## {i}. {s['label']}  — combined p {s['combined_p']:.3f}, shadow stake {s['stake_units_shadow']}u",
              f"Correlation: {s['correlation_note']}", "",
              "| leg | line (kind) | odds | model median | leg p (basis) | break-even | edge | script |", "|---|---|---|---|---|---|---|---|"]
        for l in s["legs"]:
            L.append(f"| {l['player']} {l['market']} {l['side']} | {l['line']} ({l['rung_kind']}) | {l['odds'] if l['odds'] is not None else UNKNOWN} | "
                     f"{l['median'] if l['median'] is not None else UNKNOWN} | {l['p_hit']} ({l['p_basis']}) | "
                     f"{l['break_even'] if l['break_even'] is not None else UNKNOWN} | {l['edge'] if l['edge'] is not None else UNKNOWN} | {'; '.join(l['script'])} |")
    L += ["", "## Excluded legs", "| player | market | line | reason |", "|---|---|---|---|"]
    for e in out["excluded"]:
        L.append(f"| {e['player']} | {e['market']} | {e['line']} | {e['reason']} |")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--input")
    src.add_argument("--breakout-board")
    ap.add_argument("--joint-fn")
    ap.add_argument("--conflicts-fn")
    ap.add_argument("--out", default=str(REPORTS / "generated"))
    ap.add_argument("--stem", default="tailored_slips")
    a = ap.parse_args(argv)
    slate = json.loads(Path(a.input).read_text()) if a.input else from_breakout_board(Path(a.breakout_board))
    out = build(slate, load_hook(a.joint_fn, default_joint_probability), load_hook(a.conflicts_fn, default_conflicts))
    d = guard_output(Path(a.out))
    dump(d / f"{a.stem}.json", out)
    (d / f"{a.stem}.md").write_text(to_markdown(out))
    print(json.dumps({"slips": len(out["slips"]), "excluded": len(out["excluded"]), "out": str(d)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
