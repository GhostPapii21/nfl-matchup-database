import copy
from datetime import datetime, timezone
from pathlib import Path
import runpy

import pytest

A = runpy.run_path(str(Path(__file__).with_name("audit.py")))

def sample():
    raw = {"timestamp":"2026-10-30T00:00:00Z","data":{"id":"test","commence_time":"2026-10-30T00:15:00Z",
      "home_team":"Home Team","away_team":"Away Team","bookmakers":[{"key":"draftkings","last_update":"2026-10-29T23:58:00Z",
      "markets":[{"key":"player_pass_yds","last_update":"2026-10-29T23:59:00Z","outcomes":[
       {"name":"Over","point":249.5,"description":"Player A","price":-110},
       {"name":"Under","point":249.5,"description":"Player A","price":-110}]}]}]}}
    row = {"event_id":"test","game_id":"2026_08_NYJ_BUF","snapshot_ts_utc":"2026-10-30T00:00:00Z",
           "commence_time_utc":"2026-10-30T00:15:00Z","market":"player_pass_yds","book":"draftkings",
           "outcome":"Over","line":"249.5","price":"-110","player":"Player A"}
    actual=(datetime(2026,10,30,0,15,tzinfo=timezone.utc),"hometeam","awayteam","fake-test-only")
    return row,raw,actual

def test_strict_folds_and_untouched_weeks():
    for season, week, phase in ((2025,5,"train"),(2025,18,"train"),(2026,3,"validation"),
        (2026,7,"validation"),(2026,8,"test"),(2026,11,"test"),(2026,12,None),(2026,13,None),(2026,16,None)):
        assert A["fold"](f"{season}_{week:02d}_NYJ_BUF")==phase

def test_two_sides_must_share_book_subject_and_point():
    row,raw,actual=sample()
    assert A["check"](row,raw,actual)[:5]==("2026_08_NYJ_BUF","draftkings","pass_yds","Player A",249.5)
    other=raw["data"]["bookmakers"][0]["markets"][0]["outcomes"][1]
    other["point"]=250.5
    with pytest.raises(ValueError):A["check"](row,raw,actual)

def test_fresh_book_does_not_hide_stale_market():
    row,raw,actual=sample()
    raw["data"]["bookmakers"][0]["markets"][0]["last_update"]="2026-10-29T00:00:00Z"
    with pytest.raises(ValueError,match="source_clock_stale_or_future"):A["check"](row,raw,actual)

def test_original_kickoff_must_be_after_capture():
    row,raw,actual=sample()
    with pytest.raises(ValueError,match="capture_not_in_pregame_window"):
        A["check"](row,raw,(datetime(2026,10,30,0,0,tzinfo=timezone.utc),*actual[1:]))

def test_declared_quote_must_match_raw_bytes_fields():
    row,raw,actual=sample()
    for k,bad in [("event_id","other"),("price","-155"),("snapshot_ts_utc","2026-10-30T00:00:01Z")]:
        changed=copy.copy(row)
        changed[k]=bad
        with pytest.raises(ValueError):A["check"](changed,raw,actual)
