"""Phase 14 execution evidence: prove the simulation actually ran, from its outputs, not from file existence.

    python -m pipeline.execution_evidence --game 2026_12_NO_CIN --sim-dir <sim_v7 out> [--sp-dir <spatial out>]

For sim_v7 (`<game>.sim_v7.json`) every method in {mc, gr} must have:
  * records with trial_count >= 100000 and execution_status == "OK" in every scenario cell;
  * raw_trials_generated >= trial_count (rejection sampling actually happened) ;
  * non-degenerate player distributions (some player market with sd > 0 and p90 > p10);
  * internal consistency: p05 <= p10 <= median <= p90 <= p95 for every record; probabilities in [0, 1];
  * a 64-hex input_hash and meta.runtime_seconds > 0.
`bias` is reported separately as DERIVED_FROM_MC (a monotone recalibration of mc draws), never as an
independent method. For the spatial method (`<game>.sp_receipt.json`) every invariant flag must be true and
trials >= 100000. Returns VERIFIED / FAILED per method with the reasons. No network, no model run.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MIN_TRIALS = 100_000


def _check_dist(d):
    keys = [k for k in ("p5", "p10", "median", "p90", "p95") if k in d]
    vals = [d[k] for k in keys]
    return all(a <= b + 1e-9 for a, b in zip(vals, vals[1:]))


def sim_v7_evidence(path: Path) -> dict:
    doc = json.loads(path.read_text())
    recs = doc.get("records", [])
    meta = doc.get("meta", {})
    out = {}
    for method in ("mc", "gr", "bias"):
        r = [x for x in recs if x.get("method") == method]
        why = []
        if not r:
            why.append("no records")
        else:
            if min(x.get("trial_count", 0) for x in r) < MIN_TRIALS:
                why.append(f"trial_count < {MIN_TRIALS}")
            if any(x.get("execution_status") != "OK" for x in r):
                why.append("execution_status not OK in some cell")
            if any((x.get("raw_trials_generated") or 0) < x.get("trial_count", 0) for x in r):
                why.append("raw_trials_generated < trial_count")
            pl = [x for x in r if x.get("player_id")]
            if not any(x["distribution"].get("sd", 0) > 0 and x["distribution"].get("p90", 0) > x["distribution"].get("p10", 0) for x in pl):
                why.append("all player distributions degenerate")
            if not all(_check_dist(x["distribution"]) for x in r):
                why.append("quantiles not monotone")
            for x in r:
                for lp in x.get("line_probabilities") or []:
                    if any(not (0 <= lp.get(k, 0) <= 1) for k in ("p_over", "p_under", "p_push")):
                        why.append("line probability outside [0,1]")
                        break
            if not all(re.fullmatch(r"[0-9a-f]{64}", str(x.get("input_hash", ""))) for x in r):
                why.append("input_hash missing")
        status = "VERIFIED" if not why else "FAILED"
        if method == "bias" and status == "VERIFIED":
            status = "DERIVED_FROM_MC"
        out[method] = {"status": status, "reasons": why, "records": len(r),
                       "scenarios": sorted({x.get("scenario") for x in r})}
    if not (meta.get("runtime_seconds") or 0) > 0:
        for m in ("mc", "gr"):
            out[m]["status"] = "FAILED"
            out[m]["reasons"].append("meta.runtime_seconds missing")
    return out


def sp_evidence(path: Path) -> dict:
    r = json.loads(path.read_text())
    why = []
    if r.get("trials", 0) < MIN_TRIALS:
        why.append(f"trials < {MIN_TRIALS}")
    for tm, inv in (r.get("invariants") or {}).items():
        for k, v in inv.items():
            if isinstance(v, bool) and not v:
                why.append(f"{tm}: {k} false")
        if inv.get("excluded_players_modeled"):
            why.append(f"{tm}: excluded players modeled {inv['excluded_players_modeled']}")
    if not r.get("invariants"):
        why.append("no invariants recorded")
    if not (r.get("runtime_seconds") or 0) > 0:
        why.append("runtime missing")
    return {"status": "VERIFIED" if not why else "FAILED", "reasons": why, "trials": r.get("trials")}


def evidence(game_id: str, sim_dir: Path | None, sp_dir: Path | None) -> dict:
    out = {"game_id": game_id, "methods": {}, "independent_methods_verified": 0}
    if sim_dir:
        p = Path(sim_dir) / f"{game_id}.sim_v7.json"
        out["methods"].update(sim_v7_evidence(p) if p.exists() else {"mc": {"status": "FAILED", "reasons": ["no sim_v7 output"]},
                                                                      "gr": {"status": "FAILED", "reasons": ["no sim_v7 output"]}})
    if sp_dir:
        p = Path(sp_dir) / f"{game_id}.sp_receipt.json"
        out["methods"]["sp"] = sp_evidence(p) if p.exists() else {"status": "FAILED", "reasons": ["no sp receipt"]}
    out["independent_methods_verified"] = sum(1 for m, v in out["methods"].items() if m != "bias" and v["status"] == "VERIFIED")
    out["three_distinct_methods"] = out["independent_methods_verified"] >= 3
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--game", required=True)
    ap.add_argument("--sim-dir", type=Path)
    ap.add_argument("--sp-dir", type=Path)
    a = ap.parse_args(argv)
    ev = evidence(a.game, a.sim_dir, a.sp_dir)
    print(json.dumps(ev, indent=1))
    return 0 if ev["three_distinct_methods"] else 3


if __name__ == "__main__":
    sys.exit(main())
