"""Slip-construction lessons can never touch the projection lane or weights (refs NFL-105)."""
import json

from learning import build_lessons_store as B
from learning.lessons_loader import latest_slip_lessons, load_lessons, shadow_overlay
from slip_construction.lessons import build_series


def _proj():
    return {"id": "boxreg:test:gap", "lane": "projection", "topic": "gap",
            "scope": {"market": "receiving_yards", "subject_role": "any", "subject_id": "LEAGUE"},
            "condition": {}, "effect": {"unit": "log"}, "evidence": {"as_of_date": "2026-12-01"},
            "status": "shadow_eligible", "source": "test", "source_kind": "box_registry",
            "fit": {"form": "gap", "by_target_ord": {"202614": {"fit_through_date": "2026-12-01", "b": 0.1, "n": 50}}}}


def _slip(i, as_of, ev):
    return {"id": f"slipaudit:t{i}", "lane": "slip_construction", "topic": "leg_count_win_rate",
            "scope": {"slip": "all"}, "condition": {"key": "leg_count_win_rate:5+"},
            "effect": {"direction": "observed", "magnitude": 0.9, "unit": "slip win rate"},
            "evidence": {"n": 40, "hit": 36, "as_of_date": ev}, "status": "quarantined", "source": "test",
            "source_kind": "slip_auditor", "as_of_slate": as_of, "touches_projection_weights": False}


def _store(path, lessons):
    path.write_text(json.dumps({"lessons": lessons}))
    return path


def test_projection_overlay_identical_with_slip_lessons(tmp_path):
    base = {"market": "receiving_yards", "subject_role": "WR", "subject_id": "p1", "team": "A", "opponent": "B",
            "value": 50.0, "line": 55.5, "p": 0.55}
    a = _store(tmp_path / "a.json", [_proj()])
    b = _store(tmp_path / "b.json", [_proj()] + [_slip(i, "2026-12-0%d" % (i + 2), "2026-12-0%d" % (i + 1)) for i in range(5)])
    oa = shadow_overlay(base, "2026-12-13", store_path=a)
    ob = shadow_overlay(base, "2026-12-13", store_path=b)
    assert oa["shadow"] == ob["shadow"] and oa["fired"] == ob["fired"] and oa["flags"] == ob["flags"]
    assert oa["shadow"]["value"] != base["value"]  # the projection lesson really fired, so the test can detect leakage
    assert ob["weights_touched"] is False and ob["projection_ready"] is False
    assert all(x["lane"] == "projection" for x in load_lessons("2026-12-13", "projection", store_path=b))


def test_latest_slip_lessons_walk_forward(tmp_path):
    s = _store(tmp_path / "s.json", [_slip(1, "2026-12-03", "2026-12-02"), _slip(2, "2026-12-08", "2026-12-07")])
    assert latest_slip_lessons("2026-12-05", store_path=s)["leg_count_win_rate:5+"]["id"] == "slipaudit:t1"
    assert latest_slip_lessons("2026-12-10", store_path=s)["leg_count_win_rate:5+"]["id"] == "slipaudit:t2"
    assert latest_slip_lessons("2026-12-02", store_path=s) == {}


def test_series_is_walk_forward_and_quarantined():
    slips = []
    for d, won in (("2026-11-01", True), ("2026-11-08", False), ("2026-11-15", False)):
        slips.append({"slip_id": d, "date": d, "status": "won" if won else "lost", "legs_declared": 5, "timing": "pregame",
                      "legs": [{"player": f"P{i}", "market": "rec_yds", "side": "over", "threshold": 40.5,
                                "result": "hit" if won or i else "miss", "median": 50, "p_hit": 0.6,
                                "actual": 55 if won or i else 20, "team": "A", "game": "A@B", "position": "WR",
                                "p25": None, "p75": None, "p10": None, "p90": None, "player_resolved": f"P{i}",
                                "total": None, "spread": None} for i in range(5)]})
    ser = build_series(slips, "2026-11-20")
    assert ser and all(l["evidence_as_of"] < l["as_of"] for l in ser)
    assert {l["status"] for l in ser} == {"quarantined"} and not any(l["projection_weights_touched"] for l in ser)
    assert {l["as_of"] for l in ser} == {"2026-11-08", "2026-11-15", "2026-11-20"}


def test_builder_never_approves_and_slip_rows_flagged():
    assert B.cap_status("approved") == "shadow_eligible"
    row = B.lesson(id="x", lane="slip_construction", topic="t", scope={}, condition={}, effect={}, evidence={},
                   status="approved", source="s", created_at="now")
    assert row["status"] != "approved" and row["touches_projection_weights"] is False and row["projection_ready"] is False
