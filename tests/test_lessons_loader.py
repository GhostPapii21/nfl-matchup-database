"""Tests for the shadow lesson store + walk-forward loader (refs NFL-98, NFL-105)."""
import hashlib
import json
from pathlib import Path

import pytest

from learning import lessons_loader as LL
from learning import build_lessons_store as B

ROOT = Path(__file__).resolve().parents[1]
REPO_STORE = ROOT / "learning" / "lessons_store" / "lessons_shadow.json"
FIELDS = {"id", "lane", "topic", "scope", "condition", "effect", "evidence", "status", "source", "created_at"}


def _store():
    return json.loads(REPO_STORE.read_text())


def _mini(tmp_path, lessons):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"schema": B.SCHEMA, "lessons": lessons}))
    return p


def _l(**kw):
    base = dict(id="x", lane="projection", topic="t", scope={"market": "rushing_yards"}, condition={},
                effect={"direction": 1, "magnitude": 0.01, "unit": "u"},
                evidence={"n": 10, "ci": "unknown", "weeks": 3, "as_of_week": "unknown", "as_of_date": "2026-12-01"},
                status="shadow_eligible", source="s", created_at="c")
    base.update(kw)
    return base


def test_schema_and_no_approved():
    s = _store()
    assert s["projection_ready"] is False and s["lessons"]
    for x in s["lessons"]:
        assert FIELDS <= set(x), x["id"]
        assert x["lane"] in ("projection", "slip_construction")
        assert x["status"] in ("quarantined", "shadow_eligible")
        assert {"direction", "magnitude", "unit"} <= set(x["effect"])
        assert {"n", "ci", "weeks", "as_of_week"} <= set(x["evidence"])
        if x["lane"] == "slip_construction":
            assert x["status"] == "quarantined" and x["touches_projection_weights"] is False


def test_ids_unique():
    ids = [x["id"] for x in _store()["lessons"]]
    assert len(ids) == len(set(ids))


def test_cap_status_never_approved():
    assert B.cap_status("approved") == "shadow_eligible"
    assert B.cap_status("eligible-for-approval") == "quarantined"
    assert B.cap_status("shadow_eligible") == "shadow_eligible"


def test_walk_forward_strict(tmp_path):
    p = _mini(tmp_path, [_l(id="a"), _l(id="b", evidence=dict(_l()["evidence"], as_of_date="2026-12-13")),
                         _l(id="c", evidence=dict(_l()["evidence"], as_of_date=None))])
    ids = [x["id"] for x in LL.load_lessons("2026-12-13", "projection", store_path=p)]
    assert ids == ["a"]
    assert LL.load_lessons("2026-12-01", "projection", store_path=p) == []


def test_real_store_walk_forward():
    early = LL.load_lessons("2026-11-10", "projection", store_path=REPO_STORE)
    assert all(x["evidence"]["as_of_date"] < "2026-11-10" for x in early)
    late = LL.load_lessons("2026-12-14", "projection", store_path=REPO_STORE)
    assert len(late) > len(early)


def test_lanes_separate(tmp_path):
    p = _mini(tmp_path, [_l(id="slip", lane="slip_construction", scope={"market": "rushing_yards"})])
    assert LL.load_lessons("2026-12-13", "projection", store_path=p) == []
    out = LL.shadow_overlay({"market": "rushing_yards", "p": 0.5}, "2026-12-13", store_path=p)
    assert out["fired"] == [] and out["flags"] == [] and out["shadow"]["p"] == 0.5
    with pytest.raises(ValueError):
        LL.load_lessons("2026-12-13", "weights", store_path=p)


def test_weather_is_flag_only(tmp_path):
    p = _mini(tmp_path, [_l(id="w", topic="weather")])
    out = LL.shadow_overlay({"market": "rushing_yards", "p": 0.5}, "2026-12-13", store_path=p)
    assert out["shadow"]["p"] == 0.5 and out["fired"] == [] and out["flags"][0]["kind"] == "flag"


def test_quarantined_never_moves_numbers(tmp_path):
    p = _mini(tmp_path, [_l(id="q", status="quarantined")])
    base = {"market": "rushing_yards", "p": 0.4}
    out = LL.shadow_overlay(base, "2026-12-13", store_path=p)
    assert out["shadow"]["p"] == 0.4 and out["flags"][0]["kind"] == "watch_only"
    assert base == {"market": "rushing_yards", "p": 0.4}


