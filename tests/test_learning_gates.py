"""Results ingested is not forecasts graded, a stored lesson is not an applied one, and an applied one is not effective."""
from __future__ import annotations

import json
import os
import subprocess
from types import SimpleNamespace

import pytest

from postgame_review import final_watch as FW
from postgame_review import learning_effectiveness as LE
from postgame_review import learning_gates as LG
from postgame_review import original_forecasts as OF
from research.week14_p2_native_grading import reconcile_ledger as R

G = "2026_15_AAA_BBB"
KO = "2026-12-20T18:00:00+00:00"


def _commit(root, when, msg="c"):
    env = {**os.environ, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when}
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@local", "commit", "-qm", msg], cwd=root, check=True, capture_output=True, env=env)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    p = tmp_path / f"pregame/packets/{G}/packet.json"
    p.parent.mkdir(parents=True)
    pk = {"generated_utc": "2026-12-20T17:00:00+00:00", "matchup": {"x": {"player_baselines": {"players": [{"player": "A.B"}]}}}}
    p.write_text(json.dumps(pk))
    sha = _commit(tmp_path, "2026-12-20T17:01:00+00:00")
    p.write_text(json.dumps({**pk, "generated_utc": "2026-12-20T19:00:00+00:00"}))
    _commit(tmp_path, "2026-12-20T19:01:00+00:00")
    return tmp_path, sha


def test_original_packet_is_found_behind_a_postgame_refresh(repo):
    root, sha = repo
    rec = OF.locate(G, KO, root)
    assert [o["commit"] for o in rec["originals"]] == [sha]
    assert rec["originals"][0]["proof"] == "GIT_COMMIT_TIME" and rec["originals"][0]["player_baselines"] == 1
    push = [(OF.parse_ts("2026-12-20T17:01:05Z"), 7, sha)]
    assert OF.locate(G, KO, root, push)["originals"][0]["github_activity_id"] == 7


def test_a_push_after_kickoff_is_not_push_proof(repo):
    root, sha = repo
    late = [(OF.parse_ts("2026-12-20T18:00:01Z"), 7, sha)]
    assert OF.locate(G, KO, root, late)["originals"][0]["proof"] == "GIT_COMMIT_TIME"


def test_a_file_committed_after_kickoff_is_retrospective_whatever_it_claims(repo):
    root, _ = repo
    t = root / OF.THESES / "2026_wk15" / f"{G}.late.json"
    t.parent.mkdir(parents=True)
    t.write_text(json.dumps({"created_at": "2026-12-20T10:00:00+00:00"}))
    _commit(root, "2026-12-21T10:00:00+00:00")
    rec = OF.locate(G, KO, root)
    assert [r["path"] for r in rec["retrospective"]] == [t.relative_to(root).as_posix()]
    assert all(o["class"] == "ORIGINAL_PACKET" for o in rec["originals"])


def test_shallow_history_refuses_instead_of_reporting_nothing_found(repo, tmp_path_factory):
    root, _ = repo
    dest = tmp_path_factory.mktemp("s") / "clone"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{root}", str(dest)], check=True, capture_output=True)
    with pytest.raises(OF.ShallowHistory):
        OF.require_full_history(dest)


EMPTY = LG.ledger_index({"lessons": []})


def test_ingested_results_never_imply_graded_forecasts(tmp_path):
    inv = {"games": {G: {"originals": [{"class": "ORIGINAL_PACKET", "path": "p", "proof": "GITHUB_PUSH", "player_baselines": 40}], "retrospective": []}}}
    rep = LG.evaluate(G, {"final_source": "espn"}, EMPTY, inv, {}, "PASS", tmp_path)
    assert rep["gates"]["FINAL_GAME_DETECTED"]["status"] == "COMPLETE"
    assert rep["gates"]["ORIGINAL_FORECASTS_LOCATED"]["status"] == "COMPLETE"
    assert rep["gates"]["ORIGINAL_FORECASTS_GRADED"]["status"] == "PENDING"
    assert not LG.forecasts_settled(rep) and not rep["learning_complete"]


def test_missing_actuals_leave_the_gate_partial_but_settled(tmp_path):
    inv = {"games": {G: {"originals": [{"class": "ORIGINAL_PACKET", "path": "p", "proof": "GITHUB_PUSH", "player_baselines": 40}], "retrospective": []}}}
    d = tmp_path / "grading/results"
    d.mkdir(parents=True)
    (d / f"{G}.summary.json").write_text(json.dumps({"counts": {"player_projection": {"rows": 10, "actual_known": 9}}}))
    g = LG.evaluate(G, {}, EMPTY, inv, {}, "PASS", tmp_path)
    assert g["gates"]["ORIGINAL_FORECASTS_GRADED"]["status"] == "PARTIAL" and LG.forecasts_settled(g)


def test_no_published_forecast_is_not_applicable_only_after_a_search(tmp_path):
    assert LG.evaluate(G, {}, EMPTY, None, {}, "PASS", tmp_path)["gates"]["ORIGINAL_FORECASTS_LOCATED"]["status"] == "PENDING"
    inv = {"games": {G: {"originals": [], "retrospective": []}}}
    rep = LG.evaluate(G, {}, EMPTY, inv, {}, "PASS", tmp_path)
    assert rep["gates"]["ORIGINAL_FORECASTS_GRADED"]["status"] == "NOT_APPLICABLE" and LG.forecasts_settled(rep)


