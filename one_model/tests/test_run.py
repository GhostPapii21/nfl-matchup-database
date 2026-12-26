"""The run fires in order, the parts agree, and slips come last off the projection of record."""
from datetime import datetime, timedelta, timezone

from one_model import contract as C, edges, projection, run

KO = datetime(2026, 12, 26, 21, 30, tzinfo=timezone.utc)
K = C.who("CIN", "Ja'Marr Chase")


def ctx(hours=2):
    return C.Ctx("2026_16_CIN_IND", KO, KO - timedelta(hours=hours))


def row(**k):
    return {"player": "Ja'Marr Chase", "player_id": "1", "team": "CIN", "pos": "WR", "market": "rec_yds", "projection": 90.0, "usual": 70.0, "low": 40, "high": 150, "breakout_is": 105,
            "breakout_chance": .3, "breakout_shown": .3, "facts": {"spread": 9.5}, "read": "PASS", **k}


def parts(seen, **over):
    def make(s):
        def build(c):
            assert list(c.prior) == list(C.ORDER[:C.ORDER.index(s)]), "a part ran out of order"
            seen.append(s)
            return over.get(s) or C.result(s, data={"rows": [row()]} if s == "projection" else {})
        return build
    return {s: make(s) for s in C.ORDER}


def slip(projection=90.0):
    return C.result("slips", data={"slips": [{"legs": [{"key": K, "market": "rec_yds", "projection": projection, "player": "Ja'Marr Chase", "label": "60+"}]}]})


def test_every_part_fires_once_in_order_and_slips_are_last():
    seen = []
    d = run.run(ctx(), parts(seen))
    assert seen == list(C.ORDER) and seen[-1] == "slips" and d["status"] == "COMPLETE"


def test_no_slip_without_a_projection():
    seen = []
    d = run.run(ctx(), parts(seen, projection=C.result("projection", "MISSING", missing=["none"])))
    assert "slips" not in seen and d["status"] == "BLOCKED" and not d["stages"]["slips"]["data"]["slips"]


def test_a_broken_part_is_named_and_stops_the_slip():
    p = parts([])
    p["memory"] = lambda c: 1 / 0
    d = run.run(ctx(), p)
    assert d["status"] == "BLOCKED" and d["states"]["memory"] == "MISSING" and d["states"]["randomness"] == "OK" and d["states"]["slips"] == "MISSING"


def test_a_file_from_after_the_run_time_is_refused():
    late = C.result("pressure", sources=[{"path": "x", "made_at": KO.isoformat()}])
    assert run.run(ctx(), parts([], pressure=late))["status"] == "BLOCKED"


def test_a_slip_leg_must_rest_on_the_projection_of_record():
    assert run.run(ctx(), parts([], slips=slip()))["status"] == "COMPLETE"
    assert run.run(ctx(), parts([], slips=slip(120.0)))["status"] == "BLOCKED"
    out = C.result("lineup", data={"out": [{"team": "CIN", "name": "Ja'Marr Chase", "id": "1"}]})
    assert run.run(ctx(), parts([], slips=slip(), lineup=out))["status"] == "BLOCKED"


def test_projections_made_on_an_old_line_or_the_wrong_passer_are_called_stale():
    c = ctx()
    c.prior = {"conditions": {"data": {"line": {"home_favored_by": -9.5}}}, "lineup": {"data": {"qb": {"IND": {"id": "7", "name": "A"}}, "out": []}}}
    made = c.as_of - timedelta(minutes=10)
    ind = row(team="IND", facts={"spread": -7.5})
    assert len(projection.stale(c, [ind], made)) == 1
    assert projection.stale(c, [row(team="IND", facts={"spread": -9.5})], made) == []
    assert projection.stale(c, [row(team="IND", market="pass_att", player_id="8", facts={"spread": -9.5})], made) == ["projections with A at quarterback for IND"]
    assert projection.stale(c, [], made - timedelta(hours=4))


def test_edges_order_by_measured_chance_and_evidence_only_settles_ties():
    c, loud = ctx(), [{"says": "up", "text": "leak", "strength": 1.0, "kind": "x", "markets": ["rec_yds"]}]
    a, b, d = row(), row(player="Tee Higgins", breakout_chance=.31, breakout_shown=.31), row(player="Mike Gesicki", breakout_chance=.1, breakout_shown=.1)
    c.prior = {"projection": C.result("projection", data={"rows": [a, b, d]}), "air_leak": C.result("air_leak", players={K: loud, C.who("CIN", "Mike Gesicki"): loud * 3})}
    r = edges.build(c)["data"]["ranking"]
    assert [x["player"] for x in r] == ["Ja'Marr Chase", "Tee Higgins", "Mike Gesicki"]
    assert r[0]["breakout_chance"] == .3 and r[0]["up"] == ["air_leak"]


def test_rushing_evidence_does_not_speak_for_catches():
    e = {"markets": ["rush_yds"]}
    assert edges.fits(e, "rush_yds") and not edges.fits(e, "rec_yds") and edges.fits({}, "rec_yds")
