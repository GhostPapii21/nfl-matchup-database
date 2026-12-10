"""Strict acceptance is separate from a successful research simulation."""
import pytest

from engines.sim_v7 import cli, engine


def fixture():
    gid = "2026_14_MIN_NE"
    return {
        "meta": {
            "game": {"game_id": gid},
            "engine": engine.ENGINE_VERSION,
            "probability_calibration_gate": {
                "eligible": True,
                "engine": engine.ENGINE_VERSION,
                "artifact_engine": engine.ENGINE_VERSION,
            },
            "bias_reweighting_mode": "MATCHING_ENGINE_JOINT_PIT",
        },
        "records": [
            dict(game_id=gid, player_id=None, method=method, scenario=scenario,
                 market="total_points", trial_count=100_000, execution_status="OK",
                 input_hash="frozen", source_cutoff="2026-12-10", seed=41,
                 raw_trials_generated=600_000, distribution={"median": 45},
                 is_residual=False)
            for method in engine.METHODS for scenario in engine.PRIMARY_SCENARIOS
        ],
    }


def test_exact_cells_can_execute_without_promoting_readiness():
    receipt = cli.acceptance_receipt(fixture())
    assert receipt["status"] == "EXECUTED"
    assert sum(row["trial_count"] for row in receipt["primary_cells"]) == 900_000
    assert receipt["projection_ready"] is False
    assert receipt["source_cutoff"] == "2026-12-10"


@pytest.mark.parametrize("count", [99_999, 100_001, "100000", 100_000.0, True])
def test_counts_must_match_exactly(count):
    doc = fixture()
    doc["records"][0]["trial_count"] = count
    receipt = cli.acceptance_receipt(doc)
    assert receipt["status"] == "PARTIAL"
    assert receipt["primary_cells"][0]["status"] == "REFUSED_WRONG_ACCEPTED_TRIAL_COUNT"


def test_calibration_refuses_all_legacy_bias_cells():
    doc = fixture()
    doc["meta"]["probability_calibration_gate"]["eligible"] = False
    receipt = cli.acceptance_receipt(doc)
    assert receipt["status"] == "PARTIAL"
    assert [r["status"] for r in receipt["primary_cells"] if r["method"] == "bias"] == [
        "REFUSED_BIAS_NOT_CALIBRATED"
    ] * 3


def test_duplicate_primary_and_mixed_inputs_cannot_report_success():
    doc = fixture()
    doc["records"].append(dict(doc["records"][0]))
    receipt = cli.acceptance_receipt(doc)
    assert receipt["primary_cells"][0]["status"] == "REFUSED_DUPLICATE_PRIMARY_CELL"
    doc["records"].pop()
    doc["records"][1]["input_hash"] = "different"
    receipt = cli.acceptance_receipt(doc)
    assert receipt["status"] == "PARTIAL"
    assert receipt["input_hash"] is None


@pytest.mark.parametrize(("field", "value", "expected"), [
    ("game_id", "other", "REFUSED_WRONG_PRIMARY_CELL_SCOPE"),
    ("is_residual", True, "REFUSED_WRONG_PRIMARY_CELL_SCOPE"),
    ("raw_trials_generated", 99_999, "REFUSED_MISSING_PRIMARY_CELL_EVIDENCE"),
    ("distribution", None, "REFUSED_MISSING_PRIMARY_CELL_EVIDENCE"),
])
def test_scope_and_execution_evidence(field, value, expected):
    doc = fixture()
    doc["records"][0][field] = value
    assert cli.acceptance_receipt(doc)["primary_cells"][0]["status"] == expected


def test_wildcard_bias_refusal_is_preserved():
    doc = fixture()
    row = next(row for row in doc["records"] if row["method"] == "bias")
    row.update(market="*", trial_count=0, execution_status="REFUSED_NO_CALIBRATION_ARTIFACT")
    result = cli.acceptance_receipt(doc)
    matching = next(r for r in result["primary_cells"]
                    if r["method"] == "bias" and r["scenario"] == row["scenario"])
    assert matching["status"] == "REFUSED_NO_CALIBRATION_ARTIFACT"
