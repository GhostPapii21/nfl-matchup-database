"""Slip audit & loss-diagnosis engine (shadow / report-only).

Ingests settled slips, classifies every lost slip into error buckets, and writes the
Slip Construction vs Projection Accuracy Report (markdown + JSON).

Thresholds are documented in THRESHOLDS and in README.md. Missing data stays 'unknown'.

  python -m slip_construction.audit                 # default real sources, writes reports/
  python -m slip_construction.audit --slips my.json # normalized slips file (see README schema)
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from .common import (PKG, REPORTS, ROOT, TD_MARKETS, UNKNOWN, dump, fnum, guard_output, now_et,
                     provenance, rate)

THRESHOLDS = {
    # leg-level: rung vs model median, side-adjusted (over: line/median, under: median/line)
    "over_reach_ratio": 1.00,          # missed leg whose rung sat above the model median => over-reach
    "over_reach_p": 0.50,              # or model win prob below 50% (used for TD/no-median legs)
    # cushion buckets (side-adjusted ratio) when no projection quantiles exist
    "cushion_floor_max_ratio": 0.85,   # rung <= 85% of median => floor
    "cushion_ceiling_min_ratio": 1.10, # rung > 110% of median => ceiling reach; between => median
    # slip-level
    "leg_bloat_min_legs": 5,           # 5+ legs ...
    "leg_bloat_max_misses": 2,         # ... lost by 1-2 legs ...
    "leg_bloat_low_conviction_p": 0.60,# ... each miss had model p < 0.60 (unknown p => candidate only)
    "redundant_min_slips": 2,          # same missed leg (date, player, market, rung, side) on 2+ slips
    "script_big_spread": 7.0,          # underdog RB rush over with spread >= 7 conflicts with script
    "under_cushion_vs_total": 7.0,     # a game-under rung 7+ pts above the market total is a cushion leg, not a script conflict
    "player_market_min_slips": 3,      # same player+market (any rung) missed on 3+ slips => redundant_exposure
}
STRUCTURAL = ["over_reach_vs_projection", "game_script_conflict", "leg_bloat", "redundant_exposure"]
BUCKETS = STRUCTURAL + ["projection_miss"]
LEG_COUNT_BUCKETS = ["1", "2", "3", "4", "5+"]
SETTLED = {"won", "lost"}

RICO = ROOT / "rico_slips"
DEFAULT_SOURCES = {
    "dec06_graded": RICO / "out" / "legs_graded.csv",
    "history_legs": RICO / "out" / "history_legs_all.csv",
    "history_board_tickets": RICO / "data" / "history_board_tickets.csv",
    "history_tickets": RICO / "data" / "history_tickets.csv",
    "research_slips_glob": ROOT / "grading" / "results",
    "normalized_glob": PKG / "data",   # settled_*.json in the normalized schema (README)
}


# ---------------------------------------------------------------- ingest
def _res(x: str) -> str:
    x = (x or "").strip().lower()
    return {"hit": "hit", "win": "hit", "won": "hit", "miss": "miss", "loss": "miss", "lost": "miss",
            "push": "push", "void_injury": "void", "void": "void"}.get(x, UNKNOWN)


def _leg(**k) -> dict:
    base = dict(player=UNKNOWN, team=UNKNOWN, game=UNKNOWN, market=UNKNOWN, side=UNKNOWN, threshold=None,
                leg_odds=None, result=UNKNOWN, actual=None, median=None, p_hit=None, p25=None, p75=None,
                main_line=None, spread=None, total=None, underdog=None, position=UNKNOWN)
    base.update(k)
    return base


def _slip_status(declared: str, legs: list) -> tuple:
    d = (declared or "").strip().lower()
    if d in ("won", "cashed", "win"):
        return "won", "declared"
    if d in ("lost", "loss"):
        return "lost", "declared"
    if d == "cashed_out":
        return "cashed_out", "declared"
    if any(l["result"] == "miss" for l in legs):
        return "lost", f"derived_from_legs(declared={d or UNKNOWN})"
    return UNKNOWN, f"declared={d or UNKNOWN}"


def load_dec06(path: Path) -> list:
    rows = list(csv.DictReader(open(path)))
    by = defaultdict(list)
    for r in rows:
        by[r["slip_id"]].append(r)
    slips = []
    for sid, rs in by.items():
        legs = []
        for r in rs:
            legs.append(_leg(player=r["player"] or UNKNOWN, team=r["team"] or UNKNOWN, game=r["game"] or UNKNOWN,
                             market=r["market"] or UNKNOWN, side=r["side"] or UNKNOWN, threshold=fnum(r["line"]),
                             leg_odds=fnum(r["leg_odds"]) or fnum(r["fd_pregame_price"]), result=_res(r["result"]),
                             actual=fnum(r["actual"]), median=fnum(r["engine_median"]), p_hit=fnum(r["our_p"]),
                             main_line=fnum(r["fd_main_line"])))
        r0 = rs[0]
        status, how = _slip_status(r0["slip_status"], legs)
        slips.append(dict(slip_id=f"2026-12-06:{sid}", source="dec06_graded", date="2026-12-06",
                          legs_declared=int(r0["slip_legs"]) if r0["slip_legs"] else None, legs=legs,
                          odds=fnum(r0["slip_odds"]), stake=fnum(r0["stake"]),
                          boost=("bet_protect" if r0["bet_protect"] == "yes" else None),
                          timing=r0["timing"] or UNKNOWN, status=status, status_basis=how))
    return slips


def load_history(legs_path: Path, ticket_paths: list) -> list:
    """Board/postmortem/screenshot tickets (Sep 25 - Nov 30). No model projections exist for these legs."""
    tickets = {}
    for p in ticket_paths:
        for r in csv.DictReader(open(p)):
            tickets[r["ticket"]] = r
    legs_by = defaultdict(list)
    for r in csv.DictReader(open(legs_path)):
        if r["source"] == "slips_12-06" or r["sport"] != "NFL":
            continue
        for t in (r["ticket"] or "").split(";"):
            t = t.strip()
            if t:
                txt = f" {(r['player'] or '').lower()} "
                legs_by[t].append(_leg(player=r["player"] or UNKNOWN, game=r["game"] or UNKNOWN,
                                       market=r["market"] or UNKNOWN,
                                       side=("under" if " under " in txt or r["market"] == "game_under" else "over"),
                                       threshold=fnum(r["threshold"]), leg_odds=fnum(r["odds"]),
                                       result=_res(r["result"]), actual=fnum(r["actual"])))
    slips = []
    for tid, t in tickets.items():
        if t.get("sport") and t["sport"] != "NFL":
            continue
        legs = legs_by.get(tid, [])
        status, how = _slip_status(t["status"], legs)
        slips.append(dict(slip_id=f"{t['date']}:{tid}", source=f"history:{t['source']}", date=t["date"],
                          legs_declared=int(float(t["legs"])) if t["legs"] else None, legs=legs,
                          odds=fnum(t["odds"]), stake=fnum(t["stake"]), boost=None,
                          timing=t.get("timing") or UNKNOWN, status=status, status_basis=how))
    return slips


def load_research_slips(results_dir: Path) -> tuple:
    slips, used = [], []
    for p in sorted(results_dir.glob("*.research.jsonl")):
        hit = False
        for line in open(p):
            d = json.loads(line)
            if d.get("kind") != "report_slip":
                continue
            hit = True
            legs = [_leg(player=l.get("leg", UNKNOWN), game=d["game_id"], result=_res(str(l.get("result"))),
                         actual=fnum(l.get("actual"))) for l in d.get("legs", [])]
            declared = {"win": "won", "loss": "lost"}.get(d.get("result"), "")
            status, how = _slip_status(declared, legs)
            price = str(d.get("price", "")).split()[0] if d.get("price") else None
            slips.append(dict(slip_id=f"{d['game_id']}:{d.get('slip')}", source="grading_report_slip",
                              date=(d.get("kickoff_utc") or UNKNOWN)[:10],
                              legs_declared=d.get("legs_listed") if d.get("complete_leg_list") else None,
                              legs=legs, odds=fnum(price), stake=fnum(d.get("stake_usd")),
                              boost=("boost" if "boost" in str(d.get("price", "")) else None),
                              timing="pregame", status=status, status_basis=how))
        if hit:
            used.append(p)
    return slips, used


def load_normalized(path: Path) -> list:
    doc = json.loads(Path(path).read_text())
    out = []
    for s in doc["slips"]:
        legs = [_leg(**dict(l)) for l in s["legs"]]
        status, how = _slip_status(s.get("status", ""), legs)
        out.append({**s, "legs": legs, "status": status, "status_basis": how})
    return out


# ---------------------------------------------------------------- classify
def side_ratio(leg: dict):
    """Rung relative to model median, >1 = reaching past the projection on the bet side."""
    m, t = leg.get("median"), leg.get("threshold")
    if m is None or t is None or m <= 0 or t <= 0 or leg.get("market") in TD_MARKETS:
        return None
    return t / m if leg.get("side") != "under" else m / t


def cushion(leg: dict) -> str:
    t, side = leg.get("threshold"), leg.get("side")
    p25, p75 = leg.get("p25"), leg.get("p75")
    if t is not None and p25 is not None and p75 is not None:
        lo, hi = (p25, p75) if side != "under" else (-p75, -p25)
        x = t if side != "under" else -t
        return "floor" if x <= lo else ("ceiling" if x >= hi else "median")
    r = side_ratio(leg)
    if r is None:
        return UNKNOWN
    if r <= THRESHOLDS["cushion_floor_max_ratio"]:
        return "floor"
    return "ceiling" if r > THRESHOLDS["cushion_ceiling_min_ratio"] else "median"


def leg_bucket(leg: dict) -> str:
    """For a missed leg: over_reach_vs_projection, projection_miss, or unknown (no projection)."""
    r = side_ratio(leg)
    if r is not None:
        return "over_reach_vs_projection" if r > THRESHOLDS["over_reach_ratio"] else "projection_miss"
    p = leg.get("p_hit")
    if p is not None:
        return "over_reach_vs_projection" if p < THRESHOLDS["over_reach_p"] else "projection_miss"
    return UNKNOWN


def pkey(leg: dict) -> str:
    return leg.get("player_resolved") or leg["player"]


def leg_key(slip: dict, leg: dict) -> tuple:
    return (slip["date"], pkey(leg), leg["market"], leg["threshold"], leg["side"])


def pm_key(slip: dict, leg: dict) -> tuple:
    return (slip["date"], pkey(leg), leg["market"])


def script_conflicts(legs: list) -> list:
    out = []
    games = defaultdict(list)
    for l in legs:
        games[l["game"]].append(l)
    for g, ls in games.items():
        if g == UNKNOWN:
            continue
        under = any(l["market"] in ("game_under", "total") and l["side"] == "under" and not (
            l.get("total") is not None and l.get("threshold") is not None
            and l["threshold"] - l["total"] >= THRESHOLDS["under_cushion_vs_total"]) for l in ls)
        overs = [l for l in ls if l["side"] == "over" and l["market"] not in ("game_under", "total")]
        if under and len(overs) >= 2:
            out.append(f"{g}: game-total under stacked with {len(overs)} player overs")
        rb_teams = {l["team"] for l in ls if l["market"] == "rush_yds" and l["side"] == "over" and l["team"] != UNKNOWN}
        if len(rb_teams) >= 2:
            out.append(f"{g}: rushing overs on both teams")
    for l in legs:
        if l.get("underdog") is True and l["market"] == "rush_yds" and l["side"] == "over" \
                and l.get("spread") is not None and abs(l["spread"]) >= THRESHOLDS["script_big_spread"]:
            out.append(f"{l['player']}: underdog RB rush over with spread {l['spread']}")
    return out


def classify(slips: list) -> list:
    exposure, pm_miss = Counter(), defaultdict(set)
    for s in slips:
        for k in {leg_key(s, l) for l in s["legs"]}:
            exposure[k] += 1
        for l in s["legs"]:
            if l["result"] == "miss" and s["status"] == "lost":
                pm_miss[pm_key(s, l)].add(s["slip_id"])
    records = []
    for s in slips:
        rec = {k: s.get(k) for k in ("slip_id", "source", "date", "status", "status_basis", "odds", "boost", "timing")}
        legs = s["legs"]
        n_decl = s.get("legs_declared")
        n_known = len(legs)
        n = n_decl or (n_known if n_known else None)
        complete = bool(n_decl) and n_known >= n_decl and all(l["result"] != UNKNOWN for l in legs)
        misses = [l for l in legs if l["result"] == "miss"]
        rec.update(legs_n=n, legs_known=n_known, complete_leg_list=complete,
                   misses_known=len(misses), buckets=[], primary=None, evidence={})
        if s["status"] != "lost":
            records.append(rec)
            continue
        attrib = Counter()
        lb = [leg_bucket(l) for l in misses]
        for b in lb:
            if b != UNKNOWN:
                attrib[b] += 1
        rec["evidence"]["missed_legs"] = [dict(player=l["player"], market=l["market"], threshold=l["threshold"],
                                               side=l["side"], actual=l["actual"], median=l["median"],
                                               p_hit=l["p_hit"], leg_bucket=b) for l, b in zip(misses, lb)]
        conf = script_conflicts(legs)
        if conf:
            attrib["game_script_conflict"] += len(misses) or 1
            rec["evidence"]["script_conflicts"] = conf
        if n and n >= THRESHOLDS["leg_bloat_min_legs"] and complete and 1 <= len(misses) <= THRESHOLDS["leg_bloat_max_misses"]:
            ps = [l["p_hit"] for l in misses]
            if all(p is not None and p < THRESHOLDS["leg_bloat_low_conviction_p"] for p in ps):
                attrib["leg_bloat"] += len(misses)
            else:
                rec["evidence"]["leg_bloat_candidate"] = "5+ legs lost by 1-2 legs; miss conviction unknown or >= 0.60"
        red = [l for l in misses if exposure[leg_key(s, l)] >= THRESHOLDS["redundant_min_slips"]
               or len(pm_miss[pm_key(s, l)]) >= THRESHOLDS["player_market_min_slips"]]
        if red:
            attrib["redundant_exposure"] += len(red)
            rec["evidence"]["redundant_legs"] = [
                f"{pkey(l)} {l['market']} {l['threshold']}: same rung on {exposure[leg_key(s, l)]} slips; "
                f"player+market missed on {len(pm_miss[pm_key(s, l)])} lost slips" for l in red]
        rec["buckets"] = [b for b in BUCKETS if attrib[b]]
        rec["projection_coverage_complete"] = bool(misses) and all(b != UNKNOWN for b in lb)
        if not rec["projection_coverage_complete"]:
            # Without a projection on every missed leg we cannot say structure vs projection; labels stay as evidence.
            rec["primary"] = "insufficient_projection_data"
        elif attrib:
            top = max(attrib.values())
            rec["primary"] = next(b for b in BUCKETS if attrib[b] == top)  # ties -> structural first
        else:
            rec["primary"] = "insufficient_projection_data"
        records.append(rec)
    return records


# ---------------------------------------------------------------- report
def leg_count_bucket(n) -> str:
    if not n:
        return UNKNOWN
    return str(n) if n <= 4 else "5+"


def build_report(slips: list, records: list, sources: list) -> dict:
    lost = [r for r in records if r["status"] == "lost"]
    classified = [r for r in lost if r["primary"] not in (None, "insufficient_projection_data")]
    structural = [r for r in classified if r["primary"] in STRUCTURAL]
    by_lc = {}
    for b in LEG_COUNT_BUCKETS + [UNKNOWN]:
        rs = [r for r in records if leg_count_bucket(r["legs_n"]) == b and r["status"] in SETTLED]
        by_lc[b] = rate(sum(r["status"] == "won" for r in rs), len(rs))
    cush = defaultdict(lambda: [0, 0])
    for s in slips:
        grp = "pregame" if s.get("timing") == "pregame" else "live_or_unknown_timing"
        for l in s["legs"]:
            if l["result"] in ("hit", "miss"):
                c = f"{grp}:{cushion(l)}"
                cush[c][1] += 1
                cush[c][0] += l["result"] == "hit"
    status = Counter(r["status"] for r in records)
    return {
        "title": "Slip Construction vs Projection Accuracy Report",
        "mode": "SHADOW / REPORT ONLY", "projection_ready": False,
        "generated_et": now_et(), "thresholds": THRESHOLDS, "sources": sources,
        "slips": {"n": len(records), "by_status": dict(status)},
        "losses": {
            "lost_n": len(lost), "classified_n": len(classified),
            "insufficient_projection_data_n": len(lost) - len(classified),
            "structure_share": rate(len(structural), len(classified)),
            "projection_share": rate(len(classified) - len(structural), len(classified)),
            "primary_counts": dict(Counter(r["primary"] for r in lost)),
            "multilabel_counts": {b: sum(b in r["buckets"] for r in lost) for b in BUCKETS},
            "leg_bloat_candidates_n": sum("leg_bloat_candidate" in r["evidence"] for r in lost),
        },
        "redundant_exposure_detail": sorted({e for r in lost for e in r["evidence"].get("redundant_legs", [])}),
        "rule_violations": [{"slip_id": s["slip_id"], "flags": s["rule_flags"]} for s in slips if s.get("rule_flags")],
        "hit_rate_by_leg_count": by_lc,
        "leg_hit_rate_by_cushion": {k: rate(v[0], v[1]) for k, v in sorted(cush.items())},
        "notes": [
            "Slip rates are wins / settled slips (won+lost). cashed_out and unknown are excluded and counted in by_status.",
            "Structure vs projection share uses only lost slips with model projection data; the rest are unclassified.",
            "Cushion needs a model median (or p25/p75); legs without one are 'unknown'. Live legs are split out because the pregame median does not describe a rung picked mid-game.",
            "A lost slip gets a structure/projection primary only when every missed leg has a model projection; otherwise primary = insufficient_projection_data and any structural labels stay as evidence.",
            "The same leg listed on several tickets is counted once per ticket in leg-cushion rates.",
            "Every bucket is small; read the Wilson 95% range, not the point.",
        ],
    }


def _fmt(r: dict) -> str:
    if r["n"] == 0:
        return "unknown (n=0)"
    lo, hi = r["wilson95"]
    return f"{r['hit']}/{r['n']} = {r['rate']:.1%} (95%: {lo:.0%}-{hi:.0%})"


def to_markdown(rep: dict) -> str:
    L = [f"# {rep['title']}", "", f"**{rep['mode']}** · projection_ready=false · generated {rep['generated_et']}", "",
         "## Sources", "| path | rows | last commit (ET) | sha256 |", "|---|---|---|---|"]
    for s in rep["sources"]:
        L.append(f"| {s['path']} | {s.get('rows') if s.get('rows') is not None else UNKNOWN} | {s['committed_et']} | {s['sha256'][:12]} |")
    lo = rep["losses"]
    L += ["", "## Losses: structure vs projection",
          f"- Slips: n={rep['slips']['n']}; by status: {rep['slips']['by_status']}",
          f"- Lost slips: n={lo['lost_n']}; classified (projection on every missed leg): n={lo['classified_n']}; "
          f"insufficient projection data: n={lo['insufficient_projection_data_n']}",
          f"- Structure-caused (primary bucket structural): {_fmt(lo['structure_share'])}",
          f"- Projection-caused (primary = projection_miss): {_fmt(lo['projection_share'])}",
          f"- Leg-bloat candidates (5+ legs lost by 1-2 legs, conviction unknown): n={lo['leg_bloat_candidates_n']}",
          "", "| bucket | primary (n) | any label (n) |", "|---|---|---|"]
    for b in BUCKETS + ["insufficient_projection_data"]:
        L.append(f"| {b} | {lo['primary_counts'].get(b, 0)} | {lo['multilabel_counts'].get(b, '-')} |")
    if rep.get("redundant_exposure_detail"):
        L += ["", "## Redundant exposure (missed legs repeated across slips)"] + [f"- {e}" for e in rep["redundant_exposure_detail"]]
    if rep.get("rule_violations"):
        L += ["", "## Slip-rule violations"] + [f"- {v['slip_id']}: {', '.join(v['flags'])}" for v in rep["rule_violations"]]
    L += ["", "## Slip hit rate by leg count", "| legs | won/settled |", "|---|---|"]
    for k, v in rep["hit_rate_by_leg_count"].items():
        L.append(f"| {k} | {_fmt(v)} |")
    L += ["", "## Leg hit rate by alt-line cushion", "| cushion | hit/graded |", "|---|---|"]
    for k, v in rep["leg_hit_rate_by_cushion"].items():
        L.append(f"| {k} | {_fmt(v)} |")
    L += ["", "## Thresholds", "~~~json", json.dumps(rep["thresholds"], indent=1), "~~~", "", "## Notes"]
    L += [f"- {n}" for n in rep["notes"]]
    return "\n".join(L) + "\n"


def default_slips():
    S = DEFAULT_SOURCES
    slips = load_dec06(S["dec06_graded"])
    slips += load_history(S["history_legs"], [S["history_board_tickets"], S["history_tickets"]])
    rs, used = load_research_slips(S["research_slips_glob"])
    slips += rs
    norm = sorted(S["normalized_glob"].glob("settled_*.json")) if S["normalized_glob"].exists() else []
    for p in norm:
        slips += load_normalized(p)
    srcs = [provenance(S[k], sum(1 for _ in open(S[k])) - 1) for k in
            ("dec06_graded", "history_legs", "history_board_tickets", "history_tickets")]
    srcs += [provenance(p, None) for p in used]
    for p in norm:
        d = json.loads(p.read_text())
        srcs.append({**provenance(p, len(d["slips"])), "origin": d.get("source", UNKNOWN)})
    return slips, srcs


def run(slips_path=None, out_dir: Path = REPORTS, stem="slip_audit") -> dict:
    if slips_path:
        slips = load_normalized(Path(slips_path))
        srcs = [provenance(Path(slips_path), len(slips))]
    else:
        slips, srcs = default_slips()
    recs = classify(slips)
    rep = build_report(slips, recs, srcs)
    out_dir = guard_output(Path(out_dir))
    dump(out_dir / f"{stem}.json", rep)
    dump(out_dir / f"{stem}_records.json", {"generated_et": rep["generated_et"], "records": recs})
    (out_dir / f"{stem}.md").write_text(to_markdown(rep))
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slips", help="normalized slips JSON (default: repo's settled-slip sources)")
    ap.add_argument("--out", default=str(REPORTS))
    ap.add_argument("--stem", default="slip_audit")
    a = ap.parse_args(argv)
    rep = run(a.slips, Path(a.out), a.stem)
    lo = rep["losses"]
    print(json.dumps({"slips": rep["slips"], "lost": lo["lost_n"], "classified": lo["classified_n"],
                      "structure_share": lo["structure_share"], "out": a.out}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
