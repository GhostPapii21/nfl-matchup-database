"""Quotes are immutable and cannot falsely be marked persisted."""
import json
from tools.persist_market_quotes import persist,rows_from_capture

def fixture():
    quote={"game_id":"2026_12_NO_CIN","book":"draftkings",
           "market":"moneyline","side":"CIN","price_american":-200,
           "line":None,"captured_utc":"2026-11-28T15:01:01Z",
           "book_last_update_utc":"2026-11-28T15:00:00Z"}
    return {"schema":"sim-v73-book-snapshot/1","sources":[{
         "game_id":"2026_12_NO_CIN","source_board_sha256":"f"*64,
         "status":"PREGAME_VERIFIED","kickoff_utc":"2026-11-29T18:00:00Z",
         "quotes":[quote,quote]},
         {"game_id":"SECOND","source_board_sha256":"a"*64,
          "status":"REFUSED_MISSING_OR_POST_KICKOFF_TIME","quotes":[quote]}]}

def test_market_capture_storage_fingerprint_stable():
    a=rows_from_capture(fixture())
    b=rows_from_capture(fixture())
    assert len(a)==2
    assert a[0]["fingerprint"]==a[1]["fingerprint"]==b[0]["fingerprint"]
    assert a[0]["book"]=="draftkings"
    assert a[0]["sport"]=="NFL"

def test_no_connection_means_not_persisted(tmp_path):
    p=tmp_path/"capture.json";p.write_text(json.dumps(fixture()))
    r=persist(p,None)
    assert r["status"]=="NOT_CONFIGURED"
    assert r["durable"] is False and r["rows"]==2

def test_forged_cross_game_quote_rejected():
    d=fixture()
    d["sources"][0]["quotes"][0]["game_id"]="DIFFERENT"
    import pytest
    with pytest.raises(ValueError,match="cross-game"):
        rows_from_capture(d)
