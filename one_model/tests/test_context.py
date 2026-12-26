"""The context parts: nothing from the game itself or later, honest gaps, and lessons that really apply."""
import json
import math
from datetime import timedelta

import pandas as pd
import pytest

from one_model import conditions, lineup, memory, opportunity, pressure, randomness
from one_model.contract import Ctx, check, utc

DONE = "2026_15_CIN_CAR"
PARTS = (("lineup", lineup), ("memory", memory), ("conditions", conditions), ("opportunity", opportunity), ("pressure", pressure), ("randomness", randomness))


@pytest.fixture(scope="module")
def ran():
    c = Ctx(DONE, utc("2026-12-20T18:00:00Z"), utc("2026-12-20T17:50:00Z"))
    for n, m in PARTS:
        c.prior[n] = m.build(c)
    return c


def test_every_part_keeps_the_contract_and_can_be_saved(ran):
    for n, _ in PARTS:
        assert check(ran.prior[n], n, ran) == []
        json.dumps(ran.prior[n], allow_nan=False)
        assert ran.prior[n]["summary"] or ran.prior[n]["missing"]


def test_no_play_or_snap_from_this_week_or_later(ran):
    assert opportunity.plays(ran).week.max() < ran.week
    assert opportunity.snaps(ran).week.max() < ran.week
    assert opportunity.roster(ran).week.max() <= ran.week
    assert pressure.blitz(ran, opportunity.plays(ran)).week_x.max() < ran.week
    assert (pressure.pressure(ran).avail_ts <= pd.Timestamp(ran.as_of)).all()


def test_changing_this_weeks_plays_changes_nothing(ran, monkeypatch):
    before, read = opportunity.build(ran), opportunity._read

    def spoiled(root, key, cols=None):
        d = read(root, key, cols)
        if key == "pbp_2026":
            d = d.copy()
            d.loc[d.week >= ran.week, ["receiving_yards", "yards_gained", "complete_pass"]] = 99
        return d
    monkeypatch.setattr(opportunity, "_read", spoiled)
    assert opportunity.build(ran) == before


def test_a_file_made_after_the_cutoff_is_never_used(tmp_path):
    c = Ctx("2026_16_CIN_IND", utc("2026-12-26T21:30:00Z"), utc("2026-12-26T12:00:00Z"), root=tmp_path)
    f = tmp_path / lineup.AVAIL
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"at": "2026-12-26T13:00:00+00:00", "teams": {}}))
    d, why = lineup.saved(c, lineup.AVAIL, "at")
    assert d is None and "no version made before" in why
    r = lineup.build(c)
    assert r["status"] == "MISSING" and r["missing"]


def _packet(monkeypatch, c, wx, spread=9.5):
    p = {"weather": wx, "game": {"site": "Home", "away_rest_days": 6, "home_rest_days": 6}, "market": {"home_spread": spread, "total": 54.5}}
    monkeypatch.setattr(conditions, "packet", lambda _: (p, {"path": "p", "made_at": c.as_of.isoformat()}))
    monkeypatch.setattr(conditions, "saved", lambda *a: (None, "none"))


def test_a_forecast_for_the_old_kickoff_is_refused_and_wind_counts(monkeypatch):
    k = utc("2026-12-26T21:30:00Z")
    c = Ctx("2026_16_CIN_CLE", k, k - timedelta(hours=2))
    wx = {"status": "OK", "retrieved_utc": "2026-12-26T15:00:00+00:00", "kickoff_utc": "2026-12-27T18:00:00+00:00", "at_kickoff": {"temp_f": 40, "wind_mph": 18, "precip_chance_pct": 0}, "during_game": {"wind_mph_max": 18, "precip_chance_pct_max": 0}}
    _packet(monkeypatch, c, wx)
    r = conditions.build(c)
    assert not r["data"]["wind_flag"] and any("another kickoff" in m for m in r["missing"])
    _packet(monkeypatch, c, wx | {"kickoff_utc": "2026-12-26T21:30:00+00:00"})
    r = conditions.build(c)
    assert r["data"]["wind_flag"] and r["teams"]["CIN"][0]["says"] == "down"


