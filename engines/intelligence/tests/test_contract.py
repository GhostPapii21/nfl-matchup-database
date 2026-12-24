"""The gate itself, on synthetic receipts."""
from dataclasses import replace

import pytest

from engines.intelligence.contract import (DECISION_CHAIN, MANDATORY_PRE_PROJECTION as PRE, After, IntelligenceGateError as Gate, Recorder, Stage, load_receipts,
                                           require_decision_chain, require_pre_projection_chain)

G, R, T = "2026_16_HOU_PHI", "run-1", "2026-12-24T04:00:00+00:00"


def chain(root, n=len(DECISION_CHAIN), missing_at=None):
    rec = Recorder(root, G, R, T)
    for s in DECISION_CHAIN[:n]:
        rec.record(s, {"stage": s.value}, inputs={"x": 1}, missing=["evidence"] if s is missing_at else [], sources={"board": "2026-12-24T03:00:00Z"})
    return rec


def ok(rs, root=None, protected=True):
    return require_pre_projection_chain(rs, G, R, T, protected=protected, root=root)


def test_the_fourteen_stages_are_in_the_required_order():
    assert [s.value for s in PRE] == ["historical_recall", "team_personnel", "environment", "positional_defense", "tactical_v5", "rushing_v4", "situational_football", "breakout_environment",
                                      "game_script", "coaching_decisions", "opportunity", "game_randomness_intelligence", "production_requirements", "historical_counterevidence"]
    assert DECISION_CHAIN[14] is After.ANALYST and DECISION_CHAIN[15] is After.SIMULATIONS and DECISION_CHAIN[-1] is After.SLIPS


def test_a_complete_chain_passes(tmp_path):
    rec = chain(tmp_path)
    assert ok(rec.receipts[:14], tmp_path) and require_decision_chain(rec.receipts, G, R, T, through=After.SLIPS, root=tmp_path)


@pytest.mark.parametrize("stage", list(PRE), ids=lambda s: s.value)
def test_no_mandatory_stage_can_be_left_out(stage, tmp_path):
    rs = chain(tmp_path, 14).receipts
    with pytest.raises(Gate, match="Missing, duplicated or out-of-order"):
        ok([r for r in rs if r.stage is not stage])


@pytest.mark.parametrize("stage", list(PRE), ids=lambda s: s.value)
def test_missing_evidence_in_any_stage_blocks_certification(stage, tmp_path):
    rs = chain(tmp_path, 14, missing_at=stage).receipts
    assert ok(rs, protected=False)
    with pytest.raises(Gate, match="Certification blocked: " + stage.value):
        ok(rs)


def test_reordering_repeating_and_other_games_are_refused(tmp_path):
    rs = chain(tmp_path, 14).receipts
    for bad in (rs[:3] + [rs[4], rs[3]] + rs[5:], rs[:13] + [rs[12]]):
        with pytest.raises(Gate):
            ok(bad)
    for args in (("2026_16_SF_KC", R, T), (G, "run-2", T), (G, R, "2026-12-24T05:00:00+00:00")):
        with pytest.raises(Gate, match="Incompatible"):
            require_pre_projection_chain(rs, *args)


def test_the_recorder_refuses_to_run_a_stage_early(tmp_path):
    rec = Recorder(tmp_path, G, R, T)
    with pytest.raises(Gate, match="Out of order"):
        rec.record(Stage.OPPORTUNITY, {}, inputs={})
    rec = chain(tmp_path, 13)
    with pytest.raises(Gate, match="Out of order"):
        rec.record(After.ANALYST, {}, inputs={})


def test_forged_and_late_receipts_are_refused(tmp_path):
    rs = chain(tmp_path, 14).receipts
    cases = [replace(rs[5], output_hash="0" * 64), replace(rs[5], executed=False), replace(rs[5], input_hash=""), replace(rs[5], source_timestamps={"x": "2026-12-24T06:00:00Z"}),
             replace(rs[5], executed_at="2020-01-01T00:00:00+00:00"), replace(rs[5], evidence_complete=True, missing_evidence=("hidden",))]
    for bad in cases:
        with pytest.raises(Gate):
            ok(rs[:5] + [bad] + rs[6:], tmp_path)


def test_a_changed_artifact_is_refused(tmp_path):
    rs = chain(tmp_path, 14).receipts
    p = tmp_path / rs[8].artifact
    p.write_text(p.read_text().replace("game_script", "game_scripT", 1))
    with pytest.raises(Gate, match="changed after its receipt"):
        ok(load_receipts(tmp_path), tmp_path)
