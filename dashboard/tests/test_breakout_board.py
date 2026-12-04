import json
import subprocess
import sys

import pytest

from dashboard.breakout_board import build_breakout_board
from engines.exact_market import encode

G = "2026_13_KC_LA"
P = "00-0000001"


def player(pid=P, **extra):
    return {"game_id": G, "player_id": pid, **extra}


def model(metric, **extra):
    return player(method="research_only", scenario="baseline", market=metric, **extra)


def quote(**extra):
    return player(market="receiving_yards", **{"book": "pinnacle", "line": 40.5, "source": "direct",
                  "observed_utc": "2026-12-03T23:45:00Z", **extra})


def test_keeps_entire_census_including_unknown_and_low_volume():
    board = build_breakout_board(
        [player(team="KC", tags={"alignment": "SLOT_VERIFIED"}), player("backup", availability="unknown"),
         player("inactive", availability="unavailable")],
        [model("targets", draws=[0, 1, 0, 1]), model("rec_yds", draws=[0, 0, 60, 80])])
    a, b, c = board["rows"]
    assert board["census_count"] == 3 and board["projection_ready"] is False
    assert a["status"] == "CANDIDATE" and a["targets"]["expected"] == .5
    assert a["tags"] == dict(alignment="SLOT_VERIFIED", defensive_shell=None, personnel=None, scheme=None)
    assert a["rec_yds"]["thresholds_at_least"]["60"]["probability"] == .5
    assert a["rec_yds"]["thresholds_at_least"]["80"]["probability"] == .25
    assert a["rec_yds"]["thresholds_at_least"]["100"]["probability"] == 0
    assert b["status"] == c["status"] == "UNAVAILABLE" and b["targets"]["p90"] is None


def test_native_grid_observed_pre_cutoff_lines_no_proxy_or_other_game():
    hist = encode([27, 60, 60.5, 70, 75])
    out = build_breakout_board([player()], [model("rec_yds", exact_market_counts=hist,
        distribution={"mean": 58.5, "p90": 73, "p95": 74})], [
        quote(), quote(book="postcutoff", observed_utc="2026-12-04T00:01:00Z"), quote(book="mirror", source=None),
        quote(book="wronggame", game_id="2026_13_BUF_NE"), quote(book="noluck", player_id="wrong"),
    ], as_of="2026-12-04T00:00:00Z")["rows"][0]["rec_yds"]
    line, = out["market_line_tails"]["lines"]
    assert line["book"] == "pinnacle"
    a, b = line["over_market_line_by"]
    assert a["threshold_at_least"] == 60.5 and a["exact_tail"]["probability"] == .6
    assert b["threshold_at_least"] == 70.5 and b["exact_tail"]["probability"] == .2
    assert out["p90"] == 73
    assert out["primary_tail_contrast"]["status"] == "UNAVAILABLE_NO_PAIRED_DRAWS"


def test_no_tail_imputation_from_quantiles_or_non_grid_line():
    no_count = model("rec_yds", distribution={"mean": 48, "p90": 82, "p95": 99})
    out = build_breakout_board([player()], [no_count], [quote()], as_of="2026-12-04T00:00:00Z")["rows"][0]["rec_yds"]
    assert out["evidence_status"] == "SUMMARY_ONLY"
    assert out["thresholds_at_least"]["80"] is None
    assert out["market_line_tails"]["lines"][0]["over_market_line_by"][0]["exact_tail"] is None
    with_count = model("rec_yds", exact_market_counts=encode([68, 88]))
    out = build_breakout_board([player()], [with_count], [quote(line=40.75)], as_of="2026-12-04T00:00:00Z")["rows"][0]["rec_yds"]
    assert out["market_line_tails"]["lines"][0]["over_market_line_by"][0]["exact_tail"] is None


