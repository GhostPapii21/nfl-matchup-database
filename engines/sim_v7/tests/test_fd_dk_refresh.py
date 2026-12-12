"""Fresh FanDuel/DraftKings direct-book quotes never inherit a fake timestamp."""
from datetime import datetime, timezone, timedelta
import json
from tools import refresh_fanduel_draftkings as R


def test_valid_direct_quote_replaces_only_matching_book(tmp_path,monkeypatch):
    t=datetime(2026,11,28,21,tzinfo=timezone.utc)
    p=tmp_path/"game.json"
    p.write_text(json.dumps({"game":{"game_id":"g","home":"CIN","away":"NO"},
      "weather":{"kickoff_utc":"2026-11-29T18:00:00Z"},
      "books":{"retrieved_utc":"2026-11-28T04:00:00Z","markets":{
        "receiving_yards|WR":{"sides":["Over","Under"],"books":{
          "fanduel":{"line":90.5,"prices":{"Over":-110,"Under":-110},
                     "last_update":"2026-11-28T04:00:00Z","source":"prior"},
          "draftkings":{"line":91.5,"prices":{"Over":-110,"Under":-110},
                     "last_update":"2026-11-28T20:30:00Z","source":"prior"}}}}}}))
    block={"markets":{"receiving_yards|WR":{"sides":["Over","Under"],"books":{
       "fanduel":{"line":89.5,"prices":{"Over":-115,"Under":-105},
                  "last_update":"2026-11-28T20:50:00Z","source":"direct"}}}}}
    monkeypatch.setattr(R.DB,"books_block",lambda *_args,**_kw:block)
    status=R.update_board(p,now=t)
    assert status["status"]=="UPDATED"
    b=json.loads(p.read_text())["books"]
    assert b["markets"]["receiving_yards|WR"]["books"]["fanduel"]["line"]==89.5
    assert b["markets"]["receiving_yards|WR"]["books"]["draftkings"]["line"]==91.5
    assert b["retrieved_utc"]=="2026-11-28T04:00:00Z"
    assert b["fd_dk_refresh"]["updated_quotes"]==1


def test_stale_pull_does_not_rewrite_stale_price(tmp_path,monkeypatch):
    t=datetime(2026,11,28,21,tzinfo=timezone.utc)
    p=tmp_path/"game.json"
    raw=json.dumps({"game":{"game_id":"g","home":"CIN","away":"NO"},
                    "weather":{"kickoff_utc":"2026-11-29T18:00:00Z"},
                    "books":{"markets":{}}})
    p.write_text(raw)
    block={"markets":{"receptions|WR":{"sides":["Over","Under"],"books":{
       "draftkings":{"line":6.5,"prices":{"Over":-110,"Under":-110},
                     "last_update":"2026-11-28T10:00:00Z","source":"direct"}}}}}
    monkeypatch.setattr(R.DB,"books_block",lambda *_args,**_kw:block)
    status=R.update_board(p,now=t)
    assert status["updated"]==0
    assert status["status"]=="NO_NEW_VALID_PAIRS"
    assert p.read_text()==raw


def test_missing_kickoff_is_refused_without_rewrite(tmp_path,monkeypatch):
    t=datetime(2026,11,28,21,tzinfo=timezone.utc)
    p=tmp_path/"game.json"
    raw=json.dumps({"game":{"game_id":"g","home":"CIN","away":"NO"},"books":{"markets":{}}})
    p.write_text(raw)
    monkeypatch.setattr(R.DB,"books_block",lambda *_args,**_kw:{"markets":{}})
    status=R.update_board(p,now=t)
    assert status["status"]=="REFUSED_MISSING_OR_PAST_KICKOFF"
    assert status["updated"]==0
    assert p.read_text()==raw
