"""Exact model draw probabilities are not fitted calibration or authenticated odds."""
import pytest
from engines.sim_v7.engine import ENGINE_VERSION
from tools.exact_line_probability_board import generate,_prob,implied

def _sim(line=44.5):
    return {"meta":{"game":{"game_id":"2026_12_CAR_TB"},"engine":ENGINE_VERSION,
                    "probability_calibration_gate":{"eligible":False,"reasons":["NO_EXACT_ENGINE_CHRONOLOGICAL_HOLDOUT"]}},
            "unconditional_records":[
                {"player_id":"p1","player_name":"Jalen Coker","market":"rec_yds",
                 "method":m,"scenario":"unconditional","trial_count":400000,
                 "execution_status":"OK","line_probabilities":[{"line":line,"book":"research_reference",
                    "p_over":.32,"p_under":.68,"p_push":0.0}],
                 "distribution":{"mean":32.0}} for m in ("mc","gr","bias")
            ]+[
                {"player_id":"p2","player_name":"Ted Hurst III","market":"anytime_td",
                 "method":m,"scenario":"unconditional","trial_count":400000,
                 "execution_status":"OK","line_probabilities":[],"distribution":{"mean":.14}} for m in ("mc","gr","bias")]}

def _lock():
    return {"game_id":"2026_12_CAR_TB","official_book_lock":False,
            "lock_kind":"IMMUTABLE_RESEARCH_REFERENCE_NOT_BOOK_EXECUTION",
            "underlying_snapshot_observed_at":"2026-11-30T10:34:58-05:00",
            "quoted_props":[
                {"player":"Jalen Coker","team":"CAR","market":"receiving_yards",
                 "book":"fanduel","line":44.5,"over_american":-110,"under_american":-110},
                {"player":"Ted Hurst III","team":"TB","market":"anytime_td",
                 "book":"draftkings","line":.5,"over_american":None,"under_american":None},
                {"player":"Jalen Coker","team":"CAR","market":"receptions",
                 "book":"draftkings","line":3.5,"over_american":-110,"under_american":-110}
            ]}

def test_exact_draws_non_auth_and_missing_are_visible():
    r=generate(_sim(),_lock())
    assert r["calibration_certified"] is False
    assert r["price_lock_direct_verified"] is False
    assert r["bettable_edge_certified"] is False
    assert r["quote_count"]==3
    a=r["rows"][0]
    assert a["no_vig_over"]==pytest.approx(.5)
    assert a["independent_model_probabilities"][0]["p_over"]==.32
    assert r["rows"][1]["independent_model_probabilities"][0]["p_over"]==.14
    assert r["rows"][2]["independent_model_probabilities"][0]["status"]=="PLAYER_OR_MARKET_NOT_MODELED"

def test_no_interpolation_or_normal_assumptions():
    s=_sim(line=43.5)
    r=generate(s,_lock())
    assert all(x["status"]=="EXACT_DRAW_THRESHOLD_MISSING"
               for x in r["rows"][0]["independent_model_probabilities"])

def test_no_false_calibration_by_implied_price():
    s=_sim();l=_lock();l["official_book_lock"]=True
    with pytest.raises(ValueError,match="mislabeled"):
        generate(s,l)
    assert implied(-110)==pytest.approx(110/210)
    assert implied(100)==.5
    assert implied(-50) is None

def test_no_duplicate_player_method_market():
    s=_sim();s["unconditional_records"].append(dict(s["unconditional_records"][0]))
    with pytest.raises(ValueError,match="duplicate"):
        generate(s,_lock())

def test_spatial_and_dooe_exact_line_probability_extracted():
    lock=_lock()
    sp={"meta":{"game_id":"2026_12_CAR_TB"},"records":[{
        "scenario":"unconditional","player_id":"p1","player_name":"Jalen Coker",
        "market":"rec_yds","mode":"matchup","method":"sp","trial_count":100000,
        "distribution":{"mean":33.0,"p_over":{"44.5":.263}}
    }]}
    dooe={"meta":{"game_id":"2026_12_CAR_TB"},"records":[
       {"scenario":"unconditional","player_id":"p1","player_name":"Jalen Coker",
        "market":"rec_yds","method":m,"trial_count":100000,
        "distribution":{"mean":32.0,"p_over":{"44.5":p}}}
       for m,p in (("V3_dynamic",.21),("V4_full",.23))
    ]}
    result=generate(_sim(),lock,sp,dooe)
    values={r["method"]:r.get("p_over") for r in result["rows"][0]["independent_model_probabilities"]}
    assert values["mc"]==pytest.approx(.32)
    assert values["sp"]==pytest.approx(.263)
    assert values["V3_dynamic"]==pytest.approx(.21)
    assert values["V4_full"]==pytest.approx(.23)
    assert result["calibration_certified"] is False

def test_direct_public_page_quotes_are_tagged_not_promoted():
    public={"game_id":"2026_12_CAR_TB",
       "official_book_live_lock_certified":False,
       "per_quote_last_update_timestamp_verified":False,
       "offers":[
         {"book":"fanduel","player":"Jalen Coker","market":"receiving_yards",
          "threshold":44.5,"american":-113,"side":"over"},
         {"book":"fanduel","player":"Jalen Coker","market":"receiving_yards",
          "threshold":44.5,"american":-113,"side":"under"}]}
    result=generate(_sim(),_lock(),direct_public=public)
    assert result["quote_count"]==4
    q=result["rows"][3]
    assert q["quote_source_type"]=="DIRECT_PUBLIC_PAGE_UNVERIFIED_LAST_UPDATE"
    assert q["no_vig_over"]==pytest.approx(.5)
    assert q["independent_model_probabilities"][0]["p_over"]==pytest.approx(.32)
    assert q["book_quote_timestamp_verified"] is False
    assert result["price_lock_direct_verified"] is False
