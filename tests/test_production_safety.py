"""A run that half worked must say so: receipts, the lesson store, continuity and durable game bundles."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tools import execution_receipts as R
from tools import lesson_store_guard as L

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "tools/run_autonomous_research.sh").read_text()
PERSIST = ROOT / "tools/persist_learning_state.sh"


@pytest.fixture(autouse=True)
def _run_id(monkeypatch):
    monkeypatch.setenv("GHOST6_RUN_ID", "test-run")


# --- receipts ---------------------------------------------------------------------------------------------------

def test_receipt_carries_every_required_field(tmp_path):
    (tmp_path / "in.json").write_text("{}")
    assert R.run("x", [sys.executable, "-c", f"open({str(tmp_path / 'o')!r},'w').write('1')"], certifies=True, input_path="in.json", output="o", root=tmp_path) == 0
    row = R.load(tmp_path)["components"][0]
    assert row["component"] == "x" and row["status"] == "COMPLETE" and row["input_sha256"] and row["output_sha256"]
    assert row["output_location"] == "o" and row["recorded_at"] and row["tested_commit"] and row["failure_reason"] is None
    assert row["retry"] == {"attempts": 1, "max_attempts": 1, "exhausted": False} and row["certification_eligible"] is True
    assert R.finish(root=tmp_path)["certification"] == "ELIGIBLE"


def test_failure_keeps_its_exit_code_and_blocks_certification(tmp_path):
    assert R.run("x", [sys.executable, "-c", "raise SystemExit(7)"], certifies=True, retries=1, wait=0, root=tmp_path) == 7
    row = R.load(tmp_path)["components"][0]
    assert row["failure_reason"] == "exit code 7" and row["retry"]["attempts"] == 2 and row["retry"]["exhausted"]
    doc = R.finish(root=tmp_path)
    assert doc["certification"] == "BLOCKED" and doc["projection_ready"] is False


def test_success_without_the_declared_output_is_a_failure(tmp_path):
    assert R.run("x", [sys.executable, "-c", ""], certifies=True, output="never", root=tmp_path) == 1
    assert R.finish(root=tmp_path)["certification"] == "BLOCKED"


def test_retry_recovers_and_timeouts_are_named(tmp_path):
    flag = tmp_path / "flag"
    code = f"import os,sys; p={str(flag)!r}; e=os.path.exists(p); open(p,'w').close(); sys.exit(0 if e else 1)"
    assert R.run("x", [sys.executable, "-c", code], retries=1, wait=0, root=tmp_path) == 0
    assert R.run("slow", [sys.executable, "-c", "import time; time.sleep(9)"], timeout=1, root=tmp_path) == 124
    assert [r["status"] for r in R.load(tmp_path)["components"]] == ["COMPLETE", "TIMED_OUT"]


def test_a_component_that_never_ran_blocks_certification(tmp_path):
    R.record("a", "COMPLETE", certifies=True, root=tmp_path)
    doc = R.finish(6, ["a", "lesson_store"], tmp_path)
    assert any("lesson_store: NOT_REACHED" in b for b in doc["blockers"]) and "run exit code 6" in doc["blockers"]
    assert R.finish(0, [], tmp_path / "empty")["certification"] == "BLOCKED"


def test_command_lines_are_not_stored(tmp_path):
    R.run("x", [sys.executable, "-c", "pass", "secret-looking-argument"], root=tmp_path)
    assert "secret-looking-argument" not in R.path(tmp_path).read_text()


# --- lesson store -----------------------------------------------------------------------------------------------

def _store(ids, ledger):
    return {"schema": L.B.SCHEMA, "projection_ready": False, "generated_et": "t", "sources": {"ledger": {"sha256": L._sha(ledger)}}, "lessons": [{"id": i} for i in ids]}


@pytest.fixture
def paths(tmp_path):
    led, st = tmp_path / "ledger.json", tmp_path / "store.json"
    led.write_text("{}")
    st.write_text(json.dumps(_store(["a", "b"], led)))
    return dict(store_path=st, ledger_path=led, status_path=tmp_path / "status.json", wait=0)


def test_fresh_build_then_ledger_change_is_stale(paths):
    led, st = paths["ledger_path"], paths["store_path"]
    doc = L.build(builder=lambda: st.write_text(json.dumps(_store(["a", "b", "c"], led))), **paths)
    assert doc["status"] == "FRESH" and doc["lessons"] == 3
    kw = {k: paths[k] for k in ("store_path", "ledger_path", "status_path")}
    assert L.status(**kw)["status"] == "FRESH"
    led.write_text('{"new": 1}')
    assert L.status(**kw)["status"] == "STALE"


@pytest.mark.parametrize("bad", ["raise", "lost", "duplicate", "old_ledger", "garbage"])
def test_a_bad_build_restores_the_last_good_store_and_says_degraded(paths, bad):
    led, st, calls = paths["ledger_path"], paths["store_path"], []
    good = st.read_bytes()

    def builder():
        calls.append(1)
        if bad == "raise":
            raise OSError("disk")
        doc = _store({"lost": ["a"], "duplicate": ["a", "b", "b"]}.get(bad, ["a", "b"]), led)
        if bad == "old_ledger":
            doc["sources"]["ledger"]["sha256"] = "0" * 64
        st.write_text("{not json" if bad == "garbage" else json.dumps(doc))
    doc = L.build(builder=builder, **paths)
    assert doc["status"] == "DEGRADED_LAST_KNOWN_GOOD" and len(calls) == 3 and len(doc["errors"]) == 3
    assert st.read_bytes() == good


def test_no_usable_store_is_unavailable(paths):
    paths["store_path"].write_text("{broken")

    def builder():
        raise ValueError("no")
    assert L.build(builder=builder, **paths)["status"] == "UNAVAILABLE"


# --- the Render script ------------------------------------------------------------------------------------------

def test_script_orders_safety_before_risk():
    order = [SCRIPT.index(x) for x in ("persist_learning_state.sh restore || exit 7", 'check --env "$LEARNING_ENV" --strict', "tools.run_learning_cycle", "lesson_store_guard build",
                                       "persist_learning_state.sh save || exit 7", "publish game_boards ||", "GHOST6_BUNDLE_SIMS")]
    assert order == sorted(order)


def test_continuity_and_lesson_store_failures_are_not_swallowed():
    assert 'check --env "$LEARNING_ENV" --strict || OPERATIONAL_FAILURE=1' in SCRIPT
    assert "lesson_store_guard build || OPERATIONAL_FAILURE=1" in SCRIPT
    assert "LESSON_STORE_BUILD_FAILED" not in SCRIPT and "exit 8" in SCRIPT
    assert "trap on_exit EXIT" in SCRIPT


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_the_last_receipt_wins_over_the_copy_saved_earlier(tmp_path):
    """publish() restores before it saves. The restore must not bring back this run's older, unfinished receipt."""
    bare, work = tmp_path / "remote.git", tmp_path / "work"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    rec = "research/learning_state/execution_receipts/r1.json"
    (work / rec).parent.mkdir(parents=True)
    (work / "tools").mkdir()
    shutil.copy(PERSIST, work / "tools")
    (work / rec).write_text("partial")
    body = SCRIPT[SCRIPT.index('RECEIPT="research'):SCRIPT.index("on_exit() {")]
    (work / "p.sh").write_text(f'GHOST6_RUN_ID=r1; OUT=$(mktemp -d)\n{body}\npublish one && echo -n final > {rec} && publish two\n')
    env = dict(os.environ, LEARNING_STATE_TOKEN="dummy-not-a-token", LEARNING_STATE_URL=str(bare), LEARNING_STATE_BRANCH="data/learning-state")
    r = subprocess.run(["bash", "p.sh"], cwd=work, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _git(tmp_path, "--git-dir", str(bare), "show", "data/learning-state:" + rec) == "final"


# --- durable game bundles ---------------------------------------------------------------------------------------

def _git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_bundles_survive_a_fresh_machine_and_cannot_be_rewritten(tmp_path):
    bare = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    seed = tmp_path / "seed"
    seed.mkdir()
    (seed / "f").write_text("x")
    _git(seed, "init", "-q", "-b", "data/learning-state")
    _git(seed, "add", "-A")
    _git(seed, "commit", "-q", "-m", "seed")
    _git(seed, "push", "-q", str(bare), "HEAD:refs/heads/data/learning-state")
    env = dict(os.environ, LEARNING_STATE_TOKEN="dummy-not-a-token", LEARNING_STATE_URL=str(bare), LEARNING_STATE_BRANCH="data/learning-state")
    env.pop("LEARNING_STATE_REPO", None)
    rel = "game_artifacts/2026/week_16/2026_16_HOU_PHI/runs/20261223T000000Z-pregame-00000000/manifest.json"

    def machine(name, text):
        work = tmp_path / name
        (work / rel).parent.mkdir(parents=True)
        (work / rel).write_text(text)
        codes = [subprocess.run(["bash", str(PERSIST), m], cwd=work, env=env, capture_output=True, text=True) for m in ("restore", "save")]
        return codes[-1]
    first = machine("one", "original")
    assert first.returncode == 0 and "PUSHED" in first.stdout, first.stdout + first.stderr
    second = machine("two", "rewritten")
    assert second.returncode == 3 and "ARTIFACT_IMMUTABLE_CONFLICT" in second.stdout
    assert _git(tmp_path, "--git-dir", str(bare), "show", "data/learning-state:" + rel) == "original"


def test_integrity_error_in_the_learning_cycle_is_a_named_failure(monkeypatch, capsys):
    from tools import run_learning_cycle as C

    def broken(*a):
        raise ValueError("hash changed")
    monkeypatch.setattr(C, "run", broken)
    assert C.main(["--ledger", "x"]) == 6 and "LEARNING_CYCLE_FAILED ValueError: hash changed" in capsys.readouterr().err


def test_a_known_exit_code_is_explained_in_the_receipt(tmp_path, monkeypatch):
    from tools import execution_receipts as X
    monkeypatch.setenv("GHOST6_RUN_ID", "meaning")
    assert X.run("bundles", ["bash", "-c", "exit 4"], certifies=True, root=tmp_path, meanings={"4": "incomplete"}) == 4
    assert X.finish(root=tmp_path)["blockers"] == ["bundles: FAILED (incomplete)"]
