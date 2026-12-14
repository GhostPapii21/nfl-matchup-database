"""Acceptance tests for the final-status trigger, film honesty, role memory, reliance and the durable store.

Synthetic inputs only where a live provider would be needed; the live Week 14 run is recorded in
research/learning_state/ and research/postgame_learning_2026-12-14/README.md.
"""
from __future__ import annotations

import json
import urllib.error

import numpy as np
import pandas as pd
import pytest

from engines import defense_role_memory as DRM
from engines import film_providers as FP
from engines import usage_reliance as UR
from postgame_review import final_watch as FW
from tools import verify_durable_store as VDS


def board(status="STATUS_FINAL", completed=True):
    return {"events": [{"id": "1", "date": "2026-12-14T01:15Z", "status": {"type": {"name": status, "completed": completed, "detail": "Final"}},
                        "competitions": [{"competitors": [{"homeAway": "home", "team": {"abbreviation": "JAX"}},
                                                          {"homeAway": "away", "team": {"abbreviation": "PIT"}}]}]}]}


@pytest.fixture
def fw(tmp_path, monkeypatch):
    monkeypatch.setattr(FW, "schedule", lambda season: [{"season": "2026", "week": "14", "game_id": "2026_14_PIT_JAX", "gameday": "2026-12-14", "result": ""}])
    monkeypatch.setattr(FW, "current_week", lambda rows, today=None: 14)
    monkeypatch.setattr(FW, "RECEIPTS", tmp_path / "receipts")
    ok = {"official_final_verified": True, "play_by_play_ingested": True, "projections_graded": True, "projection_review_complete": True, "breakdown_written": True,
          "defense_role_cards_updated": True, "usage_reliance_updated": True, "learning_status": "STATS_COMPLETE_FILM_PENDING"}
    monkeypatch.setattr(FW, "receipt", lambda gid, g: ok)
    monkeypatch.setattr(FW, "gamebooks", lambda *a, **k: None)
    monkeypatch.setattr(FW, "film_step", lambda gid, g, loader=None: g["film"].update(status="PENDING_NO_CREDENTIAL"))
    return tmp_path / "state.json"


def test_autonomous_trigger_starts_from_final_status(fw):
    calls = []
    r = FW.cmd_run(2026, fetch=lambda u: board(), state=fw, runner=lambda cmd: (calls.append(cmd[0]) or (True, ["ok"])))
    assert r["newly_final"] == ["2026_14_PIT_JAX"]
    assert r["advanced"]["2026_14_PIT_JAX"]["state"] == "STATS_LEARNING_COMPLETE"
    assert "postgame_review.game_review" in calls and "postgame_review.game_breakdown" in calls


def test_not_final_does_not_trigger(fw):
    r = FW.cmd_run(2026, fetch=lambda u: board("STATUS_IN_PROGRESS", False), state=fw, runner=lambda cmd: (True, []))
    assert r["newly_final"] == [] and r["advanced"] == {}


def test_ten_reruns_create_no_duplicates(fw):
    runs = []
    for _ in range(10):
        FW.cmd_run(2026, fetch=lambda u: board(), state=fw, runner=lambda cmd: (runs.append(cmd[0]) or (True, [])))
    doc = json.loads(fw.read_text())
    g = doc["games"]["2026_14_PIT_JAX"]
    assert [h["to"] for h in g["history"]].count("GAME_FINAL_DETECTED") == 1
    assert runs.count("postgame_review.game_review") == 1  # graded once, never again


def test_provider_outage_recovers_from_schedule(fw, monkeypatch):
    monkeypatch.setattr(FW, "schedule", lambda season: [{"season": "2026", "week": "14", "game_id": "2026_14_PIT_JAX", "gameday": "2026-12-14", "result": "3"}])

    def down(u):
        raise urllib.error.URLError("espn down")
    r = FW.cmd_run(2026, fetch=down, state=fw, runner=lambda cmd: (True, []))
    assert r["espn"].startswith("ESPN unavailable")
    assert r["newly_final"] == ["2026_14_PIT_JAX"]


