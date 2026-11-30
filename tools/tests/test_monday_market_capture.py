"""Monday night has one valid game; historical Sunday has ten."""
import json
import sys
from pathlib import Path
from tools import capture_market_books as C
from tools import refresh_fanduel_draftkings as R

def test_timestamped_capture_one_game_exit_zero(tmp_path,monkeypatch):
    boards=tmp_path/"boards";boards.mkdir()
    (boards/"2026_12_CAR_TB.json").write_text(json.dumps(
        {"game":{"date":"2026-11-30","game_id":"2026_12_CAR_TB"}}))
    monkeypatch.setattr(C,"capture_board",lambda path:{
        "game_id":"2026_12_CAR_TB","status":"PREGAME_VERIFIED","quotes":[],
        "opening_quote_verified":False,"closing_quote_verified":False})
    out=tmp_path/"capture.json"
    monkeypatch.setattr(sys,"argv",["market_capture","--slate","2026-11-30",
                                   "--boards",str(boards),"--out",str(out)])
    assert C.main()==0
    d=json.loads(out.read_text())
    assert d["games"]==1
    assert d["can_certify_open_or_close"] is False

def test_fanduel_draftkings_refresh_accepts_one_game(monkeypatch,tmp_path):
    # Source discovery uses the existing real Monday board but no network or quote mutations.
    monkeypatch.setattr(R,"update_board",lambda path,fetch_audit=None:
                        {"game_id":"2026_12_CAR_TB","status":"NO_NEW_VALID_PAIRS","updated":0})
    out=tmp_path/"refresh.json"
    monkeypatch.setattr(sys,"argv",["refresh","--slate","2026-11-30","--out",str(out)])
    assert R.main()==0
    d=json.loads(out.read_text())
    assert len(d["games"])==1
    assert d["quotes_updated"]==0 and d["projection_ready"] is False
