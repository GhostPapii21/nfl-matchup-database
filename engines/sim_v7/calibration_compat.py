"""Explicit, honest compatibility rules for SIM V7 Bias calibration artifacts.

Why Week 16 Bias cells were refused
-----------------------------------
The protected route loads ``calibration_v7.json``, which was fitted on engine ``sim_v7.0.0`` with marginal
per-market PIT maps and proxy lines. The live engine is ``sim_v7.5.0-...``. ``calibration_gate`` correctly
reports ``ENGINE_VERSION_MISMATCH`` (plus feature, market-line and holdout reasons), and the protected route
then dropped every Bias cell (``REFUSED_INELIGIBLE_CALIBRATION_ARTIFACT``).

What is and is not compatible
-----------------------------
* ``sim_v7.X.Y`` is the SIM V7 *family*. The family number is not a compatibility key: every SIM V7 build
  shares it, including 7.0.0, so "same major version" would admit maps fitted on a different engine.
* A map is EXACT only when its ``engine`` string equals the running ``ENGINE_VERSION`` and, when the artifact
  records one, its ``engine_source_sha256`` equals the running engine source hash.
* Same family, different build -> LEGACY_SAME_FAMILY_DIFFERENT_BUILD (never eligible).
* Different family or unparseable -> INCOMPATIBLE_FAMILY / UNPARSEABLE_ENGINE_VERSION (never eligible).

Resolution on the protected route
---------------------------------
When no artifact is eligible, the Bias method is not silently dropped and the legacy map is not applied.
Bias runs as an explicit IDENTITY (no-op) joint transform: it is the raw MC draws, labelled
``UNCALIBRATED_IDENTITY_NO_ELIGIBLE_ARTIFACT``. That is exactly the Bias variant the Dec 21 exact-engine
repair selected on validation (weight 0, i.e. identity). Eligibility is unchanged: the calibration gate stays
ineligible, ``acceptance_receipt`` still marks Bias cells ``REFUSED_BIAS_NOT_CALIBRATED``, and
``projection_ready`` stays false. No calibration parameters are created or altered.
"""
from __future__ import annotations

import hashlib
import json
import os
import re

SCHEMA = "sim-v7-calibration-compatibility/1"
_VERSION = re.compile(r"^sim_v(?P<family>\d+)(?:\.(?P<minor>\d+))?(?:\.(?P<patch>\d+))?(?P<build>.*)$")

HERE = os.path.dirname(__file__)
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
LEGACY_ARTIFACT = os.path.join(HERE, "calibration_v7.json")
REPAIRED_ARTIFACT = os.path.join(REPO, "research", "bias_repair_2026-12-21", "calibration_v732.json")

IDENTITY_MODE = "IDENTITY_UNCALIBRATED_NO_ELIGIBLE_ARTIFACT"
IDENTITY_STATUS = "UNCALIBRATED_IDENTITY_NO_ELIGIBLE_ARTIFACT"


def parse_engine_version(value) -> dict | None:
    if not isinstance(value, str):
        return None
    m = _VERSION.match(value.strip())
    if not m:
        return None
    return {"family": int(m.group("family")),
            "minor": int(m.group("minor")) if m.group("minor") is not None else None,
            "patch": int(m.group("patch")) if m.group("patch") is not None else None,
            "build": m.group("build") or "",
            "raw": value}


