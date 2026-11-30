"""Phase 14 execution evidence must be derived from outputs, and bias must never count as an independent method."""
import json

from pipeline.execution_evidence import evidence, sim_v7_evidence
from pipeline.phases import run_phase

H = "a" * 64


def _rec(method, n=100_000, sd=5.0, status="OK", raw=None):
    return {"method": method, "scenario": "competitive", "trial_count": n, "raw_trials_generated": raw or 3 * n,
            "execution_status": status, "input_hash": H, "player_id": "00-1", "market": "rec_yds",
            "distribution": {"p5": 1, "p10": 2, "median": 5, "p90": 9, "p95": 11, "sd": sd, "mean": 5},
            "line_probabilities": [{"p_over": .4, "p_under": .6, "p_push": 0}]}


def _write(tmp, recs, runtime=10.0):
    p = tmp / "G.sim_v7.json"
    p.write_text(json.dumps({"meta": {"runtime_seconds": runtime}, "records": recs}))
    return tmp


def test_verified_and_bias_is_derived(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr"), _rec("bias")])
    ev = sim_v7_evidence(tmp_path / "G.sim_v7.json")
    assert ev["mc"]["status"] == ev["gr"]["status"] == "VERIFIED"
    assert ev["bias"]["status"] == "DERIVED_FROM_MC"
    full = evidence("G", tmp_path, None)
    assert full["independent_methods_verified"] == 2 and not full["three_distinct_methods"]


def test_count_only_or_degenerate_outputs_fail(tmp_path):
    _write(tmp_path, [_rec("mc", sd=0.0) | {"distribution": {"p5": 0, "p10": 0, "median": 0, "p90": 0, "p95": 0, "sd": 0}},
                      _rec("gr", n=5000)])
    ev = sim_v7_evidence(tmp_path / "G.sim_v7.json")
    assert ev["mc"]["status"] == "FAILED" and "degenerate" in " ".join(ev["mc"]["reasons"])
    assert ev["gr"]["status"] == "FAILED"


def test_sp_receipt_invariants(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr")])
    (tmp_path / "G.sp_receipt.json").write_text(json.dumps(
        {"trials": 100_000, "runtime_seconds": 3.0, "invariants": {"A": {"targets_conserved": True, "excluded_players_modeled": []}}}))
    ev = evidence("G", tmp_path, tmp_path)
    assert ev["methods"]["sp"]["status"] == "VERIFIED" and ev["three_distinct_methods"]
    (tmp_path / "G.sp_receipt.json").write_text(json.dumps(
        {"trials": 100_000, "runtime_seconds": 3.0, "invariants": {"A": {"targets_conserved": False}}}))
    assert evidence("G", tmp_path, tmp_path)["methods"]["sp"]["status"] == "FAILED"


def test_phase14_marks_missing_without_three_methods(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr"), _rec("bias")])
    ev = evidence("G", tmp_path, None)
    pk = {"game": {"game_id": "G", "home": "A", "away": "B"}, "team_projection": {"x": 1},
          "phase_ledger": [{"phase": 14, "status": "AUTO"}]}
    row = run_phase(14, pk, [], gate={"ran": True}, exec_ev=ev)
    assert row["status"] == "MISSING"
    assert any("bias counts as mc" in m for m in row["missing"])
