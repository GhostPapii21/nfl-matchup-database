"""Acceptance 11, 14, 16, 18: mandatory recall on every protected entrypoint and slot, missing/stale data."""
import json

import pytest

from ghost6 import recall, schedule
from ghost6.intake import ingest_known_intakes, read_git_file

HAS_291 = read_git_file("origin/research/week14-reinforcement-20261214",
                        "research/learning_memory/week14_reinforcement_20261214.json") is not None


def test_et_kickoffs_convert_with_real_dst_rules():
    assert schedule.kickoff_utc("2026-12-20", "13:00") == "2026-12-20T18:00:00Z"  # EST
    assert schedule.kickoff_utc("2026-10-04", "13:00") == "2026-10-04T17:00:00Z"  # EDT
    assert schedule.game("2026_15_SF_LAC").slot == "thursday_night"
    assert schedule.game("2026_15_SEA_PHI").slot == "saturday"
    assert schedule.game("2026_15_DET_MIN").slot == "sunday_night"
    assert schedule.game("2026_15_NE_KC").slot == "monday_night"


def test_real_2026_holiday_and_international_games_are_classified():
    slots = {g.slot for g in schedule.season_games(2026)}
    assert {"holiday_thanksgiving", "international", "thursday_night", "monday_night", "sunday_day"} <= slots


def test_synthetic_playoff_holiday_international_slots(extra_schedule):
    assert schedule.game("2026_19_HOU_BUF").slot == "playoff_wild_card"
    assert schedule.game("2026_20_BUF_KC").slot == "playoff_divisional"
    assert schedule.game("2026_21_KC_DEN").slot == "playoff_conference"
    assert schedule.game("2026_22_DEN_PHI").slot == "playoff_super_bowl"
    assert schedule.game("2026_17_DAL_WAS").slot == "holiday_christmas"
    assert schedule.game("2026_16_MIA_NYJ").slot == "international"
    assert schedule.game("2026_18_JAX_NE").slot == "saturday"


@pytest.mark.skipif(not HAS_291, reason="PR #291 branch not fetched in this checkout")
def test_saints_lesson_is_recalled_for_next_saints_game(store):
    ingest_known_intakes(store)
    nxt = schedule.next_game_for_team("NO", "2026-12-15T00:00:00Z")
    assert nxt.game_id == "2026_15_NO_TB"
    r = recall.mandatory_recall(nxt.game_id, "2026-12-20T12:00:00Z", entrypoint="sim_v7.cli.run", store=store)
    saints = [e for e in r["external_lessons"] if e["lesson_key"] == "team:NO:defense:receiving_redistribution"]
    assert saints and saints[0]["mandatory"]
    cd = saints[0]["corrected_distinction"]
    assert "WR3" in cd["does_not_hold"] and "TE/RB" in cd["holds_with_caveat"]
    assert saints[0]["numeric_weight"] == 0 and saints[0]["activation_status"] == "quarantined"
    # not visible before it existed
    early = recall.mandatory_recall(nxt.game_id, "2026-12-14T05:00:00Z", entrypoint="sim_v7.cli.run", store=store)
    assert not [e for e in early["external_lessons"] if e["lesson_key"].startswith("team:NO")]


@pytest.mark.skipif(not HAS_291, reason="PR #291 branch not fetched in this checkout")
def test_saints_tertiary_examples_reconcile_to_official_records():
    from ghost6.intake import reconcile_saints_tertiary
    doc = read_git_file("origin/research/week14-reinforcement-20261214", "research/learning_memory/week14_reinforcement_20261214.json")
    rows = reconcile_saints_tertiary(doc["saints"]["tertiary_examples"])
    assert [r["status"] for r in rows] == ["reconciled"] * 7


@pytest.mark.parametrize("entrypoint", sorted(recall.PROTECTED_ENTRYPOINTS))
def test_every_protected_entrypoint_writes_a_receipt(store, entrypoint):
    r = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint=entrypoint, store=store)
    assert r["receipt_id"] and r["silent_bypass"] is False and r["state"] in ("READY", "RESEARCH_ONLY")
    assert store.query("recall_receipt", key=f"2026_15_NO_TB:{entrypoint}")


