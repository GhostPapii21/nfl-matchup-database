"""Coverage is shown, never applied: it cannot move a target."""
from engines.input_manifest import WEEK12_REPLAY
from engines.sim_v7 import cli
from engines.sim_v7 import coverage_alloc as CA


def test_live_coverage_multiplier_is_always_one():
    cfg, _ = cli.game_config("2026_12_NO_CIN", replay=WEEK12_REPLAY)
    teams = [p["coverage_allocation"] for p in cfg["defensive_profiles"].values()]
    seen = [r for t in teams for r in t["receivers"].values()]
    assert len(seen) >= 6
    assert {r["target_share_multiplier"] for r in seen} == {1.0}
    assert len({r["display_multiplier"] for r in seen}) > 1
    assert {t["effect"] for t in teams} == {"DISPLAY_ONLY_NO_PROJECTION_EFFECT"}


def test_air_yard_share_is_read_as_a_percent():
    low, _ = CA._ngs_depth_factor({"status": "MEASURED", "percent_share_of_intended_air_yards": 8.0})
    high, _ = CA._ngs_depth_factor({"status": "MEASURED", "percent_share_of_intended_air_yards": 40.0})
    assert low < high < 1.0
