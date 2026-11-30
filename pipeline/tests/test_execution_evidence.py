"""Phase 14 execution evidence must be derived from outputs, and bias must never count as an independent method."""
import json

from pipeline.execution_evidence import evidence, sim_v7_evidence
from pipeline.phases import run_phase

H = "a" * 64


SCEN = ("favorite_controls", "competitive", "underdog_chases")
PLAYERS = {"A": [{"gsis": "00-1", "role": "SKILL"}, {"gsis": "00-Q", "role": "QB"}]}
FREQ = {m: {"favorite_controls": .4, "competitive": .2, "underdog_chases": .1, "residual": .3} for m in ("mc", "gr", "bias")}


def _one(method, scen, pid, market, n=100_000, sd=5.0, status="OK", raw=None, shift=0.0):
    return {"method": method, "scenario": scen, "trial_count": n, "raw_trials_generated": raw or 3 * n,
            "execution_status": status, "input_hash": H, "player_id": pid, "market": market,
            "distribution": {"p5": 1, "p10": 2, "median": 5 + shift, "p90": 9 + shift, "p95": 11 + shift, "sd": sd,
                             "mean": 5 + shift},
            "line_probabilities": [{"p_over": .4, "p_under": .6, "p_push": 0}]}


def _rec(method, n=100_000, sd=5.0, status="OK", raw=None):
    """Every required cell x expected market for one method (gr is shifted so it is not a copy of mc)."""
    sh = {"mc": 0.0, "gr": 1.0, "bias": 0.5}[method]
    out = []
    for s_ in SCEN:
        for m in ("targets", "receptions", "rec_yds"):
            out.append(_one(method, s_, "00-1", m, n, sd, status, raw, sh))
        for m in ("pass_att", "pass_yds"):
            out.append(_one(method, s_, "00-Q", m, n, sd, status, raw, sh))
    return out


def _write(tmp, recs, runtime=10.0, players=PLAYERS, freq=FREQ):
    flat = [x for r in recs for x in (r if isinstance(r, list) else [r])]
    p = tmp / "G.sim_v7.json"
    p.write_text(json.dumps({"meta": {"runtime_seconds": runtime, "players": players,
                                      "scenario_frequency_by_method": freq}, "records": flat}))
    return tmp


def test_verified_and_bias_is_derived(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr"), _rec("bias")])
    ev = sim_v7_evidence(tmp_path / "G.sim_v7.json")
    assert ev["mc"]["status"] == ev["gr"]["status"] == "VERIFIED"
    assert ev["bias"]["status"] == "DERIVED_FROM_MC"
    full = evidence("G", tmp_path, None)
    assert full["independent_methods_verified"] == 2 and not full["three_distinct_methods"]


def test_count_only_or_degenerate_outputs_fail(tmp_path):
    deg = [x | {"distribution": {"p5": 0, "p10": 0, "median": 0, "p90": 0, "p95": 0, "sd": 0}} for x in _rec("mc", sd=0.0)]
    _write(tmp_path, [deg, _rec("gr", n=5000)])
    ev = sim_v7_evidence(tmp_path / "G.sim_v7.json")
    assert ev["mc"]["status"] == "FAILED" and "degenerate" in " ".join(ev["mc"]["reasons"])
    assert ev["gr"]["status"] == "FAILED"


def test_sp_receipt_invariants(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr")])
    (tmp_path / "G.sp_receipt.json").write_text(json.dumps(
        {"trials": 100_000, "runtime_seconds": 3.0, "frozen_input_sha256": H,
         "invariants": {"A": {"targets_conserved": True, "carries_conserved": True, "receptions_le_targets": True,
                              "excluded_players_modeled": []}}}))
    ev = evidence("G", tmp_path, tmp_path)
    assert ev["methods"]["sp"]["status"] == "VERIFIED" and ev["three_distinct_methods"]
    (tmp_path / "G.sp_receipt.json").write_text(json.dumps(
        {"trials": 100_000, "runtime_seconds": 3.0, "frozen_input_sha256": H, "invariants": {"A": {"targets_conserved": False}}}))
    assert evidence("G", tmp_path, tmp_path)["methods"]["sp"]["status"] == "FAILED"


def test_phase14_marks_missing_without_three_methods(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr"), _rec("bias")])
    ev = evidence("G", tmp_path, None)
    pk = {"game": {"game_id": "G", "home": "A", "away": "B"}, "team_projection": {"x": 1},
          "phase_ledger": [{"phase": 14, "status": "AUTO"}]}
    row = run_phase(14, pk, [], gate={"ran": True}, exec_ev=ev)
    assert row["status"] == "MISSING"
    assert any("bias counts as mc" in m for m in row["missing"])


# ---------------------------------------------------------------- hardened rejections (2026-11-30)
def _reasons(tmp, method="mc"):
    return " ".join(sim_v7_evidence(tmp / "G.sim_v7.json")[method]["reasons"])


def test_missing_scenario_cell_rejected(tmp_path):
    _write(tmp_path, [[x for x in _rec("mc") if x["scenario"] != "underdog_chases"], _rec("gr")])
    assert "missing scenario cells" in _reasons(tmp_path)


def test_missing_expected_market_rejected(tmp_path):
    _write(tmp_path, [[x for x in _rec("mc") if not (x["market"] == "rec_yds" and x["scenario"] == "competitive")], _rec("gr")])
    assert "missing expected markets" in _reasons(tmp_path)


def test_missing_players_meta_rejected(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr")], players=None)
    assert "meta.players missing" in _reasons(tmp_path)


def test_bad_probability_sum_rejected(tmp_path):
    bad = {m: {"favorite_controls": .5, "competitive": .5, "underdog_chases": .5} for m in ("mc", "gr")}
    _write(tmp_path, [_rec("mc"), _rec("gr")], freq=bad)
    assert "sum to" in _reasons(tmp_path)


def test_non_finite_rejected(tmp_path):
    r = _rec("mc")
    r[0]["distribution"]["mean"] = float("nan")
    _write(tmp_path, [r, _rec("gr")])
    assert "non-finite" in _reasons(tmp_path)


def test_derived_copy_presented_as_independent_rejected(tmp_path):
    mc = _rec("mc")
    gr = [dict(x, method="gr") for x in mc]
    _write(tmp_path, [mc, gr])
    assert "derived method presented as independent" in _reasons(tmp_path, "gr")


def test_sp_hash_and_mandatory_invariants(tmp_path):
    _write(tmp_path, [_rec("mc"), _rec("gr")])
    (tmp_path / "G.sp_receipt.json").write_text(json.dumps(
        {"trials": 100_000, "runtime_seconds": 3.0, "invariants": {"A": {"targets_conserved": True}}}))
    ev = evidence("G", tmp_path, tmp_path)["methods"]["sp"]
    txt = " ".join(ev["reasons"])
    assert ev["status"] == "FAILED" and "sha256 missing" in txt and "mandatory invariants missing" in txt
    f = tmp_path / "in.json"
    f.write_text("{}")
    (tmp_path / "G.sp_receipt.json").write_text(json.dumps(
        {"trials": 100_000, "runtime_seconds": 3.0, "frozen_input": str(f), "frozen_input_sha256": H,
         "invariants": {"A": {"targets_conserved": True, "carries_conserved": True, "receptions_le_targets": True,
                              "excluded_players_modeled": []}}}))
    assert "mismatch" in " ".join(evidence("G", tmp_path, tmp_path)["methods"]["sp"]["reasons"])
