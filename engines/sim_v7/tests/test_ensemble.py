"""The published blend, the disagreement pass, and Bias never counting as a second opinion."""
import json

import numpy as np
import pytest

from engines import board_feed
from engines.sim_v7 import book_pricing as BP
from engines.sim_v7 import ensemble as ENS

MC = np.random.default_rng(1).gamma(4, 12, 5000)
LAST = [30, 80, 55, 10, 0, 95, 60, 44, 71, 38]


def test_blend_median_is_exactly_half_and_half():
    x = ENS.blend_last_ten(MC, LAST)
    assert np.median(x) == pytest.approx((np.median(MC) + np.median(LAST)) / 2, abs=0.05)
    assert np.all(np.diff(x[np.argsort(MC, kind="stable")]) >= -1e-9)      # each draw keeps its place


def test_blend_keeps_monte_carlo_tails_around_the_blended_middle():
    x = ENS.blend_last_ten(MC, [30, 31, 32, 33, 34])                     # recent games all alike must not shrink the range
    assert np.median(x) == pytest.approx((np.median(MC) + 32) / 2, abs=0.05)
    ratio = np.median(x) / np.median(MC)
    for level in (.05, .1, .9, .95):
        assert np.quantile(x, level) == pytest.approx(ratio * np.quantile(MC, level))


def test_blend_falls_back_to_quantile_average_when_scaling_would_explode():
    for x in (np.zeros(1000), np.r_[np.zeros(400), np.full(600, 1.0)]):
        got = ENS.blend_last_ten(x, [40, 50, 60])
        assert got.max() <= 31 and np.median(got) == pytest.approx((np.median(x) + 50) / 2, abs=0.1)


def test_short_history_stays_pure_monte_carlo():
    x, recipe = ENS.publish("rec_yds", "SKILL", {"mc": MC}, [50, 60])
    assert np.array_equal(x, MC) and recipe == "MC_ONLY_FEWER_THAN_3_GAMES"


def test_blend_only_touches_skill_yards():
    assert ENS.publish("rec_yds", "SKILL", {"mc": MC}, LAST)[1] == "MC50_LAST10_50"
    assert ENS.publish("rush_yds", "SKILL", {"mc": MC}, LAST)[1] == "MC50_LAST10_50"
    assert ENS.publish("rush_yds", "QB", {"mc": MC}, LAST)[1] == "MC_ONLY"
    assert ENS.publish("receptions", "SKILL", {"mc": MC, "gr": MC}, None)[1] == "MC_ONLY"
    assert ENS.publish("rec_yds", "SKILL", {"gr": MC, "bias": MC}, LAST)[1] == "MISSING_MC"


def test_bias_has_zero_weight_and_no_vote():
    assert ENS.METHOD_WEIGHTS["bias"] == 0
    with_bias = ENS.publish("receptions", "SKILL", {"mc": MC, "gr": MC + 5, "bias": MC + 999})[0]
    assert np.array_equal(with_bias, ENS.publish("receptions", "SKILL", {"mc": MC, "gr": MC + 5})[0])
    f = ENS.disagreement_filter({"mc": 60, "bias": 61}, 50)
    assert f["decision"] == "PASS_ONE_FAMILY_ONLY" and f["families_voting"] == 1


@pytest.mark.parametrize("mc,gr,want", [(60, 40, "PASS_MC_GR_DISAGREE"), (60, 50, "PASS_MC_GR_DISAGREE"),
                                        (60, 55, "FAMILIES_AGREE_NOT_AN_EDGE"), (40, 45, "FAMILIES_AGREE_NOT_AN_EDGE"),
                                        (60, None, "PASS_ONE_FAMILY_ONLY"), (60, float("nan"), "PASS_ONE_FAMILY_ONLY")])
def test_filter(mc, gr, want):
    assert ENS.disagreement_filter({"mc": mc, "gr": gr, "bias": mc}, 50)["decision"] == want


def test_price_report_carries_the_filter():
    now = "2026-12-20T16:00:00+00:00"
    board = {"game": {}, "books": {"markets": {"receiving_yards|A B": {"books": {"fanduel": {
        "line": 50.5, "prices": {"Over": -110, "Under": -110}, "last_update": now}}}}}}
    row = dict(scenario="unconditional", execution_status="OK", player_name="A B", player_id="1", market="rec_yds", method="ensemble",
               line_probabilities=[dict(book="fanduel", line=50.5, p_over=0.6, p_under=0.4, p_push=0.0, decision="PASS_MC_GR_DISAGREE")])
    report = BP.evaluate(board, "g", [row])
    quote = (report["quotes"])[0]
    assert quote["mc_gr_filter"] == "PASS_MC_GR_DISAGREE" and quote["actionable_edge"] is False
    assert [c["method"] for c in quote["comparisons"]] == ["ensemble"]


def test_dashboard_feed_shows_the_blend(tmp_path):
    def row(method, median, **kw):
        return dict(kw, method=method, player_id="1", player_name="A B", team="NO", position="WR", market="rec_yds", source_cutoff="x",
                    distribution={"mean": median, "median": median}, audit_threshold_probabilities=[])
    doc = {"unconditional_records": [row("mc", 60)], "ensemble_records": [row("ensemble", 50, recipe="MC50_LAST10_50")]}
    f = tmp_path / "g.json"
    f.write_text(json.dumps(doc))
    got = json.dumps(board_feed.collect("g", str(f)), default=str)
    assert '"median": 50' in got and '"yards_recipe": "MC50_LAST10_50"' in got
    del doc["ensemble_records"]                 # an older run without the blend still loads
    f.write_text(json.dumps(doc))
    assert '"median": 60' in json.dumps(board_feed.collect("g", str(f)), default=str)
