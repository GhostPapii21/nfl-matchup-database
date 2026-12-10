"""Failures stay learned. The postmortem window is the files on disk."""
from engines.learning_memory import load
from engines.lesson_chronology import chronology, default_postmortem_dir, import_postmortems
from engines.sim_v7.lesson_gate import LEDGER
from engines.sim_v7.pregame_packet import build_packet


def test_quarantine_is_a_learned_failure_and_the_accepted_shift_is_the_weight():
    chrono = chronology(load(LEDGER))
    defense = [row for row in chrono["lessons"] if row["engine"] == "defense"]
    failures = [row for row in defense if row["result"] == "learned_failure"]
    kept = [row for row in defense if row["result"] == "kept"]
    unverified = [row for row in defense if row["result"] == "active_unverified_timing"]
    assert len(failures) == 35
    assert len(kept) == 0
    assert len(unverified) == 2
    assert all(row["draw_weight"] == 0.0 for row in unverified)
    assert all(row["draw_weight"] == 0.0 for row in failures)
    assert all(row["activation_timeline_valid"] for row in kept)
    dates = [row["evidence_as_of"] for row in chrono["lessons"]]
    assert dates == sorted(dates)
    index = import_postmortems(default_postmortem_dir())
    assert index["count"] == 13
    assert index["postmortems"][0]["date"] == "2026-10-26"
    assert index["postmortems"][-1]["date"] == "2026-11-06"
    assert all(row["sha256"] for row in index["postmortems"])
    packet = build_packet("2026_14_MIN_NE", "2026-12-09T12:10:00+00:00")
    assert packet["sides"]["MIN"]["production_weight"] == 0.0
    assert packet["sides"]["MIN"]["production_weight_changed"] is False
    assert packet["projection_ready"] is False