def engine_source_hash() -> str:
    """Same definition as bias_repair.engine_source_hash (engine/data/opportunity sources)."""
    h = hashlib.sha256()
    for f in ("engine.py", "data.py", "opportunity.py", "opportunity_window.py"):
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            with open(p, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def _recorded_source_hash(artifact: dict):
    v = artifact.get("engine_source_sha256")
    if isinstance(v, list):
        v = v[0] if len(v) == 1 else None
    return v if isinstance(v, str) else None


def assess_compatibility(artifact: dict | None, engine_version: str, *,
                         current_source_sha256: str | None = None) -> dict:
    """Classify one artifact against the running engine. Never grants eligibility by itself."""
    reasons: list[str] = []
    if not artifact:
        return {"schema": SCHEMA, "status": "NO_ARTIFACT", "exact_engine_match": False,
                "artifact_engine": None, "current_engine": engine_version,
                "family_match_is_not_compatibility": True, "reasons": ["NO_CALIBRATION_ARTIFACT"]}
    art_engine = artifact.get("engine")
    a, c = parse_engine_version(art_engine), parse_engine_version(engine_version)
    exact = isinstance(art_engine, str) and art_engine == engine_version
    recorded = _recorded_source_hash(artifact)
    source_match = None
    if recorded and current_source_sha256:
        source_match = recorded == current_source_sha256
    if a is None or c is None:
        status = "UNPARSEABLE_ENGINE_VERSION"
        reasons.append("ENGINE_VERSION_UNPARSEABLE")
    elif a["family"] != c["family"]:
        status = "INCOMPATIBLE_FAMILY"
        reasons.append("ENGINE_FAMILY_MISMATCH")
    elif not exact:
        status = "LEGACY_SAME_FAMILY_DIFFERENT_BUILD"
        reasons.append("ENGINE_VERSION_MISMATCH")
    elif source_match is False:
        status = "SAME_VERSION_DIFFERENT_SOURCE"
        reasons.append("ENGINE_SOURCE_HASH_MISMATCH")
    else:
        status = "EXACT_ENGINE_MATCH"
    return {"schema": SCHEMA, "status": status,
            "exact_engine_match": status == "EXACT_ENGINE_MATCH",
            "artifact_engine": art_engine, "current_engine": engine_version,
            "artifact_family": a["family"] if a else None,
            "current_family": c["family"] if c else None,
            "artifact_engine_source_sha256": recorded,
            "current_engine_source_sha256": current_source_sha256,
            "engine_source_match": source_match,
            "family_match_is_not_compatibility": True,
            "reasons": reasons}


def _candidate(path: str, engine_version: str, current_hash: str) -> dict:
    rel = os.path.relpath(path, REPO)
    if not os.path.exists(path):
        return {"file": rel, "present": False}
    try:
        with open(path, encoding="utf-8") as fh:
            art = json.load(fh)
        with open(path, "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()
    except (OSError, json.JSONDecodeError) as exc:
        return {"file": rel, "present": True, "readable": False, "error": str(exc)}
    comp = assess_compatibility(art, engine_version, current_source_sha256=current_hash)
    return {"file": rel, "present": True, "sha256": sha, "artifact_engine": art.get("engine"),
            "artifact_schema": art.get("schema"), "as_of": art.get("as_of"),
            "compatibility": comp["status"], "compatibility_reasons": comp["reasons"],
            "distribution_status": art.get("distribution_status"),
            "weight_selected": art.get("weight_selected")}


def identity_artifact(engine_version: str) -> dict:
    """A no-op joint map. Not fitted, not a calibration; weight is irrelevant because the map is identity."""
    return {"engine": engine_version, "identity": True,
            "markets": {"pass_yds": {"ginv": [i / 100 for i in range(101)],
                                     "status": IDENTITY_STATUS}},
            "note": "no-op identity map used only so Bias emits the raw MC draws when no eligible artifact exists"}


def resolve_protected_bias(loaded_artifact: dict | None, gate: dict, engine_version: str) -> dict:
    """Decide what the protected route runs for Bias and record full provenance.

    Returns {"run_artifact", "identity_fallback", "provenance"}. Eligibility itself is taken from ``gate``
    unchanged; this function never marks anything eligible.
    """
    current_hash = engine_source_hash()
    loaded = assess_compatibility(loaded_artifact, engine_version, current_source_sha256=current_hash)
    candidates = [_candidate(p, engine_version, current_hash) for p in (LEGACY_ARTIFACT, REPAIRED_ARTIFACT)]
    eligible = gate.get("eligible") is True
    provenance = {
        "schema": SCHEMA,
        "rule": "EXACT_ENGINE_VERSION_AND_SOURCE_HASH_ONLY",
        "current_engine": engine_version,
        "current_engine_source_sha256": current_hash,
        "loaded_artifact": {"file": os.path.relpath(LEGACY_ARTIFACT, REPO), **loaded},
        "gate_eligible": eligible,
        "gate_reasons": list(gate.get("reasons") or []),
        "candidates": candidates,
    }
    if eligible:
        provenance["protected_bias_execution"] = "MATCHING_ENGINE_JOINT_PIT"
        provenance["legacy_map_applied"] = False
        return {"run_artifact": loaded_artifact, "identity_fallback": False, "provenance": provenance}
    provenance["protected_bias_execution"] = IDENTITY_MODE
    provenance["legacy_map_applied"] = False
    provenance["why"] = ("no calibration artifact is eligible for the running engine; Bias emits the raw MC draws "
                         "through an identity map, labelled uncalibrated. Eligibility and acceptance are unchanged.")
    return {"run_artifact": identity_artifact(engine_version), "identity_fallback": True,
            "provenance": provenance}
