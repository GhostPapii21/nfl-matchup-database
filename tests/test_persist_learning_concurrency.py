"""Offline integration tests for concurrent durable learning writers."""
import os
from pathlib import Path
import subprocess


SCRIPT = Path(__file__).resolve().parents[1] / "tools/persist_learning_state.sh"
LEDGER = "research/learning_memory/ledger.json"


def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def fixture(tmp_path):
    remote = tmp_path / "state.git"
    git(tmp_path, "init", "--bare", "-q", str(remote))
    git(remote, "symbolic-ref", "HEAD", "refs/heads/data/learning-state")
    env = {**os.environ, "LEARNING_STATE_TOKEN": "not-a-real-credential",
           "LEARNING_STATE_BRANCH": "data/learning-state",
           "LEARNING_STATE_URL": remote.as_uri()}
    return remote, env


def invoke(cwd, env, mode):
    return subprocess.run(["bash", str(SCRIPT), mode], cwd=cwd, env=env,
                          text=True, capture_output=True, check=False)


def write(cwd, payload):
    path = cwd / LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload)


def test_stale_writer_cannot_replace_concurrent_grades(tmp_path):
    remote, env = fixture(tmp_path)
    a, b = tmp_path / "first", tmp_path / "second"
    a.mkdir()
    b.mkdir()
    assert invoke(a, env, "restore").returncode == 0
    write(a, '{"grades":["initial"]}')
    assert "LEARNING_PERSIST=PUSHED" in invoke(a, env, "save").stdout
    assert invoke(a, env, "restore").returncode == 0
    assert invoke(b, env, "restore").returncode == 0
    write(a, '{"grades":["initial","writer-a"]}')
    assert "LEARNING_PERSIST=PUSHED" in invoke(a, env, "save").stdout
    write(b, '{"grades":["initial","writer-b"]}')
    rejected = invoke(b, env, "save")
    assert rejected.returncode == 3
    assert "LEARNING_PERSIST=STALE_RESTORE" in rejected.stdout
    assert git(remote, "show", f"HEAD:{LEDGER}") == '{"grades":["initial","writer-a"]}'
    assert invoke(b, env, "restore").returncode == 0
    assert "LEARNING_PERSIST=UNCHANGED" in invoke(b, env, "save").stdout


def test_requires_successful_restore(tmp_path):
    remote, env = fixture(tmp_path)
    writer = tmp_path / "writer"
    writer.mkdir()
    write(writer, '{"grades":["unrestored"]}')
    assert "LEARNING_PERSIST=RESTORE_REQUIRED" in invoke(writer, env, "save").stdout
    assert invoke(writer, env, "restore").returncode == 0
    env["LEARNING_STATE_URL"] = (tmp_path / "missing.git").as_uri()
    assert "LEARNING_PERSIST=STATE_READ_FAILED" in invoke(writer, env, "restore").stdout
    env["LEARNING_STATE_URL"] = remote.as_uri()
    assert "LEARNING_PERSIST=RESTORE_REQUIRED" in invoke(writer, env, "save").stdout

def test_provider_cannot_silently_skip_when_token_is_missing(tmp_path):
    remote, env = fixture(tmp_path)
    writer = tmp_path / "writer"
    writer.mkdir()
    env.pop("LEARNING_STATE_TOKEN")
    for mode in ("restore", "save"):
        refused = invoke(writer, env, mode)
        assert refused.returncode == 4
        assert "LEARNING_PERSIST=MISSING_TOKEN" in refused.stdout
