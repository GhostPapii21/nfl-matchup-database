"""tools/ghost6_game_bundle.py: both boards every time, honest gaps, write-once runs, verifiable retrieval."""
import gzip
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tools import ghost6_game_bundle as B

ROOT = Path(__file__).resolve().parents[1]
GID = "2026_16_SF_KC"


def fake_sims(ok=("mc", "gr", "sp"), failures=()):
    def run(game_id, board, forecast, n, out, root):
        return {"independent_methods": {m: {"met_trials": m in ok} for m in ("mc", "gr", "sp")}, "derived_methods": {"bias": {"met_trials": True}}, "failures": list(failures)}
    return run


def make(tmp_path, **kw):
    # The frozen board of a committed bundle: the live one is refreshed several times a day and closes at kickoff.
    frozen = sorted((ROOT / "game_artifacts/2026/week_16" / GID / "runs").glob("*-pregame-*"))[0]
    kw.setdefault("sims", "skip")
    return B.build(GID, store_root=tmp_path, board_raw=gzip.decompress((frozen / "evidence/board.json.gz").read_bytes()),
                   as_of=json.loads((frozen / "manifest.json").read_text())["evidence_cutoff"], **kw)


def test_bundle_has_both_boards_all_parts_and_verifies(tmp_path):
    run, m = make(tmp_path, sims="run", simulator=fake_sims())
    assert tuple(m["components"]) == B.COMPONENTS and len(B.COMPONENTS) == 13
    assert (run / m["dashboards"]["GHOST6_TACTICAL_V5"]).is_file() and (run / m["dashboards"]["GHOST6_RUSHING_V4"]).is_file()
    assert m["components"]["three_simulation_methods"]["status"] == "COMPLETE"
    assert m["matchup_data"]["sha256"] and m["dashboards"]["source_sha256"] and m["tested_commit"]
    assert B.RUN.match(m["run_id"]) and run.parent.parent == B.game_dir(GID, tmp_path) and B.verify(run) == []
    # unreviewed evidence and an unapproved look must keep the breakdown open
    assert m["breakdown_complete"] is False and m["production_certified"] is False and m["projection_ready"] is False


def test_missing_parts_are_named_not_filled(tmp_path):
    _, m = make(tmp_path)
    assert m["components"]["three_simulation_methods"]["status"] == "BLOCKED"
    assert m["components"]["player_projections"]["missing"] and "projections/players.json" not in m["files"]
    for name, c in m["components"].items():
        assert c["status"] not in ("PARTIAL", "BLOCKED") or c["missing"], name


def test_the_recalibrated_method_never_stands_in_for_a_third(tmp_path):
    _, m = make(tmp_path, sims="run", simulator=fake_sims(ok=("mc", "gr"), failures=["spatial: x"]))
    assert m["components"]["three_simulation_methods"]["status"] == "PARTIAL"


def test_tampering_missing_and_extra_files_are_found(tmp_path):
    run, m = make(tmp_path)
    (run / "tactical_v5/tactical_v5.html").write_text("changed")
    (run / "extra.txt").write_text("x")
    (run / "learning_recall/recall.json").unlink()
    bad = " ".join(B.verify(run))
    assert "changed: tactical_v5" in bad and "not in manifest: extra.txt" in bad and "missing: learning_recall" in bad


def test_a_board_after_kickoff_is_refused(tmp_path):
    with pytest.raises(ValueError):
        B.part("BLOCKED")
    _, m = B.build(GID, store_root=tmp_path, as_of="2026-12-29T12:00:00+00:00", sims="skip")
    assert m["components"]["tactical_intelligence_v5"]["status"] == "BLOCKED" and m["dashboards"]["GHOST6_TACTICAL_V5"] is None


def test_postgame_never_substitutes_a_later_board(monkeypatch, tmp_path):
    monkeypatch.setattr(B, "original_board", lambda *a: (None, None))
    with pytest.raises(ValueError, match="NO_ORIGINAL_PREGAME_BOARD"):
        B.build("2026_15_NE_KC", "postgame", store_root=tmp_path)