def _ledger(shift):
    return {"lessons": [{"lesson_id": "L", "signal_id": "s", "subject_role": "defense", "status": "active", "holdout_n": 50, "source_game_ids": [G]}],
            "recalls": [{"recall_id": "r", "lessons": [{"lesson_id": "L", "disposition": "applied"}]}],
            "grades": [{"recall_id": "r", "game_id": "2026_16_CCC_DDD", "shift": shift, "brier_delta": -0.01, "lesson_ids_applied": ["L"]}]}


def test_stored_recalled_applied_and_measured_are_separate(tmp_path):
    games = {G: SimpleNamespace(kickoff_utc="2026-12-20T18:00:00Z"), "2026_16_CCC_DDD": SimpleNamespace(kickoff_utc="2026-12-27T18:00:00Z")}
    st = lambda shift: {k: v["status"] for k, v in LG.evaluate(G, {}, LG.ledger_index(_ledger(shift)), None, games, "PASS", tmp_path)["gates"].items()}  # noqa: E731
    zero = st(0.0)
    assert zero["LESSONS_RECALLED"] == "COMPLETE" and zero["LESSONS_NUMERICALLY_APPLIED"] == "PENDING" and zero["EFFECTIVENESS_MEASURED"] == "PENDING"
    moved = st(-0.03)
    assert moved["LESSONS_NUMERICALLY_APPLIED"] == moved["EFFECTIVENESS_MEASURED"] == "COMPLETE"


def test_missing_film_key_is_blocked_and_named(tmp_path):
    f = {"film": {"status": "PENDING_NO_CREDENTIAL", "missing": ["GEMINI_API_KEY"]}}
    g = LG.evaluate(G, f, EMPTY, None, {}, "PASS", tmp_path)["gates"]["FILM_ANALYZED"]
    assert g["status"] == "BLOCKED" and g["needs"] == ["GEMINI_API_KEY"]


def test_final_watch_stops_short_of_complete_without_graded_forecasts(tmp_path, monkeypatch):
    base = {k: True for k in ("official_final_verified", "play_by_play_ingested", "projection_review_complete", "breakdown_written",
                              "defense_role_cards_updated", "usage_reliance_updated")}
    monkeypatch.setattr(FW, "schedule", lambda s: [])
    monkeypatch.setattr(FW, "current_week", lambda rows, today=None: 15)
    monkeypatch.setattr(FW, "gamebooks", lambda *a, **k: None)
    monkeypatch.setattr(FW, "film_step", lambda gid, g, loader=None: g["film"].update(status="PENDING_NO_CREDENTIAL"))
    monkeypatch.setattr(FW, "receipt", lambda gid, g: {**base, "learning_status": FW.UNGRADED})
    board = {"events": [{"id": "1", "date": "2026-12-20T18:00Z", "status": {"type": {"name": "STATUS_FINAL", "completed": True, "detail": "Final"}},
                         "competitions": [{"competitors": [{"homeAway": "home", "team": {"abbreviation": "BBB"}}, {"homeAway": "away", "team": {"abbreviation": "AAA"}}]}]}]}
    run = lambda: FW.cmd_run(2026, fetch=lambda u: board, state=tmp_path / "s.json", runner=lambda c: (True, []))  # noqa: E731
    assert run()["advanced"][G]["state"] == "RESULTS_COMPLETE_FORECASTS_UNGRADED"
    monkeypatch.setattr(FW, "receipt", lambda gid, g: {**base, "learning_status": "STATS_COMPLETE_FILM_PENDING"})
    assert run()["advanced"][G]["state"] == "STATS_LEARNING_COMPLETE"      # upgrades once the grade lands


def test_a_nudge_toward_the_base_rate_is_not_learning():
    """Every question is true 1 time in 3. The ledger's flat 0.5 baseline calls any nudge down an improvement."""
    doc = {"lessons": [{"lesson_id": "L", "signal_id": "s", "subject_role": "defense"}], "recalls": [{"recall_id": "r", "situation": "q"}], "grades": []}
    for wk in range(1, 9):
        for i in range(120):
            y, late = int(i % 3 == 0), wk > 5
            doc["grades"].append({"recall_id": "r", "game_id": f"2026_{wk:02d}_G{i % 40}_X", "engine": "defense", "outcome": y, "p": 0.47 if late else 0.5,
                                  "baseline_p": 0.5, "shift": -0.03 if late else 0.0, "lesson_ids_applied": ["L"] if late else [],
                                  "brier_delta": (0.47 - y) ** 2 - (0.5 - y) ** 2 if late else 0.0})
    e = LE.proxy_effect(doc)
    assert e["ledger_metric_vs_flat_half"]["mean"] < -0.005           # looks like a win
    assert e["overall"]["all"]["mean"] > 0 and e["overall"]["all"]["verdict"] != "HELPS"


def test_durable_week14_inventory_survives_a_regrade_and_is_never_rewritten(monkeypatch):
    rows = R.records()
    doc = {R.KEY: rows}
    frozen = json.dumps(rows, sort_keys=True)
    moved = [dict(r, evidence={**r["evidence"], "results_file_sha256": "0" * 64}) if i < 5 else r for i, r in enumerate(rows)]
    monkeypatch.setattr(R, "records", lambda: moved)
    out = R.append_original_forecast_grades(doc)
    assert out["added"] == 0 and out["live_source_comparison"] == {"status": "PROVENANCE_ONLY_DRIFT_NOT_APPLIED", "provenance_only": 5,
                                                                    "substantive": 0, "ids_not_in_both": 0, "stored_rows_mutated": 0}
    assert json.dumps(doc[R.KEY], sort_keys=True) == frozen
    with pytest.raises(ValueError, match="canonical"):               # a damaged durable copy is still refused
        R.append_original_forecast_grades({R.KEY: [dict(rows[0], forecast=1), *rows[1:]]})
