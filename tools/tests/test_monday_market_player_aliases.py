from tools.compare_monday_market_snapshot import norm, compare

def test_kenneth_kenny_alias_matches_actual_sim_player_name():
    q={"game_id":"2026_12_CAR_TB","observed_at":"2026-11-30T10:34:58-05:00",
       "book_direct_authenticated":False,"is_official_book_lock":False,"source_url":"example",
       "quotes":[{"player":"Kenneth Gainwell","team":"TB","market":"rush_rec_yards",
                  "book":"draftkings","line":43.5,"over_american":-110,"under_american":-116}]}
    model={"game_id":"2026_12_CAR_TB",
           "rows":[{"engine":"dooe","method":"V4_full","player":"Kenny Gainwell",
                    "team":"TB","market":"rush_rec_yds","mean":44.0,"p50":41.0,"p90":72.0}]}
    r=compare(q,model)
    assert r["markets_missing_model_estimate"]==0
    assert r["rows"][0]["model_estimates"][0]["mean"]==44.0
    assert norm("Thomas Tremble")=="tommy tremble"
