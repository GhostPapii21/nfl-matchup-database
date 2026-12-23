"""Alt-line & target-markets readiness gate: unit tests + frozen W10-15 backtest checks."""
import json
from pathlib import Path

import numpy as np
import pytest

from evaluation import altline_readiness as A

ROOT = Path(__file__).resolve().parents[2]


def test_break_even_includes_vig():
    assert A.break_even(-110) == pytest.approx(110 / 210)
    assert A.break_even(150) == pytest.approx(0.4)
    assert A.break_even(-500) == pytest.approx(500 / 600)


def test_tier_rules():
    assert A.tier(0, 0, 0, None, None) == "NO ALT QUOTES ARCHIVED"
    assert A.tier(40, 5, 3.5, [1.0, 6.0], [0.5, 6.5]) == "FULL LIVE"
    assert A.tier(40, 3, 2.5, [0.2, 5.0], [-0.5, 5.5]) == "PILOT"
    assert A.tier(29, 5, 9.0, [1.0, 6.0], [0.5, 6.5]) == "FAIL"       # too few spots
    assert A.tier(40, 5, 3.5, [1.0, 6.0], [-0.1, 6.5]) == "PILOT"     # 95% CI crosses 0, but Pilot thresholds hold
    assert A.tier(40, 5, 3.5, [-0.2, 6.0], [-0.1, 6.5]) == "FAIL"     # both CIs cross 0
    assert A.tier(40, 2, 9.0, [1.0, 6.0], [0.5, 6.5]) == "FAIL"       # too few weeks


def test_select_safer_alt_below_main():
    dist = np.linspace(10, 60, 101)          # p50 = 35
    ladder = [(19.5, -400), (24.5, -250), (29.5, -150), (39.5, 110), (49.5, 200)]
    sel = A.select_alt_over(dist, 44.5, ladder)
    assert sel is not None and sel["direction"] == "safer_below"
    assert sel["line"] < 44.5
    assert sel["p_model"] > sel["break_even"]


def test_select_upside_alt_above_main_requires_edge():
    dist = np.linspace(40, 140, 101)         # p50 = 90
    ladder = [(49.5, -600), (69.5, -200), (79.5, -110), (89.5, 120), (109.5, 250)]
    sel = A.select_alt_over(dist, 69.5, ladder)
    assert sel is not None and sel["direction"] == "upside_above" and sel["line"] > 69.5
    # if every higher rung is priced so the model cannot beat break-even, there is no call
    bad = [(89.5, -5000), (109.5, -5000)]
    assert A.select_alt_over(dist, 69.5, bad) is None


def test_select_returns_none_without_ladder_or_main():
    dist = np.linspace(0, 100, 101)
    assert A.select_alt_over(dist, None, [(10.5, -200)]) is None
    assert A.select_alt_over(dist, 50.5, []) is None


def test_spread_selection_uses_team_lines():
    margin = np.linspace(-20, 10, 101)       # home median margin -5 -> home line +5
    ladder = [("home", 9.5, -150), ("home", 6.5, -110), ("away", -6.5, -110), ("away", -9.5, 130)]
    sel = A.select_alt_spread(margin, -7.5, ladder)  # model median margin -5 vs main home -7.5 -> away side
    assert sel is None or sel["side"] == "away"      # away rungs here carry no model edge, so no call is also valid
    lad2 = [("away", 3.5, -110), ("away", 6.5, -200), ("home", -3.5, -110)]
    sel2 = A.select_alt_spread(margin, -7.5, lad2)   # away +3.5 covers unless home wins by 4+; model edge exists
    assert sel2 is not None and sel2["side"] == "away"
    sel = A.select_alt_spread(-margin, -2.5, ladder)  # mirror: model likes home more than the market
    assert sel is not None and sel["side"] == "home"


def test_name_normalisation_matches_short_and_full_names():
    assert A.norm_name("D.London") == A.norm_name("Drake London")
    assert A.norm_name("T.Hockenson") == A.norm_name("T.J. Hockenson")
    assert A.norm_name("Amon-Ra St. Brown") == A.norm_name("A.St. Brown")
    assert A.norm_name("Marvin Harrison Jr.") == A.norm_name("M.Harrison")


def test_crps_handles_tied_quantiles():
    # point mass at 5: CRPS equals |5 - y|
    assert A.crps_from_quantiles([5.0] * 101, 8.0) == pytest.approx(3.0)
    # uniform draws: CRPS of the sample estimator is finite and positive
    s = np.linspace(0, 10, 101)
    assert 0 < A.crps_from_quantiles(s, 5.0) < 5


def test_clustered_ci_brackets_mean():
    vals = [1.0, -1.0, 2.0, 0.5, -0.5, 1.5]
    ci = A.clustered_ci(vals, ["a", "a", "b", "c", "d", "d"])
    assert ci[0.05][0] <= np.mean(vals) <= ci[0.05][1]


@pytest.fixture(scope="module")
def report():
    return A.evaluate()


def test_frozen_inputs_are_pre_kickoff_and_approved_books_only(report):
    D = A.load_inputs()
    from datetime import datetime
    for gid, v in D["quotes"].items():
        t = datetime.fromisoformat(v["retrieved_utc"].replace("Z", "+00:00"))
        k = datetime.fromisoformat(v["kickoff_utc"].replace("Z", "+00:00"))
        assert t < k, gid
        assert {r[0] for r in v["rows"]} <= set(A.APPROVED_BOOKS)
    for r in D["packet"]:
        assert all(w < r["week"] for w in r["log_weeks"])


def test_report_never_sets_projection_ready(report):
    assert report["projection_ready"] is False
    flags = json.loads((ROOT / "known_flags" / "KNOWN_LIMITATIONS.json").read_text())
    assert flags["projection_ready"] is False


def test_every_target_market_reported_for_each_model(report):
    for m, rows in report["part2"].items():
        assert [r["market"] for r in rows] == list(A.TARGET_MARKETS), m
        for r in rows:
            assert r["tier"] in ("FULL LIVE", "PILOT", "FAIL", "NO ALT QUOTES ARCHIVED", "NOT EVALUATED")
            if r["spots"] == 0:
                assert r.get("reason")


def test_combined_yards_alt_has_no_archived_ladder(report):
    row = [r for r in report["part2"]["sim_v7_replay"] if r["market"] == "combined_yards"][0]
    assert row["spots"] == 0 and row["tier"] == "NO ALT QUOTES ARCHIVED"


def test_part1_rows_have_metrics(report):
    for m, rows in report["part1"].items():
        for r in rows:
            if r["n"]:
                assert r["mae"] > 0 and r["crps"] > 0
                assert 0 <= r["cov80"] <= r["cov90"] <= 1
                assert r["status"] in ("PASS", "FAIL")
