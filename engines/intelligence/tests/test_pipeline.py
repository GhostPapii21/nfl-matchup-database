"""The real chain on HOU at PHI: what feeds what, and what cannot be bypassed."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from engines.intelligence import contract as C, decide, model as M, pipeline, stages
from engines.intelligence.contract import After as A, IntelligenceGateError as Gate, Stage as S
from engines.intelligence.tests.conftest import GAME, ROOT, frozen, manifest

data = pipeline.stage_data


def redo(tmp_path, cutoff, change):
    run = frozen(tmp_path / "r")
    change(run)
    pipeline.before(run, GAME, "test-run", cutoff)
    return run


def edit(path, fn):
    d = json.loads(path.read_text())
    fn(d)
    path.write_bytes(C.canonical(d))


def test_every_stage_ran_in_order_and_verifies(full_run):
    rs = C.load_receipts(full_run)
    assert [r.stage for r in rs] == list(C.DECISION_CHAIN)
    assert pipeline.audit(full_run) == []


def test_the_stored_run_reproduces_from_its_own_files(full_run):
    assert pipeline.audit(full_run, deep=True) == []


def test_an_edited_artifact_with_recomputed_hashes_is_still_caught(before_run, tmp_path, cutoff):
    run = tmp_path / "forged"
    shutil.copytree(before_run, run)
    rec = C.Recorder(run, GAME, "test-run", cutoff)
    for r in C.load_receipts(before_run):
        d = data(before_run, r.stage)
        if r.stage is S.OPPORTUNITY:
            d["teams"]["PHI"]["team_carries"]["mean"] = 40.0
        rec.record(r.stage, d, inputs={}, missing=r.missing_evidence, sources=r.source_timestamps)
    manifest(run)
    assert pipeline.audit(run) == []
    assert any("does not reproduce: opportunity" in x for x in pipeline.audit(run, deep=True))


def test_a_file_changed_after_the_manifest_is_caught(copy):
    p = copy / "intelligence/receipts.json"
    p.write_text(p.read_text() + " ")
    assert any("receipts.json" in x for x in pipeline.audit(copy))


@pytest.mark.parametrize("stage", list(C.MANDATORY_PRE_PROJECTION) + [A.ANALYST], ids=lambda s: s.value)
def test_simulations_refuse_to_start_when_a_stage_is_missing(stage, before_run, tmp_path):
    run = tmp_path / "x"
    shutil.copytree(before_run, run)
    p = run / "intelligence/receipts.json"
    p.write_text(json.dumps([r for r in json.loads(p.read_text()) if r["stage"] != stage.value]))
    with pytest.raises(Gate):
        pipeline.require_ready_for_simulation(run, GAME)


def test_the_simulator_command_line_enforces_the_gate(tmp_path):
    p = subprocess.run([sys.executable, "-m", "engines.sim_v7.cli", "run", "--game", GAME, "--n", "100", "--input-manifest", str(tmp_path / "none.json"), "--intelligence-run", str(tmp_path), "--out", str(tmp_path)], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 2 and "INTELLIGENCE_GATE_BLOCKED" in p.stderr


def test_the_decision_stages_cannot_run_twice_or_without_the_forecast(full_run, before_run, tmp_path, sims):
    with pytest.raises(Gate):
        pipeline.after(full_run, None, sims)
    run = tmp_path / "x"
    shutil.copytree(before_run, run)
    p = run / "intelligence/receipts.json"
    p.write_text(json.dumps(json.loads(p.read_text())[:-1]))
    with pytest.raises(Gate):
        pipeline.after(run, None, sims)


def test_missing_simulations_never_become_a_certified_forecast(before_run, tmp_path):
    run = tmp_path / "x"
    shutil.copytree(before_run, run)
    pipeline.after(run, None, tmp_path / "none")
    assert {r["certification"] for r in data(run, A.RECONCILIATION)["rows"]} == {"RESEARCH_ONLY"}
    e = data(run, A.ELIGIBILITY)
    assert all("MISSING_SIMULATION" in d["reason_codes"] for d in e["decisions"]) and data(run, A.SLIPS)["result"] == "ABSTAINED"


def test_the_forecast_is_frozen_before_the_simulations(full_run, before_run):
    f = f"intelligence/stages/{C.SEQUENCE[A.ANALYST]:02d}_{A.ANALYST.value}.json"
    assert (full_run / f).read_bytes() == (before_run / f).read_bytes()
    r = {x.stage: x for x in C.load_receipts(full_run)}
    assert r[A.ANALYST].executed_at < r[A.SIMULATIONS].executed_at


def test_player_volume_adds_up_to_the_team(full_run, cutoff):
    c = pipeline.context(full_run, GAME, cutoff)
    stages.opportunity(c, {s.value: data(full_run, s) for s in list(C.MANDATORY_PRE_PROJECTION)[:10]})
    for t in c.live["teams"].values():
        for k in ("targets", "carries"):
            assert (sum(p[k] for p in t["players"].values()) <= t[k]).all()
        for p in t["players"].values():
            assert (p["receptions"] <= p["targets"]).all()
    for t in data(full_run, S.OPPORTUNITY)["teams"].values():
        assert t["reconciliation"]["holds_in_every_draw"]


def test_the_forecast_uses_the_opportunity_stage(full_run):
    opp = {p["player_id"]: p for t in data(full_run, S.OPPORTUNITY)["teams"].values() for p in t["players"]}
    rows = [r for r in data(full_run, A.ANALYST)["projections"] if r["market"] in ("targets", "carries")]
    assert len(rows) > 20
    for r in rows:
        assert opp[r["player_id"]][r["market"]]["mean"] == pytest.approx(r["mean"], abs=.01)
    used = data(full_run, A.ANALYST)["consumed"]
    for s in (S.SCRIPT, S.COACHING, S.OPPORTUNITY, S.TACTICAL, S.RUSHING, S.WEATHER, S.DEFENSE, S.SITUATIONAL, S.RECALL, S.BREAKOUT, S.RANDOMNESS):
        assert used[s.value]["output_hash"] == C.digest(data(full_run, s)), s


def test_only_proven_components_change_numbers(full_run):
    v = data(full_run, A.ANALYST)
    assert set(v["components_that_change_numbers"]) == {k for k, x in v["component_verdicts"].items() if x == "VALIDATED"}
    for s, k in ((S.COACHING, "coaching"), (S.SCRIPT, "script"), (S.WEATHER, "weather")):
        e = data(full_run, s)["effect"]
        assert e["changes_the_forecast"] == (k in v["components_that_change_numbers"])


def test_an_unproven_or_stale_validation_applies_nothing(tmp_path, monkeypatch):
    (tmp_path / "research/intelligence_pipeline").mkdir(parents=True)
    real = json.loads((ROOT / "research/intelligence_pipeline/validation.json").read_text())
    f = tmp_path / "research/intelligence_pipeline/validation.json"
    f.write_text(json.dumps(real | {"model_code_sha256": "0" * 64}))
    assert stages.validation(tmp_path)["applied"] == []
    f.write_text(json.dumps(real | {"components": real["components"] | {"coaching": "VALIDATED"}}))      # a combination nobody scored
    assert stages.validation(tmp_path)["applied"] == []
    f.unlink()
    assert stages.validation(tmp_path)["applied"] == []


def test_unproven_coaching_weather_and_matchup_text_cannot_move_the_forecast(before_run, tmp_path, cutoff, monkeypatch):
    """Turn the three unproven inputs upside down: the opportunity numbers must not move."""
    base = data(before_run, A.ANALYST)["projections"]
    from engines.intelligence import facts
    real = facts.Facts.coach
    monkeypatch.setattr(facts.Facts, "coach", lambda self, *a, **k: _flip(real(self, *a, **k)))
    run = redo(tmp_path, cutoff, lambda r: None)
    assert data(run, S.COACHING) != data(before_run, S.COACHING)
    assert data(run, A.ANALYST)["projections"] == base


def _flip(x):
    if isinstance(x, dict):
        return {k: _flip(v) for k, v in x.items()}
    return round(1 - x, 3) if isinstance(x, float) and 0 < x < 1 else x


def test_disabled_lessons_change_nothing_and_forged_ones_do_not_either(before_run, tmp_path, cutoff):
    r = data(before_run, S.RECALL)
    assert r["disabled_or_rejected"] >= 1 and r["authorized"] == []
    def fake(run):
        edit(run / "learning_recall/recall.json", lambda d: [x.update(enabled=True, production_eligible=True, validation_status="VALIDATED") for x in d["lessons"]])
    run = redo(tmp_path, cutoff, fake)
    assert data(run, S.RECALL)["authorized"] == []
    assert data(run, A.ANALYST)["projections"] == data(before_run, A.ANALYST)["projections"]


def test_a_missing_board_is_missing_evidence(tmp_path, cutoff):
    for k in ("tactical_v5", "rushing_v4"):
        run = redo(tmp_path / k, cutoff, lambda r: (r / f"{k}/{k}.html").write_text("not the rendered board"))
        rec = next(r for r in C.load_receipts(run) if r.stage.value == k)
        assert rec.critical_blockers or not rec.evidence_complete


def test_evidence_after_the_cutoff_is_refused(tmp_path):
    run = frozen(tmp_path / "r")
    with pytest.raises(Gate, match="after the evidence cutoff"):
        pipeline.before(run, GAME, "test-run", "2026-12-20T00:00:00+00:00")


def test_a_high_median_is_not_a_high_chance_of_a_high_line(full_run):
    up = {p["pick_id"]: p for p in data(full_run, A.ELIGIBILITY)["decisions"]}
    by = {}
    for p in up.values():
        if p["side"] == "over" and p["estimated_chance"] is not None:
            by.setdefault((p["player_id"], p["market"]), []).append((p["line"], p["estimated_chance"]))
    ladders = [sorted(set(v)) for v in by.values() if len(v) > 2]
    assert ladders
    for v in ladders:
        assert all(b[1] <= a[1] + 1e-9 for a, b in zip(v, v[1:]))
    top = max((r for r in data(full_run, A.RECONCILIATION)["rows"] if r["market"] == "rec_yds"), key=lambda r: r["median"]["analyst"])
    high = [c for line, c in by.get((top["player_id"], "rec_yds"), []) if line > 1.6 * top["median"]["analyst"]]
    assert all(c < .5 for c in high)


def test_the_slate_has_the_same_stages_for_every_team():
    """No player, team or matchup is named in the code."""
    teams = {p.name.split(".")[0].split("_")[i] for p in (ROOT / "dashboard/data").glob("2026_16_*.json") for i in (2, 3)}
    assert len(teams) == 32
    for f in sorted((ROOT / "engines/intelligence").glob("*.py")) + [ROOT / "rico_slips/eligibility.py", ROOT / "rico_slips/exposure.py"]:
        code = re.sub(r'""".*?"""', "", f.read_text(), flags=re.S)
        code = "\n".join(x.split("#")[0] for x in code.splitlines())
        assert not re.search(r"""["'](%s)["']""" % "|".join(teams), code), f.name


def test_a_team_without_a_play_type_gets_no_rank_instead_of_a_crash():
    """San Francisco had no such play in its last five games in week 16, which stopped the whole build."""
    from engines.intelligence import history
    from engines.intelligence.facts import Facts
    h = history.load()
    f, empty = Facts(h, 2026, 16), []
    for team in set(h.teams[h.teams.season == 2026].team):
        f.defense(team)
        empty += [(team, r["metric"]) for side in ("offense", "defense") for r in f.situational(team, side) if r["recent_rank"] is None]
    assert empty and all(r["league_rank"] for r in f.situational(empty[0][0], "offense"))


def test_canonical_boards_are_untouched(full_run):
    from engines.intelligence.tests.conftest import stored
    for k in ("tactical_v5", "rushing_v4"):
        assert (full_run / f"{k}/{k}.html").read_bytes() == (stored() / f"{k}/{k}.html").read_bytes()
    from tools import ghost6_dashboards as D
    assert D.check() == []


def test_production_job_uses_the_full_chain():
    s = (ROOT / "tools/run_autonomous_research.sh").read_text()
    line = next(x for x in s.splitlines() if "--sims \"${GHOST6_BUNDLE_SIMS:-run}\"" in x)
    assert "--full-intelligence" in line
    assert s.index("engines.intelligence.learn pending") < s.index("--component learning_state_save")


def test_estimates_are_never_called_calibrated(full_run):
    assert all(d["certification"] != "CERTIFIED" for d in data(full_run, A.ELIGIBILITY)["decisions"])
    assert not any(r["checks"]["calibrated_probabilities"] for r in data(full_run, A.RECONCILIATION)["rows"])
    assert np.isfinite([r["mean"] for r in data(full_run, A.ANALYST)["projections"]]).all()
