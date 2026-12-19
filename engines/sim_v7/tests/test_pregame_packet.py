"""The Thursday packet records the recall. It does not call itself ready."""
from engines.sim_v7.pregame_packet import build_packet, manifest


def test_thursday_packet_counts_the_lessons_and_stays_unready(week14_history):
    packet = build_packet("2026_14_MIN_NE", "2026-12-09T12:00:00+00:00", ledger_path=week14_history[0])
    assert packet["projection_ready"] is False
    assert packet["college_mixed_in"] is False
    assert packet["listed_qbs"]["MIN"] == "Kirk Cousins"
    assert packet["listed_qbs"]["NE"] == "Tommy DeVito"
    for team in ("MIN", "NE"):
        counts = packet["sides"][team]["lesson_counts"]
        assert counts["considered"] == 37
        assert counts["applied"] == 1
        assert counts["rejected"] == 35
        assert packet["sides"][team]["draw"]["inside_rb_shift"] == 0.03
        assert packet["sides"][team]["coverage_published_for_2026"] is False
    assert manifest()["projection_ready"] is False
