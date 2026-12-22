"""Report separately scoped SIM V7 disagreement and finite-draw error."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

SCENARIOS = ("favorite_controls", "competitive", "underdog_chases")
METHODS = ("mc", "gr", "bias")


def diagnostics(game_id, document):
    groups = {}
    refusals = {}
    for r in document.get("records", []):
        if r.get("game_id") != game_id or r.get("scenario") not in SCENARIOS or r.get("method") not in METHODS:
            continue
        key = (r["method"], r["scenario"])
        if r.get("market") == "*" and str(r.get("execution_status", "")).startswith("REFUSED"):
            refusals[key] = r["execution_status"]
        if r.get("market") == "total_points" and r.get("player_id") is None and r.get("is_residual") is False:
            groups.setdefault(key, []).append(r)
    cells = []
    for scenario in SCENARIOS:
        methods = {}
        for method in METHODS:
            key = (method, scenario)
            rows = groups.get(key, [])
            if len(rows) != 1 or key in refusals or rows[0].get("execution_status") != "OK":
                methods[method] = {"status": "REFUSED_AMBIGUOUS" if len(rows) > 1 else refusals.get(key, "MISSING")}
                continue
            row = rows[0]
            n = row.get("trial_count")
            stats = row.get("distribution") or {}
            mu, sd = stats.get("mean"), stats.get("sd")
            if (type(n) is not int or n < 2 or not all(type(x) in (int, float) and math.isfinite(x)
                                                     for x in (mu, sd)) or sd < 0):
                methods[method] = {"status": "MISSING_DISTRIBUTION"}
                continue
            methods[method] = {"status": "OK", "trials": n, "mean_total": mu,
                               "approx_sampling_se_mean": sd / math.sqrt(n),
                               "acceptance_rate": row.get("scenario_acceptance_rate")}
        mc, gr = methods["mc"], methods["gr"]
        diff = (mc["mean_total"] - gr["mean_total"]
                if mc["status"] == gr["status"] == "OK" else None)
        cells.append({"scenario": scenario, "methods": methods, "mc_minus_gr_mean_total": diff})
    return {"schema": "ghost6-native-disagreement/1", "game_id": game_id,
            "research_only": True, "projection_ready": False,
            "convergence": "NOT_TESTED_REQUIRES_INDEPENDENT_SEED_REPLICATION",
            "scope": "same scenario only; Spatial/DOOE variants are not pooled",
            "total_points_by_primary_scenario": cells}


def sidecar(game_id, out):
    game = out / game_id
    receipt_path = game / "native_receipt.json"
    if not receipt_path.is_file():
        return "MISSING_NATIVE_RECEIPT"
    try:
        r = json.loads(receipt_path.read_bytes())
        stage = r["stages"]["sim_v7"]
        expect = f"{game_id}/sim_v7/{game_id}.sim_v7.json"
        path = out / expect
        if r["game_id"] != game_id or stage.get("status") != "EXECUTED" or stage.get("path") != expect:
            return "NO_VERIFIED_SIM_V7"
        if path.resolve() != out.resolve() / expect:
            return "SIM_ARTIFACT_SCOPE_MISMATCH"
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != stage["sha256"]:
            return "SIM_ARTIFACT_HASH_MISMATCH"
        d = diagnostics(game_id, json.loads(raw))
        with (game / "native_diagnostics.json").open("x") as f:
            json.dump(d, f, indent=2, allow_nan=False)
            f.write("\n")
        return "DISAGREEMENT_RECORDED_CONVERGENCE_NOT_TESTED"
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        return "DIAGNOSTICS_UNAVAILABLE"
