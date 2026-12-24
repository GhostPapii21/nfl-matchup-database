"""Track A overhaul regressions: sign-flipped lessons disabled, one ledger, orchestrator restored,
and every eligible sim_v7 CLI caller passing --input-manifest."""
import ast
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from engines import miss_correction
from engines.learning_memory import current_lessons, empty_ledger, load, recall
from engines.lesson_ledger_union import (
    DISABLED,
    SNAPSHOT,
    disabled_lesson_ids,
    is_disabled,
    merge_snapshot,
    snapshot_lessons,
)
from engines.miss_correction import can_come_back, correct_misses

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "research" / "learning_memory" / "ledger.json"


def _git_show(ref):
    done = subprocess.run(["git", "show", ref], cwd=ROOT, capture_output=True, text=True)
    if done.returncode:
        pytest.skip(f"{ref} not available in this checkout")
    return json.loads(done.stdout)


def _miss(**over):
    row = {
        "lesson_id": "miss-1", "evidence_hash": "e-miss", "engine": "defense", "subject_role": "defense",
        "subject_id": "LEAGUE", "signal_id": "receiver_yards_leak_persists", "situation": "receiver_yards_leak_persists",
        "claim": "The leak repeats.", "direction": 1, "support_n": 44, "oppose_n": 83, "week_span": 9,
        "source_game_ids": ["g1"], "evidence_as_of": "2026-11-30T21:00:00Z", "weight": 0.02, "shrink_k": 8.0,
        "status": "quarantined", "holdout_improved": False, "holdout_n": 20, "holdout_brier_candidate": 0.2584,
        "holdout_brier_baseline": 0.25, "supersedes": None, "pregame_safe": True, "projection_ready": False,
        "created_at": "2026-11-30T21:00:00Z",
    }
    row.update(over)
    return row


# ---------------------------------------------------------------- sign flips
def test_sign_flip_approval_is_off():
    assert miss_correction.SIGN_FLIP_APPROVAL_ENABLED is False


def test_a_failed_lesson_is_never_flipped_into_an_active_lesson():
    doc = empty_ledger()
    doc["lessons"].append(_miss())
    before = json.dumps(doc, sort_keys=True)
    assert can_come_back(_miss()) is False
    assert correct_misses(doc) == []
    assert json.dumps(doc, sort_keys=True) == before
    assert not any(str(l["signal_id"]).endswith("_comes_back") for l in doc["lessons"])


def test_disabled_list_names_exactly_the_35_live_sign_flipped_lessons():
    listed = json.loads(DISABLED.read_text())
    ids = disabled_lesson_ids()
    assert len(ids) == 35
    assert listed["projection_ready"] is False
    live = _git_show("origin/data/learning-state:research/learning_memory/ledger.json")
    flipped = {l["lesson_id"] for l in live["lessons"] if str(l["signal_id"]).endswith("_comes_back")}
    assert flipped == set(ids)


def test_unified_ledger_holds_every_lesson_from_both_ledgers_once():
    doc = load(LEDGER)
    ids = [l["lesson_id"] for l in doc["lessons"]]
    assert len(ids) == len(set(ids)), "duplicate lesson records"
    main = _git_show("origin/main:research/learning_memory/ledger.json")
    live = _git_show("origin/data/learning-state:research/learning_memory/ledger.json")
    union = {l["lesson_id"] for l in main["lessons"]} | {l["lesson_id"] for l in live["lessons"]}
    assert union <= set(ids)
    assert len(ids) == 107
    engines = {l["engine"] for l in doc["lessons"]}
    assert {"defense", "receiving_yards", "receptions", "rushing_yards", "passing_yards", "touchdowns"} <= engines
    assert doc["projection_ready"] is False


def test_all_35_sign_flipped_lessons_are_disabled_and_kept_for_audit():
    doc = load(LEDGER)
    by_id = {l["lesson_id"]: l for l in doc["lessons"]}
    for lid in disabled_lesson_ids():
        assert lid in by_id, "disabled lesson must stay in the ledger for audit"
        assert is_disabled(by_id[lid])
        assert by_id[lid]["status"] == "active", "stored row unchanged; disabled at recall"
    flipped_active = [l for l in current_lessons(doc)
                      if l["status"] == "active" and str(l["signal_id"]).endswith("_comes_back")]
    assert len(flipped_active) == 35
    usable = [l for l in current_lessons(doc) if l["status"] == "active" and not is_disabled(l)]
    assert usable and all(l["engine"] == "defense" for l in usable)


