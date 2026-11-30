"""A one-game Monday slate must be eligible without relabeling stale prices."""
from datetime import datetime,timezone
import json
import pytest
from tools import lock_noon_sportsbook_quotes as L

def test_monday_single_game_accepts_genuine_timestamps(tmp_path,monkeypatch):
    p=tmp_path/"2026_12_CAR_TB.json"
    p.write_text(json.dumps({"game":{"date":"2026-11-30","game_id":"2026_12_CAR_TB"}}))
    monkeypatch.setattr(L,"board_quotes",lambda board:[{
        "book":"fanduel","captured_utc":"2026-11-30T17:01:00Z",
        "book_last_update_utc":"2026-11-30T16:58:00Z","line":42.5
    }])
    now=datetime(2026,11,30,17,3,tzinfo=timezone.utc)
    x=L.evaluate([p],now,slate="2026-11-30",expected_games=1)
    assert x["status"]=="COMPLETE_TIMESTAMPED_LOCK"
    assert x["games_present"]==1
    assert x["eligible_quote_rows"]==1
    assert x["requested_target_time_utc"].startswith("2026-11-30T17:00")
    assert L.evaluate([p],now,slate="2026-11-30",expected_games=2)["status"]!="COMPLETE_TIMESTAMPED_LOCK"

def test_monday_lock_never_accepts_pre_noon_capture(tmp_path):
    with pytest.raises(ValueError,match="REFUSED_NOT_YET_NOON"):
        L.evaluate([],datetime(2026,11,30,16,59,tzinfo=timezone.utc),slate="2026-11-30",expected_games=1)

def test_monday_lock_refuses_missing_expected_game_count():
    with pytest.raises(ValueError,match="EXPECTED_GAMES_REQUIRED"):
        L.evaluate([],datetime(2026,11,30,17,3,tzinfo=timezone.utc),slate="2026-11-30")
