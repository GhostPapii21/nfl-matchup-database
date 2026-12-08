"""A controlled noon price lock never rewrites timestamps or treats old odds as live."""
import json
from datetime import datetime,timezone
from pathlib import Path
import pytest
from tools.lock_noon_sportsbook_quotes import evaluate

NOON=datetime(2026,11,29,17,5,tzinfo=timezone.utc)

def _board(tmp_path,last_update,board_observed="2026-11-29T17:02:00Z"):
    x={"game":{"game_id":"2026_12_SEA_SF","date":"2026-11-29"},
       "books":{"retrieved_utc":board_observed,"markets":{"moneyline":{
         "sides":["SEA","SF"],"books":{"draftkings":{"prices":{"SEA":-125,"SF":105},
                  "last_update":last_update},
                 "open":{"prices":{"SEA":-120,"SF":100},"last_update":last_update}}}}}}
    p=tmp_path/"board.json";p.write_text(json.dumps(x));return p

def test_noon_lock_requires_real_time():
    with pytest.raises(ValueError,match="NOT_YET_NOON"):
        evaluate([],datetime(2026,11,29,16,59,tzinfo=timezone.utc))
    with pytest.raises(ValueError,match="OUTSIDE_NOON"):
        evaluate([],datetime(2026,11,29,18,0,tzinfo=timezone.utc))

def test_six_hour_old_quote_allowed_not_open_or_close(tmp_path):
    p=_board(tmp_path,"2026-11-29T11:05:00Z")
    r=evaluate([p],NOON)
    assert r["games_present"]==1
    assert r["games_with_eligible_quotes"]==1
    assert len(r["games"][0]["eligible_quotes"])==2
    assert not r["closing_line_verified"] and not r["probability_calibrated"]
    assert {x["book"] for x in r["games"][0]["eligible_quotes"]}=={"draftkings"}

def test_six_hours_one_second_old_is_not_verified(tmp_path):
    p=_board(tmp_path,"2026-11-29T11:04:59Z")
    assert evaluate([p],NOON)["games_with_eligible_quotes"]==0

def test_future_source_book_timestamp_is_not_verified(tmp_path):
    p=_board(tmp_path,"2026-11-29T17:06:00Z")
    assert evaluate([p],NOON)["eligible_quote_rows"]==0

def test_noon_lock_enforces_one_game_one_entry(tmp_path):
    p=_board(tmp_path,"2026-11-29T16:30:00Z")
    with pytest.raises(ValueError,match="duplicate"):
        evaluate([p,p],NOON)