def test_recall_sees_player_engine_lessons_and_rejects_sign_flipped_ones():
    doc = load(LEDGER)
    flipped = next(l for l in doc["lessons"] if l["lesson_id"] in disabled_lesson_ids()
                   and l["engine"] != "defense")
    receipt = recall(doc, engine=flipped["engine"], subject_role=flipped["subject_role"],
                     subject_id=flipped["subject_id"], situation=flipped["signal_id"],
                     forecast_at="2026-12-23T12:00:00Z", kickoff="2026-12-27T18:00:00Z", features=None)
    rows = [r for r in receipt["lessons"] if r["lesson_id"] == flipped["lesson_id"]]
    assert rows, "player-engine lesson from the learning-state ledger was not recalled at all"
    assert rows[0]["disposition"] == "rejected"
    assert rows[0]["reason"] == "sign_flipped_disabled"


def test_merge_never_overwrites_and_refuses_duplicates():
    doc = {"lessons": [{"lesson_id": "a", "status": "quarantined"}]}
    merge_snapshot(doc, [{"lesson_id": "a", "status": "active"}, {"lesson_id": "b", "status": "active"}])
    assert doc["lessons"] == [{"lesson_id": "a", "status": "quarantined"}, {"lesson_id": "b", "status": "active"}]
    assert len(snapshot_lessons(SNAPSHOT)) == 53


def test_other_ledger_paths_are_not_merged(tmp_path):
    other = tmp_path / "ledger.json"
    doc = empty_ledger()
    other.write_text(json.dumps(doc))
    assert load(other)["lessons"] == []


def test_shadow_store_overlay_never_fires_a_sign_flipped_lesson(tmp_path):
    from learning import lessons_loader
    live_store = subprocess.run(["git", "show", "origin/data/learning-state:learning/lessons_store/lessons_shadow.json"],
                                cwd=ROOT, capture_output=True, text=True)
    if live_store.returncode:
        pytest.skip("learning-state store not available")
    store = tmp_path / "store.json"
    doc = json.loads(live_store.stdout)
    lessons = doc["lessons"]
    flip = next(x for x in lessons if x.get("source_kind") == "ledger"
                and x["condition"]["signal_id"].endswith("_comes_back"))
    # Production has quarantined these since 2026-12-24. Mark this copy eligible so the loader's own guard is what is tested.
    flip["status"] = "shadow_eligible"
    store.write_text(json.dumps(doc))
    sig = flip["condition"]["signal_id"]
    base = {"market": flip["scope"].get("market"), "engine": flip["scope"]["engine"],
            "subject_role": flip["scope"]["subject_role"], "subject_id": flip["scope"]["subject_id"],
            "team": None, "opponent": None, "p": 0.5}
    out = lessons_loader.shadow_overlay(base, "2026-12-23", features={sig: {"signal_id": sig, "prior_n": 10,
                                        "prior_rate": 0.6, "league_rate": 0.4}}, store_path=store)
    assert not any(f["id"] == flip["id"] for f in out.get("fired", []))
    assert any(f["id"] == flip["id"] and "sign_flipped_disabled" in f["reason"] for f in out.get("flags", []))


# ---------------------------------------------------------------- orchestrator
ORCH = ROOT / "tools" / "sunday_sim_orchestrator.py"


def test_sunday_sim_orchestrator_is_valid_python_and_not_base64():
    raw = ORCH.read_bytes()
    ast.parse(raw.decode("utf-8"))
    compile(raw, str(ORCH), "exec")
    assert raw.lstrip().startswith(b"#!"), "still looks base64-encoded"
    with pytest.raises(Exception):
        ast.parse(base64.b64decode(raw).decode("utf-8"))


