"""An applied lesson moves the draw. A quarantined lesson does not."""
from engines.sim_v7.lesson_draw import draw_for, points_factor, recall_defenses
from engines.sim_v7.lesson_gate import LEDGER


def test_legacy_active_lessons_without_activation_provenance_stay_out():
    _doc, receipts, feats = recall_defenses(
        "2026_14_MIN_NE", "2026-12-09T11:00:00+00:00", "2026-12-11T01:15:00+00:00", LEDGER)
    draw = draw_for(receipts, feats)
    for team in ("MIN", "NE"):
        assert draw[team]["applied"] == []
        assert draw[team]["inside_rb_shift"] == 0.0
        assert draw[team]["projection_ready"] is False
        rejected = [row for row in receipts[team]["lessons"] if row["disposition"] == "rejected"]
        assert len(rejected) == 37
        assert sum(row["reason"] == "activation_timeline_unverified" for row in rejected) == 2
        assert sum(row["reason"] == "not_active" for row in rejected) == 35
    factor = points_factor({"ra": 40, "pa": 60}, 0.03)
    assert abs(factor - 0.988) < 1e-9
    assert points_factor({"ra": 40, "pa": 60}, 0.0) == 1.0
