import json
from pathlib import Path
import pytest
from tools.compare_monday_market_snapshot import compare

SNAP=Path("research/market_snapshots/2026-11-30_CAR_TB_fd_dk_observed_1034ET.json")
def test_observation_is_complete_and_not_fake_official():
    x=json.loads(SNAP.read_text())
    assert len(x["quotes"])==45
    assert x["is_official_book_lock"] is False
    assert x["book_direct_authenticated"] is False
    assert x["allow_production_price_promotion"] is False
    assert set(q["book"] for q in x["quotes"])=={"draftkings","fanduel"}

def test_market_join_fails_closed_and_includes_chuba_gainwell():
    x=json.loads(SNAP.read_text())
    sample={"game_id":"2026_12_CAR_TB","rows":[
        {"player":"Chuba Hubbard","market":"rec_yds","engine":"sim_v7","method":"mc","mean":20,"p50":18,"p90":40},
        {"player":"Kenneth Gainwell","market":"rush_rec_yds","engine":"dooe","method":"V4_full","mean":40,"p50":36,"p90":67}
    ]}
    r=compare(x,sample)
    assert r["market_count"]==45
    assert r["bettable_edge_certified"] is False
    rows={(q["player"],q["market"],q["book"]):q for q in r["rows"]}
    assert rows[("Chuba Hubbard","receiving_yards","fanduel")]["model_coverage"]=="COVERED_EXPERIMENTAL"
    assert rows[("Kenneth Gainwell","rush_rec_yards","draftkings")]["model_coverage"]=="COVERED_EXPERIMENTAL"
    assert rows[("Ted Hurst III","anytime_td","draftkings")]["yes_american"]==360
    assert rows[("Mitchell Evans","anytime_td","draftkings")]["model_coverage"]=="MISSING_MODEL_MARKET"
    with pytest.raises(ValueError,match="game mismatch"):
        compare(x,{"game_id":"wrong","rows":[]})
