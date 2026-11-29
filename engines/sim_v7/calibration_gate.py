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
        n=int(calibrated.get("n") or 0)
        crps_ok=(calibrated.get("crps") is not None and raw.get("crps") is not None
                 and calibrated["crps"]<=raw["crps"])
        brier_ok=(calibrated.get("brier_proxy_line") is not None and
                  raw.get("brier_proxy_line") is not None and
                  calibrated["brier_proxy_line"]<=raw["brier_proxy_line"])
        enough=n>=100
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
