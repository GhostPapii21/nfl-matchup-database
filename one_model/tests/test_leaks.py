"""The Leak Finder reads only earlier weeks, agrees with the coverage map, and cannot push harder than its own test allows."""
import json

import pandas as pd
import pytest

from one_model import air_leak as A, contract as C, ground_leak as G, leak_common as K

GAME = "2026_16_CIN_IND"


@pytest.fixture(scope="module")
def ctx():
    return C.Ctx(GAME, C.utc("2026-12-26T21:30Z"), C.utc("2026-12-26T18:30Z"))


@pytest.fixture(scope="module")
def built(ctx):
    return {"air_leak": A.build(ctx), "ground_leak": G.build(ctx)}


def test_both_parts_keep_the_contract(built, ctx):
    for name, r in built.items():
        assert C.check(r, name, ctx) == []
        json.dumps(r)
        assert r["players"] and set(r["teams"]) == {"CIN", "IND"}


def test_no_game_is_counted_twice():
    p = K.load(2026)["pbp"]
    assert not p.duplicated(["game_id", "play_id"]).any()


def test_only_earlier_weeks_are_read():
    c = K.cut(K.load(2026), 10)
    for k in ("p1", "q1", "n1", "pfr"):
        assert c[k].week.max() == 9
    assert set(c["pbp"][c["pbp"].week >= 10].season) <= {2025}


def test_later_games_do_not_change_an_earlier_score():
    d = K.load(2026)
    a = K.cut(d, 10)
    short = {**d, "pbp": d["pbp"][(d["pbp"].season < 2026) | (d["pbp"].week < 10)], "q": d["q"][(d["q"].season < 2026) | (d["q"].week < 10)], "snaps": d["snaps"][(d["snaps"].season < 2026) | (d["snaps"].week < 10)], "pfr": d["pfr"][d["pfr"].week < 10]}
    pd.testing.assert_frame_equal(G.tables(a)["d"], G.tables(K.cut(short, 10))["d"])


def test_zones_match_the_coverage_map(built, ctx):
    pk = json.loads((C.ROOT / f"pregame/packets/{GAME}/packet.json").read_text())
    if C.utc(pk["generated_utc"]) > ctx.kickoff_utc:
        pytest.skip("the packet was rebuilt after the game")
    zones = pk["coverage_map"]["defenses"]["IND"]["zones"]
    for z in built["air_leak"]["data"]["CIN"]["zones"]:
        assert z["allowed_yards"] == pytest.approx(zones[z["zone"]]["yards_pg"], abs=.11)
        assert abs(z["yards_rank"] - zones[z["zone"]]["rank"]) <= 2        # the map also counts other teams' games from this week


def test_a_part_time_man_or_a_pass_rusher_is_never_a_limiter():
    m = K.defenders(K.cut(K.load(2026), 16))
    lim = m[m.label == "LIMITS"]
    assert len(lim) and lim.snap.min() >= K.REGULAR and lim.tgt.min() >= 10
    assert (lim[lim.grp == "LB"].tgt / lim[lim.grp == "LB"].g).min() >= K.COVERS


def test_a_player_ruled_out_is_left_out(ctx):
    x = C.Ctx(GAME, ctx.kickoff_utc, ctx.as_of, prior={"lineup": {"data": {"out": {"CIN": ["CIN|tee higgins"], "IND": ["IND|jonathan taylor"]}}}})
    assert "CIN|tee higgins" not in A.build(x)["players"]
    assert "IND|jonathan taylor" not in G.build(x)["players"]


def test_strength_is_capped_until_proven():
    assert K.strength("air", 100, {"air": {"verdict": "NOT PROVEN"}}) == .3
    assert K.strength("air", 50, {"air": {"verdict": "HELD"}}) == 0
    assert K.strength("air", 100, {}) == .3
    assert K.to_score("air", 1.0, {"scale": {"air": [.8, 1.0, 1.2]}}) == 50
