"""persist_learning_state.sh must merge the append-only Ghost6 journal, never copy over it.

Runs the real script against a local bare repository (LEARNING_STATE_URL), so no network is used.
Regression: on 2026-12-14 a restore copied the state branch's journal over main's and deleted the
github_actions continuity marker that main had committed 20 minutes earlier.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "persist_learning_state.sh"
J = "research/ghost6_state/journal/github_actions/2026-12.jsonl"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _run(cwd, mode, bare):
    env = dict(os.environ, LEARNING_STATE_TOKEN="dummy-not-a-token", LEARNING_STATE_URL=str(bare),
               LEARNING_STATE_BRANCH="data/learning-state")
    return subprocess.run(["bash", str(SCRIPT), mode], cwd=cwd, env=env, capture_output=True, text=True)


def _seed_branch(tmp_path, lines):
    bare = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    seed = tmp_path / "seed"
    (seed / J).parent.mkdir(parents=True)
    (seed / J).write_text("".join(line + "\n" for line in lines))
    _git(seed, "init", "-q", "-b", "data/learning-state")
    _git(seed, "add", "-A")
    _git(seed, "-c", "user.name=t", "-c", "user.email=t@e", "commit", "-q", "-m", "seed")
    _git(seed, "push", "-q", str(bare), "HEAD:refs/heads/data/learning-state")
    return bare


def _branch_journal(tmp_path, bare):
    out = tmp_path / "check"
    _git(tmp_path, "clone", "-q", "--branch", "data/learning-state", str(bare), str(out))
    return (out / J).read_text().splitlines()


def test_restore_keeps_local_records_and_adds_branch_records(tmp_path):
    bare = _seed_branch(tmp_path, ['{"rid":"a"}', '{"rid":"b"}'])
    work = tmp_path / "work"
    (work / J).parent.mkdir(parents=True)
    (work / J).write_text('{"rid":"a"}\n{"rid":"marker"}\n')
    r = _run(work, "restore", bare)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (work / J).read_text().splitlines() == ['{"rid":"a"}', '{"rid":"marker"}', '{"rid":"b"}']


def test_save_keeps_records_only_the_branch_has(tmp_path):
    bare = _seed_branch(tmp_path, ['{"rid":"a"}', '{"rid":"other_writer"}'])
    work = tmp_path / "work"
    (work / J).parent.mkdir(parents=True)
    r = _run(work, "save", bare)   # the stale-base guard: nothing may be saved that was not restored first
    assert r.returncode == 3 and "RESTORE_REQUIRED" in r.stdout
    assert _run(work, "restore", bare).returncode == 0
    (work / J).write_text('{"rid":"a"}\n{"rid":"mine"}\n')
    r = _run(work, "save", bare)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "LEARNING_PERSIST=PUSHED" in r.stdout
    assert _branch_journal(tmp_path, bare) == ['{"rid":"a"}', '{"rid":"other_writer"}', '{"rid":"mine"}']


def test_token_is_never_printed(tmp_path):
    bare = _seed_branch(tmp_path, ['{"rid":"a"}'])
    work = tmp_path / "work"
    work.mkdir()
    r = _run(work, "restore", bare)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "dummy-not-a-token" not in r.stdout + r.stderr