def test_failed_step_retries_with_backoff_then_dead_letters(fw):
    for i in range(FW.MAX_ATTEMPTS):
        doc = json.loads(fw.read_text()) if fw.exists() else None
        if doc:
            doc["games"]["2026_14_PIT_JAX"].pop("next_retry_at", None)  # pretend the backoff elapsed
            fw.write_text(json.dumps(doc))
        FW.cmd_run(2026, fetch=lambda u: board(), state=fw, runner=lambda cmd: (False, ["boom"]))
    doc = json.loads(fw.read_text())
    assert doc["games"]["2026_14_PIT_JAX"]["state"] == "DEAD_LETTER"
    assert doc["dead_letter"][0]["game_id"] == "2026_14_PIT_JAX"
    assert FW.backoff(1).total_seconds() == 600 and FW.backoff(20).total_seconds() == 720 * 60




def test_successful_retry_clears_stale_error(fw):
    # A failed first attempt is retained until all statistical artifacts succeed.
    FW.cmd_run(2026, fetch=lambda u: board(), state=fw, runner=lambda cmd: (False, ["temporary failure"]))
    doc = json.loads(fw.read_text())
    assert "last_error" in doc["games"]["2026_14_PIT_JAX"]
    doc["games"]["2026_14_PIT_JAX"].pop("next_retry_at", None)  # retry is due
    fw.write_text(json.dumps(doc))

    result = FW.cmd_run(2026, fetch=lambda u: board(), state=fw, runner=lambda cmd: (True, ["recovered"]))
    recovered = json.loads(fw.read_text())["games"]["2026_14_PIT_JAX"]
    assert result["advanced"]["2026_14_PIT_JAX"]["state"] == "STATS_LEARNING_COMPLETE"
    assert "last_error" not in recovered

def test_lease_held_by_other_environment_blocks_double_grading(fw):
    FW.cmd_run(2026, fetch=lambda u: board("STATUS_IN_PROGRESS", False), state=fw, runner=lambda cmd: (True, []))
    doc = json.loads(fw.read_text())
    g = doc["games"]["2026_14_PIT_JAX"]
    g.update(state="GAME_FINAL_DETECTED", lease={"owner": "render:x:1", "expires": "2999-01-01T00:00:00Z"})
    fw.write_text(json.dumps(doc))
    assert "2026_14_PIT_JAX" not in FW.due_games(json.loads(fw.read_text()))


