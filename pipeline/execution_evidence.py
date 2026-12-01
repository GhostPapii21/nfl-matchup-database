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

Hardened 2026-11-30 (DOOE thread). Additionally rejected:
  * missing scenario cells (every method needs favorite_controls, competitive, underdog_chases);
  * missing expected markets (every modelled skill player needs targets/receptions/rec_yds, the QB pass_att/pass_yds,
    in every required cell; meta.players must be present to check this);
  * scenario frequencies that are missing or do not sum to 1;
  * non-finite numbers anywhere in a distribution;
  * a method whose distributions are identical to mc's (a derived method presented as independent);
  * missing or mismatched artifact hashes (sp/dooe receipts: frozen input and output sha256 recomputed);
  * incomplete mandatory invariants (required invariant keys absent, not just false).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MIN_TRIALS = 100_000
REQUIRED_SCENARIOS = ("favorite_controls", "competitive", "underdog_chases")
SKILL_MARKETS = ("targets", "receptions", "rec_yds")
QB_MARKETS = ("pass_att", "pass_yds")
SP_REQUIRED_INVARIANTS = ("targets_conserved", "carries_conserved", "receptions_le_targets", "excluded_players_modeled")
DOOE_REQUIRED_INVARIANTS = ("targets_conserved", "carries_conserved", "receptions_le_targets", "team_rec_eq_sum_players",
                            "pass_td_eq_sum_rec_td", "dropbacks_partition", "plays_partition", "finite",
                            "non_degenerate", "excluded_players_modeled")
DOOE_SCENARIOS = ("unconditional", "trailing_8plus", "within_7", "leading_8plus")
DOOE_TEAM_MARKETS = ("team_possessions", "team_plays", "team_targets", "team_dropbacks", "team_designed",
                     "team_off_td", "team_points")


def _sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _finite(d):
    import math
    for v in (d or {}).values():
        if isinstance(v, dict):
            if not _finite(v):
                return False
        elif isinstance(v, (int, float)) and not math.isfinite(v):
            return False
    return True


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
            if not all(_finite(x.get("distribution")) for x in r):
                why.append("non-finite distribution value")
            have = {x.get("scenario") for x in r}
            miss = [s_ for s_ in REQUIRED_SCENARIOS if s_ not in have]
            if miss:
                why.append(f"missing scenario cells {miss}")
            freq = (meta.get("scenario_frequency_by_method") or {}).get(method)
            if not freq:
                why.append("scenario frequencies missing")
            elif abs(sum(freq.values()) - 1.0) > 1e-3:
                why.append(f"scenario frequencies sum to {sum(freq.values()):.4f}")
            players = meta.get("players")
            if not players:
                why.append("meta.players missing (expected markets cannot be checked)")
            else:
                cells = {(x.get("player_id"), x.get("market"), x.get("scenario")) for x in r}
                gaps = []
                for side in players.values():
                    for p in side:
                        mk = QB_MARKETS if p.get("role") == "QB" else SKILL_MARKETS
                        for m in mk:
                            for s_ in REQUIRED_SCENARIOS:
                                if (p.get("gsis"), m, s_) not in cells:
                                    gaps.append(f"{p.get('gsis')}:{m}:{s_}")
                if gaps:
                    why.append(f"missing expected markets ({len(gaps)}), e.g. {gaps[:3]}")
            if method != "mc":
                mc = {(x.get("player_id"), x.get("market"), x.get("scenario")): x.get("distribution")
                      for x in recs if x.get("method") == "mc"}
                same = [x for x in r if mc.get((x.get("player_id"), x.get("market"), x.get("scenario"))) == x.get("distribution")]
                if method == "gr" and r and len(same) == len(r):
                    why.append("distributions identical to mc: derived method presented as independent")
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


def _hash_checks(r, why, out_file=None):
    fi, fh = r.get("frozen_input"), r.get("frozen_input_sha256")
    if not fh or not re.fullmatch(r"[0-9a-f]{64}", str(fh)):
        why.append("frozen input sha256 missing")
    elif fi and Path(fi).exists() and _sha(fi) != fh:
        why.append("frozen input sha256 mismatch")
    if out_file is not None:
        oh = r.get("output_sha256")
        if not oh:
            why.append("output sha256 missing")
        elif not Path(out_file).exists():
            why.append("output artifact missing")
        elif _sha(out_file) != oh:
            why.append("output sha256 mismatch")


def sp_evidence(path: Path) -> dict:
    r = json.loads(path.read_text())
    why = []
    if r.get("trials", 0) < MIN_TRIALS:
        why.append(f"trials < {MIN_TRIALS}")
    _hash_checks(r, why)
    for tm, inv in (r.get("invariants") or {}).items():
        gone = [k for k in SP_REQUIRED_INVARIANTS if k not in inv]
        if gone:
            why.append(f"{tm}: mandatory invariants missing {gone}")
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