def test_a_home_team_getting_points_is_the_underdog(monkeypatch):
    k = utc("2026-12-26T21:30:00Z")
    c = Ctx("2026_16_CIN_IND", k, k - timedelta(hours=2))
    _packet(monkeypatch, c, {})
    m = conditions.build(c)["data"]["line"]
    assert m["favorite"] == "CIN" and m["by"] == 9.5 and m["implied"] == {"IND": 22.5, "CIN": 32.0}


def test_scripts_come_from_enough_finished_games(ran):
    s = randomness.scripts(ran, {"by": 7, "total": 44, "favorite": "CAR"})
    assert s["games"] >= 150 and .6 < s["favorite_wins"] < .85
    assert math.isclose(s["favorite_wins"] + s["underdog_wins"], 1, abs_tol=.02)
    z, _ = randomness.alike(ran, {"by": 7, "total": 44})
    assert (z.gameday < "2026-12-20").all()


def test_vacated_work_is_counted_over_the_same_games(ran):
    for t in ran.prior["opportunity"]["data"]["players"].values():
        assert sum(m["left"]["carries"] for m in t) <= 1 and sum(m["left"]["targets"] for m in t) <= 1
        assert all(m["left"] == {"targets": 0, "carries": 0} for m in t if not m["out"])


def test_only_lessons_known_then_and_about_these_players_are_used(tmp_path):
    def lesson(gid, at, **k):
        f = tmp_path / memory.STORE / gid / "lessons.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"game_id": gid, "final_at": at, "lessons": [{"id": gid, "text": "x", "kind": "undervalued", "applies_when": "he starts", **k}]}))
    c = Ctx("2026_16_CIN_IND", utc("2026-12-26T21:30:00Z"), utc("2026-12-26T20:00:00Z"), root=tmp_path)
    names = {"CIN|jamarr chase": {"CIN"}}
    lesson("2026_15_CIN_CAR", "2026-12-20T21:20:00Z", teams=["CIN"], player="Ja'Marr Chase")
    lesson("2026_15_NE_KC", "2026-12-20T21:20:00Z", teams=["KC"], player="Travis Kelce")
    lesson("2026_16_CIN_IND", "2026-12-20T21:20:00Z", teams=["CIN"], player=None)
    lesson("2026_16_LA_SEA", "2026-12-26T20:30:00Z", teams=["CIN"], player=None)
    got, src = memory.our_games(c, names)
    assert [g["id"] for g in got] == ["2026_15_CIN_CAR"] and got[0]["key"] == "CIN|jamarr chase" and len(src) == 1
    assert "he starts" in got[0]["why_it_applies"]


def test_an_unproven_lesson_is_only_a_note():
    c = Ctx("2026_16_CIN_IND", utc("2026-12-26T21:30:00Z"), utc("2026-12-26T20:00:00Z"))
    row = {"player": "Tee Higgins", "team": "CIN", "market": "rec_yds", "line": 90, "usual": 60, "projection": 85}
    for verdict, says in (("NOT PROVEN", "note"), ("HOLDS IN BOTH SEASONS", "up"), ("DOUBTED", "note")):
        brain = {"reason": {"lessons": [{"id": "line_jump_breakout", "lesson": "L.", "from": "g", "verdict": verdict}]}}
        fits, players = memory.tested(c, brain, {"players": [row]})
        assert players["CIN|tee higgins"][0]["says"] == says and fits[0]["trust"] is (says == "up")


def test_missing_data_is_named_not_guessed(tmp_path):
    c = Ctx("2026_16_CIN_IND", utc("2026-12-26T21:30:00Z"), utc("2026-12-26T20:00:00Z"), root=tmp_path)
    for m in (opportunity, pressure):
        r = m.build(c)
        assert r["status"] == "MISSING" and r["missing"]
