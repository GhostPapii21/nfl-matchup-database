"""Audit the *current* NFL simulation engine against committed grades.

This command never fabricates certification. Validated grades from an older
engine are useful diagnostics but cannot be reused as current-version holdout
probabilities. A certificate requires original per-market pregame probabilities,
outcome labels, authentic frozen prices, and sealed chronological test evidence.
"""
from __future__ import annotations
import argparse,ast,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def read_engine():
    tree=ast.parse((ROOT/"engines/sim_v7/engine.py").read_text())
    for n in tree.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="ENGINE_VERSION" for t in n.targets):
            return ast.literal_eval(n.value)
    raise ValueError("ENGINE_VERSION absent from current engine")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def audit():
    engine_file=ROOT/"engines/sim_v7/engine.py"
    inv_file=ROOT/"grading/FINAL_GAME_GRADE_INVENTORY_20261130.json"
    cal_file=ROOT/"engines/sim_v7/calibration_v7.json"
    engine=read_engine()
    inv=json.loads(inv_file.read_text())
    old=json.loads(cal_file.read_text())
    complete=inv["fully_archived"]
    summaries=inv["summary_only"]
    ids=[x["game_id"] for x in complete+summaries]
    if len(ids)!=len(set(ids)):raise ValueError("Duplicate game IDs")
    if len(complete)!=inv["complete_committed_machine_readable_games"]:
        raise ValueError("Complete-game manifest count mismatch")
    absent=[rel for x in complete for rel in x.get("evidence_files",[]) if not (ROOT/rel).is_file()]
    if absent:raise ValueError(f"Missing committed grading evidence: {absent[:5]}")
    markets={}
    for name,card in (old.get("holdout_scorecard") or {}).get("markets",{}).items():
        a=card.get("mc_raw") or {}
        b=card.get("bias_calibrated") or {}
        n=b.get("n") or 0
        crps_ok=bool(a.get("crps") is not None and b.get("crps") is not None and b["crps"]<=a["crps"])
        brier_ok=bool(a.get("brier_proxy_line") is not None and b.get("brier_proxy_line") is not None and b["brier_proxy_line"]<=a["brier_proxy_line"])
        markets[name]={"legacy_holdout_n":n,"legacy_crps_not_worse":crps_ok,
            "legacy_brier_not_worse":brier_ok,"legacy_100_plus":n>=100,
            "legacy_both_metrics_pass":bool(n>=100 and crps_ok and brier_ok),
            "current_version_certified":False,
            "certificate_scope":"LEGACY_DIAGNOSTIC_ONLY"}
    # The old holdout is not an independently attested current-engine replay.
    reasons=[]
    if old.get("engine")!=engine:reasons.append("HISTORICAL_ARTIFACT_ENGINE_VERSION_MISMATCH")
    if not old.get("feature_signature"):reasons.append("EXACT_ENGINE_FEATURE_SIGNATURE_NOT_ATTESTED")
    if old.get("market_line_basis")!="VERIFIED_PREGAME_SPORTSBOOK_SNAPSHOTS":
        reasons.append("VERIFIED_PREGAME_PRICE_LABELS_ABSENT")
    h=old.get("holdout_scorecard") or {}
    if h.get("exact_engine_full_pipeline") is not True:
        reasons.append("NO_SEALED_EXACT_VERSION_FULL_PIPELINE_OUT_OF_TIME_TEST")
    if len(summaries):reasons.append("SUMMARY_ONLY_GAMES_MISSING_COMMITTED_REPLAY_SOURCES")
    # Require a distinct, immutable current-engine out-of-time scorecard before
    # any possible promotion; no such artifact is supplied by this input.
    status="REFUSED_CERTIFICATION" if reasons else "CANDIDATE_REQUIRES_INDEPENDENT_PROOF"
    return {"schema":"NFL_CURRENT_ENGINE_CALIBRATION_AUDIT/1",
        "audited_at_utc":datetime.now(timezone.utc).isoformat(),
        "current_engine":engine,"current_engine_source_sha256":sha(engine_file),
        "historical_calibration_engine":old.get("engine"),
        "historical_calibration_sha256":sha(cal_file),
        "grading_inventory_sha256":sha(inv_file),
        "complete_grades_with_evidence":len(complete),
        "summary_only_game_grades":len(summaries),
        "distinct_graded_games":len(ids),
        "legacy_market_scorecards":len(markets),
        "legacy_markets_passing_both_scores_at_min_100":sum(x["legacy_both_metrics_pass"] for x in markets.values()),
        "market_diagnostics":markets,
        "certification_status":status,
        "betting_probability_validated":False,
        "production_betting_enabled":False,
        "reasons":reasons,
        "required_for_certification":[
            "Recompute the exact current engine for past pregame as-of snapshots, no future information",
            "Separate fit/validation from chronologically later sealed test games",
            "For each market collect identifiable predicted p(over), exact line, book quote time, settlement and model build hash",
            "Score Brier and calibration/reliability with uncertainty and check no-vig price baseline",
            "Require market-specific sample sizes and non-degradation, then sign immutable evidence"],
        "warning":"Graded games and winning tickets are not a calibrated probability certificate."}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path)
    args=p.parse_args(argv)
    d=audit()
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
    print("CURRENT_ENGINE_CERTIFICATION_AUDIT "+json.dumps(d,separators=(",",":"),default=str))
    return 0 # audit executed successfully; not a claim of certified model
if __name__=="__main__":
    raise SystemExit(main())
