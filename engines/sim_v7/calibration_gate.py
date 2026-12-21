"""Run-time probability calibration and correlated draw integrity gates.

A good simulation receipt is not a calibrated probability score. Every calibration
must match the engine, feature signature, historical source window and held-out
scorecard. Old V7.0 maps cannot validate V7.3, even after the joint-sampling fix.
"""
from __future__ import annotations

from datetime import datetime
import numpy as np

FEATURES=("coverage_v1","pressure_v1","opportunity_last5","catch_last5",
          "current_sharp_2026","personnel_source_tiers","joint_bias_coupling")


def calibration_eligibility(artifact: dict | None, engine: str,
                            *, kickoff_utc: str | None = None) -> dict:
    reasons=[]
    a=artifact or {}
    if not artifact:
        reasons.append("NO_CALIBRATION_ARTIFACT")
    if a.get("engine") != engine:
        reasons.append("ENGINE_VERSION_MISMATCH")
    if not a.get("feature_signature") or set(a.get("feature_signature") or [])!=set(FEATURES):
        reasons.append("FEATURE_SIGNATURE_MISSING_OR_MISMATCH")
    if a.get("market_line_basis") != "VERIFIED_PREGAME_SPORTSBOOK_SNAPSHOTS":
        reasons.append("PROXY_OR_UNVERIFIED_MARKET_LINES")
    test=(a.get("holdout_scorecard") or {})
    if test.get("exact_engine_full_pipeline") is not True:
        reasons.append("NO_EXACT_ENGINE_CHRONOLOGICAL_HOLDOUT")
    if test.get("phase")!="test":
        reasons.append("NO_SEALED_FINAL_TEST_SCORECARD")
    scorecards=(test.get("markets") or {})
    metrics={}
    if not scorecards:
        reasons.append("MISSING_MARKET_HOLDOUT_SCORECARDS")
    for market,card in scorecards.items():
        raw=card.get("mc_raw") or {}
        calibrated=card.get("bias_calibrated") or {}
        # Reject malformed or non-finite scorecards instead of crashing or admitting them.
        def valid_score(value):
            return (isinstance(value, (int, float)) and not isinstance(value, bool)
                    and np.isfinite(value) and value >= 0)
        n = calibrated.get("n", 0)
        enough = (isinstance(n, int) and not isinstance(n, bool) and n >= 100
                  and raw.get("n") == n)
        crps_ok = (valid_score(calibrated.get("crps")) and valid_score(raw.get("crps"))
                   and calibrated["crps"] <= raw["crps"])
        brier_ok = (valid_score(calibrated.get("brier_proxy_line"))
                    and valid_score(raw.get("brier_proxy_line"))
                    and calibrated["brier_proxy_line"] <= raw["brier_proxy_line"] <= 1)
        metrics[market]={"n":n,"crps_not_worse":crps_ok,"brier_not_worse":brier_ok,
                         "min_100_holdout_rows":enough,
                         "eligible":bool(enough and crps_ok and brier_ok)}
    if metrics and not any(x["eligible"] for x in metrics.values()):
        reasons.append("NO_MARKET_PASSED_MINIMUM_HOLDOUT_SCORE")
    if kickoff_utc and a.get("as_of"):
        try:
            stamp=datetime.fromisoformat(a["as_of"].replace("Z","+00:00"))
            kick=datetime.fromisoformat(kickoff_utc.replace("Z","+00:00"))
            if stamp>=kick:
                reasons.append("AFTER_KICKOFF_CALIBRATION")
        except (TypeError,ValueError):
            reasons.append("CALIBRATION_TIME_UNPARSEABLE")
    return {"schema":"sim-v73-calibration-eligibility/1",
            "engine":engine,"artifact_engine":a.get("engine"),
            "eligible":not reasons,"reasons":reasons,
            "mode":("MATCHING_ENGINE_ONLY" if not reasons else "RESEARCH_ONLY_LEGACY_SENSITIVITY"),
            "feature_signature":list(FEATURES),
            "market_eligibility":metrics}