def test_film_is_never_claimed_without_credentials(monkeypatch):
    for k in ("YOUTUBE_API_KEY", "GEMINI_API_KEY", "XAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    v = FP.discover_youtube({"game_id": "g", "away": "NO", "home": "CAR", "week": 14, "kickoff": "2026-12-13T18:00:00Z"})
    assert v["status"] == "PENDING_NO_CREDENTIAL" and v["missing"] == ["YOUTUBE_API_KEY"]
    w = FP.watch_gemini({"game_id": "g", "away": "NO", "home": "CAR", "week": 14}, {"url": "u", "video_id": "v"}, [])
    assert w["status"] == "PENDING_NO_CREDENTIAL"


def test_text_only_response_is_not_film():
    assert FP.video_tokens({"promptTokensDetails": [{"modality": "TEXT", "tokenCount": 900}]}) == 0
    assert FP.video_tokens({"promptTokensDetails": [{"modality": "VIDEO", "tokenCount": 5000}]}) == 5000


def test_title_match_requires_both_teams_and_week():
    assert FP.match_title("Saints vs. Panthers Game Highlights | NFL 2026 Week 14", "NO", "CAR", 14)
    assert not FP.match_title("Saints vs. Panthers Game Highlights | NFL 2026 Week 10", "NO", "CAR", 14)
    assert not FP.match_title("Saints vs. Buccaneers Highlights", "NO", "CAR", 14)


def plays():
    rows = []
    pid = 0
    for wk, (off, de) in enumerate([("CAR", "TB"), ("CAR", "ATL"), ("CAR", "NO")], start=1):
        for who, n, yds in (("W1", 8, 12), ("W2", 6, 9), ("W3", 3, 5)):
            for _ in range(n):
                pid += 1
                big = wk == 3 and who == "W3"
                rows.append({"game_id": f"2026_{wk:02d}_{off}_{de}", "week": wk, "posteam": off, "defteam": de, "play_type": "pass",
                             "receiver_player_id": who, "receiver_player_name": who, "rusher_player_id": None, "rusher_player_name": None,
                             "complete_pass": 1, "receiving_yards": (yds * 3 if big else yds), "rushing_yards": None, "pass_location": "left",
                             "air_yards": 8, "yards_after_catch": 2, "two_point_attempt": 0, "touchdown": 0, "td_player_id": None,
                             "td_player_name": None, "down": 1, "yardline_100": 50, "desc": "pass", "play_id": pid, "qtr": 4,
                             "score_differential": -10, "pass_touchdown": 0, "rush_touchdown": 0})
    return pd.DataFrame(rows)


def roster():
    return pd.DataFrame([{"team": "CAR", "position": "WR", "status": "ACT", "full_name": w, "gsis_id": w, "week": wk}
                         for wk in (1, 2, 3, 4) for w in ("W1", "W2", "W3")])


def test_roles_come_from_prior_games_not_the_box_score():
    _doc, roles, lines = DRM.build(2026, 3, pbp=plays(), roster=roster())
    wk3 = lines[(lines.week == 3)].set_index("role")
    assert wk3.loc["WR3", "name"] == "W3"          # W3 out-gained nobody before week 3, so he stays WR3
    assert wk3.loc["WR3", "rec_vs_norm"] > 0         # and the card sees him beat his own norm


def test_recall_refuses_a_card_built_from_the_same_week():
    doc, roles, _ = DRM.build(2026, 3, pbp=plays(), roster=roster())
    with pytest.raises(ValueError):
        DRM.recall_matchup(doc, roles, "CAR", "NO", 3)


def test_q4_targets_count_incompletions_and_score_state():
    p = plays()
    p.loc[p.index[:4], "complete_pass"] = 0
    q4 = UR.fourth_quarter(UR.load(pbp=p))
    assert int(q4.n.sum()) == len(p)                 # every target counted, caught or not
    assert set(q4.state) == {"trail_9plus"}


def test_durable_store_reports_unproven_without_token(tmp_path, monkeypatch):
    monkeypatch.setattr(VDS, "CONT", tmp_path / "c.json")
    monkeypatch.setattr(VDS, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(VDS, "STATES", tmp_path / "s.json")
    out = VDS.check("github", token_present=False)
    assert out["restart_persistence"].startswith("UNPROVEN") and out["render_to_github"].startswith("UNPROVEN")
    VDS.mark("render")
    out = VDS.check("github", token_present=True)
    assert out["render_to_github"].startswith("PASS")
    # cross-provider alone is not enough: own restart persistence is still unproven -> gate FAILs
    assert out["continuity_gate"] == "FAIL" and out["production_ready"] is False
    assert VDS.main(["check", "--env", "github", "--strict"]) == 1
    VDS.mark("github")
    out = VDS.check("github", token_present=True, record=True)
    assert out["continuity_gate"] == "PASS" and VDS.last_gate()["continuity_gate"] == "PASS"


def test_receipt_never_claims_complete_while_continuity_unproven(tmp_path, monkeypatch):
    monkeypatch.setattr(VDS, "CONT", tmp_path / "c.json")
    monkeypatch.setattr(FW, "RECEIPTS", tmp_path / "receipts")
    g = {"final_source": "espn", "film": {"status": "WATCHED_VERIFIED", "visual_input_processed": True}}
    r = FW.receipt("2026_14_NO_CAR", g)
    assert r["durable_store_continuity"] == "FAIL" and r["production_ready"] is False
    assert r["learning_status"] != "COMPLETE"


def test_external_analyst_notes_are_checked_not_trusted(tmp_path):
    """One real play (matches the official log), one invented player, one wrong yardage."""
    from engines import film_intake as FI
    from postgame_review.pbp_log import load_season
    p = load_season(2026)
    g = p[p.game_id == "2026_14_NO_CAR"]
    td = g[g.desc.fillna("").str.contains("Tremble for 58 yards")].iloc[0]
    real = {"video_url": "https://www.youtube.com/watch?v=x", "quarter": int(td.qtr), "game_clock": td.time,
            "offense": "CAR", "ball_carrier_or_target": "T.Tremble", "result": "TD", "yards": 58}
    fake = {**real, "ball_carrier_or_target": "Z.Nobody"}
    wrong = {**real, "yards": 20}
    key = FP.comprehension_exam(g)
    doc = {"game_id": "2026_14_NO_CAR", "analyst": {"name": "chatgpt", "model": "test"},
           "videos": [{"url": "https://www.youtube.com/watch?v=x"}], "observations": [real, fake, wrong], "answers": key}
    f = tmp_path / "2026_14_NO_CAR.chatgpt.json"
    f.write_text(json.dumps(doc))
    out = FI.ingest("2026_14_NO_CAR", g, files=[f])
    n = out["notes"][0]
    assert n["matched"] == 1 and n["quarantined"] == 2
    assert n["visual_input_processed_by_ghost6"] is False
    assert n["status"] == "EXTERNAL_ANALYST_UNVERIFIED"  # 1 of 3 matched is under the 60% bar even with a perfect exam
    assert n["exam"]["passed"]


def test_external_notes_need_an_official_link_and_a_named_analyst():
    from engines import film_intake as FI
    errs = FI.validate({"game_id": "g", "analyst": {"name": "x"}, "videos": [{"url": "https://pirate.example/v"}], "observations": [{}]}, "g")
    assert any("official" in e for e in errs) and any("model" in e for e in errs)


def test_verified_film_and_memory_can_reach_terminal_cycle_state(fw, monkeypatch):
    complete = {
        "official_final_verified": True, "play_by_play_ingested": True,
        "projections_graded": True, "projection_review_complete": True, "breakdown_written": True,
        "defense_role_cards_updated": True, "usage_reliance_updated": True,
        "film_comprehension_verified": True, "ghost6_memory_persisted": True,
        "durable_store_continuity": "PASS", "learning_status": "LEARNING_CYCLE_COMPLETE",
    }
    monkeypatch.setattr(FW, "receipt", lambda gid, g: complete)
    monkeypatch.setattr(FW, "film_step", lambda gid, g, loader=None: g["film"].update(
        status="WATCHED_VERIFIED", complete=True, visual_input_processed=True))
    r = FW.cmd_run(2026, fetch=lambda u: board(), state=fw,
                   runner=lambda cmd: (True, ["verified"]))
    assert r["advanced"]["2026_14_PIT_JAX"]["state"] == "LEARNING_CYCLE_COMPLETE"


def test_empty_or_malformed_forecast_inputs_do_not_crash_game_grading(tmp_path, capsys):
    from postgame_review import game_review as GR

    empty = GR.graded_reads(2026, 14, ["2026_14_PIT_JAX"], {})
    assert empty.empty and "game_id" in empty.columns
    assert GR.explain(empty).empty

    malformed = tmp_path / "bad-live-reads.csv"
    malformed.write_text("player,market,line\\nExample,receiving_yards,40\\n")
    skipped = GR.graded_reads(2026, 14, ["2026_14_PIT_JAX"], {"live_reads": malformed})
    assert skipped.empty and "game_id" in skipped.columns
    assert "PROJECTION_INPUT_REJECTED" in capsys.readouterr().out


def test_postgame_grade_manifest_distinguishes_no_forecast_rows(tmp_path, monkeypatch):
    manifest = tmp_path / "research" / "game_reviews" / "2026_wk14" / "2026_14_PIT_JAX.grade.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({
        "schema": "postgame-projection-grade/1",
        "game_id": "2026_14_PIT_JAX",
        "status": "NO_FORECAST_ROWS",
        "forecast_records": 0,
        "graded_records": 0,
    }))
    monkeypatch.setattr(FW, "ROOT", tmp_path)
    result = FW._projection_grade_manifest("2026_14_PIT_JAX", 2026, 14)
    assert result["status"] == "NO_FORECAST_ROWS"
    assert result["forecast_records"] == result["graded_records"] == 0

    manifest.write_text(json.dumps({"game_id": "2026_14_OTHER", "status": "GRADED",
                                    "forecast_records": 1, "graded_records": 1}))
    assert FW._projection_grade_manifest("2026_14_PIT_JAX", 2026, 14) is None


def test_review_written_when_no_pregame_reads_were_saved():
    """Week 14 on main had no saved learning-loop reads; every game failed at PROJECTIONS_GRADED."""
    from postgame_review import game_review as GR
    E = pd.DataFrame().assign(**{c: np.nan for c in GR.EMPTY_GRADED_COLS})
    md = GR.game_md("2026_14_NO_CAR", E[E.game_id == "2026_14_NO_CAR"], None, None)
    assert "No pre-game reads were saved" in md
