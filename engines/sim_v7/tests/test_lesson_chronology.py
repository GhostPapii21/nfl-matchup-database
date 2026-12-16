"""Failures stay learned. The postmortem window is the files on disk."""
from engines.learning_memory import load
from engines.lesson_chronology import chronology, default_postmortem_dir, import_postmortems
from engines.sim_v7.pregame_packet import build_packet


def test_quarantine_is_a_learned_failure_and_the_accepted_shift_is_the_weight(week14_history):
    chrono = chronology(load(week14_history[0]))
    defense = [row for row in chrono["lessons"] if row["engine"] == "defense"]
    failures = [row for row in defense if row["result"] == "learned_failure"]
    kept = [row for row in defense if row["result"] == "kept"]
    assert len(failures) == 35
    assert len(kept) == 2
    assert all(row["draw_weight"] == 0.0 for row in failures)
    assert {row["signal_id"] for row in kept} == {
        "short_gain_tackler_limits_explosives",
        "inside_receiving_back_strength_persists",
    }
    dates = [row["evidence_as_of"] for row in chrono["lessons"]]
    assert dates == sorted(dates)
    index = import_postmortems(default_postmortem_dir())
    assert index["count"] == 13
    assert index["postmortems"][0]["date"] == "2026-10-26"
    assert index["postmortems"][-1]["date"] == "2026-11-06"
    assert all(row["sha256"] for row in index["postmortems"])
    packet = build_packet("2026_14_MIN_NE", "2026-12-09T12:10:00+00:00", ledger_path=week14_history[0])
    assert packet["sides"]["MIN"]["production_weight"] == 0.03
    assert packet["sides"]["MIN"]["production_weight_changed"] is True
    assert packet["projection_ready"] is False


def test_live_memory_growth_preserves_chronology_and_quarantine():
    from engines.sim_v7.lesson_gate import LEDGER

    chrono = chronology(load(LEDGER))
    rows = chrono["lessons"]
    assert rows
    dates = [r["evidence_as_of"] for r in rows]
    assert dates == sorted(dates)
    assert all(r["draw_weight"] == 0.0 for r in rows if r["result"] == "learned_failure")
    assert chrono["projection_ready"] is False