def test_active_ledger_lesson_fires_capped():
    s = _store()
    x = next(l for l in s["lessons"] if l.get("source_kind") == "ledger" and l["status"] == "shadow_eligible"
             and l["condition"]["signal_id"] == "inside_receiving_back_strength_persists")
    feat = {"signal_id": x["condition"]["signal_id"], "prior_n": 12, "prior_rate": 40.0, "league_rate": 30.0}
    base = {"engine": x["scope"]["engine"], "subject_role": x["scope"]["subject_role"], "subject_id": "DET",
            "team": "DET", "p": 0.5}
    out = LL.shadow_overlay(base, "2026-12-13", features={feat["signal_id"]: feat}, store_path=REPO_STORE)
    assert out["baseline"]["p"] == 0.5
    assert out["fired"] and abs(out["shadow"]["p"] - 0.5) <= 0.03 + 1e-9
    assert out["projection_ready"] is False


def test_slip_pair_conservative():
    r = LL.slip_pair("ev_QB1_pass_yds_med", "ev_RB1_rush_yds_med", "2026-12-13", store_path=REPO_STORE)
    assert r is not None and r["status"] == "quarantined"
    assert LL.slip_pair("nope_a", "nope_b", "2026-12-13", store_path=REPO_STORE) is None
    pairs = [l for l in _store()["lessons"] if l.get("source_kind") == "sgp_pair"]
    for l in pairs:
        lo, hi = l["evidence"]["ci"]
        if l["effect"]["direction"] == 1:
            assert l["effect"]["magnitude"] == round(lo, 4)


def test_retention(tmp_path):
    prior = tmp_path / "prior.json"
    prior.write_text(json.dumps({"lessons": [_l(id="old:only", status="approved")]}))
    st = B.build("2026-12-11", prior_paths=(prior,))
    old = next(x for x in st["lessons"] if x["id"] == "old:only")
    assert old["retained"] is True and old["status"] == "shadow_eligible"


def test_weights_untouched_by_build_and_overlay(tmp_path):
    cal = ROOT / "engines" / "sim_v7" / "calibration_v7.json"
    before = hashlib.sha256(cal.read_bytes()).hexdigest()
    B.build("2026-12-11", prior_paths=())
    LL.shadow_overlay({"market": "rushing_yards", "p": 0.5}, "2026-12-13", store_path=REPO_STORE)
    assert hashlib.sha256(cal.read_bytes()).hexdigest() == before



def test_fitted_market_gap_moves_value_capped_and_labeled():
    base = {"market": "receiving_yards", "subject_role": "WR", "subject_id": "X", "team": "DET", "value": 60.0, "line": 70.5}
    out = LL.shadow_overlay(base, "2026-12-13", store_path=REPO_STORE)
    assert out["baseline"]["value"] == 60.0
    f = [x for x in out["fired"] if x["id"] == "boxreg:rec_yds:market_gap"]
    assert f and f[0]["pulls_toward"] == "FanDuel line" and f[0]["fit_through_date"] < "2026-12-13"
    assert abs(out["shadow"]["shift_log_value"]) <= LL.VALUE_CAP_LOG + 1e-12
    assert out["shadow"]["value"] > 60.0


def test_fitted_lessons_walk_forward_and_spread_cal_reported_only():
    base = {"market": "rushing_yards", "subject_role": "RB", "subject_id": "X", "team": "DET", "value": 60.0, "line": 55.5,
            "inj_out_car": 0.2}
    early = LL.shadow_overlay(base, "2026-12-06", store_path=REPO_STORE)
    assert early["fired"] == [] and early["shadow"]["value"] == 60.0  # registry evidence dated 2026-12-07
    late = LL.shadow_overlay(base, "2026-12-13", store_path=REPO_STORE)
    ids = {x["id"] for x in late["fired"]}
    assert {"boxreg:rush_yds:market_gap", "boxreg:rush_yds:inj_report"} <= ids
    rec = LL.shadow_overlay({"market": "receiving_yards", "value": 50.0, "line": 50.5}, "2026-12-13", store_path=REPO_STORE)
    assert any(x["id"] == "boxreg:rec_yds:spread_cal" and x["kind"] == "reported_only" for x in rec["flags"])


def test_pick_fit_strictly_before():
    fit = {"by_target_ord": {"202613": {"b": 0.5, "n": 200, "fit_through_date": "2026-11-30"},
                             "202614": {"b": 0.6, "n": 210, "fit_through_date": "2026-12-07"}}}
    assert LL._pick_fit(fit, "2026-12-07")["b"] == 0.5
    assert LL._pick_fit(fit, "2026-12-08")["b"] == 0.6
    assert LL._pick_fit(fit, "2026-11-30") is None

