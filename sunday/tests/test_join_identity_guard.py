from datetime import datetime, timezone
from sunday.joinflow import build_joined_decision_input

def packet(**changes):
    game = {"game_id":"G", "home":"H", "away":"A"}
    args = dict(game=game, kickoff_utc="2026-11-29T18:00:00+00:00",
        kickoff_verification="VERIFIED", as_of=datetime(2026,11,29,17,tzinfo=timezone.utc),
        research={"game":game}, script={"game_id":"G"}, players={"game_id":"G"},
        market_packet={}, hashes={"research":"a","script":"b","player_board":"c"}, base_packet={})
    args.update(changes)
    return build_joined_decision_input(**args)

def test_matching_identity():
    assert packet()["joined"]["problems"] == []

def test_wrong_game_and_future_cutoff():
    p=packet(script={"game_id":"OTHER","source_cutoff":"2026-11-29T17:30:00+00:00"})
    assert "script game identity mismatch" in p["joined"]["problems"]
    assert "script source_cutoff after decision as-of" in p["joined"]["problems"]
    assert p["projection_ready"] is False

def test_missing_kickoff_and_naive_timestamp():
    p=packet(kickoff_utc=None, research={"game_id":"G","generated_utc":"2026-11-29T16:00:00"})
    assert len(p["joined"]["problems"]) == 2

def test_exact_kickoff_is_not_pregame():
    assert any("at or after" in x for x in packet(kickoff_utc="2026-11-29T17:00:00+00:00")["joined"]["problems"])
