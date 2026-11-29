"""Market snapshots must preserve source timestamps and never fabricate open/close."""
import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
from engines.sim_v7.market_clv_archive import packet_quotes,board_quotes,audit_snapshots
from tools.capture_market_books import capture_board

def test_packet_dedups_book_side_semantics():
    pkt={"meta":{"pulled_utc":"2026-11-28T12:00:00Z","status":"PACKET_TWO_BOOK_NOT_FOUR_BOOK"},
         "rows":[{"book":"draftkings","market":"spreads","line":-7.5,"side_a":"CIN","side_b":"NO",
                  "price_a":-110,"price_b":-110,"book_last_update":"2026-11-28T11:59:00Z"}]}
    quotes=packet_quotes(pkt,"2026-11-29T18:00:00Z","2026_12_NO_CIN")
    assert len(quotes)==2
    assert quotes[0]["line"]==-7.5
    assert quotes[1]["line"]==7.5
    assert not packet_quotes(pkt,"2026-11-27T18:00:00Z","2026_12_NO_CIN")

def test_board_open_pseudo_book_is_not_current_bookmaker():
    b={"game":{"game_id":"2026_12_NO_CIN"},
       "books":{"status":"OK","retrieved_utc":"2026-11-28T14:00:00Z",
                "markets":{"moneyline":{"sides":["CIN","NO"],"books":{
                    "open":{"prices":{"CIN":-180,"NO":160}},
                    "draftkings":{"prices":{"CIN":-210,"NO":190},"last_update":"2026-11-28T13:58:00Z"}}}}}}
    quotes=board_quotes(b)
    assert len(quotes)==2
    assert {q["book"] for q in quotes}=={"draftkings"}

def test_capture_board_is_observed_snapshot_not_closing(tmp_path):
    p=tmp_path/"board.json"
    b={"game":{"game_id":"TEST"},"weather":{"kickoff_utc":"2026-11-29T18:00:00Z"},
       "books":{"retrieved_utc":"2026-11-28T14:00:00Z",
       "markets":{"moneyline":{"sides":["CIN","NO"],"books":{
        "fanduel":{"prices":{"CIN":-190,"NO":170},"last_update":"2026-11-28T13:59:00Z"}}}}}}
    p.write_text(json.dumps(b))
    a=capture_board(p,datetime(2026,11,28,15,tzinfo=timezone.utc))
    assert a["status"]=="PREGAME_VERIFIED"
    assert a["quote_count"]==2
    assert a["closing_quote_verified"] is False
    assert a["opening_quote_verified"] is False

def test_capture_rejects_postgame_board_timestamp(tmp_path):
    p=tmp_path/"board.json"
    p.write_text(json.dumps({"game":{"game_id":"TEST"},
          "weather":{"kickoff_utc":"2026-11-29T18:00:00Z"},
          "books":{"retrieved_utc":"2026-11-29T18:15:00Z"}}))
    a=capture_board(p,datetime(2026,11,29,19,tzinfo=timezone.utc))
    assert a["status"]=="MISSING_CAPTURED_BOOK_MARKETS"
    assert not a["quotes"]
