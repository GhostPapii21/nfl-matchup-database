import pytest
from tools.compare_official_inactives_rerun import compare

def samples():
    pre={"game_id":"2026_12_CAR_TB","core_run_success_verified":True,"render_run_id":"first",
         "simulated_td_probabilities":[{"player":"Jalen Coker","team":"CAR","engine":"dooe","method":"V4_full","td_probability":.2}]}
    post={**pre,"render_run_id":"second","official_inactives_applied":True,
          "official_inactives_verified":True,
          "official_inactives_source_urls":{"CAR":"https://www.panthers.com/test","TB":"https://www.buccaneers.com/test"},
          "simulated_td_probabilities":[{"player":"Jalen Coker","team":"CAR","engine":"dooe","method":"V4_full","td_probability":.3}]}
    pre["market_vs_model"]=[{"player":"Jalen Coker","team":"CAR","market":"receiving_yards","book":"draftkings","line":44.5,"method_means":[{"engine":"dooe","method":"V4_full","mean":32.0}]}]
    post["market_vs_model"]=[{"player":"Jalen Coker","team":"CAR","market":"receiving_yards","book":"draftkings","line":44.5,"method_means":[{"engine":"dooe","method":"V4_full","mean":40.0}]}]
    return pre,post

def test_computes_delta_only_from_verified_second_run():
    pre,post=samples()
    out=compare(pre,post)
    assert out["p_td_changes"][0]["delta_percentage_points"]==pytest.approx(10)
    assert out["market_changes"][0]["mean_deltas"][0]["mean_delta"]==pytest.approx(8)
    assert out["calibration_validated"] is False
    assert out["projection_ready"] is False

def test_rejects_unverified_or_same_run():
    pre,post=samples()
    post["official_inactives_verified"]=False
    with pytest.raises(ValueError):compare(pre,post)
    pre,post=samples()
    post["render_run_id"]=pre["render_run_id"]
    with pytest.raises(ValueError):compare(pre,post)
    pre,post=samples()
    del post["official_inactives_source_urls"]["CAR"]
    with pytest.raises(ValueError):compare(pre,post)
