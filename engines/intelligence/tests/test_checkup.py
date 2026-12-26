"""The checkup must notice each thing when it goes wrong. Every test breaks one thing on purpose."""
import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from engines.intelligence import brain as B, checkup as C

NOW = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
G, NEXT = "2026_16_AA_BB", "2026_17_CC_DD"
KICKS = {G: "2026-12-27T18:00:00Z", NEXT: "2027-01-03T18:00:00Z"}


def levels(out):
    return [a for a, _ in out]


def frozen(root, game=G, **change):
    row = {"player": "A Back", "market": "rush_yds", "low": 10.0, "projection": 40.0, "high": 90.0, "q": [10.0, 40.0, 90.0], "chance": .55}
    d = {"game_id": game, "made_at": "2026-12-27T16:00:00+00:00", "kickoff_utc": KICKS[game], "projection_ready": False, "players": [row | change.pop("row", {})]} | change
    f = root / B.STORE / "frozen" / f"{game}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d))
    return f


def test_a_looser_judge_is_noticed(monkeypatch):
    assert C.check_rules()[0] == "OK"
    monkeypatch.setattr(B, "MIN_EDGE", 0.0)
    assert C.check_rules()[0] == "FAIL"


def test_finished_games_without_play_data_and_changed_files_are_named(tmp_path):
    f = tmp_path / "pbp.parquet"
    pd.DataFrame({"game_id": ["2026_15_AA_BB"]}).to_parquet(f)
    pin = {"path": "pbp.parquet", "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "season": 2026, "latest_week": 15}
    (tmp_path / "engines").mkdir()
    (tmp_path / "engines/current_inputs.json").write_text(json.dumps({"inputs": {"pbp_2026": pin}}))
    out = C.check_pins(tmp_path, KICKS, NOW)
    assert levels(out) == ["OK", "TODO"] and G in out[1][1] and NEXT not in out[1][1]
    f.write_bytes(b"edited")
    assert levels(C.check_pins(tmp_path, KICKS, NOW)) == ["FAIL"]


@pytest.mark.parametrize("change,says", [
    ({}, None), ({"made_at": "2026-12-27T18:00:00+00:00"}, "after kickoff"), ({"projection_ready": True}, "projection_ready"),
    ({"row": {"projection": 95.0}}, "impossible"), ({"row": {"q": [40.0, 10.0, 90.0]}}, "impossible"), ({"row": {"chance": 1.2}}, "impossible")])
def test_a_bad_frozen_projection_fails(tmp_path, change, says):
    frozen(tmp_path, **change)
    out = C.check_frozen(tmp_path, KICKS, NOW, late=lambda *a: [])
    assert out[0][0] == ("FAIL" if says else "OK") and (says or "") in out[0][1]
    assert ("TODO", f"no projection yet for {NEXT}") in out


def test_a_projection_changed_after_kickoff_is_caught_from_git(tmp_path):
    def git(*a, at="2026-12-27T17:00:00+00:00"):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *a], cwd=tmp_path, check=True, capture_output=True, env={**C.os.environ, "GIT_COMMITTER_DATE": at, "GIT_AUTHOR_DATE": at})
    git("init", "-q")
    frozen(tmp_path)
    git("add", "."); git("commit", "-qm", "before")
    assert C.pushed_late(tmp_path, {G: KICKS[G]}) == []
    frozen(tmp_path, row={"projection": 41.0})
    git("add", "."); git("commit", "-qm", "after", at="2026-12-28T09:00:00+00:00")
    assert C.pushed_late(tmp_path, {G: KICKS[G]}) == [G]


def test_a_game_today_needs_a_run_close_to_kickoff(tmp_path):
    morning = datetime(2026, 12, 27, 13, tzinfo=timezone.utc)
    frozen(tmp_path, made_at="2026-12-27T12:00:00+00:00")
    assert "between 16:00 and 18:00 UTC" in C.check_frozen(tmp_path, KICKS, morning, late=lambda *a: [])[0][1]
    frozen(tmp_path, made_at="2026-12-27T16:30:00+00:00")
    assert not any("kicks off" in t for _, t in C.check_frozen(tmp_path, KICKS, morning + timedelta(hours=4), late=lambda *a: []))


def test_the_soonest_kickoff_is_the_first_job(tmp_path):
    late = "2026_16_EE_FF"
    kicks = KICKS | {late: "2026-12-27T21:00:00Z"}
    frozen(tmp_path, made_at="2026-12-27T12:00:00+00:00")
    frozen(tmp_path, made_at="2026-12-27T12:00:00+00:00").with_name(f"{late}.json").write_text((tmp_path / B.STORE / f"frozen/{G}.json").read_text().replace(KICKS[G], kicks[late]))
    out = C.check_frozen(tmp_path, kicks, datetime(2026, 12, 27, 13, tzinfo=timezone.utc), late=lambda *a: [])
    assert [t.split()[0] for _, t in out[:2]] == [G, late]


def test_a_check_that_could_not_run_is_said_out_loud(tmp_path):
    frozen(tmp_path)
    assert any(a == "TODO" and "shallow" in t for a, t in C.check_frozen(tmp_path, KICKS, NOW, late=lambda *a: None))


def test_profit_is_proven_only_by_enough_frozen_picks():
    assert not C.proven({"games": 0})
    assert not C.proven({"return": [.05, .01, .09], "value_picks": 999})
    assert not C.proven({"return": [.05, -.01, .11], "value_picks": 2000})
    assert C.proven({"return": [.05, .01, .09], "value_picks": 1000})


def test_every_recorded_mistake_has_a_living_test_or_a_next_step():
    items = json.loads(C.MISTAKES.read_text())
    assert len({m["id"] for m in items}) == len(items)
    assert all({"id", "status", "what_happened", "cost", "rule", "source"} <= set(m) and m["status"] in ("GUARDED", "OPEN") for m in items)
    assert levels(C.check_mistakes(C.ROOT, items)) == ["OK"]


@pytest.mark.parametrize("item", [{"status": "GUARDED"}, {"status": "OPEN"}, {"status": "GUARDED", "guard": ["engines/intelligence/tests/test_brain.py::test_that_was_deleted"]}])
def test_an_unguarded_mistake_fails(item):
    assert levels(C.check_mistakes(C.ROOT, [{"id": "X"} | item])) == ["FAIL"]


def test_a_failing_group_is_reported_with_the_test_name(tmp_path):
    (tmp_path / "test_good.py").write_text("def test_a():\n    pass\n")
    (tmp_path / "test_bad.py").write_text("def test_b():\n    assert 0\n")
    out = C.run_tests(tmp_path, {"good": ["test_good.py"], "bad": ["test_bad.py"]})
    assert levels(out) == ["OK", "FAIL", "OK"] and "test_b" in out[1][1]


def test_all_of_this_folders_tests_are_in_a_group():
    listed = {p for v in C.SUITES.values() for p in v}
    assert {f"{C.T}{f.name}" for f in (C.ROOT / C.T).glob("test_*.py")} <= listed