def dooe_evidence(receipt_path: Path) -> dict:
    r = json.loads(receipt_path.read_text())
    why = []
    out_file = receipt_path.with_name(receipt_path.name.replace(".dooe_receipt.json", ".dooe.json"))
    _hash_checks(r, why, out_file)
    if r.get("derived") is not False:
        why.append("derived flag not false")
    if (r.get("trials_per_variant") or 0) < MIN_TRIALS:
        why.append(f"trials_per_variant < {MIN_TRIALS}")
    pv = r.get("per_variant") or {}
    if not pv:
        why.append("no variants executed")
    for vn, v in pv.items():
        if not (v.get("seconds") or 0) > 0:
            why.append(f"{vn}: runtime missing")
        for tm in (r.get("home"), r.get("away")):
            inv = (v.get("invariants") or {}).get(tm) or {}
            gone = [k for k in DOOE_REQUIRED_INVARIANTS if k not in inv]
            if gone:
                why.append(f"{vn}/{tm}: mandatory invariants missing {gone}")
            bad = [k for k, x in inv.items() if isinstance(x, bool) and not x]
            if bad:
                why.append(f"{vn}/{tm}: invariants false {bad}")
            if inv.get("excluded_players_modeled"):
                why.append(f"{vn}/{tm}: excluded players modeled")
            fr = (v.get("script_frequency") or {}).get(tm)
            if not fr or abs(sum(fr.values()) - 1) > 1e-6:
                why.append(f"{vn}/{tm}: script frequencies missing or not summing to 1")
    if out_file.exists():
        doc = json.loads(out_file.read_text())
        recs = doc.get("records", [])
        if not all(x.get("distribution") is None or _finite(x["distribution"]) for x in recs):
            why.append("non-finite distribution value")
        cells = {(x["method"], x["team"], x["market"], x["scenario"]) for x in recs if x.get("player_id") is None}
        for vn in pv:
            for tm in (r.get("home"), r.get("away")):
                for m in DOOE_TEAM_MARKETS:
                    for s_ in DOOE_SCENARIOS:
                        if (vn, tm, m, s_) not in cells:
                            why.append(f"missing cell {vn}/{tm}/{m}/{s_}")
        for x in recs:
            for k, p in ((x.get("distribution") or {}).get("p_over") or {}).items():
                if not 0 <= p <= 1:
                    why.append("probability outside [0,1]")
                    break
        tri = [x for x in recs if x.get("distribution")]
        if tri and min(x["distribution"].get("trials", 0) for x in tri if x["scenario"] == "unconditional") < MIN_TRIALS:
            why.append("unconditional cell with < 100000 trials")
    return {"status": "VERIFIED" if not why else "FAILED", "reasons": why[:20], "n_reasons": len(why),
            "trials_per_variant": r.get("trials_per_variant"), "variants": list(pv)}


def evidence(game_id: str, sim_dir: Path | None, sp_dir: Path | None, dooe_dir: Path | None = None) -> dict:
    out = {"game_id": game_id, "methods": {}, "independent_methods_verified": 0}
    if sim_dir:
        p = Path(sim_dir) / f"{game_id}.sim_v7.json"
        out["methods"].update(sim_v7_evidence(p) if p.exists() else {"mc": {"status": "FAILED", "reasons": ["no sim_v7 output"]},
                                                                      "gr": {"status": "FAILED", "reasons": ["no sim_v7 output"]}})
    if sp_dir:
        p = Path(sp_dir) / f"{game_id}.sp_receipt.json"
        out["methods"]["sp"] = sp_evidence(p) if p.exists() else {"status": "FAILED", "reasons": ["no sp receipt"]}
    if dooe_dir:
        p = Path(dooe_dir) / f"{game_id}.dooe_receipt.json"
        out["methods"]["dooe"] = dooe_evidence(p) if p.exists() else {"status": "FAILED", "reasons": ["no dooe receipt"]}
    out["independent_methods_verified"] = sum(1 for m, v in out["methods"].items() if m != "bias" and v["status"] == "VERIFIED")
    out["three_distinct_methods"] = out["independent_methods_verified"] >= 3
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--game", required=True)
    ap.add_argument("--sim-dir", type=Path)
    ap.add_argument("--sp-dir", type=Path)
    ap.add_argument("--dooe-dir", type=Path)
    a = ap.parse_args(argv)
    ev = evidence(a.game, a.sim_dir, a.sp_dir, a.dooe_dir)
    print(json.dumps(ev, indent=1))
    required = {"mc", "gr", "sp", "dooe"} if a.dooe_dir else set()
    complete = all(ev["methods"].get(m, {}).get("status") == "VERIFIED" for m in required)
    return 0 if ev["three_distinct_methods"] and complete else 3


if __name__ == "__main__":
    sys.exit(main())