def test_unregistered_entrypoint_is_refused(store):
    with pytest.raises(Exception, match="unregistered"):
        recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint="some.new.path", store=store)


@pytest.mark.parametrize("gid,as_of", [
    ("2026_15_SF_LAC", "2026-12-17T20:00:00Z"),   # Thursday night
    ("2026_15_SEA_PHI", "2026-12-19T20:00:00Z"),  # Saturday
    ("2026_15_DET_MIN", "2026-12-20T23:00:00Z"),  # Sunday night
    ("2026_15_NE_KC", "2026-12-21T22:00:00Z"),    # Monday night
    ("2026_19_HOU_BUF", "2027-01-16T19:00:00Z"),  # playoffs
    ("2026_17_DAL_WAS", "2026-12-25T15:00:00Z"),  # holiday
    ("2026_16_MIA_NYJ", "2026-12-27T12:00:00Z"),  # international (09:30 ET)
])
def test_recall_covers_every_slot(store, extra_schedule, gid, as_of):
    r = recall.mandatory_recall(gid, as_of, entrypoint="ghost6.jobs.pregame_recall", store=store)
    assert r["state"] in ("READY", "RESEARCH_ONLY"), r["blockers"]
    assert r["slot"] == schedule.game(gid).slot


def test_late_and_unknown_games_are_blocked(store):
    late = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T18:00:00Z", entrypoint="sim_v7.cli.run", store=store)
    assert late["state"] == "BLOCKED"
    unknown = recall.mandatory_recall("2026_15_XXX_YYY", "2026-12-20T12:00:00Z", entrypoint="sim_v7.cli.run", store=store)
    assert unknown["state"] == "BLOCKED"


def test_guard_drops_blocked_games_and_block_mode_stops(store, capsys, monkeypatch):
    rs = recall.guard("sim_v7.cli.run", ["2026_15_NO_TB", "2026_14_NO_CAR"], "2026-12-20T12:00:00Z", store=store)
    assert recall.allowed(rs) == ["2026_15_NO_TB"]  # 2026_14 already kicked off -> BLOCKED
    assert "GHOST6_RECALL 2026_14_NO_CAR" in capsys.readouterr().err  # never silent
    monkeypatch.setenv("GHOST6_RECALL_MODE", "block")
    with pytest.raises(SystemExit):
        recall.guard("sim_v7.cli.run", ["2026_15_NO_TB"], "2026-12-20T12:00:00Z", store=store)  # RESEARCH_ONLY stops


def test_stale_slip_reads_are_research_only(store, tmp_path):
    reads = tmp_path / "reads_w13"
    reads.mkdir()
    (reads / "r.csv").write_text("x\n")
    import os
    import time
    old = time.mktime((2026, 12, 6, 12, 0, 0, 0, 0, 0))
    os.utime(reads / "r.csv", (old, old))
    r = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint="rico_slips.generate",
                                store=store, inputs={"reads_dir": reads})
    chk = [c for c in r["checks"] if c["source"] == "input:reads_dir"][0]
    assert chk["status"] == "stale" and r["state"] == "RESEARCH_ONLY"
    missing = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint="rico_slips.generate",
                                      store=store, inputs={"reads_dir": tmp_path / "nope"})
    assert missing["state"] == "RESEARCH_ONLY"


def test_positional_memory_from_a_later_week_is_refused(store, tmp_path, monkeypatch):
    pm = tmp_path / "pm.json"
    pm.write_text(json.dumps({"as_of_week": 16, "defenses": {}}))
    monkeypatch.setattr(recall, "POSITIONAL_MEMORY", pm)
    r = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint="sim_v7.cli.run", store=store)
    assert r["state"] == "BLOCKED" and any("positional_memory" in b for b in r["blockers"])


