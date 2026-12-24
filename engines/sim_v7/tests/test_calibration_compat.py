"""Calibration compatibility rules and the protected-route identity Bias fallback."""
import copy
import json
from types import SimpleNamespace

import numpy as np
import pytest

from engines.sim_v7 import calibration_compat as CC
from engines.sim_v7 import calibration_gate as G
from engines.sim_v7 import cli
from engines.sim_v7 import engine as E

CUR = E.ENGINE_VERSION


def legacy():
    return json.load(open(CC.LEGACY_ARTIFACT))


# ------------------------------------------------------------------ classification
def test_legacy_v700_artifact_is_same_family_but_not_compatible():
    c = CC.assess_compatibility(legacy(), CUR, current_source_sha256=CC.engine_source_hash())
    assert c["artifact_engine"] == "sim_v7.0.0"
    assert c["artifact_family"] == c["current_family"] == 7
    assert c["status"] == "LEGACY_SAME_FAMILY_DIFFERENT_BUILD"
    assert c["exact_engine_match"] is False
    assert "ENGINE_VERSION_MISMATCH" in c["reasons"]


def test_repaired_v732_artifact_is_not_compatible_with_current_engine():
    art = json.load(open(CC.REPAIRED_ARTIFACT))
    c = CC.assess_compatibility(art, CUR, current_source_sha256=CC.engine_source_hash())
    assert c["exact_engine_match"] is False
    assert c["status"] in ("LEGACY_SAME_FAMILY_DIFFERENT_BUILD", "SAME_VERSION_DIFFERENT_SOURCE")


def test_exact_engine_match_is_compatible():
    c = CC.assess_compatibility({"engine": CUR}, CUR, current_source_sha256=CC.engine_source_hash())
    assert c["status"] == "EXACT_ENGINE_MATCH" and c["exact_engine_match"] is True


def test_exact_version_with_different_source_hash_is_not_compatible():
    c = CC.assess_compatibility({"engine": CUR, "engine_source_sha256": ["0" * 64]}, CUR,
                                current_source_sha256=CC.engine_source_hash())
    assert c["status"] == "SAME_VERSION_DIFFERENT_SOURCE"
    assert "ENGINE_SOURCE_HASH_MISMATCH" in c["reasons"]


def test_exact_version_with_matching_source_hash_is_compatible():
    h = CC.engine_source_hash()
    c = CC.assess_compatibility({"engine": CUR, "engine_source_sha256": [h]}, CUR, current_source_sha256=h)
    assert c["status"] == "EXACT_ENGINE_MATCH"


@pytest.mark.parametrize("engine,status", [
    ("sim_v6.2.0", "INCOMPATIBLE_FAMILY"),
    ("7.0.0", "UNPARSEABLE_ENGINE_VERSION"),
    (None, "UNPARSEABLE_ENGINE_VERSION"),
])
def test_other_families_and_unparseable_versions_are_incompatible(engine, status):
    c = CC.assess_compatibility({"engine": engine}, CUR)
    assert c["status"] == status and c["exact_engine_match"] is False


def test_missing_artifact():
    assert CC.assess_compatibility(None, CUR)["status"] == "NO_ARTIFACT"


def test_source_hash_matches_bias_repair_definition():
    from engines.sim_v7 import bias_repair as B
    assert CC.engine_source_hash() == B.engine_source_hash()


# ------------------------------------------------------------------ protected resolution
def test_ineligible_gate_resolves_to_identity_without_changing_eligibility():
    cal = legacy()
    gate = G.calibration_eligibility(cal, CUR)
    assert gate["eligible"] is False
    res = CC.resolve_protected_bias(cal, gate, CUR)
    assert res["identity_fallback"] is True
    art = res["run_artifact"]
    assert art["identity"] is True and art["engine"] == CUR
    p = res["provenance"]
    assert p["gate_eligible"] is False
    assert "ENGINE_VERSION_MISMATCH" in p["gate_reasons"]
    assert p["legacy_map_applied"] is False
    assert p["protected_bias_execution"] == CC.IDENTITY_MODE
    assert {c["file"] for c in p["candidates"]} == {
        "engines/sim_v7/calibration_v7.json", "research/bias_repair_2026-12-21/calibration_v732.json"}


def test_eligible_gate_keeps_the_matching_artifact():
    art = {"engine": CUR}
    res = CC.resolve_protected_bias(art, {"eligible": True, "reasons": []}, CUR)
    assert res["identity_fallback"] is False and res["run_artifact"] is art
    assert res["provenance"]["protected_bias_execution"] == "MATCHING_ENGINE_JOINT_PIT"


def test_identity_map_leaves_every_draw_unchanged():
    n = 4000
    rng = np.random.default_rng(5)
    tg = rng.integers(0, 16, n)
    rec = rng.binomial(tg, .63)
    x = {"wr|tgt": tg, "wr|rec": rec, "wr|recyds": rec * 11,
         "qb|att": rng.integers(8, 55, n), "qb|passyds": rec * 11,
         "CIN|pts": rng.integers(0, 43, n)}
    x["qb|cmp"] = np.minimum(x["qb|att"], rng.binomial(x["qb|att"], .64))
    ctxs = {"CIN": SimpleNamespace(players=__import__("pandas").DataFrame(
        [{"gsis": "qb", "role": "QB"}, {"gsis": "wr", "role": "WR"}]))}
    y, audit = E.joint_bias_reweight(copy.deepcopy(x), ctxs, CC.identity_artifact(CUR), rng,
                                     calibrated_eligible=False)
    for k in x:
        assert np.array_equal(x[k], y[k]), k
    assert audit["validated"] is False


def test_acceptance_receipt_still_refuses_identity_bias_as_uncalibrated():
    gid = "2026_16_HOU_PHI"
    doc = {"meta": {"game": {"game_id": gid}, "engine": CUR,
                   "probability_calibration_gate": {"eligible": False, "engine": CUR,
                                                    "artifact_engine": "sim_v7.0.0"},
                   "bias_reweighting_mode": CC.IDENTITY_MODE},
           "records": [dict(game_id=gid, player_id=None, method=m, scenario=s, market="total_points",
                            trial_count=100_000, execution_status="OK", input_hash="h", source_cutoff="c",
                            seed=1, raw_trials_generated=200_000, distribution={"median": 40}, is_residual=False)
                       for m in E.METHODS for s in E.PRIMARY_SCENARIOS]}
    receipt = cli.acceptance_receipt(doc)
    assert [c["status"] for c in receipt["primary_cells"] if c["method"] == "bias"] == ["REFUSED_BIAS_NOT_CALIBRATED"] * 3
    assert receipt["projection_ready"] is False
