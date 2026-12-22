import json
from pathlib import Path

from tools import week15_native_sim as W

G = "2026_15_BAL_PIT"
T = "2026-12-20T12:00:00Z"


def test_commands_bind_distinct_native_modules_to_one_clock(tmp_path):
    for stage, module in (("sim_v7", "engines.sim_v7.cli"), ("spatial", "engines.spatial.slate"),
                          ("dooe", "engines.dooe.slate")):
        argv = W.command(stage, G, tmp_path, tmp_path, n=300, cutoff="2026-12-20", forecast_at=T, seed=1)
        assert argv[2] == module and argv.count(T) == 1
        if stage != "sim_v7":
            assert argv[argv.index("--frozen")+1] == str(tmp_path)


def test_missing_native_board_writes_refusal_without_invoking_models(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(W, "ROOT", repo)
    monkeypatch.setattr(W.subprocess, "check_output", lambda args, **kw: "a"*40 if args[1] == "rev-parse" else "")
    import sunday.kickoff
    from datetime import datetime, timezone
    monkeypatch.setattr(sunday.kickoff, "nfl_official_kickoff", lambda *a: {
        "status": "OK", "pregame_capture": True, "as_of": T, "retrieved_utc": T,
        "kickoff_utc": datetime(2026, 12, 20, 18, tzinfo=timezone.utc)})
    def unexpected(*a, **kw):
        raise AssertionError("model dispatched on missing board")
    monkeypatch.setattr(W.subprocess, "run", unexpected)
    out = tmp_path / "out"
    got = W.run(G, out, n=300, cutoff="2026-12-20", forecast_at=T, seed=1, timeout=60)
    assert got == json.loads((out / G / "native_receipt.json").read_text())
    assert got["status"] == "REFUSED" and not got["accepted"] and got["stages"] == {}


def test_acceptance_requires_all_native_cells_three_stage_recall_and_real_deadline():
    cells = [{"method": m, "scenario": s, "trial_count": 100_000, "status": "OK"}
             for m in ("mc", "gr", "bias") for s in W.PRIMARY]
    r = {"completed_before_kickoff": True, "trials_requested": 100_000,
         "ghost6_recall": {"status": "VERIFIED"},
         "stages": {s: {"status": "EXECUTED", "recall_verified": True} for s in W.SUFFIX},
         "sim_v7_acceptance": {"status": "EXECUTED", "primary_cells": cells}}
    assert W.accepted_full(r)
    assert not W.accepted_full(r | {"trials_requested": 300})
    assert not W.accepted_full(r | {"completed_before_kickoff": False})
    cells[-1]["status"] = "REFUSED_BIAS_NOT_CALIBRATED"
    assert not W.accepted_full(r)


def test_restored_state_binds_bytes_and_refuses_other_changes(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(W, "ROOT", tmp_path)
    name = "research/learning_memory/ledger.json"
    path = tmp_path / name
    path.parent.mkdir(parents=True)
    path.write_text("{}")
    monkeypatch.setattr(W.subprocess, "check_output", lambda *a, **kw: f" M {name}\0")
    with pytest.raises(ValueError, match="non-allowlisted"):
        W.state_hashes(False)
    first = W.state_hashes(True)
    assert first[name]
    path.write_text('{"changed":true}')
    assert W.state_hashes(True)[name] != first[name]
    monkeypatch.setattr(W.subprocess, "check_output", lambda *a, **kw: " M engines/sim_v7/cli.py\0")
    with pytest.raises(ValueError, match="non-allowlisted"):
        W.state_hashes(True)


def test_ghost6_recall_is_separate_from_sim_artifact(tmp_path):
    from ghost6.core import content_hash
    game_dir = tmp_path / G
    file = game_dir / "sim_v7" / "ghost6_recall" / f"{G}.json"
    file.parent.mkdir(parents=True)
    kickoff = "2026-12-20T18:00:00Z"
    doc = {"schema": "ghost6-recall-receipt/1", "game_id": G, "entrypoint": "sim_v7.cli.run",
           "projection_ready": False, "silent_bypass": False, "as_of": T, "kickoff": kickoff,
           "state": "RESEARCH_ONLY"}
    doc["receipt_id"] = content_hash(doc)
    file.write_text(json.dumps(doc))
    rec = W.collect_ghost6(G, game_dir, tmp_path, T, kickoff)
    assert rec["status"] == "VERIFIED" and rec["state"] == "RESEARCH_ONLY" and rec["sha256"]
    doc["state"] = "pretend"
    file.write_text(json.dumps(doc))
    assert W.collect_ghost6(G, game_dir, tmp_path, T, kickoff)["status"] == "REFUSED"
