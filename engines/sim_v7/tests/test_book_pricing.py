"""FanDuel / DraftKings odds and model probability integrity tests."""
from datetime import datetime, timezone, timedelta
from engines.sim_v7 import book_pricing as P


def test_american_odds_and_true_break_even():
    assert round(P.implied(-110),4)==.5238
    assert round(P.implied(120),4)==.4545
    assert P.implied(0) is None
    assert P.implied(-80) is None
    assert P.implied(None) is None


def test_no_vig_and_expected_value_push_rules():
    x=P.compare(.55,.40,.05,-110,-110)
    assert x["status"]=="RESEARCH_PRICE_COMPARISON"
    assert x["book_no_vig_over"]==.5
    assert x["model_over_conditional_no_push"]==round(.55/.95,6)
    assert abs(x["over_ev_per_dollar"]-(.55*100/110-.40))<.00001
    assert x["certainty"]=="UNVALIDATED_MODEL_NOT_A_BETTING_EDGE"
    assert P.compare(.4,.4,.4,-110,-110)["status"]=="REJECTED_MODEL_PROBABILITIES"
    assert P.compare(0,0,1,-110,-110)["status"]=="ALL_PUSH"


def test_draftkings_vs_fanduel_at_their_own_lines_and_freshness():
    now=datetime(2026,11,28,19,tzinfo=timezone.utc)
    market={"books":{
        "draftkings":{"line":90.5,"prices":{"Over":-114,"Under":-110},
                      "last_update":"2026-11-28T18:30:00+00:00","source":"direct"},
        "fanduel":{"line":91.5,"prices":{"Over":-120,"Under":100},
                   "last_update":"2026-11-28T11:00:00+00:00","source":"direct"}}}
    board={"books":{"markets":{"receiving_yards|Ja'Marr Chase":market}}}
    row={"scenario":"unconditional","execution_status":"OK","method":"mc",
         "player_name":"Ja'Marr Chase","market":"rec_yds",
         "line_probabilities":[
           {"book":"draftkings","line":90.5,"p_over":.55,"p_under":.45,"p_push":0},
           {"book":"fanduel","line":91.5,"p_over":.53,"p_under":.47,"p_push":0}
         ]}
    got=P.evaluate(board,"game", [row],calibrated=False,now_utc=now)
    assert got["actionable_bets"]==0
    q={x["book"]:x for x in got["quotes"]}
    assert q["draftkings"]["decision_status"]=="MODEL_UNVALIDATED_RESEARCH_ONLY"
    assert q["draftkings"]["comparisons"][0]["offered_over_american"]==-114
    assert q["fanduel"]["decision_status"]=="STALE_OR_INVALID_QUOTE"
    assert q["fanduel"]["comparisons"][0]["offered_over_american"]==-120
    assert q["fanduel"]["issues"]==["STALE_OVER_6H"]


def test_mismatched_line_is_not_a_false_edge():
    now=datetime(2026,11,28,19,tzinfo=timezone.utc)
    board={"books":{"markets":{"receptions|WR":{"books":{
       "draftkings":{"line":7.5,"prices":{"Over":-110,"Under":-110},
                       "last_update":now.isoformat(),"source":"direct"}}}}}}
    row={"scenario":"unconditional","execution_status":"OK","method":"mc",
         "player_name":"WR","market":"receptions",
         "line_probabilities":[{"book":"draftkings","line":6.5,"p_over":.63,
                                "p_under":.37,"p_push":0}]}
    q=P.evaluate(board,"g",[row],now_utc=now)["quotes"][0]
    assert q["decision_status"]=="UNMATCHED_SIM_PLAYER_MARKET_OR_LINE"
    assert q["comparisons"]==[]


def test_no_vig_is_not_calibration():
    p=P.compare(.6,.4,0,-110,-110)
    assert p["over_probability_difference_vs_no_vig"]==.1
    assert p["over_ev_per_dollar"]>0
    assert p["certainty"]=="UNVALIDATED_MODEL_NOT_A_BETTING_EDGE"
