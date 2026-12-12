import json

import pandas as pd

from reasoning.matchup_reasoner import CausalEdge, _apply_reliability, load_reliability


def _edge():
    return CausalEdge("spatial_breakout", "g", "p", "P", "T", "c", "m", "rec_yds", 1, 0.8, 200)


def test_unproven_edges_get_zero_weight():
    rel = {"spatial_breakout": {"hits": 70, "n": 100, "held_out": "fails"}}
    e = _apply_reliability(_edge(), rel)
    assert e.weight == 0 and e.status == "NOT_PROVEN"


def test_proven_edges_weighted_by_sample():
    rel = {"spatial_breakout": {"hits": 70, "n": 100, "held_out": "holds"}}
    big = _apply_reliability(_edge(), rel)
    small = _edge()
    small.n = 10
    small = _apply_reliability(small, rel)
    assert big.weight > small.weight > 0 and big.status == "ACTIVE"


def test_confounders_reduce_weight():
    rel = {"spatial_breakout": {"hits": 70, "n": 100, "held_out": "holds"}}
    a = _apply_reliability(_edge(), rel)
    b = _edge()
    b.confounders = ["garbage_time: 40%"]
    assert _apply_reliability(b, rel).weight < a.weight


def test_live_grades_only_count_before_as_of(tmp_path):
    rel = tmp_path / "rel.json"
    rel.write_text(json.dumps({"edge_types": {"wind_cap": {"dev_hits": 5, "dev_n": 10}}}))
    led = tmp_path / "led.jsonl"
    led.write_text("\n".join(json.dumps(r) for r in [
        {"kind": "wind_cap", "hit": True, "graded_at": "2026-12-01T00:00:00Z", "source": "live"},
        {"kind": "wind_cap", "hit": True, "graded_at": "2026-12-20T00:00:00Z", "source": "live"},
    ]))
    r = load_reliability("2026-12-10T00:00:00Z", str(rel), str(led))
    assert r["wind_cap"]["n"] == 11 and r["wind_cap"]["hits"] == 6
