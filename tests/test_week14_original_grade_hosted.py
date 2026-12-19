
import json
from pathlib import Path

import pytest
from research.week14_p2_native_grading import reconcile_ledger as R

def test_hosted_append_verified_receipt_and_idempotence():
    doc = {"grades": [{"untouched": 1}], "lessons": [{"production_weight": 0}]}
    assert R.append_original_forecast_grades(doc)["added"] == 4344
    assert R.append_original_forecast_grades(doc)["added"] == 0
    assert doc["grades"] == [{"untouched": 1}]
    assert doc["lessons"] == [{"production_weight": 0}]
    assert all(r["source_class"] != "original_pre_kickoff_blueprint_thesis" for r in doc[R.KEY])

def test_copied_damaged_canonical_ledger_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ROOT", tmp_path)
    p = tmp_path / "research/learning_memory/ledger.json"
    p.parent.mkdir(parents=True)
    p.write_text("{}")
    (tmp_path / ".learning-state-restored-base").write_text("octo/project data/learning-state commit-a\n")
    marker = tmp_path / ".learning-state-restored-ledger"
    marker.write_text("commit-a " + R.fsha(p))
    assert R.verify_canonical_restore(p, "octo/project", "data/learning-state") == "commit-a"
    p.write_text('{"changed": true}')
    with pytest.raises(ValueError, match="checksum"):
        R.verify_canonical_restore(p, "octo/project", "data/learning-state")
    marker.write_text("commit-b " + R.fsha(p))
    with pytest.raises(ValueError, match="checksum"):
        R.verify_canonical_restore(p, "octo/project", "data/learning-state")

def test_replay_does_not_conflate_booleans_and_integers():
    with pytest.raises(ValueError, match="immutable"):
        R.validate_merge([{"grade_id":"g", "projection_ready":0}],
                         [{"grade_id":"g", "projection_ready":False}])

def test_guarded_provider_restore_publish_restore_retains_original_grades(tmp_path, monkeypatch):
    import os
    import subprocess

    script = Path(__file__).resolve().parents[1] / "tools" / "persist_learning_state.sh"
    seed, remote, first, second = (tmp_path / item for item in ("seed", "remote.git", "first", "second"))
    relative = Path("research/learning_memory/ledger.json")
    for directory in (seed, first, second):
        directory.mkdir()
    (seed / relative).parent.mkdir(parents=True)
    (seed / relative).write_text('{"immutable":"original"}')
    def git(directory, *args):
        subprocess.run(["git", *args], cwd=directory, check=True, capture_output=True)
    git(tmp_path, "init", "--bare", str(remote))
    git(seed, "init", "-b", "data/learning-state")
    git(seed, "add", "-A")
    git(seed, "-c", "user.name=t", "-c", "user.email=t@local", "commit", "-m", "seed state")
    git(seed, "push", str(remote), "HEAD:refs/heads/data/learning-state")
    env = dict(os.environ, LEARNING_STATE_TOKEN="local-test", LEARNING_STATE_URL=str(remote),
               LEARNING_STATE_REPO="octo/project", LEARNING_STATE_BRANCH="data/learning-state")
    def persist(directory, mode):
        result = subprocess.run(["bash", str(script), mode], cwd=directory, env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout
    assert "LEARNING_RESTORED" in persist(first, "restore")
    with monkeypatch.context() as m:
        m.setattr(R, "ROOT", first)
        assert R.verify_canonical_restore(first / relative, "octo/project", "data/learning-state")
    state = json.loads((first / relative).read_text())
    assert R.append_original_forecast_grades(state)["added"] == 4344
    (first / relative).write_text(json.dumps(state))
    assert "LEARNING_PERSIST=PUSHED" in persist(first, "save")
    assert not (first / ".learning-state-restored-ledger").exists()
    assert "LEARNING_RESTORED" in persist(second, "restore")
    with monkeypatch.context() as m:
        m.setattr(R, "ROOT", second)
        assert R.verify_canonical_restore(second / relative, "octo/project", "data/learning-state")
    assert json.loads((second / relative).read_text()) == state
