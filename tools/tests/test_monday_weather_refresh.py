"""Regression: NWS success on a one-game Monday slate must return success."""
import json
import sys
from tools import refresh_game_weather as W

def test_monday_one_game_weather_refresh_does_not_require_sunday_ten(tmp_path,monkeypatch):
    monkeypatch.setattr(W,"update_one",lambda path,fetch:{
        "game_id":"2026_12_CAR_TB","status":"REFRESHED","board_changed":True})
    out=tmp_path/"weather.json"
    monkeypatch.setattr(sys,"argv",["refresh_weather","--slate","2026-11-30","--out",str(out)])
    assert W.main()==0
    doc=json.loads(out.read_text())
    assert len(doc["games"])==1
    assert doc["refreshed"]==1
    assert doc["projection_ready"] is False