def test_missing_native_ledger_degrades_not_silently(store, tmp_path, monkeypatch):
    monkeypatch.setattr(recall, "NATIVE_LEDGER", tmp_path / "missing.json")
    monkeypatch.setattr(recall, "POSITIONAL_MEMORY", tmp_path / "missing_pm.json")
    import ghost6.lessons as L
    monkeypatch.setattr(L, "NATIVE_LEDGER", tmp_path / "missing.json")
    r = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint="sim_v7.cli.run", store=store)
    assert r["state"] == "RESEARCH_ONLY" and "positional_memory" in r["degraded"]


def test_positional_memory_is_judged_as_it_stood_at_the_cutoff(store):
    """A Week 13 replay must not be blocked by the Week 14 snapshot committed later (12-13);
    at 12-06 no snapshot existed yet, so the check is 'missing' (research-only), never leakage."""
    from ghost6 import recall
    from ghost6.pit import _history
    rel = recall.POSITIONAL_MEMORY.relative_to(recall.ROOT).as_posix()
    if not _history(rel):
        import pytest
        pytest.skip("positional memory history not in this checkout")
    r = recall.mandatory_recall("2026_13_GB_NO", "2026-12-06T16:00:00Z", entrypoint="sim.sunday_slate_engine",
                                store=store, persist=False)
    pos = next(c for c in r["checks"] if c["source"] == "positional_memory")
    assert pos["status"] == "missing"
    assert r["state"] == "RESEARCH_ONLY"
    assert not any("positional_memory" in b for b in r["blockers"])


def test_prior_game_experience_recall_is_point_in_time_and_non_numeric(store):
    store.put("postgame_experience", "NO", {
        "game_id": "2026_14_NO_CAR",
        "evidence_hash": "sha256:official-evidence",
        "learning_status": "STATS_COMPLETE_FILM_PENDING",
        "activation_status": "episodic_recall_only",
        "numerical_weight": 0,
    }, available_at="2026-12-14T20:00:00Z", recorded_at="2026-12-14T20:00:00Z")
    # Backfilled with an earlier event time, but not actually recorded until after this cutoff.
    store.put("postgame_experience", "NO", {
        "game_id": "2026_13_NO_XXX",
        "evidence_hash": "sha256:late-backfill",
        "activation_status": "episodic_recall_only",
        "numerical_weight": 0,
    }, available_at="2026-12-15T20:00:00Z", recorded_at="2026-12-21T00:00:00Z")

    future = recall.mandatory_recall(
        "2026_15_NO_TB", "2026-12-20T12:00:00Z",
        entrypoint="sim_v7.cli.run", store=store,
    )
    assert len(future["postgame_experiences"]) == 1
    episode = future["postgame_experiences"][0]
    assert episode["game_id"] == "2026_14_NO_CAR"
    assert episode["evidence_hash"] == "sha256:official-evidence"
    assert episode["activation_status"] == "episodic_recall_only"
    assert episode["numerical_weight"] == 0

    at_boundary = recall.mandatory_recall(
        "2026_15_NO_TB", "2026-12-14T20:00:00Z",
        entrypoint="sim_v7.cli.run", store=store,
    )
    assert at_boundary["postgame_experiences"] == []


def test_prior_game_experience_versions_collapse_to_one_episode(store):
    """A postgame rerun that appends a new evidence version must not show the same game twice."""
    for status, rec_at in (("STATS_COMPLETE_FILM_PENDING", "2026-12-14T20:00:00Z"),
                           ("STATS_COMPLETE_FILM_VIA_EXTERNAL_ANALYST", "2026-12-14T21:00:00Z")):
        store.put("postgame_experience", "NO", {
            "game_id": "2026_14_NO_CAR", "evidence_hash": f"sha256:{status}", "learning_status": status,
            "activation_status": "episodic_recall_only", "numerical_weight": 0,
        }, available_at="2026-12-14T20:00:00Z", recorded_at=rec_at)
    r = recall.mandatory_recall("2026_15_NO_TB", "2026-12-20T12:00:00Z", entrypoint="sim_v7.cli.run",
                                store=store, persist=False)
    eps = [e for e in r["postgame_experiences"] if e["game_id"] == "2026_14_NO_CAR"]
    assert len(eps) == 1
    assert eps[0]["evidence_hash"] == "sha256:STATS_COMPLETE_FILM_VIA_EXTERNAL_ANALYST"