def test_only_same_population_and_order_can_prove_primary_tail_suppression():
    draws = model("rec_yds", draws=[0, 60, 70, 110], trial_ids=[1,2,3,4], paired_sample_id="same", conditional=True)
    base = model("rec_yds", draws=[0, 30, 40, 100], trial_ids=[1,2,3,4], paired_sample_id="same")
    row, = build_breakout_board([player()], [draws], paired_primary=[base])["rows"]
    assert row["status"] == "CONDITIONAL"
    contrast = row["rec_yds"]["primary_tail_contrast"]
    assert contrast["thresholds_at_least"]["60"] == dict(additional_hits=2, lost_hits=0, n=4,
                                                         delta_probability=.5, status="PRIMARY_LOWER")
    for wrong in (dict(base, trial_ids=[2,1,3,4]), dict(base, paired_sample_id="other")):
        row, = build_breakout_board([player()], [draws], paired_primary=[wrong])["rows"]
        assert row["rec_yds"]["primary_tail_contrast"]["status"] == "UNAVAILABLE_TRIAL_ALIGNMENT"


def test_ambiguity_and_eligibility_are_not_resolved_by_inferred_roles():
    row, = build_breakout_board([player(availability="unavailable")], [model("targets", draws=[0,0])])["rows"]
    assert row["status"] == "UNAVAILABLE" and row["targets"]["expected"] == 0
    with pytest.raises(ValueError, match="ambiguous"):
        build_breakout_board([player()], [model("targets"), model("targets")])


def test_input_json_entrypoint(tmp_path):
    f = tmp_path / "board.json"
    f.write_text(json.dumps(dict(census=[player()], series=[model("rec_yds", draws=[70,0])])) )
    out = subprocess.check_output([sys.executable, "-m", "dashboard.breakout_board", str(f)], text=True)
    assert json.loads(out)["rows"][0]["rec_yds"]["thresholds_at_least"]["60"]["n"] == 2



def test_secondary_joint_tail_only_with_explicit_primary_target_cutoff():
    candidate = model("rec_yds", draws=[0, 65, 99, 115], trial_ids=[4,5,6,7], paired_sample_id="common")
    primary = player("first", method="research_only", scenario="baseline", market="targets",
                     draws=[3, 8, 2, 9], trial_ids=[4,5,6,7], paired_sample_id="common")
    census = [player(), player("first")]
    rule = player(method="research_only", scenario="baseline", primary_player_id="first", max_primary_targets=3)
    row = build_breakout_board(census, [candidate, primary], [quote()],
                               primary_suppression=[rule], as_of="2026-12-04T00:00:00Z")["rows"][0]
    result = row["rec_yds"]["secondary_under_primary_suppression"]
    assert result["primary_player_id"] == "first"
    assert result["thresholds_at_least"]["60"] == dict(joint_hits=1, n=4, suppression_n=2,
        joint_probability=.25, conditional_probability_given_primary_suppression=.5)
    assert result["thresholds_at_least"]["100"]["joint_probability"] == 0
    assert result["market_line_tails"][0]["over_market_line_by"][1]["joint_hits"] == 1
    wrong_order = dict(primary, trial_ids=[5,4,6,7])
    row = build_breakout_board(census, [candidate, wrong_order], primary_suppression=[rule])["rows"][0]
    assert row["rec_yds"]["secondary_under_primary_suppression"]["status"] == "UNAVAILABLE_TRIAL_ALIGNMENT"
    row = build_breakout_board(census, [candidate, primary], [quote()])["rows"][0]
    assert row["rec_yds"]["market_line_tails"]["status"] == "UNKNOWN_NO_CUTOFF"
    assert row["rec_yds"]["secondary_under_primary_suppression"]["status"] == "UNAVAILABLE_NO_EXPLICIT_PRIMARY_RULE"


def test_absent_suppression_event_has_undefined_conditional_probability():
    candidate = model("rec_yds", draws=[70,90], trial_ids=[1,2], paired_sample_id="common")
    primary = player("first", method="research_only", scenario="baseline", market="targets",
                     draws=[4,5], trial_ids=[1,2], paired_sample_id="common")
    rule = player(method="research_only", scenario="baseline", primary_player_id="first", max_primary_targets=3)
    out = build_breakout_board([player(), player("first")], [candidate, primary],
                               primary_suppression=[rule])["rows"][0]["rec_yds"]["secondary_under_primary_suppression"]
    assert out["status"] == "EXACT_ALIGNED_NO_SUPPRESSION_DRAWS"
    assert out["thresholds_at_least"]["80"]["joint_probability"] == 0
    assert out["thresholds_at_least"]["80"]["conditional_probability_given_primary_suppression"] is None
