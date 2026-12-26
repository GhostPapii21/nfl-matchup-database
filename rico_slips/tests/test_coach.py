"""The slip coach: blame uses only pregame facts, and a ticket is stopped for the mistakes that keep repeating."""
import json

import pandas as pd
import pytest

from rico_slips import coach as C


def leg(player="A Man", market="rec_yds", line=50, **k):
    return {"game_id": "2026_16_HOU_PHI", "player": player, "market": market, "line": line, "side": "over"} | k


@pytest.mark.parametrize("facts,want", [
    (dict(ours=.36, needs=.52), "YOUR CALL"), (dict(ours=.71, needs=.77), "VARIANCE"), (dict(ours=.18, needs=.18), "YOUR CALL"),
    (dict(ours=.9), "CANNOT JUDGE"), (dict(ours=.36, needs=.52, live=True), "CANNOT JUDGE"), (dict(ours=.8, needs=.8, status="OUT"), "YOUR CALL"), ({}, "CANNOT JUDGE")])
def test_blame_needs_a_pregame_reason(facts, want):
    assert C.blame(leg(**facts)) == want


def test_blame_never_looks_at_the_result():
    x = leg(ours=.71, needs=.77)
    assert C.blame(x | {"actual": 0}) == C.blame(x | {"actual": 49}) == "VARIANCE"


def test_fifty_plus_is_over_49_and_a_half():
    assert (C.over_line(50), C.over_line(4.5), C.over_line(4.0)) == (49.5, 4.5, 3.5)


def test_review_catches_long_tickets_repeats_and_wasted_boosts():
    good = dict(ours=.7, needs=.68, main=60)
    long = {"name": "L", "boost": .3, "legs": [leg(f"Man {c}", **good) for c in "abcde"]}
    r = C.review([long])[0]
    assert r["status"] == "FIX" and any("5 legs" in p for p in r["problems"]) and any("boost" in p for p in r["problems"])
    same = [{"name": n, "legs": [leg("Same Guy", **good), leg(f"Man {n}", **good)]} for n in "xyz"]
    assert all(any("Same Guy is on 3" in p for p in r["problems"]) for r in C.review(same))
    twice = {"name": "T", "legs": [leg("Same Guy", **good), leg("Same Guy or Other", market="td_anytime_either", line=1)]}
    assert any("Same Guy is on this ticket 2" in p for p in C.review([twice])[0]["problems"])


def test_bad_price_stops_and_a_clean_short_ticket_is_valued():
    assert C.review([{"name": "K", "legs": [leg(ours=.36, needs=.52)]}])[0]["status"] == "STOP"
    r = C.review([{"name": "K", "odds": 100, "boost": .5, "legs": [leg("M a", ours=.8, needs=.78), leg("M b", ours=.75, needs=.75)]}])[0]
    assert r["status"] == "OK" and r["chance"] == pytest.approx(.6) and r["value"]["ret"] == pytest.approx(.6 * 2.5 - 1)


def test_fill_reads_the_frozen_forecast_and_player_status(tmp_path):
    f = tmp_path / "research/learning_state/brain/frozen"
    f.mkdir(parents=True)
    (f / "2026_16_HOU_PHI.json").write_text(json.dumps({"players": [{"player": "A Man Jr.", "market": "rec_yds", "q": list(range(5, 100, 5))}]}))
    a = tmp_path / "research/learning_state/availability"
    a.mkdir()
    (a / "latest.json").write_text(json.dumps({"teams": {"PHI": {"players": {"g": {"player": "A Man", "status": "QUESTIONABLE"}}}}}))
    x = C.fill(leg(american=-150), tmp_path)
    assert x["ours"] == pytest.approx(.505) and x["needs"] == .6 and x["status"] == "QUESTIONABLE"
    assert C.fill(leg(side="under", line=50.5), tmp_path)["ours"] == pytest.approx(.505)
    assert "ours" not in C.fill(leg("Nobody Known"), tmp_path)


def test_saved_slips_hold_no_money_or_bet_ids():
    d = C.load()
    assert not {"stake", "charged", "returned", "bet_id", "placed_et"} & set(d.columns)
    assert (d.groupby("slip_id").size() == d.groupby("slip_id").slip_legs.first()).all()


def test_lessons_count_every_loss_once():
    g = pd.read_csv(C.HERE / "out/coach_legs.csv", keep_default_na=False)
    m = g[g.screen_status == "miss"]
    assert set(m.verdict) <= {"YOUR CALL", "VARIANCE", "CANNOT JUDGE"} and (g[g.screen_status != "miss"].verdict == "").all()
    s = g[g.actual != ""]
    hit = (s.actual.astype(float) >= s.line.astype(float)) == (s.side == "over")
    assert (hit == (s.screen_status == "hit"))[s.screen_status != "void_injury"].all()
