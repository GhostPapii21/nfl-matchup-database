"""Offline tests for tools/weekly_pipeline.py and tools/pipeline_ownership.json."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from tools import weekly_pipeline as P

ROOT = Path(__file__).resolve().parents[2]


def test_map_valid_and_five_canonical_stages_in_order():
    m = P.load_map()
    assert P.validate_map(m) == []
    assert tuple(s["id"] for s in sorted(m["stages"], key=lambda s: s["order"])) == P.STAGE_IDS
    assert set(m["bots"]) == set(P.BOTS)
    assert m["projection_ready"] is False


def test_map_validator_catches_double_claimed_path_and_prefix():
    m = P.load_map()
    m["bots"]["blitz"]["exclusive_paths"].append("tools/")
    m["bots"]["betguru"]["branch_prefixes"].append("blitz/")
    bad = P.validate_map(m)
    assert any("tools/" in b and "claimed by" in b for b in bad)
    assert any("blitz/" in b and "claimed by" in b for b in bad)


def test_map_validator_catches_missing_stage():
    m = P.load_map()
    m["stages"] = [s for s in m["stages"] if s["id"] != "primary_sim"]
    assert P.validate_map(m)


def test_stage_commands_reference_existing_entrypoints():
    m = P.load_map()
    for s in m["stages"]:
        for cmd in s["commands"] + s.get("optional_network_commands", []):
            f = P._module_file(cmd)
            assert f is not None
            if s.get("optional_when_missing"):
                continue
            assert f.exists(), f"{s['id']}: {f} missing"


def test_pregame_plan_orders_stages_and_passes_stage1_manifests_to_primary_sim():
    plan = P.build_plan("2026-12-27", "2026-12-24T12:00:00+00:00")
    assert plan["problems"] == []
    assert [s["id"] for s in plan["stages"]] == list(P.STAGE_IDS[:4])
    assert plan["games"], "week 16 Sunday boards expected on main"
    s1 = plan["stages"][0]["commands"][0]["argv"]
    s3 = plan["stages"][2]["commands"][0]["argv"]
    assert "tools.build_input_manifest" in s1
    assert "tools/sunday_sim_orchestrator.py" in s3 and "--input-manifest" in s3
    assert s3[s3.index("--input-manifest") + 1] == s1[s1.index("--out") + 1]
    assert plan["projection_ready"] is False


def test_postgame_phase_plans_only_grading_without_write():
    plan = P.build_plan("2026-12-27", "2026-12-24T12:00:00+00:00", phase="postgame")
    assert [s["id"] for s in plan["stages"]] == ["postgame_auto_grade"]
    cmds = [c["argv"] for c in plan["stages"][0]["commands"]]
    assert sum("grading.grade" in c for c in cmds) == len(plan["games"])
    assert all("--write" not in c for c in cmds)
    assert any("tools.run_learning_cycle" in c for c in cmds)


def test_plan_flags_bad_inputs():
    assert P.build_plan("1999-01-01", "2026-12-24T12:00:00+00:00")["problems"]
    assert any("offset" in p for p in P.build_plan("2026-12-27", "2026-12-24T12:00:00")["problems"])


def test_run_defaults_to_dry_run_and_executes_nothing(monkeypatch, capsys):
    monkeypatch.setattr(P.subprocess, "call", lambda *a, **k: pytest.fail("dry run must not execute"))
    assert P.main(["run", "--slate", "2026-12-27", "--as-of", "2026-12-24T12:00:00+00:00", "--dry-run"]) == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "dry-run"
    assert P.main(["run", "--slate", "2026-12-27", "--as-of", "2026-12-24T12:00:00+00:00"]) == 0


def test_execute_stops_at_first_required_failure_and_skips_missing_pod_builder():
    plan = P.build_plan("2026-12-27", "2026-12-24T12:00:00+00:00", phase="all")
    calls = []

    def fake(argv, cwd=None):
        calls.append(argv)
        return 1 if "tools.weather_hourly" in argv else 0
    res = P.execute(plan, runner=fake)
    assert res["failed"] is True
    assert res["results"][-1]["stage"] == "injury_weather_lock"
    assert not any("sunday_sim_orchestrator.py" in " ".join(c) for c in calls)

    ok = P.execute(plan, runner=lambda argv, cwd=None: 0)
    pod = [r for r in ok["results"] if r["stage"] == "correlated_pod_builder"]
    if not (ROOT / "slips" / "pod_pricer.py").exists():
        assert pod and pod[0]["status"] == "SKIPPED_NOT_ON_BRANCH"
    assert ok["failed"] is False


def test_ownership_allows_own_paths_and_blocks_others_and_protected():
    r = P.check_ownership("einstein", ["tools/weekly_pipeline.py", "tools/tests/test_weather_hourly.py"], "feat/phase-a-pipeline-weather-20261224")
    assert r["ok"]
    r = P.check_ownership("einstein", ["engines/sim_v7/cli.py", "config/x.json", "evaluation/altline_readiness.py",
                                       "pregame/weather.py", ".github/workflows/offline-tests.yml",
                                       "evaluation/PRISTINE_EVALUATION_PROTOCOL.json", "known_flags/KNOWN_LIMITATIONS.json"],
                          "blitz/something")
    reasons = {v["path"]: v["reason"] for v in r["violations"]}
    assert not r["ok"]
    assert "owned by blitz" in reasons["engines/sim_v7/cli.py"]
    assert "owned by blitz" in reasons["config/x.json"]
    assert "owned by betguru" in reasons["evaluation/altline_readiness.py"]
    assert reasons["pregame/weather.py"].startswith("PROTECTED")
    assert reasons[".github/workflows/offline-tests.yml"].startswith("PROTECTED")
    assert reasons["evaluation/PRISTINE_EVALUATION_PROTOCOL.json"].startswith("PROTECTED")
    assert reasons["known_flags/KNOWN_LIMITATIONS.json"].startswith("PROTECTED")
    assert any("blitz" in v["reason"] for v in r["violations"] if v["path"] is None)


def test_ownership_normalizes_paths_and_unknown_bot():
    assert P.check_ownership("Einstein", ["./tools/a.py"])["ok"]
    assert not P.check_ownership("nobody", ["tools/a.py"])["ok"]
    assert not P.check_ownership("blitz", ["tools\\weekly_pipeline.py"])["ok"]


def test_cli_check_ownership_exit_codes(capsys):
    assert P.main(["check-ownership", "--bot", "einstein", "--paths", "tools/x.py"]) == 0
    assert P.main(["check-ownership", "--bot", "einstein", "--paths", "engines/sim_v7/x.py"]) == 1
    assert P.main(["validate-map"]) == 0
    assert P.main(["stages"]) == 0
    assert P.main(["ownership-table"]) == 0


def test_sunday_sim_orchestrator_still_plain_python_and_manifest_aware():
    src = (ROOT / "tools" / "sunday_sim_orchestrator.py").read_text(encoding="utf-8")
    ast.parse(src)
    assert "--input-manifest" in src


def test_pipeline_never_calls_odds_api_or_sets_projection_ready():
    for name in ("tools/weekly_pipeline.py", "tools/pipeline_ownership.json"):
        src = (ROOT / name).read_text()
        assert "odds-api" not in src.lower() and "ODDS_API_KEY" not in src
        assert '"projection_ready": true' not in src.lower()