@pytest.mark.parametrize("gid", ["../../etc", "2026_16_hou_PHI", "2026_16_HOU", ""])
def test_bad_game_ids_are_rejected(gid):
    with pytest.raises(ValueError):
        B.parse_game(gid)


def test_qb_evidence_keeps_its_own_dates(tmp_path):
    gid = "2026_16_HOU_PHI"
    src = ROOT / "pregame/qb_evidence" / f"{gid}.json"
    if not src.exists():
        pytest.skip("evidence not in this checkout")
    board = {"sources": {"rosters": {"url": "u", "sha256": "s", "retrieved_utc": "r"}}}
    doc = json.loads(B.qb_scenario(gid, board, "2026-12-24T12:00:00+00:00", "2026-12-24", tmp_path).read_text())
    assert doc["as_of"] == "2026-12-24T12:00:00+00:00" and doc["roster_snapshot"]["sha256"] == "s"
    assert doc["team_evidence"] == json.loads(src.read_text())["team_evidence"]
    assert B.qb_scenario("2026_16_SF_KC", board, "x", "y", tmp_path) is None


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_fetch_brings_a_run_to_a_fresh_checkout(tmp_path):
    remote, fresh = tmp_path / "remote", tmp_path / "fresh"
    remote.mkdir()
    run, m = make(remote)
    git = lambda cwd, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@e", *a], cwd=cwd, check=True, capture_output=True)
    git(remote, "init", "-q", "-b", B.BRANCH)
    git(remote, "add", "-A")
    git(remote, "commit", "-q", "-m", "x")
    git(tmp_path, "init", "-q", "fresh")
    git(fresh, "remote", "add", "origin", str(remote))
    assert B.fetch(GID, fresh) == len(m["files"]) + 1
    assert B.verify(B.runs(GID, fresh)[-1]) == []
    (B.runs(GID, fresh)[-1] / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="IMMUTABLE_RUN_DIFFERS"):
        B.fetch(GID, fresh)


def test_next_slate_looks_ahead_but_not_back():
    if not (ROOT / "dashboard/data/2026_16_HOU_PHI.json").exists():
        pytest.skip("board not in this checkout")
    assert B.next_slate("2026-12-23", 2, at=B.utc("2026-12-23T12:00:00Z")) == "2026-12-24"
    assert B.next_slate("2026-12-23", 0, at=B.utc("2026-12-23T12:00:00Z")) == ""
    assert B.next_slate("2026-12-24", 0, at=B.utc("2026-12-25T02:00:00Z")) == ""      # already kicked off


def test_failure_reason_is_the_real_error_not_the_last_line():
    p = subprocess.CompletedProcess([], 1, "G: FAILED ValueError('no roster')\n", "GHOST6_RECALL state=RESEARCH_ONLY\n")
    assert "no roster" in B._tail(p) and B._tail(subprocess.CompletedProcess([], 3, "", "")) == "exit 3"


def test_a_scenario_the_engine_could_not_fill_is_named(tmp_path):
    def rare(*a, **k):
        return {"independent_methods": {"mc": {"met_trials": True}, "sp": {"met_trials": True},
                "gr": {"met_trials": False, "engine_status": {"underdog_chases": "PARTIAL_SCENARIO_RARE"}}}, "derived_methods": {}, "failures": []}
    _, m = make(tmp_path, sims="run", simulator=rare)
    c = m["components"]["three_simulation_methods"]
    assert c["status"] == "PARTIAL" and c["missing"] == ["100,000 trials for gr (underdog_chases: PARTIAL_SCENARIO_RARE)"]


def test_owner_approval_is_tied_to_the_renderer_that_was_approved(tmp_path):
    for f in ("dashboards/registry.json", "tools/ghost6_dual_board_render.py"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, tmp_path / f)
    assert B.visually_approved(tmp_path)
    (tmp_path / "tools/ghost6_dual_board_render.py").write_text("# changed\n")
    assert not B.visually_approved(tmp_path)
