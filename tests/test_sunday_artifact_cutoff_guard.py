from datetime import datetime, timezone
import pytest
from sunday.joinflow import build_joined_decision_input

@pytest.mark.parametrize("bad", ["game", "future", "missing", None])
def test_artifact_guard(bad):
    artifact = {"game_id": "g", "as_of_utc": "2026-11-29T10:00:00+00:00"}
    research = dict(artifact)
    if bad == "game":
        research["game_id"] = "other"
    elif bad == "future":
        research["as_of_utc"] = "2026-11-29T13:00:00+00:00"
    elif bad == "missing":
        research.pop("as_of_utc")
    packet = build_joined_decision_input(
        game={"game_id": "g"}, kickoff_utc="2026-11-29T18:00:00+00:00",
        kickoff_verification="VERIFIED",
        as_of=datetime(2026, 11, 29, 12, tzinfo=timezone.utc),
        research=research, script=artifact, players=artifact,
        market_packet={}, hashes={k: "a"*64 for k in ("research","script","player_board")},
        base_packet={"theses": [{"thesis_id": "existing"}]},
    )
    assert packet["projection_ready"] is False
    assert bool(packet["joined"]["problems"]) == bool(bad)
    assert bool(packet["theses"]) == (bad is None)

@pytest.mark.parametrize("field", ["research", "script", "players"])
@pytest.mark.parametrize("malformed", [[], ["bad"], "bad", 42])
def test_malformed_artifact_refuses_without_crashing(field, malformed):
    artifact = {"game_id": "g", "as_of_utc": "2026-11-29T10:00:00+00:00"}
    inputs = dict(research=artifact, script=artifact, players=artifact)
    inputs[field] = malformed
    packet = build_joined_decision_input(
        game={"game_id": "g"}, kickoff_utc="2026-11-29T18:00:00+00:00",
        kickoff_verification="VERIFIED",
        as_of=datetime(2026, 11, 29, 12, tzinfo=timezone.utc),
        market_packet={}, hashes={k: "a"*64 for k in ("research","script","player_board")},
        base_packet={"theses": [{"thesis_id": "existing"}]}, **inputs,
    )
    assert packet["projection_ready"] is False
    assert packet["joined"]["problems"]
    assert packet["theses"] == []