def test_sunday_sim_orchestrator_passes_input_manifest(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "tools"))
    import sunday_sim_orchestrator as O
    calls = []

    def fake_call(cmd, **kw):
        calls.append(list(cmd))
        if "tools.build_input_manifest" in cmd:
            d = Path(cmd[cmd.index("--out") + 1])
            d.mkdir(parents=True, exist_ok=True)
            (d / "g.input_manifest.json").write_text("{}")
        return 0

    monkeypatch.setattr(O.subprocess, "call", fake_call)
    monkeypatch.setattr(sys, "argv", ["x", "--slate", "2026-12-27", "--out", str(tmp_path / "o")])
    O.main()
    build = [c for c in calls if "tools.build_input_manifest" in c]
    run = [c for c in calls if "engines.sim_v7.cli" in c]
    assert build and run
    cmd = run[0]
    assert "--input-manifest" in cmd
    assert cmd[cmd.index("--input-manifest") + 1] == build[0][build[0].index("--out") + 1]


def test_sunday_sim_orchestrator_stops_when_manifests_refuse(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "tools"))
    import sunday_sim_orchestrator as O
    calls = []
    monkeypatch.setattr(O.subprocess, "call", lambda cmd, **kw: calls.append(list(cmd)) or 1)
    monkeypatch.setattr(sys, "argv", ["x", "--slate", "2026-12-06", "--out", str(tmp_path / "o")])
    with pytest.raises(SystemExit) as exc:
        O.main()
    assert exc.value.code == 1
    assert not any("engines.sim_v7.cli" in c for c in calls)


# ---------------------------------------------------------------- CLI callers
CALL = re.compile(r"engines\.sim_v7\.cli[\"\',\s]+run\b")
SKIP_PREFIXES = ("pregame/", ".github/workflows/", "runs/", "outputs/", "research/", "engines/sim_v7/", "engines/spatial/")  # spatial: docstring mentions only
SKIP_SUFFIXES = (".md", ".json", ".txt", ".jsonl", ".csv", ".parquet")


def _callers():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    out = []
    for rel in files:
        if rel.startswith(SKIP_PREFIXES) or rel.endswith(SKIP_SUFFIXES) or rel.startswith("tests/"):
            continue
        path = ROOT / rel
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if CALL.search(text):
            out.append(rel)
    return out


def test_every_eligible_sim_v7_cli_caller_passes_input_manifest():
    callers = _callers()
    assert "tools/sunday_sim_orchestrator.py" in callers
    assert "tools/dual_board_interactive.py" in callers
    missing = [rel for rel in callers if "--input-manifest" not in (ROOT / rel).read_text(encoding="utf-8")]
    assert missing == [], missing


def test_dual_board_interactive_builds_and_passes_input_manifest(monkeypatch, tmp_path):
    from tools import dual_board_interactive as I
    calls = []

    class P:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(cmd, **kw):
        calls.append(list(cmd))
        if "tools.build_input_manifest" in cmd:
            d = Path(cmd[cmd.index("--out") + 1])
            (d / "2026_16_ARI_NO.input_manifest.json").write_text("{}")
        return P()

    monkeypatch.setattr(I.subprocess, "run", fake_run)
    game = {"game_id": "2026_16_ARI_NO", "date": "2026-12-27", "board": {}}
    I.run_sim(game, tmp_path, 100, repo=ROOT)
    run = [c for c in calls if "engines.sim_v7.cli" in c]
    assert run and "--input-manifest" in run[0]


def test_dual_board_interactive_does_not_run_sim_when_manifest_refuses(monkeypatch, tmp_path):
    from tools import dual_board_interactive as I
    calls = []

    class P:
        returncode = 1
        stdout = ""
        stderr = "REFUSED INPUT_AFTER_AS_OF"

    monkeypatch.setattr(I.subprocess, "run", lambda cmd, **kw: calls.append(list(cmd)) or P())
    res = I.run_sim({"game_id": "2026_13_BUF_NE", "date": "2026-12-06", "board": {}}, tmp_path, 100, repo=ROOT)
    assert not any("engines.sim_v7.cli" in c for c in calls)
    assert "input manifest refused" in res["error"]