def operational_bias_eligibility(artifact, base_gate, *, forecast_at):
    """The protected route never uses a legacy, future or unusable PIT map."""
    from engines.autonomous_learning import stamp

    if base_gate.get("eligible") is not True:
        return {**base_gate, "mode": "REFUSED_UNVALIDATED_ARTIFACT"}
    reasons = list(base_gate.get("reasons") or [])
    a = artifact or {}
    try:
        if stamp(a["as_of"]) > stamp(forecast_at):
            reasons.append("CALIBRATION_NOT_AVAILABLE_AS_OF_FORECAST")
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        reasons.append("CALIBRATION_FORECAST_TIME_UNPROVEN")
    if ((base_gate.get("market_eligibility") or {}).get("pass_yds") or {}).get("eligible") is not True:
        reasons.append("PASSING_YARDS_ANCHOR_HOLDOUT_NOT_ELIGIBLE")
    try:
        levels = np.asarray(((a.get("markets") or {}).get("pass_yds") or {}).get("ginv"), dtype=float)
        valid = (levels.shape == (101,) and np.isfinite(levels).all()
                 and (levels >= 0).all() and (levels <= 1).all()
                 and (np.diff(levels) >= -1e-8).all())
    except (AttributeError, TypeError, ValueError, OverflowError):
        valid = False
    if not valid:
        reasons.append("PASSING_YARDS_ANCHOR_MAP_INVALID")
    return {**base_gate, "eligible": not reasons, "reasons": reasons,
            "mode": "MATCHING_ENGINE_ONLY" if not reasons else "REFUSED_UNVALIDATED_ARTIFACT"}


def draw_integrity(X: dict, ctxs: dict) -> dict:
    """Detect impossible player counts *before* accepting any scenario cell."""
    errors=[]
    checked=0
    for ctx in ctxs.values():
        for row in ctx.players.itertuples(index=False):
            gs=str(row.gsis)
            pairs=(("rec","tgt"),("cmp","att"))
            for left,right in pairs:
                k,v=f"{gs}|{left}",f"{gs}|{right}"
                if k not in X or v not in X:
                    continue
                a,b=np.asarray(X[k]),np.asarray(X[v])
                if len(a)!=len(b):
                    errors.append({"player_id":gs,"rule":f"{left}_and_{right}_length",
                                   "violations":abs(len(a)-len(b))})
                    continue
                violations=int(np.count_nonzero((a<0)|(b<0)|(a>b)))
                checked+=len(a)
                if violations:
                    errors.append({"player_id":gs,"rule":f"{left}_must_not_exceed_{right}",
                                   "violations":violations})
    return {"status":"PASS" if not errors else "REFUSED",
            "observations_checked":checked,"failures":errors}


def distribution_calibration_eligibility(artifact: dict | None, engine: str, run_features,
                                         *, kickoff_utc: str | None = None) -> dict:
    """Distribution component only (CRPS/coverage vs actual outcomes). Separate from the market-probability
    component, which still requires verified pregame sportsbook lines through calibration_eligibility().
    The map must come from the same engine version AND the same active feature signature as the run."""
    a = artifact or {}
    reasons = []
    if not artifact:
        reasons.append("NO_CALIBRATION_ARTIFACT")
    if a.get("engine") != engine:
        reasons.append("ENGINE_VERSION_MISMATCH")
    if not run_features or set(a.get("feature_signature") or []) != set(run_features):
        reasons.append("FEATURE_SIGNATURE_MISSING_OR_MISMATCH")
    if a.get("distribution_status") != "VALIDATED":
        reasons.append("DISTRIBUTION_NOT_VALIDATED_ON_HOLDOUT")
    if (a.get("holdout_scorecard") or {}).get("markets_significantly_worse"):
        reasons.append("SOME_MARKET_SIGNIFICANTLY_WORSE")
    if kickoff_utc and a.get("as_of"):
        try:
            if datetime.fromisoformat(a["as_of"].replace("Z", "+00:00")) >= datetime.fromisoformat(
                    kickoff_utc.replace("Z", "+00:00")):
                reasons.append("AFTER_KICKOFF_CALIBRATION")
        except (TypeError, ValueError):
            reasons.append("CALIBRATION_TIME_UNPARSEABLE")
    return {"schema": "sim-v7-distribution-calibration-eligibility/1", "eligible": not reasons,
            "reasons": reasons, "market_probability_status": a.get("market_probability_status", "UNKNOWN")}
